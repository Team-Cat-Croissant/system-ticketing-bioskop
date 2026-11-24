from typing import Generic

from cinema_ticketing.core.access import Permission
from cinema_ticketing.core.exceptions import NotFoundError
from cinema_ticketing.database.connection import Database
from cinema_ticketing.shared.limits import DEFAULT_PAGE_SIZE
from cinema_ticketing.shared.repository import ModelT, SQLRepository
from cinema_ticketing.shared.validators import validate_pagination


class ReadService(Generic[ModelT]):
    """Fondasi list/get. Aturan mutasi ditambahkan di service masing-masing fitur."""

    repository_type: type[SQLRepository[ModelT]]
    read_permission: Permission

    def __init__(self, database: Database) -> None:
        self._database = database

    def list(self, *, limit: int = DEFAULT_PAGE_SIZE, offset: int = 0) -> list[ModelT]:
        validate_pagination(limit, offset)
        with self._database.transaction(self.read_permission) as connection:
            return self.repository_type(connection).list(limit=limit, offset=offset)

    def get(self, entity_id: int) -> ModelT:
        with self._database.transaction(self.read_permission) as connection:
            entity = self.repository_type(connection).get(entity_id)
            if entity is None:
                raise NotFoundError(f"Data dengan ID {entity_id} tidak ditemukan.")
            return entity
