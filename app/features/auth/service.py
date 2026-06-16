from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.db.database import get_db
from app.core.observability.logging import get_logger
from app.core.web.schemas import MessageResponse, TokenPair
from app.features.auth.security import get_password_hash, verify_password
from app.features.auth.token_service import (
    decode_token,
    issue_token_pair,
    refresh_tokens,
    revoke_tokens,
    TokenError,
)
from app.features.auth.otp_service import otp_service
from app.features.users.repository import UserRepository

logger = get_logger(__name__)


def _map_token_error(error: TokenError) -> HTTPException:
    """Map domain TokenError to HTTPException with appropriate status codes."""
    status_map = {
        "token_revoked": status.HTTP_401_UNAUTHORIZED,
        "token_invalid": status.HTTP_401_UNAUTHORIZED,
        "account_unavailable": status.HTTP_401_UNAUTHORIZED,
    }
    return HTTPException(
        status_code=status_map.get(error.code, status.HTTP_401_UNAUTHORIZED),
        detail=error.message,
    )


class AuthService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.users = UserRepository(db)

    def request_otp(self, identifier: str) -> MessageResponse:
        """Request OTP with brute-force protection."""
        success = otp_service.create_and_send_otp(identifier)
        if not success:
            raise HTTPException(status_code=429, detail="Too many OTP requests. Please try again later.")
        return MessageResponse(message="OTP sent successfully")

    def verify_otp_and_login(self, identifier: str, otp: str, password: str | None) -> TokenPair:
        if not otp_service.verify_otp(identifier, otp):
            # Check if locked out
            channel = "auth_email" if "@" in identifier else "auth_sms"
            from app.core.setup.container import container
            if container.otp._is_locked_out(identifier, channel):
                raise HTTPException(status_code=429, detail="Too many failed attempts. Please try again after 15 minutes.")
            raise HTTPException(status_code=400, detail="Invalid or expired OTP code")

        user = self.users.get_by_identifier(identifier)
        password_hash = get_password_hash(password) if password else None

        if not user:
            try:
                user = self.users.create_with_profile(identifier, password_hash)
            except Exception as exc:
                self.users.rollback()
                logger.error("Registration failed", identifier=identifier, error=str(exc))
                raise HTTPException(status_code=500, detail="Registration failed") from exc
        else:
            user.is_verified = True
            if password_hash:
                user.password = password_hash
            self.users.commit()
            self.users.refresh(user)

        return issue_token_pair(user.id)

    def login_with_password(self, identifier: str, password: str) -> TokenPair:
        user = self.users.get_by_identifier(identifier)
        if not user or not user.password or not verify_password(password, user.password):
            raise HTTPException(status_code=401, detail="Invalid credentials")
        if not user.is_active:
            raise HTTPException(status_code=400, detail="User account is deactivated")
        return issue_token_pair(user.id)

    def refresh(self, refresh_token: str) -> TokenPair:
        try:
            payload = decode_token(refresh_token)
        except TokenError as exc:
            raise _map_token_error(exc) from exc

        if payload.get("type") != "refresh":
            raise HTTPException(status_code=401, detail="Invalid refresh token")
        user_id = payload.get("sub")
        user = self.users.get_by_id(int(user_id)) if user_id else None
        if not user:
            raise HTTPException(status_code=401, detail="User account is unavailable")

        try:
            return refresh_tokens(refresh_token, user)
        except TokenError as exc:
            raise _map_token_error(exc) from exc

    def logout(self, access_token: str | None, refresh_token: str) -> MessageResponse:
        revoke_tokens(access_token, refresh_token)
        return MessageResponse(message="Successfully logged out")


def get_auth_service(db: Session = Depends(get_db)) -> AuthService:
    return AuthService(db)
