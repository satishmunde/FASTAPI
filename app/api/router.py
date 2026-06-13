from fastapi import APIRouter

from app.features.admin.router import router as admin_router
from app.features.auth.router import router as auth_router
from app.features.notifications.router import router as notifications_router
from app.features.payments.router import router as payments_router
from app.features.users.router import router as users_router

api_router = APIRouter()
api_router.include_router(auth_router, prefix="/auth", tags=["Authentication"])
api_router.include_router(users_router, prefix="/users", tags=["Users"])
api_router.include_router(notifications_router, prefix="/notification", tags=["Notifications"])
api_router.include_router(payments_router, prefix="/payment", tags=["Payments"])
api_router.include_router(admin_router, prefix="/admin", tags=["Admin"])
