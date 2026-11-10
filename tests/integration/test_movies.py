"""Integration test domain film dan jadwal tayang terhadap PostgreSQL nyata."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest

from cinema_ticketing.core.enums import ShowtimeStatus, TicketStatus
from cinema_ticketing.core.exceptions import ConflictError, NotFoundError
from cinema_ticketing.modules.movies.service import MovieService, ShowtimeService

pytestmark = pytest.mark.integration


@pytest.fixture
def movie_env(database):
    """Menyiapkan bioskop, studio, dan kursi dasar untuk pengujian jadwal."""
    now = datetime.now(UTC)
    with database.transaction() as connection:
        cinema_id = connection.execute(
            "INSERT INTO cinemas (name, address) VALUES (%s, %s) RETURNING cinema_id",
            (f"Cinema Test {uuid4().hex[:6]}", "Jl. Test No. 1"),
        ).fetchone()[0]

        studio1_id = connection.execute(
            "INSERT INTO studios (cinema_id, studio_name) VALUES (%s, %s) RETURNING studio_id",
            (cinema_id, "Studio 1"),
        ).fetchone()[0]

        studio2_id = connection.execute(
            "INSERT INTO studios (cinema_id, studio_name) VALUES (%s, %s) RETURNING studio_id",
            (cinema_id, "Studio 2"),
        ).fetchone()[0]

        inactive_studio_id = connection.execute(
            """
            INSERT INTO studios (cinema_id, studio_name, is_active)
            VALUES (%s, %s, false)
            RETURNING studio_id
            """,
            (cinema_id, "Studio Tutup"),
        ).fetchone()[0]

        # Buat beberapa kursi di Studio 1: A1, A2, B1
        for row, num in [("A", 1), ("A", 2), ("B", 1)]:
            connection.execute(
                """
                INSERT INTO seats (studio_id, seat_row, seat_number, seat_class)
                VALUES (%s, %s, %s, 'REGULAR')
                """,
                (studio1_id, row, num),
            )

        customer_id = connection.execute(
            "INSERT INTO customers (username, email) VALUES (%s, %s) RETURNING customer_id",
            (f"cust_{uuid4().hex[:8]}", f"{uuid4().hex[:8]}@example.com"),
        ).fetchone()[0]

        return {
            "cinema_id": cinema_id,
            "studio1_id": studio1_id,
            "studio2_id": studio2_id,
            "inactive_studio_id": inactive_studio_id,
            "customer_id": customer_id,
            "now": now,
        }


def test_movie_service_crud_and_deactivate(database) -> None:
    service = MovieService(database)
    title = f"Film Test {uuid4().hex[:6]}"

    # 1. Create
    movie = service.create(title=title, duration_minutes=120, genre="Action", age_rating="13+")
    assert movie.title == title
    assert movie.duration_minutes == 120
    assert movie.genre == "Action"
    assert movie.age_rating == "13+"
    assert movie.is_active is True
    assert movie.created_at is not None
    assert movie.updated_at is not None

    # 2. Get & List Active
    fetched = service.get(movie.id)
    assert fetched.title == title

    active_list = service.list_active(search=title, genre="action")
    assert len(active_list) == 1
    assert active_list[0].id == movie.id

    # 3. Update
    updated = service.update(
        movie.id,
        title=f"{title} Remastered",
        duration_minutes=135,
        genre="Action / Sci-Fi",
        age_rating="17+",
    )
    assert updated.title == f"{title} Remastered"
    assert updated.duration_minutes == 135
    assert updated.genre == "Action / Sci-Fi"
    assert updated.age_rating == "17+"

    # 4. Deactivate (Soft Delete)
    service.deactivate(movie.id)
    deactivated = service.get(movie.id)
    assert deactivated.is_active is False

    # Tidak muncul di list_active
    assert service.list_active(search=title) == []

    # Update dan deactivate film nonexistent raise NotFoundError
    with pytest.raises(NotFoundError):
        service.update(999999, title="Tidak Ada")
    with pytest.raises(NotFoundError):
        service.deactivate(999999)


def test_showtime_service_auto_ends_at_and_crud(database, movie_env) -> None:
    movie_service = MovieService(database)
    showtime_service = ShowtimeService(database)

    movie = movie_service.create("Dune", duration_minutes=155, genre="Sci-Fi", age_rating="13+")
    starts_at = movie_env["now"] + timedelta(days=2, hours=10)

    # Buat showtime tanpa ends_at: harus otomatis dihitung starts_at + 155 menit
    showtime = showtime_service.create(
        movie_id=movie.id,
        studio_id=movie_env["studio1_id"],
        starts_at=starts_at,
        base_price=Decimal("60000.00"),
    )
    expected_ends_at = starts_at + timedelta(minutes=155)
    assert showtime.starts_at == starts_at
    assert showtime.ends_at == expected_ends_at
    assert showtime.base_price == Decimal("60000.00")
    assert showtime.status == ShowtimeStatus.SCHEDULED
    assert showtime.is_active is True

    # List by movie & studio
    by_movie = showtime_service.list_by_movie(movie.id)
    assert any(s.id == showtime.id for s in by_movie)

    by_studio = showtime_service.list_by_studio(movie_env["studio1_id"])
    assert any(s.id == showtime.id for s in by_studio)

    # List upcoming
    upcoming = showtime_service.list_upcoming(movie_id=movie.id)
    assert any(s.id == showtime.id for s in upcoming)


def test_showtime_service_rejects_inactive_movie_or_studio(database, movie_env) -> None:
    movie_service = MovieService(database)
    showtime_service = ShowtimeService(database)

    movie = movie_service.create("Film Lama", duration_minutes=90)
    movie_service.deactivate(movie.id)

    starts_at = movie_env["now"] + timedelta(days=1)

    # Jadwalkan film nonaktif -> ConflictError
    with pytest.raises(ConflictError, match="sedang nonaktif"):
        showtime_service.create(
            movie_id=movie.id,
            studio_id=movie_env["studio1_id"],
            starts_at=starts_at,
            base_price=Decimal("50000.00"),
        )

    # Jadwalkan di studio nonaktif -> ConflictError
    active_movie = movie_service.create("Film Baru", duration_minutes=100)
    with pytest.raises(ConflictError, match="sedang nonaktif"):
        showtime_service.create(
            movie_id=active_movie.id,
            studio_id=movie_env["inactive_studio_id"],
            starts_at=starts_at,
            base_price=Decimal("50000.00"),
        )

    # Film atau studio tidak ditemukan -> NotFoundError
    with pytest.raises(NotFoundError):
        showtime_service.create(
            movie_id=999999,
            studio_id=movie_env["studio1_id"],
            starts_at=starts_at,
            base_price=Decimal("50000.00"),
        )
    with pytest.raises(NotFoundError):
        showtime_service.create(
            movie_id=active_movie.id,
            studio_id=999999,
            starts_at=starts_at,
            base_price=Decimal("50000.00"),
        )


def test_showtime_service_schedule_conflict_exclusion_constraint(database, movie_env) -> None:
    movie_service = MovieService(database)
    showtime_service = ShowtimeService(database)

    movie1 = movie_service.create("Film 1", duration_minutes=120)
    movie2 = movie_service.create("Film 2", duration_minutes=90)

    t0 = movie_env["now"] + timedelta(days=3, hours=12)
    # Jadwal 1: 12:00 - 14:00 di Studio 1
    s1 = showtime_service.create(
        movie_id=movie1.id,
        studio_id=movie_env["studio1_id"],
        starts_at=t0,
        base_price=Decimal("45000.00"),
    )
    assert s1.ends_at == t0 + timedelta(hours=2)

    # Jadwal 2: 13:00 - 14:30 di Studio 1 (bentrok overlap!) -> ConflictError
    with pytest.raises(ConflictError, match="bentrok"):
        showtime_service.create(
            movie_id=movie2.id,
            studio_id=movie_env["studio1_id"],
            starts_at=t0 + timedelta(hours=1),
            base_price=Decimal("45000.00"),
        )

    # Jadwal 3: 13:00 - 14:30 di Studio 2 (studio berbeda) -> Berhasil!
    s3 = showtime_service.create(
        movie_id=movie2.id,
        studio_id=movie_env["studio2_id"],
        starts_at=t0 + timedelta(hours=1),
        base_price=Decimal("45000.00"),
    )
    assert s3.id != s1.id

    # Jadwal 4: Dimulai tepat ketika Jadwal 1 berakhir (14:00 - 15:30) di Studio 1 -> Berhasil!
    s4 = showtime_service.create(
        movie_id=movie2.id,
        studio_id=movie_env["studio1_id"],
        starts_at=s1.ends_at,
        base_price=Decimal("45000.00"),
    )
    assert s4.id != s1.id


def test_showtime_service_status_lifecycle(database, movie_env) -> None:
    movie_service = MovieService(database)
    showtime_service = ShowtimeService(database)

    movie = movie_service.create("Film Action", duration_minutes=120)
    t0 = movie_env["now"] + timedelta(days=4, hours=10)

    s1 = showtime_service.create(
        movie_id=movie.id,
        studio_id=movie_env["studio1_id"],
        starts_at=t0,
        base_price=Decimal("50000.00"),
    )

    # Cancel showtime
    cancelled = showtime_service.cancel(s1.id)
    assert cancelled.status == ShowtimeStatus.CANCELLED
    assert cancelled.is_active is False

    # Membatalkan ulang -> ConflictError
    with pytest.raises(ConflictError, match="sudah dibatalkan"):
        showtime_service.cancel(s1.id)

    # Menyelesaikan showtime yang dibatalkan -> ConflictError
    with pytest.raises(ConflictError, match="dibatalkan tidak dapat diselesaikan"):
        showtime_service.complete(s1.id)

    # Setelah s1 CANCELLED, slot waktu t0 di studio 1 bisa dijadwalkan ulang tanpa bentrok!
    s2 = showtime_service.create(
        movie_id=movie.id,
        studio_id=movie_env["studio1_id"],
        starts_at=t0,
        base_price=Decimal("50000.00"),
    )
    assert s2.id != s1.id

    # Complete showtime s2
    completed = showtime_service.complete(s2.id)
    assert completed.status == ShowtimeStatus.COMPLETED

    # Membatalkan showtime yang sudah COMPLETED -> ConflictError
    with pytest.raises(ConflictError, match="sudah selesai tidak dapat dibatalkan"):
        showtime_service.cancel(s2.id)


def test_movie_deactivate_cancels_upcoming_showtimes(database, movie_env) -> None:
    movie_service = MovieService(database)
    showtime_service = ShowtimeService(database)

    movie = movie_service.create("Film Segera Ditarik", duration_minutes=90)
    t0 = movie_env["now"] + timedelta(days=5, hours=10)

    s1 = showtime_service.create(
        movie_id=movie.id,
        studio_id=movie_env["studio1_id"],
        starts_at=t0,
        base_price=Decimal("40000.00"),
    )
    assert s1.status == ShowtimeStatus.SCHEDULED

    # Nonaktifkan film
    movie_service.deactivate(movie.id)

    # Showtime mendatang otomatis dibatalkan
    refreshed = showtime_service.get(s1.id)
    assert refreshed.status == ShowtimeStatus.CANCELLED
    assert refreshed.is_active is False


def test_showtime_seat_availability_query(database, movie_env) -> None:
    movie_service = MovieService(database)
    showtime_service = ShowtimeService(database)

    movie = movie_service.create("Avatar", duration_minutes=180)
    t0 = movie_env["now"] + timedelta(days=6, hours=14)

    showtime = showtime_service.create(
        movie_id=movie.id,
        studio_id=movie_env["studio1_id"],
        starts_at=t0,
        base_price=Decimal("50000.00"),
    )

    # 1. Sebelum ada pemesanan tiket: seluruh kursi berstatus tersedia (is_reserved = False)
    availability = showtime_service.get_seat_availability(showtime.id)
    assert availability.total_seats == 3
    assert availability.available_seats == 3
    assert availability.reserved_seats == 0
    assert all(not s.is_reserved for s in availability.seats)
    assert "A" in availability.rows and len(availability.rows["A"]) == 2
    assert "B" in availability.rows and len(availability.rows["B"]) == 1

    # Ambil seat_id A1
    seat_a1 = [s for s in availability.seats if s.seat_row == "A" and s.seat_number == 1][0]

    # 2. Simulasikan pembuatan tiket RESERVED untuk kursi A1
    with database.transaction() as connection:
        booking_id = connection.execute(
            """
            INSERT INTO bookings (booking_code, customer_id, total_amount, expires_at)
            VALUES (%s, %s, %s, %s)
            RETURNING booking_id
            """,
            (uuid4().hex[:20], movie_env["customer_id"], Decimal("50000.00"), t0),
        ).fetchone()[0]

        connection.execute(
            """
            INSERT INTO tickets (booking_id, showtime_id, seat_id, ticket_price, status)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                booking_id,
                showtime.id,
                seat_a1.seat_id,
                Decimal("50000.00"),
                TicketStatus.RESERVED.value,
            ),
        )

    # 3. Periksa ketersediaan kursi kembali: A1 sekarang is_reserved = True
    updated_avail = showtime_service.get_seat_availability(showtime.id)
    assert updated_avail.total_seats == 3
    assert updated_avail.available_seats == 2
    assert updated_avail.reserved_seats == 1

    seat_a1_updated = [s for s in updated_avail.seats if s.seat_id == seat_a1.seat_id][0]
    assert seat_a1_updated.is_reserved is True

    other_seats = [s for s in updated_avail.seats if s.seat_id != seat_a1.seat_id]
    assert all(not s.is_reserved for s in other_seats)
