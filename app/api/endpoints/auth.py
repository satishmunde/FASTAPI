from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
import jwt
from app.core.config import settings
from app.core.database import get_db
from app.core.security import (
    ALGORITHM,
    create_access_token,
    create_refresh_token,
    get_password_hash,
    verify_password,
    blacklist_token
)
from app.models.user import User, Profile
from app.schemas.user import OTPRequest, OTPVerify, Token, UserLogin
from app.services.otp import otp_service

router = APIRouter()


@router.post("/request-otp/", status_code=status.HTTP_200_OK)
def request_otp(payload: OTPRequest):
    """Request a secure 6-digit SMS OTP code for authentication"""
    try:
        otp_service.create_and_send_sms_otp(payload.phone_number)
        return {"success": True, "message": "OTP sent successfully"}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error sending OTP: {str(e)}"
        )


@router.post("/verify-otp/", response_model=Token)
def verify_otp(payload: OTPVerify, db: Session = Depends(get_db)):
    """Verify OTP. Automatically registers and activates new phone profiles"""
    # 1. Validate OTP
    is_valid = otp_service.verify_sms_otp(payload.phone_number, payload.otp)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired OTP code"
        )

    # 2. Check if user already exists
    user = db.query(User).filter(User.phone_number == payload.phone_number).first()
    
    if not user:
        # Register new user and profile inside an atomic transaction
        try:
            password_hash = get_password_hash(payload.password) if payload.password else None
            user = User(
                phone_number=payload.phone_number,
                password=password_hash,
                is_verified=True,
                is_active=True
            )
            db.add(user)
            db.flush()  # Generate user.id safely without committing yet

            # Create user profile linked to the flushed user ID
            profile = Profile(user_id=user.id)
            db.add(profile)
            db.commit()
            db.refresh(user)
        except Exception as e:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Atomic registration transaction failed: {str(e)}"
            )
    else:
        # User exists, ensure marked as verified
        if not user.is_verified:
            user.is_verified = True
        # If password is provided, set/update it
        if payload.password:
            user.password = get_password_hash(payload.password)
        db.commit()
        db.refresh(user)

    # 3. Create tokens
    access_token = create_access_token(subject=user.id)
    refresh_token = create_refresh_token(subject=user.id)

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer"
    }


@router.post("/login/password/", response_model=Token)
def login_password(payload: UserLogin, db: Session = Depends(get_db)):
    """Authenticate phone and password credentials"""
    user = db.query(User).filter(User.phone_number == payload.phone_number).first()
    
    if not user or not user.password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials"
        )

    if not verify_password(payload.password, user.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials"
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User account is deactivated"
        )

    # Issue tokens
    access_token = create_access_token(subject=user.id)
    refresh_token = create_refresh_token(subject=user.id)

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer"
    }


@router.post("/refresh/", response_model=Token)
def refresh_token_endpoint(refresh_token: str, db: Session = Depends(get_db)):
    """Exchange refresh token for a fresh access token"""
    try:
        payload = jwt.decode(refresh_token, settings.JWT_SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("sub")
        token_type = payload.get("type")
        
        if not user_id or token_type != "refresh":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token payload"
            )
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token signature"
        )

    # Issue fresh tokens
    user = db.query(User).filter(User.id == int(user_id)).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is unavailable"
        )

    access_token = create_access_token(subject=user.id)
    new_refresh = create_refresh_token(subject=user.id)

    return {
        "access_token": access_token,
        "refresh_token": new_refresh,
        "token_type": "bearer"
    }


@router.post("/logout/", status_code=status.HTTP_200_OK)
def logout(refresh_token: str):
    """Revoke and blacklist refresh token in Redis cache"""
    try:
        payload = jwt.decode(refresh_token, settings.JWT_SECRET_KEY, algorithms=[ALGORITHM])
        exp = payload.get("exp")
        
        if exp:
            now = datetime.now(timezone.utc).timestamp()
            remaining_seconds = int(exp - now)
            if remaining_seconds > 0:
                blacklist_token(refresh_token, expires_in_seconds=remaining_seconds)
                
        return {"success": True, "message": "Successfully logged out"}
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired token"
        )
