"""Feature Flags System for plug-and-play functionality.

Provides:
- Toggle features on/off without deployment
- Gradual rollout (percentage-based)
- User-based targeting
- A/B testing support
- Feature audit logging
"""

import json
import random
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from typing import Any, Optional

from app.core.cache import get_redis_client
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class FeatureState(Enum):
    """Feature flag states."""
    OFF = "off"
    ON = "on"
    PERCENTAGE = "percentage"
    USER_TARGET = "user_target"


@dataclass
class FeatureFlag:
    """Feature flag configuration."""
    name: str
    state: FeatureState
    description: str = ""
    percentage: int = 0  # 0-100 for percentage rollout
    allowed_users: Optional[set[str]] = None
    allowed_groups: Optional[set[str]] = None
    metadata: Optional[dict[str, Any]] = None

    def is_enabled(self, user_id: Optional[str] = None) -> bool:
        """Check if feature is enabled for given user."""
        if self.state == FeatureState.ON:
            return True
        if self.state == FeatureState.OFF:
            return False
        if self.state == FeatureState.PERCENTAGE:
            # Use user_id for consistent rollout if provided
            if user_id:
                hash_val = hash(f"{self.name}:{user_id}") % 100
                return hash_val < self.percentage
            return random.randint(0, 99) < self.percentage
        if self.state == FeatureState.USER_TARGET:
            if user_id and self.allowed_users:
                return user_id in self.allowed_users
        return False


