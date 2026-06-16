from typing import Generic, TypeVar, Any
from app.core.db.repository import BaseRepository

ModelT = TypeVar("ModelT")
CreateSchemaT = TypeVar("CreateSchemaT")
UpdateSchemaT = TypeVar("UpdateSchemaT")

class BaseService(Generic[ModelT, CreateSchemaT, UpdateSchemaT]):
    """
    A base service layer that handles business logic and acts as an intermediary 
    between the API layer and the Repository layer.
    """
    def __init__(self, repository: BaseRepository[ModelT]):
        self.repo = repository

    def get(self, id: Any) -> ModelT:
        return self.repo.get_or_404(id)

    def list(self, skip: int = 0, limit: int = 100) -> list[ModelT]:
        return self.repo.list(skip=skip, limit=limit)

    def create(self, obj_in: CreateSchemaT) -> ModelT:
        # Assuming Pydantic v2 schemas
        create_data = obj_in.model_dump(exclude_unset=True) if hasattr(obj_in, "model_dump") else obj_in
        obj = self.repo.create(create_data)
        self.repo.session.commit()
        self.repo.session.refresh(obj)
        return obj

    def update(self, id: Any, obj_in: UpdateSchemaT) -> ModelT:
        db_obj = self.get(id)
        update_data = obj_in.model_dump(exclude_unset=True) if hasattr(obj_in, "model_dump") else obj_in
        obj = self.repo.update(db_obj, update_data)
        self.repo.session.commit()
        self.repo.session.refresh(obj)
        return obj

    def delete(self, id: Any) -> bool:
        result = self.repo.delete(id)
        self.repo.session.commit()
        return result
