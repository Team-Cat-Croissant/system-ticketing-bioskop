"""Handler CLI meneruskan input ke service; aturan bisnis tetap milik service."""

from argparse import Namespace
from collections.abc import Callable
from datetime import datetime
from typing import Any, TypeAlias

from cinema_ticketing.database.connection import Database
from cinema_ticketing.modules.bookings.models import Booking, BookingWithTickets, Ticket
from cinema_ticketing.modules.bookings.service import BookingService, TicketService
from cinema_ticketing.modules.cinemas.service import CinemaService, SeatService, StudioService
from cinema_ticketing.modules.customers.models import Customer, CustomerDetail, Profile, ProfileData
from cinema_ticketing.modules.customers.service import CustomerService, ProfileService
from cinema_ticketing.modules.movies.service import MovieService, ShowtimeService
from cinema_ticketing.modules.payments.models import Payment, PaymentResult
from cinema_ticketing.modules.payments.service import PaymentService
from cinema_ticketing.modules.reports.models import (
    MovieTicketReportRow,
    OccupancyReportRow,
    PaymentSuccessReport,
    RevenueReportRow,
)
from cinema_ticketing.modules.reports.service import ReportService

CommandResult: TypeAlias = Any
CommandHandler: TypeAlias = Callable[[Namespace, Database], CommandResult]


def create_booking(args: Namespace, database: Database) -> BookingWithTickets:
    return BookingService(database).create_reservation(
        args.customer_id,
        args.showtime_id,
        args.seat_ids,
        expires_in_minutes=args.expires_in_minutes,
        booking_code=args.booking_code,
    )


def list_bookings(args: Namespace, database: Database) -> list[Booking]:
    service = BookingService(database)
    if args.customer_id is not None:
        return service.list_by_customer(args.customer_id, limit=args.limit, offset=args.offset)
    return service.list(limit=args.limit, offset=args.offset)


def get_booking(args: Namespace, database: Database) -> Booking:
    return BookingService(database).get(args.booking_id)


def get_booking_detail(args: Namespace, database: Database) -> BookingWithTickets:
    return BookingService(database).get_detail(args.booking_id)


def find_booking_by_code(args: Namespace, database: Database) -> BookingWithTickets:
    return BookingService(database).get_by_code(args.booking_code)


def cancel_booking(args: Namespace, database: Database) -> BookingWithTickets:
    return BookingService(database).cancel_reservation(args.booking_id)


def expire_booking(args: Namespace, database: Database) -> BookingWithTickets:
    return BookingService(database).expire_booking(args.booking_id)


def expire_stale_bookings(args: Namespace, database: Database) -> dict[str, int]:
    count = BookingService(database).expire_stale_bookings(limit=args.limit)
    return {"expired_count": count}


def validate_booking_payable(args: Namespace, database: Database) -> Booking:
    return BookingService(database).validate_payable(args.booking_id)


def get_ticket(args: Namespace, database: Database) -> Ticket:
    return TicketService(database).get(args.ticket_id)


def list_tickets(args: Namespace, database: Database) -> list[Ticket]:
    return TicketService(database).list(limit=args.limit, offset=args.offset)


def list_tickets_by_booking(args: Namespace, database: Database) -> list[Ticket]:
    return TicketService(database).list_by_booking(args.booking_id)


def list_tickets_by_showtime(args: Namespace, database: Database) -> list[Ticket]:
    return TicketService(database).list_by_showtime(args.showtime_id)


def _profile_data(args: Namespace) -> ProfileData:
    return ProfileData(full_name=args.full_name, description=args.description, about=args.about)


# ==================== CUSTOMER & PROFILE ====================


def create_customer(args: Namespace, database: Database) -> Customer:
    return CustomerService(database).create(args.username, args.email, args.phone)


def list_customers(args: Namespace, database: Database) -> list[Customer]:
    return CustomerService(database).list(limit=args.limit, offset=args.offset)


def get_customer(args: Namespace, database: Database) -> Customer:
    return CustomerService(database).get(args.customer_id)


def get_customer_detail(args: Namespace, database: Database) -> CustomerDetail:
    return CustomerService(database).get_detail(args.customer_id)


def find_customer_by_email(args: Namespace, database: Database) -> Customer | None:
    return CustomerService(database).find_by_email(args.email)


