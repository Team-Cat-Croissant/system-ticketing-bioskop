from abc import ABC, abstractmethod
from typing import Generic, TypeVar

from psycopg import Connection
from psycopg.rows import class_row

from cinema_ticketing.database.base import Record

ModelT = TypeVar("ModelT", bound=Record)


class Repository(ABC, Generic[ModelT]):
    @abstractmethod
    def get(self, entity_id: int) -> ModelT | None:
        """Cari satu entitas berdasarkan primary key."""

    @abstractmethod
    def list(self, *, limit: int = 100, offset: int = 0) -> list[ModelT]:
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

    def list(self, *, limit: int = 100, offset: int = 0) -> list[ModelT]:
        if not 1 <= limit <= 1000 or offset < 0:
            raise ValueError("Limit harus 1–1000 dan offset tidak boleh negatif.")
        return self._fetch_all(self.list_query, (limit, offset))
