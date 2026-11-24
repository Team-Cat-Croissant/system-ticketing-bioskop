import re
from dataclasses import dataclass, field
from datetime import datetime
from secrets import token_urlsafe

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from psycopg import Connection
from psycopg.errors import UniqueViolation

from cinema_ticketing.core.access import StaffRole
from cinema_ticketing.core.exceptions import (
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    NotFoundError,
    ValidationError,
)
from cinema_ticketing.database.connection import Database, session_hash

_PASSWORDS = PasswordHasher(time_cost=2, memory_cost=19_456, parallelism=1)
_USERNAME = re.compile(r"[a-z0-9][a-z0-9_.-]{0,79}")
_LOGIN_ERROR = "Username atau password salah, atau akun sedang tidak tersedia."
_MAX_ATTEMPTS = 5


@dataclass(frozen=True)
class StaffSession:
    token: str = field(repr=False)
    username: str
    role: StaffRole
    expires_at: datetime


class StaffService:
    def __init__(self, database: Database) -> None:
        self._database = database

    def authenticate(self, username: str, password: str) -> StaffSession:
        username = username.strip().lower()
        if not _USERNAME.fullmatch(username) or not 1 <= len(password) <= 256:
            raise AuthenticationError(_LOGIN_ERROR)
        session = None
        with self._database.transaction() as connection:
            row = connection.execute(
                """
                SELECT staff_id, password_hash, role, is_active, failed_attempts,
                       locked_until, locked_until > statement_timestamp()
                FROM staff_users WHERE username = %s FOR UPDATE
                """,
                (username,),
            ).fetchone()
            if row is None or not row[3] or row[6]:
                _PASSWORDS.hash(password)
            else:
                staff_id, stored_hash, role, _, attempts, locked_until, _ = row
                try:
                    verified = _PASSWORDS.verify(stored_hash, password)
                except (VerificationError, InvalidHashError):
                    verified = False
                if verified:
                    session = self._start_session(connection, staff_id, username, StaffRole(role))
                else:
                    failures = 1 if locked_until else min(attempts + 1, _MAX_ATTEMPTS)
                    connection.execute(
                        """
                        UPDATE staff_users
                        SET failed_attempts = %s, locked_until = CASE
                            WHEN %s THEN statement_timestamp() + interval '5 minutes'
                        END
                        WHERE staff_id = %s
                        """,
                        (failures, failures >= _MAX_ATTEMPTS, staff_id),
                    )
        if session is None:
            raise AuthenticationError(_LOGIN_ERROR)
        return session

    @staticmethod
    def _start_session(
        connection: Connection, staff_id: int, username: str, role: StaffRole
    ) -> StaffSession:
        token = token_urlsafe(32)
        connection.execute(
            "UPDATE staff_users SET failed_attempts = 0, locked_until = NULL WHERE staff_id = %s",
            (staff_id,),
        )
        connection.execute(
            """
            DELETE FROM staff_sessions
            WHERE staff_id = %s AND expires_at <= statement_timestamp()
            """,
            (staff_id,),
        )
        expires_at = connection.execute(
            """
            INSERT INTO staff_sessions (token_hash, staff_id, expires_at)
            VALUES (%s, %s, statement_timestamp() + interval '8 hours') RETURNING expires_at
            """,
            (session_hash(token), staff_id),
        ).fetchone()[0]
        return StaffSession(token, username, role, expires_at)

    def logout(self, session: StaffSession) -> None:
        with self._database.transaction() as connection:
            connection.execute(
                "DELETE FROM staff_sessions WHERE token_hash = %s",
                (session_hash(session.token),),
            )

    @staticmethod
    def _normalize_username(username: str) -> str:
        name = username.strip().lower()
        if not _USERNAME.fullmatch(name):
            raise ValidationError("Username harus berisi 1–80 huruf, angka, titik, _ atau -.")
        return name

    @staticmethod
    def _require_provisioner(connection: Connection) -> None:
        row = connection.execute(
            """
            SELECT pg_has_role(relowner, 'USAGE') FROM pg_class
            WHERE oid = 'staff_users'::regclass
            """
        ).fetchone()
        if row is None or not row[0]:
            raise AuthorizationError(
                "Gunakan akun PostgreSQL pemilik tabel staf untuk provisioning."
            )

    def provision(self, username: str, password: str, role: StaffRole) -> None:
        name = self._normalize_username(username)
        if not 12 <= len(password) <= 256:
            raise ValidationError("Password harus 12–256 karakter.")
        encrypted = _PASSWORDS.hash(password)
        try:
            with self._database.transaction() as connection:
                self._require_provisioner(connection)
                connection.execute(
                    "INSERT INTO staff_users (username, password_hash, role) VALUES (%s, %s, %s)",
                    (name, encrypted, role.value),
                )
        except UniqueViolation as exc:
            raise ConflictError("Username staf sudah terdaftar.") from exc

    def deactivate(self, username: str) -> None:
        name = self._normalize_username(username)
        with self._database.transaction() as connection:
            self._require_provisioner(connection)
            row = connection.execute(
                "UPDATE staff_users SET is_active = FALSE WHERE username = %s RETURNING staff_id",
                (name,),
            ).fetchone()
            if row is None:
                raise NotFoundError("Akun staf tidak ditemukan.")
            connection.execute("DELETE FROM staff_sessions WHERE staff_id = %s", (row[0],))
