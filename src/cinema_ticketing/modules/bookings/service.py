"""Fondasi baca data; mutasi dan aturan bisnis modul belum diimplementasikan."""

from cinema_ticketing.modules.bookings.models import Booking, Ticket
from cinema_ticketing.modules.bookings.repository import BookingRepository, TicketRepository
from cinema_ticketing.shared.service import ReadService


class BookingService(ReadService[Booking]):
    repository_type = BookingRepository


class TicketService(ReadService[Ticket]):
    repository_type = TicketRepository