def search_customers(args: Namespace, database: Database) -> list[Customer]:
    active = None if args.active == "all" else args.active == "true"
    return CustomerService(database).search(
        args.query, limit=args.limit, offset=args.offset, active=active
    )


def update_customer(args: Namespace, database: Database) -> Customer:
    return CustomerService(database).update(args.customer_id, args.username, args.email, args.phone)


def delete_customer(args: Namespace, database: Database) -> Customer:
    return CustomerService(database).delete(args.customer_id)


def activate_customer(args: Namespace, database: Database) -> Customer:
    return CustomerService(database).activate(args.customer_id)


def deactivate_customer(args: Namespace, database: Database) -> Customer:
    return CustomerService(database).deactivate(args.customer_id)


def set_customer_active(args: Namespace, database: Database) -> Customer:
    return CustomerService(database).set_active(args.customer_id, args.active == "true")


def create_customer_with_profile(args: Namespace, database: Database) -> CustomerDetail:
    return CustomerService(database).create_with_profile(
        args.username, args.email, args.phone, profile=_profile_data(args)
    )


def update_customer_with_profile(args: Namespace, database: Database) -> CustomerDetail:
    return CustomerService(database).update_with_profile(
        args.customer_id, args.username, args.email, args.phone, profile=_profile_data(args)
    )


def create_profile(args: Namespace, database: Database) -> Profile:
    return ProfileService(database).create(args.customer_id, _profile_data(args))


def get_profile(args: Namespace, database: Database) -> Profile:
    return ProfileService(database).get_for_customer(args.customer_id)


def update_profile(args: Namespace, database: Database) -> Profile:
    return ProfileService(database).update(args.customer_id, _profile_data(args))


def delete_profile(args: Namespace, database: Database) -> Profile:
    return ProfileService(database).delete(args.customer_id)


# ==================== CINEMA ====================


def create_cinema(args: Namespace, database: Database) -> Any:
    return CinemaService(database).create(name=args.name, address=args.address, city=args.city)


def list_cinemas(args: Namespace, database: Database) -> Any:
    return CinemaService(database).list_active(city=args.city, limit=args.limit, offset=args.offset)


def get_cinema(args: Namespace, database: Database) -> Any:
    return CinemaService(database).get(args.cinema_id)


def update_cinema(args: Namespace, database: Database) -> Any:
    return CinemaService(database).update(
        args.cinema_id, name=args.name, address=args.address, city=args.city
    )


def deactivate_cinema(args: Namespace, database: Database) -> dict[str, Any]:
    CinemaService(database).deactivate(args.cinema_id)
    return {"cinema_id": args.cinema_id, "status": "deactivated"}


# ==================== STUDIO ====================


def create_studio(args: Namespace, database: Database) -> Any:
    return StudioService(database).create(
        cinema_id=args.cinema_id, studio_name=args.studio_name, studio_type=args.studio_type
    )


def list_studios(args: Namespace, database: Database) -> Any:
    active_only = args.active != "all"
    return StudioService(database).list_by_cinema(args.cinema_id, active_only=active_only)


def get_studio(args: Namespace, database: Database) -> Any:
    return StudioService(database).get(args.studio_id)


def update_studio(args: Namespace, database: Database) -> Any:
    return StudioService(database).update(
        args.studio_id, studio_name=args.studio_name, studio_type=args.studio_type
    )


def deactivate_studio(args: Namespace, database: Database) -> dict[str, Any]:
    StudioService(database).deactivate(args.studio_id)
    return {"studio_id": args.studio_id, "status": "deactivated"}


def get_studio_layout(args: Namespace, database: Database) -> Any:
    return SeatService(database).get_layout(args.studio_id)


# ==================== SEAT ====================


def create_seat(args: Namespace, database: Database) -> Any:
    return SeatService(database).create_seat(
        studio_id=args.studio_id,
        seat_row=args.seat_row,
        seat_number=args.seat_number,
        seat_class=args.seat_class,
    )


def generate_seats(args: Namespace, database: Database) -> Any:
    return SeatService(database).generate_layout(
        studio_id=args.studio_id,
        rows=args.rows,
        seats_per_row=args.seats_per_row,
        seat_class=args.seat_class,
    )