class FeatureFlagManager:
    """Manager for feature flags with Redis persistence."""

    REDIS_KEY_PREFIX = "feature_flag:"
    CACHE_TTL = 300  # 5 minutes

    def __init__(self):
        self._local_cache: dict[str, FeatureFlag] = {}
        self._initialized = False

    def _get_redis(self):
        """Get Redis client with error handling."""
        try:
            return get_redis_client()
        except Exception as e:
            logger.error("Failed to connect to Redis", error=str(e))
            return None

    def _get_key(self, name: str) -> str:
        """Get Redis key for feature flag."""
        return f"{self.REDIS_KEY_PREFIX}{name}"

    def initialize_defaults(self) -> None:
        """Initialize default feature flags."""
        if self._initialized:
            return

        defaults = [
            FeatureFlag("payments", FeatureState.ON, "Payment processing"),
            FeatureFlag("notifications", FeatureState.ON, "Push notifications"),
            FeatureFlag("websocket", FeatureState.ON, "WebSocket real-time"),
            FeatureFlag("advanced_analytics", FeatureState.OFF, "Advanced analytics"),
            FeatureFlag("beta_features", FeatureState.OFF, "Beta features access"),
            FeatureFlag("maintenance_mode", FeatureState.OFF, "Maintenance mode"),
            FeatureFlag("new_auth_flow", FeatureState.PERCENTAGE, "New authentication flow", percentage=10),
        ]

        for flag in defaults:
            self.create_flag(flag)

        self._initialized = True
        logger.info("Default feature flags initialized")

    def create_flag(self, flag: FeatureFlag) -> bool:
        """Create or update a feature flag."""
        try:
            redis = self._get_redis()
            if not redis:
                self._local_cache[flag.name] = flag
                return True

            data = {
                "name": flag.name,
                "state": flag.state.value,
                "description": flag.description,
                "percentage": flag.percentage,
                "allowed_users": list(flag.allowed_users) if flag.allowed_users else [],
                "allowed_groups": list(flag.allowed_groups) if flag.allowed_groups else [],
                "metadata": flag.metadata or {},
            }

            redis.setex(
                self._get_key(flag.name),
                self.CACHE_TTL,
                json.dumps(data)
            )

            self._local_cache[flag.name] = flag
            logger.info("Feature flag created/updated", name=flag.name, state=flag.state.value)
            return True

        except Exception as e:
            logger.error("Failed to create feature flag", name=flag.name, error=str(e))
            return False

    def get_flag(self, name: str) -> Optional[FeatureFlag]:
        """Get feature flag by name."""
        # Check local cache first
        if name in self._local_cache:
            return self._local_cache[name]

        try:
            redis = self._get_redis()
            if not redis:
                return None

            data = redis.get(self._get_key(name))
            if not data:
                return None

            flag_data = json.loads(data)
            flag = FeatureFlag(
                name=flag_data["name"],
                state=FeatureState(flag_data["state"]),
                description=flag_data.get("description", ""),
                percentage=flag_data.get("percentage", 0),
                allowed_users=set(flag_data.get("allowed_users", [])),
                allowed_groups=set(flag_data.get("allowed_groups", [])),
                metadata=flag_data.get("metadata"),
            )

            self._local_cache[name] = flag
            return flag

        except Exception as e:
            logger.error("Failed to get feature flag", name=name, error=str(e))
            return None

    def is_enabled(self, name: str, user_id: Optional[str] = None) -> bool:
        """Check if feature is enabled."""
        flag = self.get_flag(name)
        if not flag:
            # Default to False for unknown features
            return False

        enabled = flag.is_enabled(user_id)

        logger.debug(
            "Feature flag checked",
            name=name,
            user_id=user_id,
            enabled=enabled,
        )

        return enabled

    def toggle_flag(self, name: str, new_state: FeatureState) -> bool:
        """Toggle feature flag state."""
        flag = self.get_flag(name)
        if not flag:
            return False

        old_state = flag.state
        flag.state = new_state

        success = self.create_flag(flag)
        if success:
            logger.info(
                "Feature flag toggled",
                name=name,
                old_state=old_state.value,
                new_state=new_state.value,
            )
        return success

    def set_percentage(self, name: str, percentage: int) -> bool:
        """Set percentage rollout for feature."""
        if not 0 <= percentage <= 100:
            return False

        flag = self.get_flag(name)
        if not flag:
            return False

        flag.state = FeatureState.PERCENTAGE
        flag.percentage = percentage

        return self.create_flag(flag)

    def add_user_to_flag(self, name: str, user_id: str) -> bool:
        """Add user to feature flag allowlist."""
        flag = self.get_flag(name)
        if not flag:
            return False

        if flag.allowed_users is None:
            flag.allowed_users = set()

        flag.allowed_users.add(user_id)
        flag.state = FeatureState.USER_TARGET

        return self.create_flag(flag)

    def remove_user_from_flag(self, name: str, user_id: str) -> bool:
        """Remove user from feature flag allowlist."""
        flag = self.get_flag(name)
        if not flag or not flag.allowed_users:
            return False

        flag.allowed_users.discard(user_id)
        return self.create_flag(flag)

    def get_all_flags(self) -> dict[str, FeatureFlag]:
        """Get all feature flags."""
        try:
            redis = self._get_redis()
            if not redis:
                return self._local_cache

            keys = redis.keys(f"{self.REDIS_KEY_PREFIX}*")
            flags = {}

            for key in keys:
                name = key.decode().replace(self.REDIS_KEY_PREFIX, "")
                flag = self.get_flag(name)
                if flag:
                    flags[name] = flag

            return flags

        except Exception as e:
            logger.error("Failed to get all feature flags", error=str(e))
            return self._local_cache

    def delete_flag(self, name: str) -> bool:
        """Delete a feature flag."""
        try:
            redis = self._get_redis()
            if redis:
                redis.delete(self._get_key(name))

            self._local_cache.pop(name, None)
            logger.info("Feature flag deleted", name=name)
            return True

        except Exception as e:
            logger.error("Failed to delete feature flag", name=name, error=str(e))
            return False

    def check_maintenance_mode(self) -> tuple[bool, Optional[str]]:
        """Check if system is in maintenance mode."""
        flag = self.get_flag("maintenance_mode")
        if flag and flag.is_enabled():
            return True, flag.metadata.get("message", "System maintenance in progress")
        return False, None


# Global instance
feature_manager = FeatureFlagManager()


def feature_required(name: str):
    """Decorator to require feature flag for endpoint.

    Usage:
        @app.get("/new-feature")
        @feature_required("new_auth_flow")
        async def new_feature():
            return {"message": "New feature"}
    """
    def decorator(func: Callable) -> Callable:
        def wrapper(*args, **kwargs):
            if not feature_manager.is_enabled(name):
                from fastapi import HTTPException
                raise HTTPException(status_code=403, detail=f"Feature '{name}' is not enabled")
            return func(*args, **kwargs)
        return wrapper
    return decorator


def with_feature_flag(name: str, user_id: Optional[str] = None) -> bool:
    """Quick check if feature is enabled.

    Usage:
        if with_feature_flag("advanced_analytics", user_id="123"):
            # Show advanced analytics
    """
    return feature_manager.is_enabled(name, user_id)