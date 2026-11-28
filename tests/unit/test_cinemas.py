"""Tes unit domain cinema: model, validasi kursi, dan penyusunan denah studio."""

from datetime import UTC, datetime
from unittest.mock import Mock

import pytest

from cinema_ticketing.core.access import Permission
from cinema_ticketing.core.exceptions import ConflictError, ValidationError
from cinema_ticketing.modules.cinemas import service as cinema_module
from cinema_ticketing.modules.cinemas.models import Cinema, Seat, Studio, StudioLayout
from cinema_ticketing.modules.cinemas.service import (
    build_studio_layout,
    normalize_seat_row,
    parse_seat_rows,
    validate_seat_number,
)

TIMESTAMP = datetime(2026, 1, 1, tzinfo=UTC)


def make_cinema(**overrides) -> Cinema:
    fields = {
        "cinema_id": 1,
        "name": "Cinema Contoh",
        "address": "Jl. Contoh 1",
        "city": "Bandung",
        "is_active": True,
        "created_at": TIMESTAMP,
        "updated_at": TIMESTAMP,
    }
    fields.update(overrides)
    return Cinema(**fields)


def make_studio(**overrides) -> Studio:
    fields = {
        "studio_id": 1,
        "cinema_id": 1,
        "studio_name": "Studio 1",
        "studio_type": "REGULAR",
        "is_active": True,
        "created_at": TIMESTAMP,
        "updated_at": TIMESTAMP,
    }
    fields.update(overrides)
    return Studio(**fields)


def make_seat(seat_id: int, seat_row: str, seat_number: int, **overrides) -> Seat:
    fields = {
        "seat_id": seat_id,
        "studio_id": 1,
        "seat_row": seat_row,
        "seat_number": seat_number,
        "seat_class": "REGULAR",
        "is_active": True,
        "created_at": TIMESTAMP,
        "updated_at": TIMESTAMP,
    }
    fields.update(overrides)
    return Seat(**fields)


def test_models_carry_schema_fields_and_id_alias() -> None:
    cinema = make_cinema()
    studio = make_studio()
    seat = make_seat(1, "A", 1)
    assert (cinema.id, cinema.is_active, cinema.created_at, cinema.updated_at) == (
        1,
        True,
        TIMESTAMP,
        TIMESTAMP,
    )
    assert (studio.id, studio.studio_type) == (1, "REGULAR")
    assert (seat.id, seat.seat_class) == (1, "REGULAR")


def test_studio_layout_is_frozen_value_object() -> None:
    layout = StudioLayout(
        studio=make_studio(),
        total_capacity=2,
        rows={"A": [make_seat(1, "A", 1), make_seat(2, "A", 2)]},
    )
    assert layout.total_capacity == 2
    assert [seat.seat_number for seat in layout.rows["A"]] == [1, 2]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("A-E", ["A", "B", "C", "D", "E"]),
        ("C", ["C"]),
        ("c", ["C"]),
        ("a-a", ["A"]),
        (["a", "B"], ["A", "B"]),
        (["AA", "AB"], ["AA", "AB"]),
    ],
)
def test_parse_seat_rows_accepts_ranges_lists_and_single_letters(raw, expected) -> None:
    assert parse_seat_rows(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["", "  ", [], "E-A", "AA-AB", "A-", "1-5", ["A", "a"], ["A", "A"], ["A", 1], 42],
)
def test_parse_seat_rows_rejects_invalid_input(raw) -> None:
    with pytest.raises(ValidationError):
        parse_seat_rows(raw)


@pytest.mark.parametrize(
    ("raw", "expected"), [(" a ", "A"), ("A", "A"), ("ab", "AB"), ("ZZ", "ZZ")]
)
def test_normalize_seat_row_uppercases_and_trims(raw, expected) -> None:
    assert normalize_seat_row(raw) == expected


@pytest.mark.parametrize("raw", ["", "ABCD", "A1", "1", "A B", "Å"])
def test_normalize_seat_row_rejects_invalid_rows(raw) -> None:
    with pytest.raises(ValidationError):
        normalize_seat_row(raw)


@pytest.mark.parametrize("valid", [1, 10, 32767])
def test_validate_seat_number_accepts_positive_range(valid) -> None:
    assert validate_seat_number(valid) == valid


@pytest.mark.parametrize("invalid", [0, -1, 32768, "5", 2.0, True, None])
def test_validate_seat_number_rejects_out_of_range_or_non_int(invalid) -> None:
    with pytest.raises(ValidationError):
        validate_seat_number(invalid)


def test_build_studio_layout_groups_sorts_and_counts() -> None:
    studio = make_studio()
    seats = [
        make_seat(3, "A", 3),
        make_seat(1, "A", 1),
        make_seat(5, "B", 2),
        make_seat(2, "A", 2),
        make_seat(4, "B", 1),
    ]
    layout = build_studio_layout(studio, seats)
    assert isinstance(layout, StudioLayout)
    assert list(layout.rows) == ["A", "B"]
    assert [seat.seat_number for seat in layout.rows["A"]] == [1, 2, 3]
    assert [seat.seat_number for seat in layout.rows["B"]] == [1, 2]
    assert layout.total_capacity == 5
    assert layout.studio == studio


def test_build_studio_layout_without_seats_has_zero_capacity() -> None:
    layout = build_studio_layout(make_studio(), [])
    assert (layout.total_capacity, layout.rows) == (0, {})


@pytest.mark.parametrize("level", ["cinema", "studio", "seat"])
def test_catalog_deactivation_rejects_items_with_active_bookings(
    transaction_db,
    monkeypatch,
    level,
):
    database, connection = transaction_db
    cinema, studio, seat = Mock(), Mock(), Mock()
    cinema.lock.return_value = make_cinema()
    studio.get.return_value = studio.lock.return_value = make_studio()
    seat.get.return_value = seat.lock.return_value = make_seat(1, "A", 1)
    seat.has_live_bookings.return_value = True
    monkeypatch.setattr(cinema_module, "CinemaRepository", Mock(return_value=cinema))
    monkeypatch.setattr(cinema_module, "StudioRepository", Mock(return_value=studio))
    monkeypatch.setattr(cinema_module, "SeatRepository", Mock(return_value=seat))
    monkeypatch.setattr(cinema_module.SeatService, "repository_type", Mock(return_value=seat))
    deactivate = {
        "cinema": cinema_module.CinemaService(database).deactivate,
        "studio": cinema_module.StudioService(database).deactivate,
        "seat": cinema_module.SeatService(database).deactivate_seat,
    }[level]
    with pytest.raises(ConflictError, match="reservasi aktif atau booking lunas"):
        deactivate(1)

    database.transaction.assert_called_once_with(Permission.CATALOG_WRITE)
    cinema_module.CinemaRepository.assert_called_with(connection)
    seat.has_live_bookings.assert_called_once_with(**{f"{level}_id": 1})
    cinema.deactivate.assert_not_called()
    studio.deactivate.assert_not_called()
    studio.deactivate_by_cinema.assert_not_called()
    seat.deactivate.assert_not_called()
    seat.deactivate_by_cinema.assert_not_called()
    seat.deactivate_by_studio.assert_not_called()
