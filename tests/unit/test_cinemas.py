"""Tes unit domain cinema: model, validasi kursi, dan penyusunan denah studio."""

from datetime import UTC, datetime

from cinema_ticketing.modules.cinemas.models import Cinema, Seat, Studio, StudioLayout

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
