from hashlib import sha256
from unittest.mock import call

import pytest

from cinema_ticketing.database.migrations import apply_migrations


def test_migrations_skip_recorded_files_and_apply_new_files_in_order(tmp_path, transaction_db):
    database, connection = transaction_db
    initial = "SELECT 'initial'"
    second = "SELECT 'second'"
    third = "SELECT 'third'"
    (tmp_path / "0003_third.sql").write_text(third, encoding="utf-8")
    (tmp_path / "0001_initial.sql").write_text(initial, encoding="utf-8")
    (tmp_path / "0002_second.sql").write_text(second, encoding="utf-8")
    connection.execute.return_value.fetchall.return_value = [
        ("0001_initial.sql", sha256(initial.encode()).hexdigest())
    ]
    connection.execute.return_value.fetchone.return_value = (False,)

    assert apply_migrations(database, tmp_path) == ["0002_second.sql", "0003_third.sql"]
    database.transaction.assert_called_once_with()
    assert [item for item in connection.execute.call_args_list if item.kwargs] == [
        call(second, prepare=False),
        call(third, prepare=False),
    ]
    recorded = [item.args[1] for item in connection.execute.call_args_list if len(item.args) > 1]
    assert recorded == [
        ("0002_second.sql", sha256(second.encode()).hexdigest()),
        ("0003_third.sql", sha256(third.encode()).hexdigest()),
    ]


def test_migrations_reject_changes_to_recorded_files(tmp_path, transaction_db):
    database, connection = transaction_db
    (tmp_path / "0001_initial.sql").write_text("SELECT 'modified'", encoding="utf-8")
    connection.execute.return_value.fetchall.return_value = [("0001_initial.sql", "a" * 64)]
    connection.execute.return_value.fetchone.return_value = (False,)

    with pytest.raises(ValueError, match="sudah diterapkan dan tidak boleh diubah"):
        apply_migrations(database, tmp_path)
    assert all(not item.kwargs for item in connection.execute.call_args_list)


def test_duplicate_migration_versions_are_rejected_before_connecting(tmp_path, transaction_db):
    database, _ = transaction_db
    (tmp_path / "0001_first.sql").touch()
    (tmp_path / "0001_second.sql").touch()

    with pytest.raises(ValueError, match="Nomor migration SQL harus unik"):
        apply_migrations(database, tmp_path)
    database.transaction.assert_not_called()
