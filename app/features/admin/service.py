"""Admin panel service layer."""

import time
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.cache import get_redis_client
from app.core.config import settings
from app.core.database import engine
from app.core.feature_flags import FeatureFlag, FeatureFlagState, feature_manager
from app.core.logging import get_logger
from app.core.security import get_password_hash
from app.features.users.models import User
from app.features.users.repository import UserRepository

from .schemas import (
    AdminStatsResponse,
    AdminUserResponse,
    AdminUserUpdate,
    BlockIPRequest,
    BlockedIP,
    ComponentHealth,
    ConfigItem,
    FeatureFlagCreate,
    FeatureFlagResponse,
    FeatureFlagUpdate,
    HealthStatus,
    SecurityAuditResponse,
    SecurityEvent,
    SystemHealthResponse,
)

logger = get_logger(__name__)


class AdminService:
    """Admin panel service for system management."""

    def __init__(self, db: Session):
        self.db = db
        self.user_repo = UserRepository(db)
        self.redis = get_redis_client()

    # ==================== Feature Flags ====================

    def get_feature_flags(self) -> list[FeatureFlagResponse]:
        """Get all feature flags."""
        flags = feature_manager.get_all_flags()
        return [
            FeatureFlagResponse(
                name=flag.name,
                state=flag.state.value,
                description=flag.description,
                percentage=flag.percentage,
                allowed_users=list(flag.allowed_users) if flag.allowed_users else [],
                metadata=flag.metadata or {},
                is_enabled=flag.is_enabled(),
            )
            for flag in flags.values()
        ]

    def create_feature_flag(self, data: FeatureFlagCreate) -> bool:
        """Create a new feature flag."""
        flag = FeatureFlag(
            name=data.name,
            state=FeatureState(data.state),
            description=data.description,
            percentage=data.percentage,
            allowed_users=set(data.allowed_users),
            metadata=data.metadata,
        )
        return feature_manager.create_flag(flag)

    def update_feature_flag(self, name: str, data: FeatureFlagUpdate) -> bool:
        """Update an existing feature flag."""
        flag = feature_manager.get_flag(name)
        if not flag:
            return False

        if data.state is not None:
            flag.state = FeatureState(data.state)
        if data.description is not None:
            flag.description = data.description
        if data.percentage is not None:
            flag.percentage = data.percentage
        if data.allowed_users is not None:
            flag.allowed_users = set(data.allowed_users)
        if data.metadata is not None:
            flag.metadata = data.metadata

        return feature_manager.create_flag(flag)

    def delete_feature_flag(self, name: str) -> bool:
        """Delete a feature flag."""
        return feature_manager.delete_flag(name)

    def toggle_feature_flag(self, name: str, state: FeatureFlagState) -> bool:
        """Toggle feature flag state."""
        return feature_manager.toggle_flag(name, FeatureState(state))

    # ==================== System Health ====================

    def get_system_health(self) -> SystemHealthResponse:
        """Get comprehensive system health."""
        components: list[ComponentHealth] = []
        overall_status = HealthStatus.HEALTHY

        # Check Database
        db_start = time.time()
        try:
            with engine.connect() as conn:
                conn.execute("SELECT 1")
            db_status = HealthStatus.HEALTHY
        except Exception as e:
            db_status = HealthStatus.UNHEALTHY
            overall_status = HealthStatus.UNHEALTHY
            logger.error("Database health check failed", error=str(e))
        db_time = (time.time() - db_start) * 1000

        components.append(ComponentHealth(
            name="database",
            status=db_status,
            response_time_ms=round(db_time, 2),
            last_checked=datetime.now(timezone.utc),
        ))

        # Check Redis
        redis_start = time.time()
        try:
            self.redis.ping()
            redis_status = HealthStatus.HEALTHY
        except Exception as e:
            redis_status = HealthStatus.UNHEALTHY
            overall_status = HealthStatus.UNHEALTHY
            logger.error("Redis health check failed", error=str(e))
        redis_time = (time.time() - redis_start) * 1000

        components.append(ComponentHealth(
            name="redis",
            status=redis_status,
            response_time_ms=round(redis_time, 2),
            last_checked=datetime.now(timezone.utc),
        ))

        # Check Celery (if configured)
        celery_start = time.time()
        try:
            from app.core.celery_app import celery_app
            celery_app.control.ping(timeout=1)
            celery_status = HealthStatus.HEALTHY
        except Exception:
            celery_status = HealthStatus.DEGRADED  # Celery not critical
        celery_time = (time.time() - celery_start) * 1000

        components.append(ComponentHealth(
            name="celery",
            status=celery_status,
            response_time_ms=round(celery_time, 2),
            last_checked=datetime.now(timezone.utc),
        ))

        # Check External Services (optional)
        cashfree_start = time.time()
        try:
            # Light-weight check - just verify config
            if settings.CASHFREE_APP_ID and settings.CASHFREE_SECRET_KEY:
                cashfree_status = HealthStatus.HEALTHY
            else:
                cashfree_status = HealthStatus.DEGRADED
        except Exception:
            cashfree_status = HealthStatus.DEGRADED
        cashfree_time = (time.time() - cashfree_start) * 1000

        components.append(ComponentHealth(
            name="cashfree_config",
            status=cashfree_status,
            response_time_ms=round(cashfree_time, 2),
            last_checked=datetime.now(timezone.utc),
        ))

        return SystemHealthResponse(
            overall_status=overall_status,
            components=components,
            timestamp=datetime.now(timezone.utc),
            version="2.0.0",
        )

    # ==================== Security Audit ====================

    def get_security_events(
        self,
        hours: int = 24,
        event_type: Optional[str] = None,
        limit: int = 100,
    ) -> SecurityAuditResponse:
        """Get security audit events from logs."""
        # In production, this would query your log aggregation system
        # For now, return mock data based on Redis security logs
        events: list[SecurityEvent] = []

        try:
            # Get recent blocked IPs
            blocked_key = "security:blocked_ips"
            blocked = self.redis.smembers(blocked_key)

            for ip in blocked:
                ip_str = ip.decode() if isinstance(ip, bytes) else ip
                events.append(SecurityEvent(
                    timestamp=datetime.now(timezone.utc),
                    event_type="ip_blocked",
                    ip=ip_str,
                    user_id=None,
                    path="/api",
                    method="GET",
                    details={"reason": "Rate limit exceeded"},
                ))

        except Exception as e:
            logger.error("Failed to fetch security events", error=str(e))

        return SecurityAuditResponse(
            events=events[:limit],
            total_events=len(events),
            period=f"Last {hours} hours",
        )

    def block_ip(self, request: BlockIPRequest, blocked_by: str) -> bool:
        """Block an IP address."""
        try:
            key = f"blocked_ip:{request.ip}"
            duration = request.duration_hours or 24

            data = {
                "ip": request.ip,
                "reason": request.reason,
                "blocked_at": datetime.now(timezone.utc).isoformat(),
                "expires_at": (datetime.now(timezone.utc) + timedelta(hours=duration)).isoformat(),
                "blocked_by": blocked_by,
            }

            self.redis.hmset(key, data)
            self.redis.expire(key, duration * 3600)

            # Add to blocked set for quick lookup
            self.redis.sadd("security:blocked_ips", request.ip)

            logger.warning("IP manually blocked", ip=request.ip, reason=request.reason, by=blocked_by)
            return True

        except Exception as e:
            logger.error("Failed to block IP", ip=request.ip, error=str(e))
            return False

    def unblock_ip(self, ip: str) -> bool:
        """Unblock an IP address."""
        try:
            key = f"blocked_ip:{ip}"
            self.redis.delete(key)
            self.redis.srem("security:blocked_ips", ip)

            logger.info("IP unblocked", ip=ip)
            return True

        except Exception as e:
            logger.error("Failed to unblock IP", ip=ip, error=str(e))
            return False

    def get_blocked_ips(self) -> list[BlockedIP]:
        """Get list of blocked IPs."""
        blocked: list[BlockedIP] = []

        try:
            keys = self.redis.keys("blocked_ip:*")
            for key in keys:
                data = self.redis.hgetall(key)
                if data:
                    ip = key.decode().replace("blocked_ip:", "") if isinstance(key, bytes) else key.replace("blocked_ip:", "")
                    blocked.append(BlockedIP(
                        ip=ip,
                        reason=data.get(b"reason", b"").decode() if isinstance(data.get(b"reason"), bytes) else str(data.get("reason", "")),
                        blocked_at=datetime.fromisoformat(data.get(b"blocked_at", b"").decode() if isinstance(data.get(b"blocked_at"), bytes) else str(data.get("blocked_at", ""))),
                        expires_at=datetime.fromisoformat(data.get(b"expires_at", b"").decode() if isinstance(data.get(b"expires_at"), bytes) else str(data.get("expires_at", ""))) if data.get(b"expires_at") or data.get("expires_at") else None,
                        blocked_by=data.get(b"blocked_by", b"").decode() if isinstance(data.get(b"blocked_by"), bytes) else str(data.get("blocked_by", "")),
                    ))
        except Exception as e:
            logger.error("Failed to get blocked IPs", error=str(e))

        return blocked

    # ==================== User Management ====================

    def get_users(
        self,
        skip: int = 0,
        limit: int = 100,
        is_active: Optional[bool] = None,
        is_superuser: Optional[bool] = None,
    ) -> list[AdminUserResponse]:
        """Get users with optional filters."""
        query = self.db.query(User)

        if is_active is not None:
            query = query.filter(User.is_active == is_active)
        if is_superuser is not None:
            query = query.filter(User.is_superuser == is_superuser)

        users = query.offset(skip).limit(limit).all()

        return [
            AdminUserResponse(
                id=user.id,
                email=user.email,
                phone=user.phone,
                is_active=user.is_active,
                is_superuser=user.is_superuser,
                is_staff=getattr(user, "is_staff", False),
                created_at=user.created_at,
                last_login=getattr(user, "last_login", None),
            )
            for user in users
        ]

    def update_user(self, user_id: int, data: AdminUserUpdate) -> Optional[AdminUserResponse]:
        """Update user admin status."""
        user = self.user_repo.get_by_id(user_id)
        if not user:
            return None

        if data.is_active is not None:
            user.is_active = data.is_active
        if data.is_superuser is not None:
            user.is_superuser = data.is_superuser
        if data.is_staff is not None:
            user.is_staff = data.is_staff

        self.db.commit()
        self.db.refresh(user)

        return AdminUserResponse(
            id=user.id,
            email=user.email,
            phone=user.phone,
            is_active=user.is_active,
            is_superuser=user.is_superuser,
            is_staff=getattr(user, "is_staff", False),
            created_at=user.created_at,
            last_login=getattr(user, "last_login", None),
        )

    # ==================== System Statistics ====================

    def get_system_stats(self) -> AdminStatsResponse:
        """Get system-wide statistics."""
        # User statistics
        total_users = self.db.query(User).count()
        active_today = self.db.query(User).filter(
            User.last_login >= datetime.now(timezone.utc) - timedelta(days=1)
        ).count() if hasattr(User, 'last_login') else 0

        # Cache statistics
        try:
            info = self.redis.info()
            cache_hit_rate = info.get("keyspace_hits", 0) / (info.get("keyspace_hits", 0) + info.get("keyspace_misses", 1)) * 100
        except Exception:
            cache_hit_rate = 0.0

        # Notification queue size
        try:
            queue_size = self.redis.llen("celery")
        except Exception:
            queue_size = 0

        # System uptime (approximate from Redis)
        try:
            uptime_hours = info.get("uptime_in_seconds", 0) / 3600
        except Exception:
            uptime_hours = 0.0

        return AdminStatsResponse(
            total_users=total_users,
            active_users_today=active_today,
            total_orders=0,  # Would query from payments
            total_revenue=0.0,
            pending_payments=0,
            notification_queue_size=queue_size,
            system_uptime_hours=round(uptime_hours, 2),
            cache_hit_rate=round(cache_hit_rate, 2),
        )

    # ==================== Configuration ====================

    def get_config(self) -> list[ConfigItem]:
        """Get system configuration."""
        return [
            ConfigItem(
                key="DEBUG",
                value=settings.DEBUG,
                description="Debug mode enabled",
                is_sensitive=False,
                updated_at=datetime.now(timezone.utc),
            ),
            ConfigItem(
                key="RATE_LIMIT",
                value=settings.RATE_LIMIT,
                description="Global rate limit",
                is_sensitive=False,
                updated_at=datetime.now(timezone.utc),
            ),
            ConfigItem(
                key="JWT_ACCESS_TOKEN_LIFETIME",
                value=settings.JWT_ACCESS_TOKEN_LIFETIME,
                description="JWT access token lifetime in minutes",
                is_sensitive=False,
                updated_at=datetime.now(timezone.utc),
            ),
            ConfigItem(
                key="CASHFREE_ENV",
                value=settings.CASHFREE_ENV,
                description="Cashfree environment",
                is_sensitive=False,
                updated_at=datetime.now(timezone.utc),
            ),
        ]

    def trigger_maintenance_mode(self, enabled: bool, message: str = "") -> bool:
        """Enable/disable maintenance mode."""
        flag = feature_manager.get_flag("maintenance_mode")
        if not flag:
            return False

        flag.state = FeatureState.ON if enabled else FeatureState.OFF
        flag.metadata = {"message": message, "enabled_by": "admin"}

        return feature_manager.create_flag(flag)