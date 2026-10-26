"""Integration test domain cinema/studio/seat terhadap PostgreSQL nyata."""

import pytest

from cinema_ticketing.modules.cinemas.repository import (
    CinemaRepository,
    SeatRepository,
    StudioRepository,
)

pytestmark = pytest.mark.integration


def test_repository_mutations_filters_and_batch_operations(database) -> None:
    with database.transaction() as connection:
        cinemas = CinemaRepository(connection)
        studios = StudioRepository(connection)
        seats = SeatRepository(connection)

        cinema = cinemas.create("Repo Cinema", "Jl. Repo 1", "Surabaya")
        assert (cinema.is_active, cinema.city) == (True, "Surabaya")
        assert cinema.created_at is not None and cinema.updated_at is not None

        updated = cinemas.update(cinema.id, name="Repo Cinema Baru", city="Malang")
        assert (updated.name, updated.city) == ("Repo Cinema Baru", "Malang")

        retired = cinemas.create("Repo Lama", "Jl. Lama")
        assert cinemas.deactivate(retired.id) is True
        assert cinemas.deactivate(retired.id) is False  # idempoten: sudah nonaktif

        active = cinemas.list_active("Malang")
        assert [row.id for row in active] == [cinema.id]
        assert cinemas.list_active("Surabaya") == []

        studio = studios.create(cinema.id, "Studio Repo")
        assert studio.studio_type == "REGULAR"
        other = studios.create(cinema.id, "Studio Lain", "IMAX")
        renamed = studios.update(other.id, studio_type="PREMIUM")
        assert (renamed.studio_name, renamed.studio_type) == ("Studio Lain", "PREMIUM")

        created = seats.batch_create(
            studio.id,
            [("B", 1, "PREMIUM"), ("A", 2, "REGULAR"), ("A", 1, "REGULAR")],
        )
        assert [(s.seat_row, s.seat_number, s.seat_class) for s in created] == [
            ("A", 1, "REGULAR"),
            ("A", 2, "REGULAR"),
            ("B", 1, "PREMIUM"),
        ]
        single = seats.create(studio.id, "C", 1, "VIP")
        assert (single.seat_row, single.seat_number) == ("C", 1)

        assert seats.deactivate(created[0].seat_id) is True
        remaining = seats.list_by_studio(studio.id, active_only=True)
        assert [s.seat_row + str(s.seat_number) for s in remaining] == ["A2", "B1", "C1"]
        assert all(s.is_active is not None for s in seats.list_by_studio(studio.id))

        assert seats.deactivate_by_studio(studio.id) == 3
        assert seats.deactivate_by_studio(studio.id) == 0
        assert [row.studio_name for row in studios.list_by_cinema(cinema.id)] == [
            "Studio Repo",
            "Studio Lain",
        ]
        assert studios.deactivate_by_cinema(cinema.id) == 2
        deactivated = studios.list_by_cinema(cinema.id, active_only=False)
        assert [s.is_active for s in deactivated] == [False, False]
        # Kursi studio 'other' (C1) ikut nonaktif lewat cascade batch helper.
        assert seats.deactivate_by_cinema(cinema.id) == 0
        assert seats.list_by_studio(other.id, active_only=True) == []
