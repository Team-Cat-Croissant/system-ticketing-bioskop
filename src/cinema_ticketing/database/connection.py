from collections.abc import Iterator
from contextlib import contextmanager
from hashlib import sha256

import psycopg
from psycopg import Connection

from cinema_ticketing.core.access import Permission, StaffRole, allows
from cinema_ticketing.core.config import DATABASE_SCHEMA, Settings
from cinema_ticketing.core.exceptions import AuthenticationError, AuthorizationError


def session_hash(token: str) -> str:
    return sha256(token.encode()).hexdigest()


def require_permission(connection: Connection, permission: Permission) -> None:
    row = connection.execute(
        """
        SELECT u.staff_id, u.role
        FROM staff_sessions s JOIN staff_users u USING (staff_id)
        WHERE s.token_hash = current_setting('cinema.staff_session', true)::char(64)
          AND s.expires_at > statement_timestamp() AND u.is_active
        FOR SHARE OF u
        """
    ).fetchone()
    if row is None:
        raise AuthenticationError("Silakan masuk. Sesi tidak aktif atau sudah berakhir.")
    staff_id, role = row
    if not allows(StaffRole(role), permission):
        raise AuthorizationError("Peran Anda tidak memiliki izin untuk operasi ini.")
    connection.execute("SELECT set_config('cinema.staff_actor', %s, true)", (str(staff_id),))


def record_staff_action(connection: Connection, action: str, target_id: int | None = None) -> None:
    connection.execute(
        """
        INSERT INTO staff_audit_events (staff_id, action, target_id)
        VALUES (NULLIF(current_setting('cinema.staff_actor', true), '')::bigint, %s, %s)
        """,
        (action, target_id),
    )


def record_staff_actions(connection: Connection, action: str, target_ids: list[int]) -> None:
    if not target_ids:
        return
    connection.execute(
        """
        INSERT INTO staff_audit_events (staff_id, action, target_id)
        SELECT NULLIF(current_setting('cinema.staff_actor', true), '')::bigint, %s, target_id
        FROM unnest(%s::bigint[]) AS targets(target_id)
        """,
        (action, target_ids),
    )


class Database:
    """Satu koneksi per operasi service, ditutup setelah transaksi selesai."""

    def __init__(self, settings: Settings, *, token: str | None = None) -> None:
        self._settings = settings
        self._session_hash = session_hash(token) if token else None

    def with_session(self, token: str) -> "Database":
        return Database(self._settings, token=token)

    @contextmanager
    def transaction(self, permission: Permission | None = None) -> Iterator[Connection]:
        """Commit saat sukses; rollback dan close otomatis saat exception."""
        if permission is not None and self._session_hash is None:
            raise AuthenticationError("Silakan masuk untuk menjalankan operasi ini.")
        with psycopg.connect(
            self._settings.database_url, autocommit=True, connect_timeout=5
        ) as connection:
            with connection.transaction():
                connection.execute(
                    "SELECT set_config('search_path', %s, true)",
                    (f"{DATABASE_SCHEMA}, pg_temp",),
                )
                if self._session_hash is not None:
                    connection.execute(
                        "SELECT set_config('cinema.staff_session', %s, true)",
                        (self._session_hash,),
                    )
                if permission is not None:
                    require_permission(connection, permission)
                yield connection

    def check_connection(self) -> None:
        with self.transaction() as connection:
            connection.execute("SELECT 1")
