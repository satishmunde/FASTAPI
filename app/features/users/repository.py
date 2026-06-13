from sqlalchemy.orm import Session

from app.core.repository import BaseRepository
from app.features.users.models import Profile, User


class UserRepository(BaseRepository[User]):
    def __init__(self, session: Session) -> None:
        super().__init__(session, User)

    def get_by_phone(self, phone_number: str) -> User | None:
        return self.get_by_field("phone_number", phone_number)

    def get_active_users(self) -> list[User]:
        return self.session.query(User).filter(User.is_active.is_(True)).all()

    def create_with_profile(
        self,
        phone_number: str,
        password_hash: str | None,
        *,
        is_verified: bool = True,
        is_active: bool = True,
    ) -> User:
        user = User(
            phone_number=phone_number,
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
