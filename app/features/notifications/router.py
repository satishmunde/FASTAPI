from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_active_user, get_current_superuser
from app.core.schemas import DispatchResponse, MessageResponse
from app.features.notifications.repository import NotificationRepository
from app.features.notifications.schemas import (
    FCMDeviceRegister,
    FCMDeviceResponse,
    NotificationCreate,
    NotificationListResponse,
    NotificationResponse,
)
from app.features.notifications.service import (
    fcm_service,
    get_notification_dispatch_service,
    NotificationDispatchService,
)
from app.features.users.models import User

router = APIRouter()


@router.post("/fcm-devices/", response_model=FCMDeviceResponse)
def register_fcm_device(
    payload: FCMDeviceRegister,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    device, created, deactivated = fcm_service.register_device(
        db=db,
        user_id=current_user.id,
        registration_id=payload.registration_id,
        device_type=payload.type,
        device_id=payload.device_id,
        device_name=payload.device_name,
    )
    return FCMDeviceResponse(
        id=device.id,
        registration_id=device.registration_id,
        device_id=device.device_id,
        device_name=device.device_name,
        type=device.type,
        active=device.active,
        last_used=device.last_used,
        created_at=device.created_at,
        was_deactivated=deactivated,
        created=created,
    )


@router.get("/", response_model=NotificationListResponse)
def list_notifications(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    unread_only: bool = Query(False),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """List notifications with pagination and unread filter (G-API-02)."""
    repo = NotificationRepository(db)
    notifications = repo.list_for_user_paginated(
        user_id=current_user.id,
        limit=limit,
        offset=offset,
        unread_only=unread_only,
    )
    total_unread = (
        len([n for n in notifications if not n.is_read])
        if unread_only
        else None
    )
    return NotificationListResponse(
        items=[NotificationResponse.from_notification(n) for n in notifications],
        total=len(notifications),
        limit=limit,
        offset=offset,
        total_unread=total_unread,
    )


@router.patch("/{notification_id}/read/", response_model=NotificationResponse)
def mark_notification_read(
    notification_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Mark a notification as read (G-API-03)."""
    repo = NotificationRepository(db)
    notification = repo.mark_read(notification_id, current_user.id)
    if not notification:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    return NotificationResponse.from_notification(notification)


@router.post("/mark-all-read/", response_model=MessageResponse)
def mark_all_notifications_read(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Mark all notifications as read for current user."""
    repo = NotificationRepository(db)
    count = repo.mark_all_read(current_user.id)
    return MessageResponse(message=f"Marked {count} notifications as read")


@router.post("/send-notification/", status_code=status.HTTP_201_CREATED, response_model=DispatchResponse)
def send_notification(
    payload: NotificationCreate,
    _admin: User = Depends(get_current_superuser),
    service: NotificationDispatchService = Depends(get_notification_dispatch_service),
):
    """Admin broadcast notification (sync endpoint for consistency)."""
    return service.dispatch_sync(payload)
