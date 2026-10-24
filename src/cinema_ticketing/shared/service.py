from typing import Generic

from cinema_ticketing.core.exceptions import NotFoundError
from cinema_ticketing.database.session import Database
from cinema_ticketing.shared.repository import ModelT, SQLAlchemyRepository


class ReadService(Generic[ModelT]):
    """Fondasi list/get. Aturan mutasi ditambahkan di service masing-masing fitur."""

    repository_type: type[SQLAlchemyRepository[ModelT]]

    def __init__(self, database: Database) -> None:
        self._database = database

    def list(self, *, limit: int = 100, offset: int = 0) -> list[ModelT]:
        with self._database.transaction() as session:
            return self.repository_type(session).list(limit=limit, offset=offset)

    def get(self, entity_id: int) -> ModelT:
        with self._database.transaction() as session:
            entity = self.repository_type(session).get(entity_id)
            if entity is None:
                raise NotFoundError(f"Data dengan ID {entity_id} tidak ditemukan.")
            return entity
