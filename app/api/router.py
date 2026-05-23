from fastapi import APIRouter
from app.api.endpoints import auth, users, notifications, payments

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(users.router, prefix="/users", tags=["Users"])
api_router.include_router(notifications.router, prefix="/notification", tags=["Notifications"])
api_router.include_router(payments.router, prefix="/payment", tags=["Payments"])
