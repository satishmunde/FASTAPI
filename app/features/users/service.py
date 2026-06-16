from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.db.database import get_db
from app.core.observability.logging import get_logger
from app.features.users.models import Profile, User
from app.features.users.repository import UserRepository

logger = get_logger(__name__)


class UserProfileService:
    def __init__(self, db: Session) -> None:
        self.users = UserRepository(db)

    def update_profile(self, user: User, profile_data: dict) -> User:
        profile = user.profile
        if not profile:
            profile = Profile(user_id=user.id)
            self.users.add(profile)
            self.users.commit()
            self.users.refresh(profile)

        for key, value in profile_data.items():
            setattr(profile, key, value)

        self.users.commit()
        self.users.refresh(user)
        logger.info("Profile updated", user_id=user.id)
        return user


def get_user_profile_service(db: Session = Depends(get_db)) -> UserProfileService:
    return UserProfileService(db)
