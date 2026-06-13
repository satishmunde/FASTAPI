"""Admin panel schemas."""

from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


# Feature Flag Schemas
class FeatureFlagState(str, Enum):
    OFF = "off"
    ON = "on"
    PERCENTAGE = "percentage"
    USER_TARGET = "user_target"


class FeatureFlagCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    state: FeatureFlagState
    description: str = Field(default="", max_length=500)
    percentage: int = Field(default=0, ge=0, le=100)
    allowed_users: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class FeatureFlagUpdate(BaseModel):
    state: Optional[FeatureFlagState] = None
    description: Optional[str] = Field(default=None, max_length=500)
    percentage: Optional[int] = Field(default=None, ge=0, le=100)
    allowed_users: Optional[list[str]] = None
    metadata: Optional[dict[str, Any]] = None


class FeatureFlagResponse(BaseModel):
    name: str
    state: str
    description: str
    percentage: int
    allowed_users: list[str]
    metadata: dict[str, Any]
    is_enabled: bool


# System Health Schemas
class HealthStatus(str, Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"


class ComponentHealth(BaseModel):
    name: str
    status: HealthStatus
    response_time_ms: float
    details: Optional[dict[str, Any]] = None
    last_checked: datetime


class SystemHealthResponse(BaseModel):
    overall_status: HealthStatus
    components: list[ComponentHealth]
    timestamp: datetime
    version: str


# Security Audit Schemas
class SecurityEvent(BaseModel):
    timestamp: datetime
    event_type: str
    ip: str
    user_id: Optional[str]
    path: str
    method: str
    details: dict[str, Any]


class SecurityAuditResponse(BaseModel):
    events: list[SecurityEvent]
    total_events: int
    period: str


class BlockedIP(BaseModel):
    ip: str
    reason: str
    blocked_at: datetime
    expires_at: Optional[datetime]
    blocked_by: str


class BlockIPRequest(BaseModel):
    ip: str = Field(..., pattern=r"^(\d{1,3}\.){3}\d{1,3}(\/\d{1,2})?$|^([0-9a-fA-F:]+)$")
    reason: str = Field(..., min_length=1)
    duration_hours: Optional[int] = Field(default=None, ge=1)


class UnblockIPRequest(BaseModel):
    ip: str


# User Management Schemas
class UserStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"


class AdminUserUpdate(BaseModel):
    is_active: Optional[bool] = None
    is_superuser: Optional[bool] = None
    is_staff: Optional[bool] = None


class AdminUserResponse(BaseModel):
    id: int
    email: str
    phone: Optional[str]
    is_active: bool
    is_superuser: bool
    is_staff: bool
    created_at: datetime
    last_login: Optional[datetime]


# Metrics Schemas
class MetricPoint(BaseModel):
    timestamp: datetime
    value: float


class MetricsResponse(BaseModel):
    metric_name: str
    points: list[MetricPoint]
    aggregation: str
    period: str


# System Config Schemas
class ConfigItem(BaseModel):
    key: str
    value: Any
    description: str
    is_sensitive: bool
    updated_at: datetime


class ConfigUpdate(BaseModel):
    value: Any


class AdminStatsResponse(BaseModel):
    total_users: int
    active_users_today: int
    total_orders: int
    total_revenue: float
    pending_payments: int
    notification_queue_size: int
    system_uptime_hours: float
    cache_hit_rate: float