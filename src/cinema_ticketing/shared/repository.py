from abc import ABC, abstractmethod
from typing import Generic, TypeVar

from psycopg import Connection
from psycopg.rows import class_row

from cinema_ticketing.database.base import Record
from cinema_ticketing.shared.limits import DEFAULT_PAGE_SIZE
from cinema_ticketing.shared.validators import validate_pagination

ModelT = TypeVar("ModelT", bound=Record)


class Repository(ABC, Generic[ModelT]):
    @abstractmethod
    def get(self, entity_id: int) -> ModelT | None:
        """Cari satu entitas berdasarkan primary key."""

    @abstractmethod
    def list(self, *, limit: int = DEFAULT_PAGE_SIZE, offset: int = 0) -> list[ModelT]:
        """Baca entitas dengan pagination."""


class SQLRepository(Repository[ModelT]):
    """Eksekusi SQL literal milik fitur; tidak membangun query atau commit."""

    model: type[ModelT]
    get_query: str
    list_query: str

    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def _fetch_one(self, query: str, parameters: tuple = ()) -> ModelT | None:
        with self._connection.cursor(row_factory=class_row(self.model)) as cursor:
            cursor.execute(query, parameters)
            return cursor.fetchone()

    def _fetch_all(self, query: str, parameters: tuple = ()) -> list[ModelT]:
        with self._connection.cursor(row_factory=class_row(self.model)) as cursor:
            cursor.execute(query, parameters)
            return cursor.fetchall()

    def get(self, entity_id: int) -> ModelT | None:
        return self._fetch_one(self.get_query, (entity_id,))

    def list(self, *, limit: int = DEFAULT_PAGE_SIZE, offset: int = 0) -> list[ModelT]:
        validate_pagination(limit, offset)
        return self._fetch_all(self.list_query, (limit, offset))