def list_seats(args: Namespace, database: Database) -> Any:
    active_only = args.active != "all"
    return SeatService(database).list_by_studio(args.studio_id, active_only=active_only)


def deactivate_seat(args: Namespace, database: Database) -> dict[str, Any]:
    SeatService(database).deactivate_seat(args.seat_id)
    return {"seat_id": args.seat_id, "status": "deactivated"}


# ==================== MOVIE ====================


def create_movie(args: Namespace, database: Database) -> Any:
    return MovieService(database).create(
        title=args.title,
        duration_minutes=args.duration_minutes,
        genre=args.genre,
        age_rating=args.age_rating,
    )


def list_movies(args: Namespace, database: Database) -> Any:
    return MovieService(database).list_active(
        genre=args.genre,
        search=args.search,
        limit=args.limit,
        offset=args.offset,
    )


def get_movie(args: Namespace, database: Database) -> Any:
    return MovieService(database).get(args.movie_id)


def update_movie(args: Namespace, database: Database) -> Any:
    return MovieService(database).update(
        args.movie_id,
        title=args.title,
        duration_minutes=args.duration_minutes,
        genre=args.genre,
        age_rating=args.age_rating,
    )


def deactivate_movie(args: Namespace, database: Database) -> dict[str, Any]:
    MovieService(database).deactivate(args.movie_id)
    return {"movie_id": args.movie_id, "status": "deactivated"}


# ==================== SHOWTIME ====================


def create_showtime(args: Namespace, database: Database) -> Any:
    starts_at = datetime.fromisoformat(args.starts_at)
    ends_at = datetime.fromisoformat(args.ends_at) if args.ends_at else None
    return ShowtimeService(database).create(
        movie_id=args.movie_id,
        studio_id=args.studio_id,
        starts_at=starts_at,
        base_price=args.base_price,
        ends_at=ends_at,
    )


def list_showtimes(args: Namespace, database: Database) -> Any:
    return ShowtimeService(database).list_upcoming(
        movie_id=args.movie_id,
        studio_id=args.studio_id,
        limit=args.limit,
        offset=args.offset,
    )


def get_showtime(args: Namespace, database: Database) -> Any:
    return ShowtimeService(database).get(args.showtime_id)


def cancel_showtime(args: Namespace, database: Database) -> Any:
    return ShowtimeService(database).cancel(args.showtime_id)


def complete_showtime(args: Namespace, database: Database) -> Any:
    return ShowtimeService(database).complete(args.showtime_id)


def get_showtime_availability(args: Namespace, database: Database) -> Any:
    return ShowtimeService(database).get_seat_availability(args.showtime_id)


# ==================== PAYMENT ====================


def process_payment(args: Namespace, database: Database) -> PaymentResult:
    paid_at = datetime.fromisoformat(args.paid_at) if args.paid_at else None
    return PaymentService(database).process_payment(
        args.booking_id,
        args.amount,
        args.method,
        provider_reference=args.reference,
        simulate_success=args.result == "success",
        paid_at=paid_at,
    )


def get_payment(args: Namespace, database: Database) -> Payment:
    return PaymentService(database).get(args.payment_id)


def list_payments(args: Namespace, database: Database) -> list[Payment]:
    return PaymentService(database).list(limit=args.limit, offset=args.offset)


def payment_history(args: Namespace, database: Database) -> list[Payment]:
    return PaymentService(database).list_by_booking(
        args.booking_id, limit=args.limit, offset=args.offset
    )


# ==================== REPORT ====================


def _report_range(args: Namespace) -> tuple[datetime, datetime]:
    return datetime.fromisoformat(args.start), datetime.fromisoformat(args.end)


def report_revenue(args: Namespace, database: Database) -> list[RevenueReportRow]:
    return ReportService(database).revenue_by_day(*_report_range(args))


def report_tickets(args: Namespace, database: Database) -> list[MovieTicketReportRow]:
    return ReportService(database).tickets_per_movie(*_report_range(args))


def report_occupancy(args: Namespace, database: Database) -> list[OccupancyReportRow]:
    return ReportService(database).occupancy_by_showtime(*_report_range(args))


def report_payment_success(args: Namespace, database: Database) -> PaymentSuccessReport:
    return ReportService(database).payment_success_ratio(*_report_range(args))
