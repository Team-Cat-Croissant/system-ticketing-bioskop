"""Unit test GUI Booking & Tiket: riwayat, filter deterministik, detail, aksi, dan reservasi."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import Mock, call

import pytest

from cinema_ticketing.core.access import StaffRole
from cinema_ticketing.core.enums import BookingStatus, ShowtimeStatus, TicketStatus
from cinema_ticketing.core.exceptions import ConflictError, NotFoundError
from cinema_ticketing.gui import format_wib
from cinema_ticketing.modules.bookings.models import Booking, BookingWithTickets, Ticket
from cinema_ticketing.modules.cinemas.models import Studio
from cinema_ticketing.modules.customers.models import Customer
from cinema_ticketing.modules.movies.models import (
    Movie,
    SeatAvailability,
    Showtime,
    ShowtimeSeatAvailability,
)
from tests.unit.gui_support import drain


def make_dummy_movie(movie_id: int = 1, title: str = "Interstellar") -> Movie:
    now = datetime.now(UTC)
    return Movie(
        movie_id=movie_id,
        title=title,
        duration_minutes=169,
        genre="Sci-Fi",
        age_rating="PG-13",
        is_active=True,
        created_at=now,
        updated_at=now,
    )


def make_dummy_studio(studio_id: int = 1, studio_name: str = "Studio 1") -> Studio:
    now = datetime.now(UTC)
    return Studio(
        studio_id=studio_id,
        cinema_id=1,
        studio_name=studio_name,
        studio_type="REGULAR",
        is_active=True,
        created_at=now,
        updated_at=now,
    )


def make_dummy_booking(
    booking_id: int = 1,
    booking_code: str = "BK-20261123-0001",
    customer_id: int | None = 10,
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
    pytest.importorskip("tkinter")
    from cinema_ticketing.gui.pages.bookings import is_booking_expired

    now_utc = datetime.now(UTC)
    # 1. Aware datetime di masa depan
    future_aware = now_utc + timedelta(minutes=10)
    assert not is_booking_expired(future_aware, now_utc)

    # 2. Aware datetime di masa lalu
    past_aware = now_utc - timedelta(minutes=10)
    assert is_booking_expired(past_aware, now_utc)

    # 3. Naive datetime di masa depan
    future_naive = future_aware.replace(tzinfo=None)
    assert not is_booking_expired(future_naive, now_utc)

    # 4. Naive datetime di masa lalu
    past_naive = past_aware.replace(tzinfo=None)
    assert is_booking_expired(past_naive, now_utc)


def test_format_wib_handles_none_and_timezones():
    assert format_wib(None) == "—"

    # Datetime UTC tepat 10:00 UTC -> 17:00 WIB
    dt_utc = datetime(2026, 11, 23, 10, 0, 0, tzinfo=UTC)
    formatted = format_wib(dt_utc)
    assert "23-11-2026 17:00 WIB" == formatted

    # Datetime naive
    dt_naive = datetime(2026, 11, 23, 10, 0, 0)
    assert "23-11-2026 17:00 WIB" == format_wib(dt_naive)


# --- 2. Pengujian Halaman BookingsPage ---


@pytest.fixture
def bookings_gui(monkeypatch, desktop, request):
    from cinema_ticketing.gui import app as app_module
    from cinema_ticketing.gui.pages import bookings as bookings_page

    booking_service = Mock()
    booking_service.list.return_value = []
    customer_service = Mock()
    showtime_service = Mock()
    movie_service = Mock()
    movie_service.list_active.return_value = []
    studio_service = Mock()
    studio_service.list.return_value = []
    cinema_service = Mock()
    cinema_service.list_active.return_value = []
    cinema_service.list_filtered.return_value = []

    monkeypatch.setattr(bookings_page, "BookingService", lambda _: booking_service)
    monkeypatch.setattr(bookings_page, "CustomerService", lambda _: customer_service)
    monkeypatch.setattr(bookings_page, "ShowtimeService", lambda _: showtime_service)
    monkeypatch.setattr(bookings_page, "MovieService", lambda _: movie_service)
    monkeypatch.setattr(bookings_page, "StudioService", lambda _: studio_service)
    monkeypatch.setattr(bookings_page, "CinemaService", lambda _: cinema_service)
    monkeypatch.setattr(
        "cinema_ticketing.gui.pages.cinemas.CinemaService", lambda _: cinema_service
    )

    errors = Mock()
    monkeypatch.setattr(app_module.messagebox, "showerror", errors)
    role = getattr(request, "param", StaffRole.CASHIER)
    app = desktop(role)
    if role == StaffRole.OPERATIONS_ADMIN:
        app.navigation.show("history")
        drain(app, app.tasks)
    page_key = "history" if role == StaffRole.OPERATIONS_ADMIN else "bookings"
    return {
        "app": app,
        "page": app.navigation._pages[page_key],
        "bookings": booking_service,
        "customers": customer_service,
        "showtimes": showtime_service,
        "movies": movie_service,
        "studios": studio_service,
        "errors": errors,
    }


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
    env["bookings"].list.reset_mock()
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
    assert env["bookings"].list.call_args_list == [
        call(limit=26, offset=25),
        call(limit=26, offset=0),
    ]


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
    env["page"].filter_type.set("ID Pelanggan")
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

    env["page"].filter_type.set("ID Pelanggan")
    env["page"].query_var.set("88")
    env["page"].reset_search()
    drain(env["app"], env["app"].tasks)

    assert env["page"].filter_type.get() == "Semua"
    assert env["page"].query_var.get() == ""
    assert env["page"].offset == 0


def test_booking_detail_dialog_shows_tickets(bookings_gui):
    from cinema_ticketing.gui.pages.bookings import BookingDetailDialog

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
    dialog = next(
        child for child in env["page"].winfo_children() if isinstance(child, BookingDetailDialog)
    )
    assert dialog.table.tree.get_children() == ("10", "11")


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


@pytest.mark.parametrize("bookings_gui", [StaffRole.OPERATIONS_ADMIN], indirect=True)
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


@pytest.mark.parametrize("bookings_gui", [StaffRole.OPERATIONS_ADMIN], indirect=True)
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
    from cinema_ticketing.gui.components.seat_map import SeatMap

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


def _open_reservation(env, *, showtime_available=True):
    from cinema_ticketing.gui.pages.bookings import CreateReservationDialog

    availability = make_dummy_availability(showtime_id=5)
    env["movies"].list_active.return_value = [make_dummy_movie()]
    env["studios"].list.return_value = [make_dummy_studio()]
    env["showtimes"].list_upcoming.return_value = (
        [availability.showtime] if showtime_available else []
    )
    env["showtimes"].get_seat_availability.return_value = availability
    callback = Mock()
    app = env["app"]
    dialog = CreateReservationDialog(app, app, on_created=callback)
    drain(app, app.tasks)
    (movie_label,) = dialog.combo_movie["values"]
    assert movie_label == "Interstellar (#1)"
    assert str(dialog.combo_showtime.cget("state")) == "disabled"
    dialog.movie_var.set(movie_label)
    dialog._on_movie_selected()
    drain(app, app.tasks)
    return dialog, callback


def _select_two_seats(dialog):
    dialog.showtime_var.set(dialog.combo_showtime["values"][0])
    dialog._on_showtime_selected()
    drain(dialog.app, dialog.app.tasks)
    dialog.seat_map._seat_buttons[101].invoke()
    dialog.seat_map._seat_buttons[102].invoke()


@pytest.mark.parametrize(
    ("registered", "pay_now"),
    [(False, False), (False, True), (True, False), (True, True)],
)
def test_create_reservation_dialog_workflow(bookings_gui, registered, pay_now):
    env = bookings_gui
    dialog, callback = _open_reservation(env)
    env["showtimes"].list_upcoming.assert_called_once_with(movie_id=1, limit=500, offset=0)
    assert str(dialog.combo_showtime.cget("state")) == "readonly"
    assert len(dialog.combo_showtime["values"]) == 1
    _select_two_seats(dialog)
    env["showtimes"].get_seat_availability.assert_called_once_with(5)
    assert dialog.seat_map.selected_seat_ids() == [101, 102]
    assert "Kursi A1, A2 • Total Rp 100,000.00" in dialog.selection_summary_var.get()

    if registered:
        customer = Customer(
            customer_id=1,
            username="adam_test",
            email="adam@example.com",
            phone=None,
            created_at=datetime.now(UTC),
        )
        env["customers"].find_by_email.return_value = customer
        dialog.registered.set(True)
        dialog._toggle_customer()
        dialog.email_var.set(" adam@example.com ")

    created = BookingWithTickets(
        booking=make_dummy_booking(99, customer_id=1 if registered else None),
        tickets=[make_dummy_ticket(1, booking_id=99), make_dummy_ticket(2, booking_id=99)],
    )
    env["bookings"].create_reservation.return_value = created
    button = dialog.pay_button if pay_now else dialog.save_button
    button.invoke()
    drain(dialog.app, dialog.app.tasks)

    if registered:
        env["customers"].find_by_email.assert_called_once_with("adam@example.com")
    else:
        env["customers"].find_by_email.assert_not_called()
    env["bookings"].create_reservation.assert_called_once_with(
        customer_id=1 if registered else None,
        showtime_id=5,
        seat_ids=[101, 102],
        expected_total=Decimal("100000.00"),
    )
    callback.assert_called_once_with(created, pay_now)
    assert not dialog.winfo_exists()


def test_create_reservation_conflict_preserves_form(bookings_gui):
    env = bookings_gui
    dialog, callback = _open_reservation(env)
    _select_two_seats(dialog)
    env["bookings"].create_reservation.side_effect = ConflictError("Kursi sudah terisi.")
    dialog.save_button.invoke()
    drain(dialog.app, dialog.app.tasks)

    assert env["errors"].call_args.args[1] == "Kursi sudah terisi."
    assert dialog.winfo_exists()
    assert dialog.seat_map.selected_seat_ids() == [101, 102]
    assert dialog.reload_button.instate(["!disabled"])
    callback.assert_not_called()


def test_registered_customer_without_matching_email_cannot_reserve(bookings_gui):
    env = bookings_gui
    dialog, callback = _open_reservation(env)
    _select_two_seats(dialog)
    dialog.registered.set(True)
    dialog._toggle_customer()
    assert dialog.email_entry.winfo_manager() == "pack"
    dialog.save_button.invoke()
    env["customers"].find_by_email.assert_not_called()

    env["customers"].find_by_email.return_value = None
    dialog.email_var.set("unknown@example.com")
    dialog.save_button.invoke()
    drain(dialog.app, dialog.app.tasks)

    env["customers"].find_by_email.assert_called_once_with("unknown@example.com")
    env["bookings"].create_reservation.assert_not_called()
    callback.assert_not_called()
    assert "Pelanggan tidak ditemukan" in env["errors"].call_args.args[1]


def test_movie_without_upcoming_showtimes_disables_reservation(bookings_gui):
    dialog, _ = _open_reservation(bookings_gui, showtime_available=False)
    assert str(dialog.combo_showtime.cget("state")) == "disabled"
    assert "Tidak ada jadwal" in dialog.showtime_status_var.get()
    assert dialog.save_button.instate(["disabled"])
    assert dialog.pay_button.instate(["disabled"])
