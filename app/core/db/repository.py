from typing import Generic, TypeVar, Any
from sqlalchemy.orm import Session
from app.core.web.exceptions import NotFoundError

ModelT = TypeVar("ModelT")

class BaseRepository(Generic[ModelT]):
    """
    A fully featured generic repository pattern for SQLAlchemy models.
    Handles all standard CRUD operations.
    """
    def __init__(self, session: Session, model: type[ModelT]) -> None:
        self.session = session
        self.model = model

    def get(self, id: Any) -> ModelT | None:
        """Get a single record by primary key."""
        return self.session.get(self.model, id)

    def get_or_404(self, id: Any) -> ModelT:
        """Get a record or raise NotFoundError."""
        obj = self.get(id)
        if not obj:
            raise NotFoundError(resource=self.model.__name__, resource_id=id)
        return obj

    def list(self, skip: int = 0, limit: int = 100) -> list[ModelT]:
        """List records with pagination."""
        return self.session.query(self.model).offset(skip).limit(limit).all()

    def create(self, create_data: dict[str, Any]) -> ModelT:
        """Create a new record from a dictionary."""
        obj = self.model(**create_data)
        self.session.add(obj)
        self.session.flush()
        return obj

    def update(self, db_obj: ModelT, update_data: dict[str, Any]) -> ModelT:
        """Update an existing record."""
        for field, value in update_data.items():
            setattr(db_obj, field, value)
        self.session.flush()
        return db_obj

    def delete(self, id: Any) -> bool:
        """Delete a record by primary key."""
        obj = self.get(id)
        if obj:
            self.session.delete(obj)
            self.session.flush()
            return True
        return False
