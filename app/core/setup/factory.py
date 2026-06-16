"""Reusable FastAPI application factory."""

import json
import time
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Query, Request, WebSocket, WebSocketDisconnect, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
import structlog
import msgspec
from typing import Any

from app.api.router import api_router
from app.core.cache.cache import get_valkey_client
from app.core.setup.config import settings
from app.core.db.database import engine
from app.core.setup.feature_flags import feature_manager
from app.core.observability.logging import get_logger, setup_logging
from app.core.observability.monitoring import health_manager, setup_monitoring, MetricsCollector
from app.core.web.rate_limit import limiter
from app.core.web.security_middleware import setup_security_middleware
from app.core.messaging import ws_manager, nats_service

class MsgSpecJSONResponse(JSONResponse):
    """Extremely fast JSON response using msgspec."""
    def render(self, content: Any) -> bytes:
        return msgspec.json.encode(content)

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager with graceful shutdown (G-RUN-04)."""
    # Initialize feature flags
    feature_manager.initialize_defaults()
    
    # Initialize NATS connection
    await nats_service.connect()
    
    # Start the distributed WebSocket listener
    await ws_manager.start_nats_listener()
    
    # Start NATS JetStream Event Consumers
    from app.features.auth.events import start_auth_consumers
    from app.features.notifications.events import start_notification_consumers
    await start_auth_consumers()
    await start_notification_consumers()
    
    logger.info("Application startup complete", version="2.0.0")
    yield
    # Shutdown: cleanup resources
    logger.info("Application shutting down - disposing database engine")
    engine.dispose()
    logger.info("Closing Valkey/Redis connections")
    try:
        get_valkey_client().close()
    except Exception:
        pass
        
    logger.info("Closing NATS connection")
    await nats_service.shutdown()
    
    logger.info("Shutdown complete")


def create_app() -> FastAPI:
    setup_logging()

    application = FastAPI(
        title=settings.PROJECT_NAME,
        description="DineFlow Restaurant POS Server core services with authentication, payments, and notifications.",
        version="2.0.0",
        docs_url="/docs" if settings.DEBUG else None,
        redoc_url="/redoc" if settings.DEBUG else None,
        lifespan=lifespan,
        default_response_class=MsgSpecJSONResponse,
    )

    # Setup security middleware (IP blocking, SQL injection detection, XSS protection)
    setup_security_middleware(application)

    # Setup monitoring (Prometheus metrics, health checks)
    setup_monitoring(application)

    # Rate limiting
    application.state.limiter = limiter
    application.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    application.add_middleware(SlowAPIMiddleware)

    # CORS configuration
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Webhook-Signature", "X-Webhook-Timestamp", "X-Request-ID"],
    )

    @application.middleware("http")
    async def add_request_id_and_enhanced_headers(request: Request, call_next):
        """Add request ID for tracing and enhanced security headers (G-OBS-03)."""
        request_id = str(uuid4())
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(
            request_id=request_id,
            path=request.url.path,
            method=request.method,
        )

        # Check maintenance mode
        maintenance, message = feature_manager.check_maintenance_mode()
        if maintenance and not request.url.path.startswith("/api/admin"):
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={"error": "Maintenance mode", "message": message},
                headers={"X-Request-ID": request_id},
            )

        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id

        # Add comprehensive security headers
        security_headers = {
            "X-Frame-Options": "DENY",
            "X-Content-Type-Options": "nosniff",
            "X-XSS-Protection": "1; mode=block",
            "Referrer-Policy": "strict-origin-when-cross-origin",
            "Permissions-Policy": "geolocation=(), microphone=(), camera=(), payment=()",
        }

        for header, value in security_headers.items():
            response.headers[header] = value

        if not settings.DEBUG:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains; preload"
            # CSP in production
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; "
                "script-src 'self' 'unsafe-inline'; "
                "style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data: https:; "
                "font-src 'self'; "
                "connect-src 'self'; "
                "frame-ancestors 'none'; "
                "base-uri 'self'; "
                "form-action 'self';"
            )

        return response

    application.include_router(api_router, prefix="/api")

    @application.exception_handler(IntegrityError)
    async def integrity_exception_handler(request: Request, exc: IntegrityError):
        logger.error("Database integrity violation", path=request.url.path)
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "Resource conflict", "detail": "Database constraint violation"},
        )

    @application.exception_handler(SQLAlchemyError)
    async def sqlalchemy_exception_handler(request: Request, exc: SQLAlchemyError):
        logger.error("Database error", path=request.url.path, error=str(exc))
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"error": "Database service unavailable"},
        )

    @application.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception):
        logger.exception("Unhandled exception", path=request.url.path)
        detail = str(exc) if settings.DEBUG else "An unexpected system error occurred."
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "Internal server error", "detail": detail},
        )

    @application.get("/")
    def read_root():
        return {
            "message": f"Welcome to the {settings.PROJECT_NAME} API server",
            "status": "active",
            "company": settings.COMPANY_NAME,
        }

    @application.get("/health")
    async def health_check():
        """Basic health check endpoint."""
        return {"status": "healthy", "version": "2.0.0"}

    @application.get("/health/live")
    def health_live():
        """Liveness probe - check if application is running."""
        return {"status": "alive", "timestamp": structlog.contextvars.get_contextvars().get("timestamp")}

    @application.get("/health/ready")
    async def health_ready():
        """Readiness probe - check if application can serve requests."""
        detailed_checks = await health_manager.run_checks()
        overall_status = detailed_checks.get("status", "unhealthy")
        return JSONResponse(
            status_code=status.HTTP_200_OK if overall_status == "healthy" else status.HTTP_503_SERVICE_UNAVAILABLE,
            content=detailed_checks,
        )

    @application.get("/health/deps")
    async def health_deps():
        """Dependency health check - includes external services."""
        from app.core.setup.config import settings

        checks = await health_manager.run_checks()

        # Add external service checks
        external_services = {}

        # Check Cashfree config
        external_services["cashfree"] = {
            "status": "healthy" if settings.CASHFREE_APP_ID and settings.CASHFREE_SECRET_KEY else "not_configured",
            "environment": settings.CASHFREE_ENV,
        }

        # Check Firebase config
        external_services["firebase"] = {
            "status": "healthy" if settings.FIREBASE_SERVICE_ACCOUNT_FILE else "not_configured",
        }

        checks["external_services"] = external_services

        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content=checks,
        )

    @application.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket, token: str = Query(...)):
        """WebSocket endpoint with metrics and monitoring."""
        user_id = await ws_manager.connect(websocket, token)
        if not user_id:
            return

        # Update metrics
        MetricsCollector.update_websocket_connections(
            len([conns for conns in ws_manager.active_connections.values() for _ in conns])
        )

        await websocket.send_json({"event": "connected", "user_id": user_id})

        try:
            while True:
                raw = await websocket.receive_text()
                try:
                    message = json.loads(raw)
                except json.JSONDecodeError:
                    await websocket.send_json({"event": "error", "detail": "Invalid JSON payload"})
                    continue

                action = message.get("action")
                if action == "ping":
                    await websocket.send_json({"event": "pong", "timestamp": time.time()})
                elif action == "subscribe":
                    await websocket.send_json({"event": "subscribed", "channel": "notifications"})
                else:
                    await websocket.send_json(
                        {"event": "error", "detail": "Unsupported action. Use ping or subscribe."}
                    )
        except WebSocketDisconnect:
            ws_manager.disconnect(user_id, websocket)
            # Update metrics on disconnect
            MetricsCollector.update_websocket_connections(
                len([conns for conns in ws_manager.active_connections.values() for _ in conns])
            )

    return application
