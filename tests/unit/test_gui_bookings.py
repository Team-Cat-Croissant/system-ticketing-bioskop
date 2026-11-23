"""Unit test GUI Booking & Tiket: riwayat, filter deterministik, detail, aksi, dan reservasi."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import Mock

import pytest

from cinema_ticketing.core.enums import BookingStatus, ShowtimeStatus, TicketStatus
from cinema_ticketing.core.exceptions import ConflictError, NotFoundError
from cinema_ticketing.gui.components.seat_map import SeatMap
from cinema_ticketing.gui.pages import bookings as bookings_page
from cinema_ticketing.gui.pages.bookings import (
    CreateReservationDialog,
    format_wib,
    is_booking_expired,
)
from cinema_ticketing.modules.bookings.models import Booking, BookingWithTickets, Ticket
from cinema_ticketing.modules.customers.models import Customer
from cinema_ticketing.modules.movies.models import (
    SeatAvailability,
    Showtime,
    ShowtimeSeatAvailability,
)
from tests.unit.test_gui import drain


def make_dummy_booking(
    booking_id: int = 1,
    booking_code: str = "BK-20261123-0001",
    customer_id: int = 10,
    status: BookingStatus = BookingStatus.PENDING,
    total_amount: Decimal = Decimal("100000.00"),
    expires_at: datetime | None = None,
) -> Booking:
    now = datetime.now(UTC)
    return Booking(
        booking_id=booking_id,
        customer_id=customer_id,
        booking_code=booking_code,
        status=status,
        total_amount=total_amount,
        expires_at=expires_at or (now + timedelta(minutes=15)),
        created_at=now,
    )


def make_dummy_ticket(
    ticket_id: int = 1,
    booking_id: int = 1,
    showtime_id: int = 5,
    seat_id: int = 101,
    status: TicketStatus = TicketStatus.RESERVED,
) -> Ticket:
    now = datetime.now(UTC)
    return Ticket(
        ticket_id=ticket_id,
        booking_id=booking_id,
        showtime_id=showtime_id,
        seat_id=seat_id,
        ticket_price=Decimal("50000.00"),
        status=status,
        issued_at=now if status == TicketStatus.ISSUED else None,
        created_at=now,
    )


def make_dummy_availability(showtime_id: int = 5) -> ShowtimeSeatAvailability:
    now = datetime.now(UTC)
    showtime = Showtime(
        showtime_id=showtime_id,
        movie_id=1,
        studio_id=1,
        starts_at=now + timedelta(days=1),
        ends_at=now + timedelta(days=1, hours=2),
        base_price=Decimal("50000.00"),
        status=ShowtimeStatus.SCHEDULED,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    seat_a1 = SeatAvailability(
        seat_id=101,
        studio_id=1,
        seat_row="A",
        seat_number=1,
        seat_class="REGULAR",
        is_reserved=False,
    )
    seat_a2 = SeatAvailability(
        seat_id=102,
        studio_id=1,
        seat_row="A",
        seat_number=2,
        seat_class="REGULAR",
        is_reserved=False,
    )
    seat_a3 = SeatAvailability(
        seat_id=103,
        studio_id=1,
        seat_row="A",
        seat_number=3,
        seat_class="REGULAR",
        is_reserved=True,
    )
    seats = [seat_a1, seat_a2, seat_a3]
    return ShowtimeSeatAvailability(
        showtime=showtime,
        total_seats=3,
        available_seats=2,
        reserved_seats=1,
        seats=seats,
        rows={"A": seats},
    )


# --- 1. Pengujian Helper Waktu (Timezone-Aware & Format WIB) ---


def test_is_booking_expired_handles_naive_and_aware_datetimes():
    now_utc = datetime.now(UTC)
    # 1. Aware datetime di masa depan
    future_aware = now_utc + timedelta(minutes=10)
    assert not is_booking_expired(future_aware, now_utc)

    # 2. Aware datetime di masa lalu
    past_aware = now_utc - timedelta(minutes=10)
    assert is_booking_expired(past_aware, now_utc)

    # 3. Naive datetime di masa depan
    future_naive = datetime.utcnow() + timedelta(minutes=10)  # noqa: DTZ003
    assert not is_booking_expired(future_naive, now_utc)

    # 4. Naive datetime di masa lalu
    past_naive = datetime.utcnow() - timedelta(minutes=10)  # noqa: DTZ003
    assert is_booking_expired(past_naive, now_utc)


def test_format_wib_handles_none_and_timezones():
    assert format_wib(None) == "—"

    # Datetime UTC tepat 10:00 UTC -> 17:00 WIB
    dt_utc = datetime(2026, 11, 23, 10, 0, 0, tzinfo=UTC)
    formatted = format_wib(dt_utc)
    assert "2026-11-23 17:00 WIB" == formatted

    # Datetime naive
    dt_naive = datetime(2026, 11, 23, 10, 0, 0)
    assert "2026-11-23 17:00 WIB" == format_wib(dt_naive)


# --- 2. Pengujian Halaman BookingsPage ---


@pytest.fixture
def bookings_gui(monkeypatch):
    tk = pytest.importorskip("tkinter")
    from cinema_ticketing.gui import app as app_module
    from cinema_ticketing.gui.pages import customers as customers_page

    try:
        probe = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"Display Tkinter tidak tersedia: {exc}")
    probe.destroy()

    cust_init_svc = Mock()
    cust_init_svc.list.return_value = []
    monkeypatch.setattr(customers_page, "CustomerService", lambda _: cust_init_svc)
    monkeypatch.setattr(customers_page, "ProfileService", lambda _: Mock())

    booking_service = Mock()
    booking_service.list.return_value = []
    ticket_service = Mock()
    customer_service = Mock()
    showtime_service = Mock()

    monkeypatch.setattr(bookings_page, "BookingService", lambda _: booking_service)
    monkeypatch.setattr(bookings_page, "TicketService", lambda _: ticket_service)
    monkeypatch.setattr(bookings_page, "CustomerService", lambda _: customer_service)
    monkeypatch.setattr(bookings_page, "ShowtimeService", lambda _: showtime_service)

    errors = Mock()
    monkeypatch.setattr(app_module.messagebox, "showerror", errors)
    monkeypatch.setattr(bookings_page.messagebox, "showerror", errors)
    monkeypatch.setattr(bookings_page.messagebox, "showinfo", Mock())
    monkeypatch.setattr(bookings_page.messagebox, "showwarning", Mock())
    monkeypatch.setattr(bookings_page.messagebox, "askyesno", Mock(return_value=True))

    try:
        app = app_module.CinemaApp(Mock())
    except tk.TclError as exc:
        pytest.skip(f"Display Tkinter tidak dapat membuat interpreter: {exc}")
    app.withdraw()
    drain(app, app.tasks)

    app.navigation.show("bookings")
    drain(app, app.tasks)
    page = app.navigation._pages["bookings"]

    try:
        yield {
            "app": app,
            "page": page,
            "bookings": booking_service,
            "tickets": ticket_service,
            "customers": customer_service,
            "showtimes": showtime_service,
            "errors": errors,
        }
    finally:
        drain(app, app.tasks)
        app.close()


def test_bookings_page_initial_load(bookings_gui):
    env = bookings_gui
    dummy_list = [make_dummy_booking(i, f"BK-{i:04d}") for i in range(1, 10)]
    env["bookings"].list.return_value = dummy_list

    env["page"].load()
    drain(env["app"], env["app"].tasks)

    env["bookings"].list.assert_called_with(limit=26, offset=0)
    assert len(env["page"]._rows) == 9
    assert env["page"].previous.instate(["disabled"])
    assert env["page"].next.instate(["disabled"])
    assert "Pemesanan 1–9" in env["page"].summary.get()


def test_bookings_page_pagination_fetch_plus_one(bookings_gui):
    env = bookings_gui
    # Mengembalikan 26 baris (PAGE_SIZE + 1)
    dummy_list = [make_dummy_booking(i, f"BK-{i:04d}") for i in range(1, 27)]
    env["bookings"].list.return_value = dummy_list

    env["page"].load()
    drain(env["app"], env["app"].tasks)

    # Hanya 25 baris yang masuk ke _rows
    assert len(env["page"]._rows) == 25
    assert env["page"].next.instate(["!disabled"])
    assert env["page"].previous.instate(["disabled"])

    # Navigasi ke halaman berikutnya
    env["page"].next.invoke()
    drain(env["app"], env["app"].tasks)
    env["bookings"].list.assert_called_with(limit=26, offset=25)


def test_bookings_page_pagination_empty_fallback(bookings_gui):
    env = bookings_gui
    # Simulasi halaman target kosong padahal target_offset = 25
    env["bookings"].list.side_effect = [
        [],  # Permintaan offset 25 menghasilkan kosong
        [make_dummy_booking(1)],  # Fallback otomatis ke offset 0
    ]

    env["page"].load(offset=25)
    drain(env["app"], env["app"].tasks)

    # Verifikasi sistem auto-fallback mundur ke offset 0
    assert env["page"].offset == 0
    assert len(env["page"]._rows) == 1


def test_bookings_search_deterministic_modes(bookings_gui):
    env = bookings_gui
    dummy = make_dummy_booking(1, "BK-FIND-001", customer_id=88)
    dummy_detail = BookingWithTickets(booking=dummy, tickets=[make_dummy_ticket(1)])

    # 1. Mode Kode Booking
    env["bookings"].get_by_code.return_value = dummy_detail
    env["page"].filter_type.set("Kode Booking")
    env["page"].query_var.set("BK-FIND-001")
    env["page"].load(reset=True)
    drain(env["app"], env["app"].tasks)
    env["bookings"].get_by_code.assert_called_with("BK-FIND-001")
    assert len(env["page"]._rows) == 1

    # 2. Mode Kode Booking tidak ditemukan
    env["bookings"].get_by_code.side_effect = NotFoundError("Tidak ada")
    env["page"].load(reset=True)
    drain(env["app"], env["app"].tasks)
    assert len(env["page"]._rows) == 0

    # 3. Mode ID Cust (sebelumnya ID Pelanggan)
    env["bookings"].list_by_customer.return_value = [dummy]
    env["page"].filter_type.set("ID Cust")
    env["page"].query_var.set("88")
    env["page"].load(reset=True)
    drain(env["app"], env["app"].tasks)
    env["bookings"].list_by_customer.assert_called_with(88, limit=26, offset=0)
    assert len(env["page"]._rows) == 1

    # 4. Mode ID (sebelumnya ID Booking)
    env["bookings"].get_detail.return_value = dummy_detail
    env["page"].filter_type.set("ID")
    env["page"].query_var.set("1")
    env["page"].load(reset=True)
    drain(env["app"], env["app"].tasks)
    env["bookings"].get_detail.assert_called_with(1)
    assert len(env["page"]._rows) == 1

    # 5. Mode Status (fitur baru)
    env["bookings"].list_by_status.return_value = [dummy]
    env["page"].filter_type.set("Status")
    env["page"]._on_filter_type_changed()
    drain(env["app"], env["app"].tasks)
    assert env["page"].combo_status.winfo_manager() == "grid"
    assert env["page"].entry_query.winfo_manager() == ""
    env["page"].status_var.set("PAID")
    env["page"].load(reset=True)
    drain(env["app"], env["app"].tasks)
    env["bookings"].list_by_status.assert_called_with(status="PAID", limit=26, offset=0)
    assert len(env["page"]._rows) == 1


def test_bookings_reset_search(bookings_gui):
    env = bookings_gui
    env["bookings"].list.return_value = [make_dummy_booking(1)]

    env["page"].filter_type.set("ID Cust")
    env["page"].query_var.set("88")
    env["page"].reset_search()
    drain(env["app"], env["app"].tasks)

    assert env["page"].filter_type.get() == "Semua"
    assert env["page"].query_var.get() == ""
    assert env["page"].offset == 0


def test_booking_detail_dialog_shows_tickets(bookings_gui):
    env = bookings_gui
    dummy = make_dummy_booking(1, "BK-DETAIL-01")
    detail = BookingWithTickets(
        booking=dummy,
        tickets=[make_dummy_ticket(10, seat_id=101), make_dummy_ticket(11, seat_id=102)],
    )
    env["bookings"].list.return_value = [dummy]
    env["bookings"].get_detail.return_value = detail

    env["page"].load()
    drain(env["app"], env["app"].tasks)

    # Pilih baris pertama dan buka detail
    env["page"].table.tree.selection_set("1")
    env["page"].show_detail()
    drain(env["app"], env["app"].tasks)

    env["bookings"].get_detail.assert_called_with(1)


def test_cancel_reservation_action(bookings_gui):
    env = bookings_gui
    dummy = make_dummy_booking(1, status=BookingStatus.PENDING)
    cancelled = make_dummy_booking(1, status=BookingStatus.CANCELLED)
    detail = BookingWithTickets(booking=cancelled, tickets=[])

    env["bookings"].list.return_value = [dummy]
    env["bookings"].cancel_reservation.return_value = detail

    env["page"].load()
    drain(env["app"], env["app"].tasks)

    env["page"].table.tree.selection_set("1")
    env["page"]._update_action_button_states()
    assert env["page"].btn_cancel.instate(["!disabled"])

    env["page"].cancel_selected()
    drain(env["app"], env["app"].tasks)
    env["bookings"].cancel_reservation.assert_called_with(1)


def test_expire_booking_button_state_and_action(bookings_gui):
    env = bookings_gui
    now = datetime.now(UTC)
    # 1. Booking PENDING yang belum kedaluwarsa
    unexpired = make_dummy_booking(1, expires_at=now + timedelta(minutes=15))
    # 2. Booking PENDING yang sudah kedaluwarsa
    expired_booking = make_dummy_booking(2, expires_at=now - timedelta(minutes=5))

    env["bookings"].list.return_value = [unexpired, expired_booking]
    env["page"].load()
    drain(env["app"], env["app"].tasks)

    # Pilih booking yang belum kedaluwarsa -> btn_expire harus disabled
    env["page"].table.tree.selection_set("1")
    env["page"]._update_action_button_states()
    assert env["page"].btn_expire.instate(["disabled"])

    # Pilih booking yang sudah kedaluwarsa -> btn_expire harus aktif
    env["page"].table.tree.selection_set("2")
    env["page"]._update_action_button_states()
    assert env["page"].btn_expire.instate(["!disabled"])

    # Eksekusi expire_selected
    env["bookings"].expire_booking.return_value = BookingWithTickets(
        booking=make_dummy_booking(2, status=BookingStatus.EXPIRED), tickets=[]
    )
    env["page"].expire_selected()
    drain(env["app"], env["app"].tasks)
    env["bookings"].expire_booking.assert_called_with(2)


def test_expire_stale_bookings_batch(bookings_gui):
    env = bookings_gui
    env["bookings"].expire_stale_bookings.return_value = 5
    env["bookings"].list.return_value = []

    env["page"].expire_stale_batch()
    drain(env["app"], env["app"].tasks)
    env["bookings"].expire_stale_bookings.assert_called_with(limit=100)


# --- 3. Pengujian CreateReservationDialog & Integrasi SeatMap Nyata ---


def test_seat_map_real_integration_contract(bookings_gui):
    """Pengujian langsung interaksi komponen SeatMap nyata via .invoke() dan kontrak publik."""
    env = bookings_gui
    availability = make_dummy_availability(showtime_id=5)

    selected_records = []
    seat_map = SeatMap(
        env["app"],
        selectable=True,
        on_selection_change=selected_records.append,
    )
    seat_map.set_availability(availability)

    # 1. Kursi 101 dan 102 tersedia, 103 terisi
    assert 101 in seat_map._seat_buttons
    assert 102 in seat_map._seat_buttons
    assert 103 in seat_map._seat_buttons
    assert seat_map._seat_buttons[101].cget("state") == "normal"
    assert seat_map._seat_buttons[103].cget("state") == "disabled"

    # 2. Simulasikan klik kursi 101 menggunakan kontrak resmi Tkinter .invoke()
    seat_map._seat_buttons[101].invoke()
    assert seat_map.selected_seat_ids() == [101]
    assert seat_map.selected_labels() == ["A1"]
    assert selected_records[-1] == [101]

    # 3. Simulasikan klik kursi 102
    seat_map._seat_buttons[102].invoke()
    assert seat_map.selected_seat_ids() == [101, 102]
    assert seat_map.selected_labels() == ["A1", "A2"]

    # 4. Uji kontrak publik clear_selection()
    seat_map.clear_selection()
    assert seat_map.selected_seat_ids() == []
    assert selected_records[-1] == []

    seat_map.destroy()


def test_create_reservation_dialog_workflow(bookings_gui):
    env = bookings_gui
    now = datetime.now(UTC)
    customer = Customer(
        customer_id=1,
        username="adam_test",
        email="adam@example.com",
        phone="+6281234567890",
        is_active=True,
        created_at=now,
    )
    availability = make_dummy_availability(showtime_id=5)
    showtime = availability.showtime

    env["customers"].get.return_value = customer
    env["showtimes"].get.return_value = showtime
    env["showtimes"].get_seat_availability.return_value = availability

    created_result = BookingWithTickets(
        booking=make_dummy_booking(99, "BK-NEW-99", total_amount=Decimal("100000.00")),
        tickets=[make_dummy_ticket(1), make_dummy_ticket(2)],
    )
    env["bookings"].create_reservation.return_value = created_result

    callback_record = []
    dialog = CreateReservationDialog(env["app"], env["app"], on_created=callback_record.append)

    # 1. Input dan Cek Pelanggan
    dialog.customer_id_var.set("1")
    dialog._check_customer()
    drain(env["app"], env["app"].tasks)
    env["customers"].get.assert_called_with(1)
    assert "adam_test" in dialog.customer_status_var.get()

    # 2. Input dan Muat Jadwal & Kursi
    dialog.showtime_id_var.set("5")
    dialog._load_showtime_and_seats()
    drain(env["app"], env["app"].tasks)
    env["showtimes"].get.assert_called_with(5)
    env["showtimes"].get_seat_availability.assert_called_with(5)
    assert "Studio 1" in dialog.showtime_status_var.get()

    # 3. Klik kursi A1 (101) dan A2 (102) via button .invoke()
    dialog.seat_map._seat_buttons[101].invoke()
    dialog.seat_map._seat_buttons[102].invoke()
    assert dialog.seat_map.selected_seat_ids() == [101, 102]
    assert "Estimasi Total: Rp 100,000.00" in dialog.selection_summary_var.get()

    # 4. Proses Reservasi
    dialog.expires_in_var.set("20")
    dialog.booking_code_var.set("BK-CUSTOM-01")
    dialog._process_reservation()
    drain(env["app"], env["app"].tasks)

    env["bookings"].create_reservation.assert_called_with(
        customer_id=1,
        showtime_id=5,
        seat_ids=[101, 102],
        expires_in_minutes=20,
        booking_code="BK-CUSTOM-01",
    )
    assert len(callback_record) == 1
    assert callback_record[0].booking.booking_id == 99


def test_create_reservation_conflict_error_handling(bookings_gui):
    env = bookings_gui
    availability = make_dummy_availability(showtime_id=5)

    env["customers"].get.return_value = Customer(
        customer_id=1,
        username="adam",
        email="adam@test.com",
        phone=None,
        is_active=True,
        created_at=datetime.now(UTC),
    )
    env["showtimes"].get.return_value = availability.showtime
    env["showtimes"].get_seat_availability.return_value = availability

    # Service menolak akibat kursi bentrok (ConflictError)
    env["bookings"].create_reservation.side_effect = ConflictError("Kursi sudah terisi orang lain.")

    dialog = CreateReservationDialog(env["app"], env["app"])
    dialog.customer_id_var.set("1")
    dialog.showtime_id_var.set("5")
    dialog._load_showtime_and_seats()
    drain(env["app"], env["app"].tasks)

    dialog.seat_map._seat_buttons[101].invoke()
    dialog._process_reservation()
    drain(env["app"], env["app"].tasks)

    # Verifikasi error dialog muncul dan popup error ditangani
    assert env["errors"].called
    dialog.destroy()
