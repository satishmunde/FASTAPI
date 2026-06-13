"""Admin panel API routes."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_current_superuser
from app.features.users.models import User

from .schemas import (
    AdminStatsResponse,
    AdminUserResponse,
    AdminUserUpdate,
    BlockIPRequest,
    BlockedIP,
    ConfigItem,
    FeatureFlagCreate,
    FeatureFlagResponse,
    FeatureFlagState,
    FeatureFlagUpdate,
    HealthStatus,
    SecurityAuditResponse,
    SystemHealthResponse,
    UnblockIPRequest,
)
from .service import AdminService

router = APIRouter(prefix="/admin", tags=["admin"])


def get_admin_service(db: Session = Depends(get_db)) -> AdminService:
    """Dependency to get AdminService."""
    return AdminService(db)


# ==================== Dashboard ====================

@router.get("/dashboard/stats", response_model=AdminStatsResponse)
async def get_dashboard_stats(
    current_user: User = Depends(get_current_superuser),
    service: AdminService = Depends(get_admin_service),
):
    """Get admin dashboard statistics."""
    return service.get_system_stats()


# ==================== Feature Flags ====================

@router.get("/features", response_model=list[FeatureFlagResponse])
async def list_feature_flags(
    current_user: User = Depends(get_current_superuser),
    service: AdminService = Depends(get_admin_service),
):
    """List all feature flags."""
    return service.get_feature_flags()


@router.post("/features", status_code=status.HTTP_201_CREATED)
async def create_feature_flag(
    data: FeatureFlagCreate,
    current_user: User = Depends(get_current_superuser),
    service: AdminService = Depends(get_admin_service),
):
    """Create a new feature flag."""
    success = service.create_feature_flag(data)
    if not success:
        raise HTTPException(status_code=400, detail="Failed to create feature flag")
    return {"message": "Feature flag created", "name": data.name}


@router.patch("/features/{name}")
async def update_feature_flag(
    name: str,
    data: FeatureFlagUpdate,
    current_user: User = Depends(get_current_superuser),
    service: AdminService = Depends(get_admin_service),
):
    """Update a feature flag."""
    success = service.update_feature_flag(name, data)
    if not success:
        raise HTTPException(status_code=404, detail="Feature flag not found")
    return {"message": "Feature flag updated", "name": name}


@router.post("/features/{name}/toggle")
async def toggle_feature_flag(
    name: str,
    state: FeatureFlagState,
    current_user: User = Depends(get_current_superuser),
    service: AdminService = Depends(get_admin_service),
):
    """Toggle feature flag state."""
    success = service.toggle_feature_flag(name, state)
    if not success:
        raise HTTPException(status_code=404, detail="Feature flag not found")
    return {
        "message": f"Feature flag '{name}' set to {state.value}",
        "enabled": state == FeatureFlagState.ON,
    }


@router.delete("/features/{name}")
async def delete_feature_flag(
    name: str,
    current_user: User = Depends(get_current_superuser),
    service: AdminService = Depends(get_admin_service),
):
    """Delete a feature flag."""
    success = service.delete_feature_flag(name)
    if not success:
        raise HTTPException(status_code=404, detail="Feature flag not found")
    return {"message": "Feature flag deleted", "name": name}


# ==================== System Health ====================

@router.get("/health", response_model=SystemHealthResponse)
async def get_system_health(
    current_user: User = Depends(get_current_superuser),
    service: AdminService = Depends(get_admin_service),
):
    """Get detailed system health status."""
    return service.get_system_health()


@router.post("/maintenance-mode")
async def set_maintenance_mode(
    enabled: bool,
    message: str = "System maintenance in progress",
    current_user: User = Depends(get_current_superuser),
    service: AdminService = Depends(get_admin_service),
):
    """Enable/disable maintenance mode."""
    success = service.trigger_maintenance_mode(enabled, message)
    if not success:
        raise HTTPException(status_code=400, detail="Failed to toggle maintenance mode")

    return {
        "message": f"Maintenance mode {'enabled' if enabled else 'disabled'}",
        "maintenance_mode": enabled,
    }


# ==================== Security ====================

@router.get("/security/events", response_model=SecurityAuditResponse)
async def get_security_events(
    hours: int = Query(default=24, ge=1, le=168),
    event_type: Optional[str] = None,
    limit: int = Query(default=100, ge=1, le=1000),
    current_user: User = Depends(get_current_superuser),
    service: AdminService = Depends(get_admin_service),
):
    """Get security audit events."""
    return service.get_security_events(hours=hours, event_type=event_type, limit=limit)


@router.get("/security/blocked-ips", response_model=list[BlockedIP])
async def get_blocked_ips(
    current_user: User = Depends(get_current_superuser),
    service: AdminService = Depends(get_admin_service),
):
    """Get list of blocked IP addresses."""
    return service.get_blocked_ips()


@router.post("/security/block-ip")
async def block_ip(
    request: BlockIPRequest,
    current_user: User = Depends(get_current_superuser),
    service: AdminService = Depends(get_admin_service),
):
    """Block an IP address."""
    success = service.block_ip(request, blocked_by=current_user.email)
    if not success:
        raise HTTPException(status_code=400, detail="Failed to block IP")
    return {"message": f"IP {request.ip} blocked", "ip": request.ip}


@router.post("/security/unblock-ip")
async def unblock_ip(
    request: UnblockIPRequest,
    current_user: User = Depends(get_current_superuser),
    service: AdminService = Depends(get_admin_service),
):
    """Unblock an IP address."""
    success = service.unblock_ip(request.ip)
    if not success:
        raise HTTPException(status_code=400, detail="Failed to unblock IP")
    return {"message": f"IP {request.ip} unblocked", "ip": request.ip}


# ==================== User Management ====================

@router.get("/users", response_model=list[AdminUserResponse])
async def list_users(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    is_active: Optional[bool] = None,
    is_superuser: Optional[bool] = None,
    current_user: User = Depends(get_current_superuser),
    service: AdminService = Depends(get_admin_service),
):
    """List all users with optional filters."""
    return service.get_users(skip=skip, limit=limit, is_active=is_active, is_superuser=is_superuser)


@router.patch("/users/{user_id}", response_model=AdminUserResponse)
async def update_user(
    user_id: int,
    data: AdminUserUpdate,
    current_user: User = Depends(get_current_superuser),
    service: AdminService = Depends(get_admin_service),
):
    """Update user admin status."""
    if user_id == current_user.id and data.is_superuser is False:
        raise HTTPException(status_code=400, detail="Cannot remove your own superuser status")

    result = service.update_user(user_id, data)
    if not result:
        raise HTTPException(status_code=404, detail="User not found")
    return result


# ==================== Configuration ====================

@router.get("/config", response_model=list[ConfigItem])
async def get_config(
    current_user: User = Depends(get_current_superuser),
    service: AdminService = Depends(get_admin_service),
):
    """Get system configuration (non-sensitive)."""
    return service.get_config()


# ==================== Server Control ====================

@router.post("/cache/clear")
async def clear_cache(
    current_user: User = Depends(get_current_superuser),
):
    """Clear Redis cache."""
    from app.core.cache import get_redis_client

    try:
        redis = get_redis_client()
        redis.flushdb()
        return {"message": "Cache cleared successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to clear cache: {str(e)}")