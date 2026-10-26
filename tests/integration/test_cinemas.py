"""Integration test domain cinema/studio/seat terhadap PostgreSQL nyata."""

import pytest

from cinema_ticketing.core.exceptions import ConflictError, NotFoundError, ValidationError
from cinema_ticketing.modules.cinemas.repository import (
    CinemaRepository,
    SeatRepository,
    StudioRepository,
)
from cinema_ticketing.modules.cinemas.service import CinemaService, StudioService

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


def test_cinema_lifecycle_and_atomic_cascade_soft_delete(database) -> None:
    cinemas = CinemaService(database)

    with pytest.raises(ValidationError):
        cinemas.create("   ", "Jl. Kosong")
    with pytest.raises(ValidationError):
        cinemas.create("Nama", "   ")

    cinema = cinemas.create("  Cinema Plaza  ", " Jl. Merdeka 1 ", " Bandung ")
    assert (cinema.name, cinema.address, cinema.city) == (
        "Cinema Plaza",
        "Jl. Merdeka 1",
        "Bandung",
    )
    plain = cinemas.create("Cinema Sederhana", "Jl. Sederhana")
    assert plain.city is None

    updated = cinemas.update(cinema.id, name="Cinema Plaza Utama", city="Cimahi")
    assert (updated.name, updated.city) == ("Cinema Plaza Utama", "Cimahi")
    assert cinemas.get(cinema.id).name == "Cinema Plaza Utama"

    assert [row.id for row in cinemas.list_active("Cimahi")] == [cinema.id]
    assert cinemas.list_active("Denpasar") == []

    # Setup studio dan kursi memakai repository agar tes cascade bioskop terisolasi.
    with database.transaction() as connection:
        studio = StudioRepository(connection).create(cinema.id, "Studio 1")
        other = StudioRepository(connection).create(cinema.id, "Studio 2")
        SeatRepository(connection).batch_create(
            studio.id, [("A", 1, "REGULAR"), ("A", 2, "REGULAR"), ("B", 1, "REGULAR")]
        )
        SeatRepository(connection).batch_create(other.id, [("A", 1, "REGULAR")])

    cinemas.deactivate(cinema.id)
    with database.transaction() as connection:
        cinema_flag, active_studios, total_studios = connection.execute(
            """
            SELECT
                (SELECT is_active FROM cinemas WHERE cinema_id = %s),
                COUNT(*) FILTER (WHERE is_active),
                COUNT(*)
            FROM studios WHERE cinema_id = %s
            """,
            (cinema.id, cinema.id),
        ).fetchone()
        active_seats, total_seats = connection.execute(
            """
            SELECT COUNT(*) FILTER (WHERE s.is_active), COUNT(*)
            FROM seats s
            JOIN studios st ON st.studio_id = s.studio_id
            WHERE st.cinema_id = %s
            """,
            (cinema.id,),
        ).fetchone()
    assert cinema_flag is False
    assert (active_studios, total_studios) == (0, 2)
    assert (active_seats, total_seats) == (0, 4)

    cinemas.deactivate(cinema.id)  # idempoten; tidak error
    assert cinemas.list_active("Cimahi") == []

    with pytest.raises(NotFoundError):
        cinemas.deactivate(999999)
    with pytest.raises(NotFoundError):
        cinemas.update(999999, name="Hantu")
    with pytest.raises(ConflictError):
        cinemas.update(cinema.id, name="Tidak Boleh")


def test_studio_validation_conflict_and_deactivate_cascade(database) -> None:
    cinemas = CinemaService(database)
    studios = StudioService(database)
    cinema = cinemas.create("Cinema Studio", "Jl. Studio 2", "Depok")

    with pytest.raises(ValidationError):
        studios.create(cinema.id, "   ")
    with pytest.raises(ValidationError):
        studios.create(cinema.id, "Studio Valid", "   ")
    with pytest.raises(NotFoundError):
        studios.create(999999, "Studio Yatim")

    studio = studios.create(cinema.id, "  studio satu  ", " imax ")
    assert (studio.studio_name, studio.studio_type) == ("studio satu", "IMAX")

    with pytest.raises(ConflictError, match="sudah ada di bioskop ini"):
        studios.create(cinema.id, "studio satu")
    sibling = studios.create(cinema.id, "Studio Dua")
    with pytest.raises(ConflictError, match="sudah ada di bioskop ini"):
        studios.update(sibling.id, studio_name="studio satu")

    renamed = studios.update(studio.id, studio_name="Studio Utama", studio_type="4DX")
    assert (renamed.studio_name, renamed.studio_type) == ("Studio Utama", "4DX")
    with pytest.raises(NotFoundError):
        studios.update(999999, studio_name="Hantu")
    with pytest.raises(ValidationError):
        studios.update(studio.id, studio_name=" ")

    # Setup kursi memakai repository agar tes deaktivasi studio terisolasi.
    with database.transaction() as connection:
        SeatRepository(connection).batch_create(
            studio.id, [("A", 1, "REGULAR"), ("A", 2, "REGULAR")]
        )
    assert [row.studio_name for row in studios.list_by_cinema(cinema.id)] == [
        "Studio Utama",
        "Studio Dua",
    ]
    studios.deactivate(studio.id)
    assert [row.studio_name for row in studios.list_by_cinema(cinema.id)] == ["Studio Dua"]
    deactivated = studios.list_by_cinema(cinema.id, active_only=False)
    assert [row.is_active for row in deactivated] == [False, True]
    with database.transaction() as connection:
        active_seats = connection.execute(
            "SELECT COUNT(*) FROM seats WHERE studio_id = %s AND is_active",
            (studio.id,),
        ).fetchone()[0]
    assert active_seats == 0  # kursi ikut dinonaktifkan secara atomik
    with pytest.raises(NotFoundError):
        studios.deactivate(999999)
