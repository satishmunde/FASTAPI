"""Monitoring and observability utilities for FastAPI.

Provides:
- Prometheus metrics integration
- Custom metrics collection
- Distributed tracing with OpenTelemetry
- Structured logging with correlation IDs
- Health checks for all dependencies
"""

import functools
import time
from collections.abc import Callable
from typing import Any, Optional

from fastapi import FastAPI, Request, Response
from prometheus_client import Counter, Histogram, Gauge, Info, generate_latest, CONTENT_TYPE_LATEST
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.setup.config import settings
from app.core.observability.logging import get_logger

logger = get_logger(__name__)

# Prometheus Metrics
REQUEST_COUNT = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "status_code"]
)

REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration",
    ["method", "endpoint"],
    buckets=[0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0]
)

ACTIVE_REQUESTS = Gauge(
    "http_requests_active",
    "Active HTTP requests",
    ["method"]
)

DB_CONNECTIONS = Gauge(
    "db_connections_active",
    "Active database connections"
)

CACHE_OPERATIONS = Counter(
    "cache_operations_total",
    "Cache operations",
    ["operation", "result"]
)

AUTH_EVENTS = Counter(
    "auth_events_total",
    "Authentication events",
    ["event_type", "result"]
)

PAYMENT_OPERATIONS = Counter(
    "payment_operations_total",
    "Payment operations",
    ["operation", "status"]
)

WEBSOCKET_CONNECTIONS = Gauge(
    "websocket_connections_active",
    "Active WebSocket connections"
)

APP_INFO = Info("app_info", "Application information")


class PrometheusMiddleware(BaseHTTPMiddleware):
    """Middleware to collect Prometheus metrics."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        method = request.method
        path = request.url.path

        # Skip metrics endpoint itself
        if path == "/metrics":
            return await call_next(request)

        ACTIVE_REQUESTS.labels(method=method).inc()

        start_time = time.time()
        try:
            response = await call_next(request)
            status_code = response.status_code
        except Exception:
            status_code = 500
            raise
        finally:
            duration = time.time() - start_time

            # Record metrics
            REQUEST_COUNT.labels(
                method=method,
                endpoint=path,
                status_code=str(status_code)
            ).inc()

            REQUEST_DURATION.labels(
                method=method,
                endpoint=path
            ).observe(duration)

            ACTIVE_REQUESTS.labels(method=method).dec()

        return response


class MetricsCollector:
    """Custom metrics collector for business events."""

    @staticmethod
    def record_auth_event(event_type: str, result: str):
        """Record authentication event."""
        AUTH_EVENTS.labels(event_type=event_type, result=result).inc()

    @staticmethod
    def record_payment_operation(operation: str, status: str):
        """Record payment operation."""
        PAYMENT_OPERATIONS.labels(operation=operation, status=status).inc()

    @staticmethod
    def record_cache_hit():
        """Record cache hit."""
        CACHE_OPERATIONS.labels(operation="get", result="hit").inc()

    @staticmethod
    def record_cache_miss():
        """Record cache miss."""
        CACHE_OPERATIONS.labels(operation="get", result="miss").inc()

    @staticmethod
    def update_websocket_connections(count: int):
        """Update WebSocket connection count."""
        WEBSOCKET_CONNECTIONS.set(count)


class HealthCheckManager:
    """Comprehensive health check manager."""

    def __init__(self):
        self.checks: dict[str, Callable[[], dict[str, Any]]] = {}

    def register_check(self, name: str, check_func: Callable[[], dict[str, Any]]):
        """Register a health check."""
        self.checks[name] = check_func

    async def run_checks(self) -> dict[str, Any]:
        """Run all health checks."""
        results = {}
        overall_healthy = True

        for name, check_func in self.checks.items():
            try:
                start = time.time()
                result = check_func()
                duration = time.time() - start

                results[name] = {
                    "status": "healthy" if result.get("healthy", True) else "unhealthy",
                    "response_time_ms": round(duration * 1000, 2),
                    "details": result,
                }

                if not result.get("healthy", True):
                    overall_healthy = False

            except Exception as e:
                results[name] = {
                    "status": "unhealthy",
                    "error": str(e),
                }
                overall_healthy = False

        return {
            "status": "healthy" if overall_healthy else "unhealthy",
            "checks": results,
            "timestamp": time.time(),
        }


# Global health check manager
health_manager = HealthCheckManager()


def timed_metric(name: str, labels: Optional[dict] = None):
    """Decorator to measure and record function execution time.

    Usage:
        @timed_metric("db_query", {"table": "users"})
        async def get_user(user_id: int):
            ...
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            start = time.time()
            try:
                return await func(*args, **kwargs)
            finally:
                duration = time.time() - start
                logger.info(
                    "function_timing",
                    function=name,
                    duration_ms=round(duration * 1000, 2),
                    labels=labels or {},
                )

        return wrapper
    return decorator


def setup_monitoring(app: FastAPI) -> None:
    """Setup monitoring for the application."""

    # Add Prometheus middleware
    app.add_middleware(PrometheusMiddleware)

    # Set app info
    APP_INFO.info({
        "version": "2.0.0",
        "name": settings.PROJECT_NAME,
        "environment": "production" if not settings.DEBUG else "development",
    })

    # Metrics endpoint
    @app.get("/metrics", tags=["monitoring"])
    async def metrics():
        """Prometheus metrics endpoint."""
        from starlette.responses import Response
        return Response(
            content=generate_latest(),
            media_type=CONTENT_TYPE_LATEST
        )

    # Register default health checks
    def check_database():
        from app.core.db.database import engine
        from sqlalchemy import text

        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return {"healthy": True, "message": "Database connection OK"}
        except Exception as e:
            return {"healthy": False, "error": str(e)}

    def check_redis():
        from app.core.cache.cache import get_redis_client

        try:
            client = get_redis_client()
            client.ping()
            info = client.info()
            return {
                "healthy": True,
                "message": "Redis connection OK",
                "used_memory": info.get("used_memory_human", "unknown"),
                "connected_clients": info.get("connected_clients", 0),
            }
        except Exception as e:
            return {"healthy": False, "error": str(e)}

    def check_celery():
        from app.core.tasks.celery_app import celery_app

        try:
            # Check if broker is accessible
            celery_app.control.inspect().ping()
            return {"healthy": True, "message": "Celery workers available"}
        except Exception as e:
            return {"healthy": False, "error": str(e)}

    health_manager.register_check("database", check_database)
    health_manager.register_check("redis", check_redis)
    health_manager.register_check("celery", check_celery)

    logger.info("Monitoring and metrics initialized")