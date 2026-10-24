import os

import pytest
from dotenv import load_dotenv
from sqlalchemy import inspect
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from cinema_ticketing.core.config import Settings
from cinema_ticketing.database.base import Base
from cinema_ticketing.database.session import Database


@pytest.fixture
def database():
    load_dotenv(".env", override=False)
    database_url = os.getenv("TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("Atur TEST_DATABASE_URL untuk menjalankan integration test PostgreSQL.")
    url = make_url(database_url)
    if not url.database or not url.database.endswith("_test"):
        pytest.fail("TEST_DATABASE_URL wajib memakai database dengan nama berakhiran _test.")
    application_url = os.getenv("DATABASE_URL")
    if application_url and make_url(application_url) == url:
        pytest.fail("DATABASE_URL dan TEST_DATABASE_URL harus berbeda.")
    db = Database(Settings(database_url=database_url))
    try:
        db.check_connection()
        tables = set(inspect(db.engine).get_table_names())
        if not set(Base.metadata.tables).issubset(tables):
            pytest.fail(
                "Database tes belum dimigrasikan. Jalankan alembic upgrade head terlebih dulu."
            )
        with db.engine.connect() as connection:
            outer = connection.begin()
            # Service boleh commit savepoint; fixture tetap rollback seluruh data tes.
            db.session_factory = sessionmaker(
                bind=connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
            )
            try:
                yield db
            finally:
                outer.rollback()
    finally:
        db.close()
