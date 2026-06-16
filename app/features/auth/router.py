from fastapi import APIRouter, Depends, Request, status

from app.core.web.rate_limit import limiter
from app.core.web.schemas import MessageResponse
from app.features.auth.schemas import LogoutRequest, OTPRequest, OTPVerify, RefreshTokenRequest, Token, UserLogin
from app.features.auth.service import AuthService, get_auth_service

router = APIRouter()


def _to_token(pair) -> Token:
    return Token(
        access_token=pair.access_token,
        refresh_token=pair.refresh_token,
        token_type=pair.token_type,
    )


@router.post("/request-otp/", status_code=status.HTTP_200_OK, response_model=MessageResponse)
@limiter.limit("5/minute")
def request_otp(request: Request, payload: OTPRequest, auth: AuthService = Depends(get_auth_service)):
    return auth.request_otp(payload.identifier)


@router.post("/verify-otp/", response_model=Token)
@limiter.limit("10/minute")
def verify_otp(
    request: Request,
    payload: OTPVerify,
    auth: AuthService = Depends(get_auth_service),
):
    return _to_token(auth.verify_otp_and_login(payload.identifier, payload.otp, payload.password))


@router.post("/login/password/", response_model=Token)
@limiter.limit("10/minute")
def login_password(
    request: Request,
    payload: UserLogin,
    auth: AuthService = Depends(get_auth_service),
):
    return _to_token(auth.login_with_password(payload.identifier, payload.password))


@router.post("/refresh/", response_model=Token)
@limiter.limit("30/minute")
def refresh_token_endpoint(
    request: Request,
    payload: RefreshTokenRequest,
    auth: AuthService = Depends(get_auth_service),
):
    return _to_token(auth.refresh(payload.refresh_token))


@router.post("/logout/", status_code=status.HTTP_200_OK, response_model=MessageResponse)
def logout(payload: LogoutRequest, auth: AuthService = Depends(get_auth_service)):
    return auth.logout(payload.access_token, payload.refresh_token)
