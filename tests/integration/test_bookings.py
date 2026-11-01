"""Integration test domain booking & ticket terhadap PostgreSQL nyata."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest

from cinema_ticketing.core.enums import BookingStatus, TicketStatus
from cinema_ticketing.core.exceptions import ConflictError, NotFoundError
from cinema_ticketing.modules.bookings.service import BookingService, TicketService

pytestmark = pytest.mark.integration


@pytest.fixture
def booking_env(database):
    """Menyiapkan data master awal untuk pengujian."""
    now = datetime.now(UTC)
    with database.transaction() as connection:
        # Customer aktif 1
        c1_id = connection.execute(
            "INSERT INTO customers (username, email) VALUES (%s, %s) RETURNING customer_id",
            (f"user1_{uuid4().hex[:8]}", f"{uuid4().hex[:8]}@example.com"),
        ).fetchone()[0]

        # Customer aktif 2
        c2_id = connection.execute(
            "INSERT INTO customers (username, email) VALUES (%s, %s) RETURNING customer_id",
            (f"user2_{uuid4().hex[:8]}", f"{uuid4().hex[:8]}@example.com"),
        ).fetchone()[0]

        # Customer nonaktif
        c_inactive_id = connection.execute(
            """
            INSERT INTO customers (username, email, is_active)
            VALUES (%s, %s, false)
            RETURNING customer_id
            """,
            (f"inactive_{uuid4().hex[:8]}", f"{uuid4().hex[:8]}@example.com"),
        ).fetchone()[0]

        # Bioskop & Studio 1
        cinema_id = connection.execute(
            "INSERT INTO cinemas (name, address) VALUES (%s, %s) RETURNING cinema_id",
            ("Bioskop Uji", "Jl. Bioskop No. 1"),
        ).fetchone()[0]

        studio1_id = connection.execute(
            "INSERT INTO studios (cinema_id, studio_name) VALUES (%s, %s) RETURNING studio_id",
            (cinema_id, "Studio 1"),
        ).fetchone()[0]

        # Studio 2 (untuk uji validasi beda studio)
        studio2_id = connection.execute(
            "INSERT INTO studios (cinema_id, studio_name) VALUES (%s, %s) RETURNING studio_id",
            (cinema_id, "Studio 2"),
        ).fetchone()[0]

        # Film & Jadwal Tayang Masa Depan (+1 hari)
        movie_id = connection.execute(
            "INSERT INTO movies (title, duration_minutes) VALUES (%s, %s) RETURNING movie_id",
            ("Film Petualangan", 120),
        ).fetchone()[0]

        base_price = Decimal("50000.00")
        starts_at = now + timedelta(days=1)
        ends_at = starts_at + timedelta(hours=2)

        showtime_id = connection.execute(
            """
            INSERT INTO showtimes (movie_id, studio_id, starts_at, ends_at, base_price, status)
            VALUES (%s, %s, %s, %s, %s, 'SCHEDULED') RETURNING showtime_id
            """,
            (movie_id, studio1_id, starts_at, ends_at, base_price),
        ).fetchone()[0]

        # Jadwal Masa Lalu
        past_starts = now - timedelta(hours=3)
        past_ends = now - timedelta(hours=1)
        past_showtime_id = connection.execute(
            """
            INSERT INTO showtimes (movie_id, studio_id, starts_at, ends_at, base_price, status)
            VALUES (%s, %s, %s, %s, %s, 'SCHEDULED') RETURNING showtime_id
            """,
            (movie_id, studio1_id, past_starts, past_ends, base_price),
        ).fetchone()[0]

        # Kursi di Studio 1: A1, A2, A3 (aktif)
        seat_a1 = connection.execute(
            """
            INSERT INTO seats (studio_id, seat_row, seat_number)
            VALUES (%s, %s, %s) RETURNING seat_id
            """,
            (studio1_id, "A", 1),
        ).fetchone()[0]
        seat_a2 = connection.execute(
            """
            INSERT INTO seats (studio_id, seat_row, seat_number)
            VALUES (%s, %s, %s) RETURNING seat_id
            """,
            (studio1_id, "A", 2),
        ).fetchone()[0]
        seat_a3 = connection.execute(
            """
            INSERT INTO seats (studio_id, seat_row, seat_number)
            VALUES (%s, %s, %s) RETURNING seat_id
            """,
            (studio1_id, "A", 3),
        ).fetchone()[0]

        # Kursi di Studio 1 tapi nonaktif: B1
        seat_inactive = connection.execute(
            """
            INSERT INTO seats (studio_id, seat_row, seat_number, is_active)
            VALUES (%s, %s, %s, false) RETURNING seat_id
            """,
            (studio1_id, "B", 1),
        ).fetchone()[0]

        # Kursi di Studio 2: S2-A1
        seat_studio2 = connection.execute(
            """
            INSERT INTO seats (studio_id, seat_row, seat_number)
            VALUES (%s, %s, %s) RETURNING seat_id
            """,
            (studio2_id, "A", 1),
        ).fetchone()[0]

        return {
            "customer1_id": c1_id,
            "customer2_id": c2_id,
            "inactive_customer_id": c_inactive_id,
            "cinema_id": cinema_id,
            "studio1_id": studio1_id,
            "studio2_id": studio2_id,
            "movie_id": movie_id,
            "showtime_id": showtime_id,
            "past_showtime_id": past_showtime_id,
            "base_price": base_price,
            "seat_a1": seat_a1,
            "seat_a2": seat_a2,
            "seat_a3": seat_a3,
            "seat_inactive": seat_inactive,
            "seat_studio2": seat_studio2,
        }


def test_create_reservation_single_and_multi_seat(database, booking_env) -> None:
    service = BookingService(database)
    c1 = booking_env["customer1_id"]
    showtime = booking_env["showtime_id"]
    a1 = booking_env["seat_a1"]
    a2 = booking_env["seat_a2"]

    # Reservasi multi-kursi (A1, A2)
    detail = service.create_reservation(c1, showtime, [a1, a2], expires_in_minutes=20)
    booking = detail.booking
    tickets = detail.tickets

    assert booking.customer_id == c1
    assert booking.status == BookingStatus.PENDING
    assert booking.total_amount == Decimal("100000.00")
    assert booking.booking_code.startswith("BK-")
    assert len(tickets) == 2
    assert {t.seat_id for t in tickets} == {a1, a2}
    assert all(t.status == TicketStatus.RESERVED for t in tickets)
    assert all(t.ticket_price == Decimal("50000.00") for t in tickets)
    assert all(t.issued_at is None for t in tickets)

    # Verifikasi pembacaan detail via ID & kode
    by_id = service.get_detail(booking.booking_id)
    assert by_id.booking.booking_code == booking.booking_code
    assert len(by_id.tickets) == 2

    by_code = service.get_by_code(booking.booking_code)
    assert by_code.booking.booking_id == booking.booking_id

    # Verifikasi list_by_customer
    history = service.list_by_customer(c1)
    assert any(b.booking_id == booking.booking_id for b in history)


def test_double_booking_conflict(database, booking_env) -> None:
    service = BookingService(database)
    c1 = booking_env["customer1_id"]
    c2 = booking_env["customer2_id"]
    showtime = booking_env["showtime_id"]
    a1 = booking_env["seat_a1"]

    # Customer 1 memesan kursi A1
    service.create_reservation(c1, showtime, [a1])

    # Customer 2 mencoba memesan kursi A1 pada jadwal yang sama -> ConflictError
    with pytest.raises(ConflictError) as exc_info:
        service.create_reservation(c2, showtime, [a1])
    assert "dipesan" in str(exc_info.value).lower()


def test_multi_seat_atomic_rollback_on_failure(database, booking_env) -> None:
    """Jika salah satu kursi tidak valid, seluruh transaksi harus di-ROLLBACK (ACID)."""
    service = BookingService(database)
    c1 = booking_env["customer1_id"]
    showtime = booking_env["showtime_id"]
    a1 = booking_env["seat_a1"]
    non_existent_seat = 999999

    with pytest.raises(NotFoundError):
        service.create_reservation(c1, showtime, [a1, non_existent_seat])

    # Bukti rollback: kursi a1 TIDAK tersimpan sebagai tiket dan tidak ada booking baru
    with database.transaction() as connection:
        count_booking = connection.execute(
            "SELECT COUNT(*) FROM bookings WHERE customer_id = %s", (c1,)
        ).fetchone()[0]
        assert count_booking == 0

        count_tickets = connection.execute(
            "SELECT COUNT(*) FROM tickets WHERE seat_id = %s", (a1,)
        ).fetchone()[0]
        assert count_tickets == 0


def test_cross_studio_seat_rejected(database, booking_env) -> None:
    service = BookingService(database)
    c1 = booking_env["customer1_id"]
    showtime = booking_env["showtime_id"]
    seat_wrong_studio = booking_env["seat_studio2"]

    with pytest.raises(ConflictError) as exc_info:
        service.create_reservation(c1, showtime, [seat_wrong_studio])
    assert "studio" in str(exc_info.value).lower()


def test_inactive_customer_and_past_showtime_rejected(database, booking_env) -> None:
    service = BookingService(database)
    inactive_c = booking_env["inactive_customer_id"]
    c1 = booking_env["customer1_id"]
    showtime = booking_env["showtime_id"]
    past_showtime = booking_env["past_showtime_id"]
    a3 = booking_env["seat_a3"]

    # Customer nonaktif
    with pytest.raises(ConflictError, match="nonaktif"):
        service.create_reservation(inactive_c, showtime, [a3])

    # Jadwal sudah lewat
    with pytest.raises(ConflictError, match="lewat"):
        service.create_reservation(c1, past_showtime, [a3])


def test_cancel_reservation_releases_seats(database, booking_env) -> None:
    service = BookingService(database)
    c1 = booking_env["customer1_id"]
    c2 = booking_env["customer2_id"]
    showtime = booking_env["showtime_id"]
    a1 = booking_env["seat_a1"]

    # 1. Customer 1 reservasi A1
    detail = service.create_reservation(c1, showtime, [a1])
    b_id = detail.booking.booking_id

    # 2. Customer 1 membatalkan reservasi
    cancelled_detail = service.cancel_reservation(b_id)
    assert cancelled_detail.booking.status == BookingStatus.CANCELLED
    assert all(t.status == TicketStatus.CANCELLED for t in cancelled_detail.tickets)

    # 3. Kursi A1 sekarang bebas; Customer 2 memesan kursi A1 -> Sukses!
    c2_detail = service.create_reservation(c2, showtime, [a1])
    assert c2_detail.booking.customer_id == c2
    assert c2_detail.tickets[0].status == TicketStatus.RESERVED


def test_cancel_paid_booking_rejected(database, booking_env) -> None:
    service = BookingService(database)
    c1 = booking_env["customer1_id"]
    showtime = booking_env["showtime_id"]
    a1 = booking_env["seat_a1"]

    detail = service.create_reservation(c1, showtime, [a1])
    b_id = detail.booking.booking_id

    # Konfirmasi pembayaran
    service.confirm_payment(b_id)

    # Membatalkan booking PAID harus ditolak
    with pytest.raises(ConflictError, match="sudah dibayar"):
        service.cancel_reservation(b_id)


def test_expire_booking_releases_seats(database, booking_env) -> None:
    service = BookingService(database)
    c1 = booking_env["customer1_id"]
    c2 = booking_env["customer2_id"]
    showtime = booking_env["showtime_id"]
    a1 = booking_env["seat_a1"]

    # Reservasi dengan hold 10 menit
    detail = service.create_reservation(c1, showtime, [a1], expires_in_minutes=10)
    b_id = detail.booking.booking_id
    now = datetime.now(UTC)

    # Belum lewat batas waktu -> ditolak
    with pytest.raises(ConflictError, match="belum melewati"):
        service.expire_booking(b_id, reference_time=now + timedelta(minutes=5))

    # Sudah lewat 11 menit -> sukses kadaluarsa
    expired_detail = service.expire_booking(b_id, reference_time=now + timedelta(minutes=11))
    assert expired_detail.booking.status == BookingStatus.EXPIRED
    assert all(t.status == TicketStatus.EXPIRED for t in expired_detail.tickets)

    # Customer 2 sekarang dapat memesan kursi A1
    c2_detail = service.create_reservation(c2, showtime, [a1])
    assert c2_detail.booking.status == BookingStatus.PENDING


def test_expire_stale_bookings_batch(database, booking_env) -> None:
    service = BookingService(database)
    c1 = booking_env["customer1_id"]
    showtime = booking_env["showtime_id"]
    a1 = booking_env["seat_a1"]
    a2 = booking_env["seat_a2"]

    # Booking 1 hold 5 menit, Booking 2 hold 30 menit
    d1 = service.create_reservation(c1, showtime, [a1], expires_in_minutes=5)
    d2 = service.create_reservation(c1, showtime, [a2], expires_in_minutes=30)

    now = datetime.now(UTC)
    # Jalankan cleaner dengan waktu +10 menit (hanya d1 yang harus expired)
    cleaned = service.expire_stale_bookings(reference_time=now + timedelta(minutes=10))
    assert cleaned >= 1

    assert service.get(d1.booking.booking_id).status == BookingStatus.EXPIRED
    assert service.get(d2.booking.booking_id).status == BookingStatus.PENDING


def test_payment_integration_contract_mark_paid(database, booking_env) -> None:
    """Membuktikan kontrak lintas domain untuk Dimas (modul payment)."""
    service = BookingService(database)
    c1 = booking_env["customer1_id"]
    showtime = booking_env["showtime_id"]
    a1 = booking_env["seat_a1"]
    a2 = booking_env["seat_a2"]

    detail = service.create_reservation(c1, showtime, [a1, a2])
    b_id = detail.booking.booking_id

    # 1. Validasi payable
    payable_booking = service.validate_payable(b_id)
    assert payable_booking.status == BookingStatus.PENDING

    # 2. Simulasi modul payment Dimas memanggil mark_paid dalam transaksinya
    paid_time = datetime.now(UTC)
    with database.transaction() as connection:
        paid_detail = BookingService.mark_paid(connection, b_id, paid_at=paid_time)
        assert paid_detail.booking.status == BookingStatus.PAID
        assert len(paid_detail.tickets) == 2
        for t in paid_detail.tickets:
            assert t.status == TicketStatus.ISSUED
            assert t.issued_at == paid_time

    # 3. Panggilan ulang bersifat idempoten
    with database.transaction() as connection:
        again = BookingService.mark_paid(connection, b_id)
        assert again.booking.status == BookingStatus.PAID


def test_ticket_service_reads(database, booking_env) -> None:
    ticket_service = TicketService(database)
    booking_service = BookingService(database)
    c1 = booking_env["customer1_id"]
    showtime = booking_env["showtime_id"]
    a1 = booking_env["seat_a1"]

    detail = booking_service.create_reservation(c1, showtime, [a1])
    ticket_id = detail.tickets[0].ticket_id

    ticket = ticket_service.get(ticket_id)
    assert ticket.ticket_id == ticket_id
    assert ticket.booking_id == detail.booking.booking_id

    by_showtime = ticket_service.list_by_showtime(showtime)
    assert any(t.ticket_id == ticket_id for t in by_showtime)


def test_concurrent_double_booking_race_condition(database, booking_env) -> None:
    """Membuktikan penanganan konkurensi (race condition) dua thread memesan kursi yang sama."""
    import concurrent.futures
    import os

    from cinema_ticketing.core.config import Settings
    from cinema_ticketing.database.connection import Database

    db_url = os.getenv("TEST_DATABASE_URL")
    if not db_url:
        pytest.skip("Atur TEST_DATABASE_URL untuk menjalankan concurrency test.")

    real_db = Database(Settings(database_url=db_url))
    service = BookingService(real_db)

    now = datetime.now(UTC)
    with real_db.transaction() as conn:
        c1 = conn.execute(
            "INSERT INTO customers (username, email) VALUES (%s, %s) RETURNING customer_id",
            (f"conc1_{uuid4().hex[:8]}", f"{uuid4().hex[:8]}@example.com"),
        ).fetchone()[0]
        c2 = conn.execute(
            "INSERT INTO customers (username, email) VALUES (%s, %s) RETURNING customer_id",
            (f"conc2_{uuid4().hex[:8]}", f"{uuid4().hex[:8]}@example.com"),
        ).fetchone()[0]
        cin = conn.execute(
            "INSERT INTO cinemas (name, address) VALUES (%s, %s) RETURNING cinema_id",
            ("Cinema Conc", "Jl. Conc"),
        ).fetchone()[0]
        st = conn.execute(
            "INSERT INTO studios (cinema_id, studio_name) VALUES (%s, %s) RETURNING studio_id",
            (cin, "Studio Conc"),
        ).fetchone()[0]
        mov = conn.execute(
            "INSERT INTO movies (title, duration_minutes) VALUES (%s, %s) RETURNING movie_id",
            ("Movie Conc", 100),
        ).fetchone()[0]
        sht = conn.execute(
            """
            INSERT INTO showtimes (movie_id, studio_id, starts_at, ends_at, base_price, status)
            VALUES (%s, %s, %s, %s, %s, 'SCHEDULED') RETURNING showtime_id
            """,
            (
                mov,
                st,
                now + timedelta(days=2),
                now + timedelta(days=2, hours=2),
                Decimal("45000.00"),
            ),
        ).fetchone()[0]
        seat = conn.execute(
            """
            INSERT INTO seats (studio_id, seat_row, seat_number)
            VALUES (%s, %s, %s) RETURNING seat_id
            """,
            (st, "X", 1),
        ).fetchone()[0]

    try:
        successes = []
        conflicts = []

        def book_seat(cid: int):
            try:
                res = service.create_reservation(cid, sht, [seat])
                successes.append(res)
            except ConflictError as err:
                conflicts.append(str(err))

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            fut1 = executor.submit(book_seat, c1)
            fut2 = executor.submit(book_seat, c2)
            fut1.result()
            fut2.result()

        assert len(successes) == 1
        assert len(conflicts) == 1
        assert "dipesan" in conflicts[0].lower() or "pengguna lain" in conflicts[0].lower()
    finally:
        with real_db.transaction() as conn:
            conn.execute("DELETE FROM tickets WHERE showtime_id = %s", (sht,))
            conn.execute("DELETE FROM bookings WHERE customer_id IN (%s, %s)", (c1, c2))
            conn.execute("DELETE FROM showtimes WHERE showtime_id = %s", (sht,))
            conn.execute("DELETE FROM seats WHERE studio_id = %s", (st,))
            conn.execute("DELETE FROM movies WHERE movie_id = %s", (mov,))
            conn.execute("DELETE FROM studios WHERE studio_id = %s", (st,))
            conn.execute("DELETE FROM cinemas WHERE cinema_id = %s", (cin,))
            conn.execute("DELETE FROM customers WHERE customer_id IN (%s, %s)", (c1, c2))
