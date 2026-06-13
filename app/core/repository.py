"""Generic SQLAlchemy repository base for reusable data access."""

from typing import Generic, TypeVar

from sqlalchemy.orm import Session

ModelT = TypeVar("ModelT")


class BaseRepository(Generic[ModelT]):
    def __init__(self, session: Session, model: type[ModelT]) -> None:
        self.session = session
        self.model = model

    def get_by_id(self, record_id: int) -> ModelT | None:
        return self.session.get(self.model, record_id)

    def get_by_field(self, field: str, value: object) -> ModelT | None:
        column = getattr(self.model, field)
        return self.session.query(self.model).filter(column == value).first()

    def list_all(self) -> list[ModelT]:
        return self.session.query(self.model).all()

    def add(self, instance: ModelT) -> ModelT:
        self.session.add(instance)
        return instance

    def commit(self) -> None:
        self.session.commit()

    def refresh(self, instance: ModelT) -> None:
        self.session.refresh(instance)

    def rollback(self) -> None:
        self.session.rollback()

    def flush(self) -> None:
        self.session.flush()
