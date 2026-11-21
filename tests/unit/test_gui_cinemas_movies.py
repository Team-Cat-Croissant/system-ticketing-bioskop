"""Unit test GUI Bioskop/Studio/Kursi dan Film/Jadwal memakai service pengganti."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import Mock

import pytest

from cinema_ticketing.core.enums import ShowtimeStatus
from cinema_ticketing.core.exceptions import ValidationError
from cinema_ticketing.gui.pages.showtimes import parse_showtime_start
from cinema_ticketing.modules.cinemas.models import Cinema, Seat, Studio, StudioLayout
from cinema_ticketing.modules.movies.models import (
    Movie,
    SeatAvailability,
    Showtime,
    ShowtimeSeatAvailability,
)
from tests.unit.test_gui import drain


@pytest.fixture
def cinema_movie_gui(monkeypatch):
    tk = pytest.importorskip("tkinter")
    from cinema_ticketing.gui import app as app_module
    from cinema_ticketing.gui.pages import cinemas as cinemas_page
    from cinema_ticketing.gui.pages import customers as customers_page
    from cinema_ticketing.gui.pages import movies as movies_page
    from cinema_ticketing.gui.pages import showtimes as showtimes_page

    now = datetime.now(UTC)
    cinema = Cinema(
        cinema_id=1,
        name="Grand Mall Cinema",
        address="Jl. Sudirman No. 1",
        city="Jakarta",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    studio = Studio(
        studio_id=10,
        cinema_id=1,
        studio_name="Studio 1",
        studio_type="IMAX",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    seat_a1 = Seat(
        seat_id=101,
        studio_id=10,
        seat_row="A",
        seat_number=1,
        seat_class="REGULAR",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    seat_a2 = Seat(
        seat_id=102,
        studio_id=10,
        seat_row="A",
        seat_number=2,
        seat_class="VIP",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    layout = StudioLayout(studio=studio, total_capacity=2, rows={"A": [seat_a1, seat_a2]})

    movie = Movie(
        movie_id=5,
        title="Inception",
        duration_minutes=148,
        genre="Sci-Fi",
        age_rating="13+",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    showtime = Showtime(
        showtime_id=20,
        movie_id=5,
        studio_id=10,
        starts_at=now + timedelta(days=1),
        ends_at=now + timedelta(days=1, minutes=148),
        base_price=Decimal("50000"),
        status=ShowtimeStatus.SCHEDULED,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    availability = ShowtimeSeatAvailability(
        showtime=showtime,
        total_seats=2,
        available_seats=1,
        reserved_seats=1,
        seats=[
            SeatAvailability(
                seat_id=101,
                studio_id=10,
                seat_row="A",
                seat_number=1,
                seat_class="REGULAR",
                is_reserved=False,
            ),
            SeatAvailability(
                seat_id=102,
                studio_id=10,
                seat_row="A",
                seat_number=2,
                seat_class="VIP",
                is_reserved=True,
            ),
        ],
        rows={
            "A": [
                SeatAvailability(
                    seat_id=101,
                    studio_id=10,
                    seat_row="A",
                    seat_number=1,
                    seat_class="REGULAR",
                    is_reserved=False,
                ),
                SeatAvailability(
                    seat_id=102,
                    studio_id=10,
                    seat_row="A",
                    seat_number=2,
                    seat_class="VIP",
                    is_reserved=True,
                ),
            ]
        },
    )

    customer_svc = Mock()
    customer_svc.list.return_value = []
    monkeypatch.setattr(customers_page, "CustomerService", lambda _: customer_svc)
    monkeypatch.setattr(customers_page, "ProfileService", lambda _: Mock())

    cinema_svc, studio_svc, seat_svc = Mock(), Mock(), Mock()
    cinema_svc.list_active.return_value = [cinema]
    cinema_svc.list.return_value = [cinema]
    studio_svc.list_by_cinema.return_value = [studio]
    studio_svc.list.return_value = [studio]
    seat_svc.get_layout.return_value = layout

    movie_svc, showtime_svc = Mock(), Mock()
    movie_svc.list_active.return_value = [movie]
    movie_svc.list.return_value = [movie]
    showtime_svc.list_upcoming.return_value = [showtime]
    showtime_svc.list.return_value = [showtime]
    showtime_svc.get_seat_availability.return_value = availability

    monkeypatch.setattr(cinemas_page, "CinemaService", lambda _: cinema_svc)
    monkeypatch.setattr(cinemas_page, "StudioService", lambda _: studio_svc)
    monkeypatch.setattr(cinemas_page, "SeatService", lambda _: seat_svc)

    monkeypatch.setattr(movies_page, "MovieService", lambda _: movie_svc)
    monkeypatch.setattr(showtimes_page, "ShowtimeService", lambda _: showtime_svc)
    monkeypatch.setattr(showtimes_page, "MovieService", lambda _: movie_svc)
    monkeypatch.setattr(showtimes_page, "CinemaService", lambda _: cinema_svc)
    monkeypatch.setattr(showtimes_page, "StudioService", lambda _: studio_svc)

    errors = Mock()
    monkeypatch.setattr(app_module.messagebox, "showerror", errors)
    for mod in (cinemas_page, movies_page, showtimes_page):
        monkeypatch.setattr(mod.messagebox, "showinfo", Mock())
        monkeypatch.setattr(mod.messagebox, "askyesno", Mock(return_value=True))

    try:
        probe = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"Display Tk tidak tersedia: {exc}")
    probe.destroy()

    app = app_module.CinemaApp(Mock())
    app.withdraw()
    drain(app, app.tasks)
    try:
        yield app, cinema_svc, studio_svc, seat_svc, movie_svc, showtime_svc, errors
    finally:
        drain(app, app.tasks)
        app.close()


def test_parse_showtime_start_validates_format():
    parsed = parse_showtime_start("2026-12-01", "14:30")
    assert parsed.year == 2026
    assert parsed.hour == 14
    assert parsed.minute == 30
    assert parsed.utcoffset() == timedelta(hours=7)

    with pytest.raises(ValidationError):
        parse_showtime_start("01-12-2026", "14:30")


def test_seat_map_selectable_mode(cinema_movie_gui):
    from cinema_ticketing.gui.components.seat_map import SeatMap

    app, _, _, _, _, showtime_svc, _ = cinema_movie_gui
    selected_calls = []
    seat_map = SeatMap(app, selectable=True, on_selection_change=selected_calls.append)
    availability = showtime_svc.get_seat_availability.return_value
    seat_map.set_availability(availability)

    assert "Tersedia: 1" in seat_map.info_var.get()
    assert seat_map._seat_buttons[102].cget("state") == "disabled"
    assert seat_map._seat_buttons[101].cget("state") == "normal"

    seat_map._seat_buttons[101].invoke()
    assert seat_map.selected_seat_ids() == [101]
    assert seat_map.selected_labels() == ["A1"]
    seat_map.clear_selection()
    assert seat_map.selected_seat_ids() == []
    assert selected_calls[-1] == []
    seat_map.destroy()

    from cinema_ticketing.gui.pages.showtimes import ShowtimeAvailabilityDialog

    app.navigation.show("movies")
    drain(app, app.tasks)
    showtimes_page = app.navigation._pages["movies"].showtimes_page
    dialog = ShowtimeAvailabilityDialog(
        showtimes_page, "Inception", "Grand Mall — Studio 1", availability
    )
    dialog.seat_map._seat_buttons[101].invoke()
    assert "A1 (1 kursi)" in dialog.selection_var.get()
    assert "50,000" in dialog.selection_var.get()
    dialog.seat_map.clear_selection()
    assert "Klik kursi" in dialog.selection_var.get()
    dialog.destroy()


def test_cinemas_page_cascade_selection_and_editors(cinema_movie_gui):
    from cinema_ticketing.gui.pages.cinemas import (
        CinemaEditor,
        GenerateLayoutDialog,
        SeatEditor,
        StudioEditor,
    )

    app, cinema_svc, studio_svc, seat_svc, _, _, errors = cinema_movie_gui
    app.navigation.show("cinemas")
    drain(app, app.tasks)
    page = app.navigation._pages["cinemas"]

    cinema_svc.list_active.assert_called_with(city=None, limit=26, offset=0)
    page.cinema_table.tree.selection_set("1")
    page.on_cinema_selected()
    drain(app, app.tasks)
    studio_svc.list_by_cinema.assert_called_with(1, active_only=True)

    page.studio_table.tree.selection_set("10")
    page.on_studio_selected()
    drain(app, app.tasks)
    seat_svc.get_layout.assert_called_with(10)
    assert "Kapasitas aktif: 2 kursi" in page.seat_map.info_var.get()

    editor = CinemaEditor(page)
    editor.name_var.set("XXI Plaza")
    editor.address_var.set("Jl. Thamrin")
    editor.city_var.set("Jakarta")
    editor.save()
    drain(app, app.tasks)
    cinema_svc.create.assert_called_once_with("XXI Plaza", "Jl. Thamrin", "Jakarta")

    studio_editor = StudioEditor(page, page._cinema_rows[1])
    studio_editor.name_var.set("Studio 2")
    studio_editor.type_var.set("DOLBY")
    studio_editor.save()
    drain(app, app.tasks)
    studio_svc.create.assert_called_once_with(1, "Studio 2", "DOLBY")

    layout_dlg = GenerateLayoutDialog(page, studio_svc.list_by_cinema.return_value[0])
    layout_dlg.seats_per_row_var.set("abc")
    layout_dlg.save()
    assert errors.called
    layout_dlg.rows_var.set("A-B")
    layout_dlg.seats_per_row_var.set("5")
    layout_dlg.seat_class_var.set("VIP")
    layout_dlg.save()
    drain(app, app.tasks)
    seat_svc.generate_layout.assert_called_once_with(10, "A-B", 5, "VIP")

    seat_dlg = SeatEditor(page, studio_svc.list_by_cinema.return_value[0])
    seat_dlg.row_var.set("C")
    seat_dlg.number_var.set("1")
    seat_dlg.class_var.set("SWEETBOX")
    seat_dlg.save()
    drain(app, app.tasks)
    seat_svc.create_seat.assert_called_once_with(10, "C", 1, "SWEETBOX")


def test_movies_and_showtimes_pages(cinema_movie_gui):
    from cinema_ticketing.gui.pages.movies import MovieEditor
    from cinema_ticketing.gui.pages.showtimes import ShowtimeEditor

    app, _, _, _, movie_svc, showtime_svc, errors = cinema_movie_gui
    app.navigation.show("movies")
    drain(app, app.tasks)
    wrapper = app.navigation._pages["movies"]
    movies_page = wrapper.movies_page
    showtimes_page = wrapper.showtimes_page

    movie_svc.list_active.assert_called_with(genre=None, search=None, limit=26, offset=0)

    movie_editor = MovieEditor(movies_page)
    movie_editor.title_var.set("Interstellar")
    movie_editor.duration_var.set("invalid")
    movie_editor.save()
    assert errors.called
    movie_editor.duration_var.set("169")
    movie_editor.genre_var.set("Sci-Fi")
    movie_editor.rating_var.set("13+")
    movie_editor.save()
    drain(app, app.tasks)
    movie_svc.create.assert_called_once_with(
        title="Interstellar",
        duration_minutes=169,
        genre="Sci-Fi",
        age_rating="13+",
    )

    movies_page.table.tree.selection_set("5")
    movies_page.deactivate_movie()
    drain(app, app.tasks)
    movie_svc.deactivate.assert_called_once_with(5, cancel_upcoming_showtimes=True)

    wrapper.notebook.select(showtimes_page)
    app.update()
    drain(app, app.tasks)
    showtime_svc.list_upcoming.assert_called_with(movie_id=None, studio_id=None, limit=26, offset=0)

    st_editor = ShowtimeEditor(showtimes_page)
    st_editor.date_var.set("2026-12-10")
    st_editor.time_var.set("19:00")
    st_editor.price_var.set("65000")
    st_editor.save()
    drain(app, app.tasks)
    assert showtime_svc.create.call_args.kwargs["movie_id"] == 5
    assert showtime_svc.create.call_args.kwargs["studio_id"] == 10
    assert showtime_svc.create.call_args.kwargs["base_price"] == Decimal("65000")

    showtimes_page.table.tree.selection_set("20")
    showtimes_page.cancel_showtime()
    drain(app, app.tasks)
    showtime_svc.cancel.assert_called_once_with(20)

    showtimes_page.table.tree.selection_set("20")
    showtimes_page.complete_showtime()
    drain(app, app.tasks)
    showtime_svc.complete.assert_called_once_with(20)
