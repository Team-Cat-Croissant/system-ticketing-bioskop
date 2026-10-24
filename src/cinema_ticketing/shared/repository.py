from abc import ABC, abstractmethod
from typing import Generic, TypeVar

from sqlalchemy import select
from sqlalchemy.orm import Session

from cinema_ticketing.database.base import Base

ModelT = TypeVar("ModelT", bound=Base)


class Repository(ABC, Generic[ModelT]):
    @abstractmethod
    def get(self, entity_id: int) -> ModelT | None:
        """Cari satu entitas berdasarkan primary key."""

    @abstractmethod
    def list(self, *, limit: int = 100, offset: int = 0) -> list[ModelT]:
        """Baca entitas dengan pagination."""

    @abstractmethod
    def add(self, entity: ModelT) -> ModelT:
        """Tambahkan entitas tanpa commit transaksi."""


class SQLAlchemyRepository(Repository[ModelT]):
    model: type[ModelT]

    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, entity_id: int) -> ModelT | None:
        return self._session.get(self.model, entity_id)

    def list(self, *, limit: int = 100, offset: int = 0) -> list[ModelT]:
        if not 1 <= limit <= 1000 or offset < 0:
            raise ValueError("Limit harus 1–1000 dan offset tidak boleh negatif.")
        statement = select(self.model).order_by(self.model.id).limit(limit).offset(offset)
        return list(self._session.scalars(statement))

    def add(self, entity: ModelT) -> ModelT:
        self._session.add(entity)
        self._session.flush()
        return entity
