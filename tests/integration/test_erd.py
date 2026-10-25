import html
import re
from pathlib import Path
from xml.etree import ElementTree

import pytest

pytestmark = pytest.mark.integration
ERD = Path(__file__).resolve().parents[2] / "docs/ERD_Final_Sistem_Ticketing_Bioskop.drawio"


def test_database_columns_and_keys_match_source_erd(database) -> None:
    # ERD pengguna menjadi sumber ekspektasi, bukan salinan mapping model Python.
    diagram = ElementTree.parse(ERD)
    expected = {}
    primary_keys = {}
    foreign_keys = []
    for cell in diagram.iter("mxCell"):
        table_match = re.fullmatch(r"([a-z_]+)_col\d+", cell.get("id", ""))
        if not table_match:
            continue
        value = html.unescape(re.sub(r"<[^>]*>", " ", cell.get("value", "")))
        field = re.search(
            r"\b([a-z_]+)\s+(BIGSERIAL|BIGINT|SMALLINT|INT|BOOLEAN|TEXT|TIMESTAMPTZ|"
            r"VARCHAR\(\d+\)|NUMERIC\(\d+,\d+\))",
            value,
        )
        if not field:
            continue  # Baris UNIQUE komposit tidak mendefinisikan kolom baru.
        table = table_match[1]
        column, data_type = field.groups()
        expected[table, column] = "BIGINT" if data_type == "BIGSERIAL" else data_type
        if re.search(r"\bPK\b", value):
            primary_keys[column] = table
        if re.search(r"\bFK\b", value):
            foreign_keys.append((table, column))
    assert len(set(table for table, _ in expected)) == 10

    with database.transaction() as connection:
        actual = {}
        for table, column, kind, length, precision, scale in connection.execute("""
            SELECT table_name, column_name, data_type, character_maximum_length,
                   numeric_precision, numeric_scale
            FROM information_schema.columns WHERE table_schema = current_schema()
        """):
            if kind == "character varying":
                actual[table, column] = f"VARCHAR({length})"
            elif kind == "numeric":
                actual[table, column] = f"NUMERIC({precision},{scale})"
            else:
                actual[table, column] = {
                    "bigint": "BIGINT",
                    "smallint": "SMALLINT",
                    "integer": "INT",
                    "timestamp with time zone": "TIMESTAMPTZ",
                    "boolean": "BOOLEAN",
                    "text": "TEXT",
                }.get(kind, kind)
        for key, expected_type in expected.items():
            assert actual.get(key) == expected_type, (key, expected_type, actual.get(key))

        actual_keys = set(
            connection.execute("""
            SELECT tc.table_name, kcu.column_name
            FROM information_schema.table_constraints AS tc
            JOIN information_schema.key_column_usage AS kcu
              USING (constraint_catalog, constraint_schema, constraint_name)
            WHERE tc.table_schema = current_schema() AND tc.constraint_type = 'PRIMARY KEY'
        """).fetchall()
        )
        assert {(table, column) for column, table in primary_keys.items()} <= actual_keys
        actual_relations = set(
            connection.execute("""
            SELECT tc.table_name, kcu.column_name, ccu.table_name, ccu.column_name
            FROM information_schema.table_constraints AS tc
            JOIN information_schema.key_column_usage AS kcu
              USING (constraint_catalog, constraint_schema, constraint_name)
            JOIN information_schema.constraint_column_usage AS ccu
              USING (constraint_catalog, constraint_schema, constraint_name)
            WHERE tc.table_schema = current_schema() AND tc.constraint_type = 'FOREIGN KEY'
        """).fetchall()
        )
        expected_relations = {
            (table, column, primary_keys[column], column) for table, column in foreign_keys
        }
        assert len(expected_relations) == 10
        assert expected_relations <= actual_relations
