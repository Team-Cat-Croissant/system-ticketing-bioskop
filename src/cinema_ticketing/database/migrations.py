"""Runner kecil untuk migration SQL berurutan, atomik, dan tercatat checksum-nya."""

import hashlib
import re
from pathlib import Path

from cinema_ticketing.database.connection import Database


def apply_migrations(
    database: Database, directory: Path, *, adopt_alembic: bool = False
) -> list[str]:
    files = sorted(directory.glob("[0-9]*_*.sql"))
    if not files:
        raise ValueError("Tidak ada file migration SQL.")
    versions = [path.name.split("_", 1)[0] for path in files]
    if any(not re.fullmatch(r"[0-9]{4}", version) for version in versions):
        raise ValueError("Nama migration harus NNNN_deskripsi.sql.")
    if len(set(versions)) != len(versions):
        raise ValueError("Nomor migration SQL harus unik.")
    scripts = {path.name: path.read_text(encoding="utf-8") for path in files}
    checksums = {
        name: hashlib.sha256(script.encode("utf-8")).hexdigest() for name, script in scripts.items()
    }
    executed = []
    with database.transaction() as connection:
        # Serialisasi dua proses migrasi; lock dilepas otomatis setelah commit/rollback.
        connection.execute("SELECT pg_advisory_xact_lock(72418391)")
        # Nama schema wajib untuk seluruh instalasi aplikasi. search_path koneksi
        # sudah diarahkan ke schema ini oleh Database.transaction().
        connection.execute("CREATE SCHEMA IF NOT EXISTS system_ticketing_bioskop")
        connection.execute("""
            CREATE TABLE IF NOT EXISTS schema_migrations (
                filename TEXT PRIMARY KEY,
                checksum CHAR(64) NOT NULL,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """)
        applied = dict(
            connection.execute(
                "SELECT filename, checksum FROM schema_migrations ORDER BY filename"
            ).fetchall()
        )
        legacy_exists = connection.execute(
            "SELECT to_regclass('alembic_version') IS NOT NULL"
        ).fetchone()[0]
        if not applied and legacy_exists:
            if not adopt_alembic:
                raise ValueError(
                    "Skema Alembic terdeteksi. Gunakan --adopt-alembic untuk beralih "
                    "tanpa membuat ulang tabel atau menghapus data."
                )
            rows = connection.execute("SELECT version_num FROM alembic_version").fetchall()
            if len(rows) != 1 or rows[0][0] not in {"0001", "0002"}:
                raise ValueError("Hanya revisi boilerplate Alembic 0001/0002 yang dapat diadopsi.")
            legacy_version = rows[0][0]
            for path, version in zip(files, versions, strict=True):
                if version <= legacy_version:
                    connection.execute(
                        "INSERT INTO schema_migrations (filename, checksum) VALUES (%s, %s)",
                        (path.name, checksums[path.name]),
                    )
                    applied[path.name] = checksums[path.name]

        unknown = set(applied) - set(scripts)
        if unknown:
            raise ValueError(f"File migration yang sudah diterapkan hilang: {sorted(unknown)}")
        applied_names = list(applied)
        if applied_names != list(scripts)[: len(applied_names)]:
            raise ValueError("Migration baru harus ditambahkan setelah versi terakhir.")
        for path in files:
            if path.name in applied:
                if applied[path.name] != checksums[path.name]:
                    raise ValueError(
                        f"Migration {path.name} sudah diterapkan dan tidak boleh diubah."
                    )
                continue
            # Satu file dapat berisi beberapa statement atau function PL/pgSQL.
            connection.execute(scripts[path.name], prepare=False)
            connection.execute(
                "INSERT INTO schema_migrations (filename, checksum) VALUES (%s, %s)",
                (path.name, checksums[path.name]),
            )
            executed.append(path.name)
    return executed
