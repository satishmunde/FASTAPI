from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.api.deps import get_current_active_user, get_db
from app.core.websockets import manager as ws_manager
from app.models.user import User
from app.models.notification import Notification, FCMDevice
from app.schemas.notification import (
    FCMDeviceRegister,
    FCMDeviceResponse,
    NotificationCreate,
    NotificationResponse
)
from app.services.fcm import fcm_service

router = APIRouter()


@router.post("/fcm-devices/", response_model=FCMDeviceResponse)
def register_fcm_device(
    payload: FCMDeviceRegister,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Register an FCM push device, automatically deactivating other active tokens for the user"""
    device, created, deactivated = fcm_service.register_device(
        db=db,
        user_id=current_user.id,
        registration_id=payload.registration_id,
        device_type=payload.type,
        device_id=payload.device_id,
        device_name=payload.device_name
    )

    return {
        "id": device.id,
        "registration_id": device.registration_id,
        "device_id": device.device_id,
        "device_name": device.device_name,
        "type": device.type,
        "active": device.active,
        "last_used": device.last_used,
        "created_at": device.created_at,
        "was_deactivated": deactivated,
        "created": created
    }


@router.get("/", response_model=List[NotificationResponse])
def list_notifications(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Retrieve notifications list for the authenticated user"""
    notifications = db.query(Notification).filter(Notification.user_id == current_user.id).order_by(Notification.created_at.desc()).all()
    return notifications


@router.post("/send-notification/", status_code=status.HTTP_201_CREATED)
async def send_notification(
    payload: NotificationCreate,
    db: Session = Depends(get_db)
):
    """
    Send a notification to a specific user (by ID or phone) or broadcast globally.
    Integrates DB logging, Celery background push messaging, and real-time WebSockets!
    """
    # 1. Identify target user
    user = None
    if payload.user_id:
        user = db.query(User).filter(User.id == payload.user_id).first()
    elif payload.phone_number:
        user = db.query(User).filter(User.phone_number == payload.phone_number).first()

    # 2. Compile dispatch logic
    if user:
        # Create single notification in DB
        notification = Notification(
            user_id=user.id,
            title=payload.title,
            message=payload.message,
            notification_type=payload.notification_type,
            image_url=payload.image_url
        )
        notification.metadata = payload.metadata
        db.add(notification)
        db.commit()
        db.refresh(notification)

        # Trigger real-time WebSocket dispatch (non-blocking)
        ws_event = {
            "event": "notification",
            "data": {
                "id": notification.id,
                "title": notification.title,
                "message": notification.message,
                "notification_type": notification.notification_type,
                "image_url": notification.image_url,
                "metadata": notification.metadata,
                "created_at": notification.created_at.isoformat()
            }
        }
        await ws_manager.send_personal_message(ws_event, str(user.id))

        # Enqueue FCM task if user has an active registered device
        active_device = db.query(FCMDevice).filter(
            FCMDevice.user_id == user.id,
            FCMDevice.active == True
        ).first()
        
        if active_device:
            fcm_service.send_push_notification(
                device=active_device,
                title=notification.title,
                message=notification.message,
                data=notification.metadata
            )

        return {"success": True, "message": "Notification dispatched to user successfully", "id": notification.id}
    
    else:
        # Broadcast globally to all active database users!
        users = db.query(User).filter(User.is_active == True).all()
        
        for u in users:
            # Database logging
            notification = Notification(
                user_id=u.id,
                title=payload.title,
                message=payload.message,
                notification_type=payload.notification_type,
                image_url=payload.image_url
            )
            notification.metadata = payload.metadata
            db.add(notification)
            
            # WebSocket dispatch
            ws_event = {
                "event": "notification",
                "data": {
                    "title": payload.title,
                    "message": payload.message,
                    "notification_type": payload.notification_type,
                    "image_url": payload.image_url,
                    "metadata": payload.metadata
                }
            }
            await ws_manager.send_personal_message(ws_event, str(u.id))
            
            # Push enqueue
            active_device = db.query(FCMDevice).filter(
                FCMDevice.user_id == u.id,
                FCMDevice.active == True
            ).first()
            if active_device:
                fcm_service.send_push_notification(
                    device=active_device,
                    title=payload.title,
                    message=payload.message,
                    data=payload.metadata
                )
                
        db.commit()
        return {"success": True, "message": f"Broadcast notification enqueued for {len(users)} users"}
