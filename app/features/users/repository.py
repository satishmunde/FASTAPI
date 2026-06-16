from sqlalchemy.orm import Session

from app.core.db.repository import BaseRepository
from app.features.users.models import Profile, User


class UserRepository(BaseRepository[User]):
    def __init__(self, session: Session) -> None:
        super().__init__(session, User)

    def get_by_identifier(self, identifier: str) -> User | None:
        if "@" in identifier:
            return self.session.query(User).filter(User.email == identifier).first()
        return self.session.query(User).filter(User.phone_number == identifier).first()

    def get_active_users(self) -> list[User]:
        return self.session.query(User).filter(User.is_active.is_(True)).all()

    def create_with_profile(
        self,
        identifier: str,
        password_hash: str | None,
        *,
        is_verified: bool = True,
        is_active: bool = True,
    ) -> User:
        is_email = "@" in identifier
        user = User(
            email=identifier if is_email else None,
            phone_number=None if is_email else identifier,
            password=password_hash,
            is_verified=is_verified,
            is_active=is_active,
        )
        self.add(user)
        self.flush()
        self.add(Profile(user_id=user.id))
        self.commit()
        self.refresh(user)
        return user
