from fastapi import APIRouter, Depends

from app.features.auth.deps import get_current_active_user
from app.features.users.models import User
from app.features.users.schemas import ProfileUpdate, UserResponse
from app.features.users.service import UserProfileService, get_user_profile_service

router = APIRouter()


@router.get("/me/", response_model=UserResponse)
def get_current_user_profile(current_user: User = Depends(get_current_active_user)):
    return current_user


@router.put("/me/profile/", response_model=UserResponse)
def update_profile(
    payload: ProfileUpdate,
    current_user: User = Depends(get_current_active_user),
    service: UserProfileService = Depends(get_user_profile_service),
):
    return service.update_profile(current_user, payload.model_dump(exclude_unset=True))
