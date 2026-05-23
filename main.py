import logging
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, ORJSONResponse
from sqlalchemy.exc import SQLAlchemyError, IntegrityError

from app.core.config import settings
from app.core.database import Base, engine
from app.core.websockets import manager as ws_manager
from app.api.router import api_router

# Configure logging formats
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize database tables on startup (ensures SQLite is instantly active)
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="State-of-the-art asynchronous FastAPI server boilerplate featuring Auth, WebSockets, Payments, and Notifications.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    default_response_class=ORJSONResponse
)

# Parse CORS allowed hosts
origins = [origin.strip() for origin in settings.ALLOWED_HOSTS.split(",")]

# 1. Register Standard CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 2. Register Custom HTTP Nested Security Headers Middleware
@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Inject browser protection and security hardening headers in every HTTP response"""
    response = await call_next(request)
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if not settings.DEBUG:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response

# Include central endpoints
app.include_router(api_router, prefix="/api")

@app.exception_handler(IntegrityError)
async def integrity_exception_handler(request: Request, exc: IntegrityError):
    logger.error(f"Database integrity violation on {request.url.path}: {str(exc)}")
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"error": "Resource conflict", "detail": "This record already exists or violates a database constraint."}
    )

@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_exception_handler(request: Request, exc: SQLAlchemyError):
    logger.error(f"Database connection error on {request.url.path}: {str(exc)}")
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"error": "Database service unavailable", "detail": "Operations are temporarily delayed. Please try again shortly."}
    )

@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    logger.exception(f"Unhandled exception occurred on {request.url.path}: {str(exc)}")
    detail = str(exc) if settings.DEBUG else "An unexpected system error occurred."
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"error": "Internal server error", "detail": detail}
    )


@app.get("/")
def read_root():
    """Service health status dashboard"""
    return {
        "message": f"Welcome to the {settings.PROJECT_NAME} API server!",
        "status": "active",
        "company": settings.COMPANY_NAME
    }


# WebSocket endpoint for real-time notifications
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket, token: str = Query(...)):
    """
    Live WebSocket gateway.
    Accepts client sockets, decodes access tokens, maps connection states,
    and supports active real-time notification dispatching.
    """
    user_id = await ws_manager.connect(websocket, token)
    if not user_id:
        return

    logger.info(f"WebSocket client registered: user ID: {user_id}")
    
    try:
        while True:
            # Keep socket alive and receive echo payloads if dispatched
            data = await websocket.receive_text()
            await websocket.send_json({"event": "echo", "data": data})
    except WebSocketDisconnect:
        ws_manager.disconnect(user_id, websocket)
        logger.info(f"WebSocket client disconnected: user ID: {user_id}")
    except Exception as e:
        logger.error(f"WebSocket exception for user {user_id}: {str(e)}")
        ws_manager.disconnect(user_id, websocket)
