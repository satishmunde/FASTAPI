"""Reusable JWT lifecycle helpers."""

from datetime import datetime, timezone

import jwt

from app.core.setup.config import settings
from app.core.web.schemas import TokenPair
from app.features.auth.security import (
    ALGORITHM,
    blacklist_token,
    create_access_token,
    create_refresh_token,
    is_token_blacklisted,
)
from app.features.users.models import User


class TokenError(Exception):
    """Domain exception for token validation failures (G-ARCH-06)."""
    def __init__(self, message: str, code: str = "token_invalid"):
        self.message = message
        self.code = code
        super().__init__(message)


def issue_token_pair(user_id: int) -> TokenPair:
    return TokenPair(
        access_token=create_access_token(subject=user_id),
        refresh_token=create_refresh_token(subject=user_id),
    )


def decode_token(token: str) -> dict:
    """Decode token, raising domain exception on failure (no HTTP coupling)."""
    try:
        return jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.PyJWTError as exc:
        raise TokenError("Invalid token", code="token_invalid") from exc


def refresh_tokens(refresh_token: str, user: User) -> TokenPair:
    if is_token_blacklisted(refresh_token):
        raise TokenError("Refresh token has been revoked", code="token_revoked")

    payload = decode_token(refresh_token)
    user_id = payload.get("sub")
    if not user_id or payload.get("type") != "refresh":
        raise TokenError("Invalid refresh token", code="token_invalid")

    if str(user.id) != str(user_id) or not user.is_active:
        raise TokenError("User account is unavailable", code="account_unavailable")

    now = datetime.now(timezone.utc).timestamp()
    exp = payload.get("exp")
    if exp:
        remaining = int(exp - now)
        if remaining > 0:
            blacklist_token(refresh_token, expires_in_seconds=remaining)

    return issue_token_pair(user.id)


def revoke_tokens(access_token: str | None, refresh_token: str | None) -> None:
    now = datetime.now(timezone.utc).timestamp()
    for token in filter(None, [refresh_token, access_token]):
        try:
            payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[ALGORITHM])
            exp = payload.get("exp")
            if exp:
                remaining = int(exp - now)
                if remaining > 0:
                    blacklist_token(token, expires_in_seconds=remaining)
        except jwt.PyJWTError:
            continue
