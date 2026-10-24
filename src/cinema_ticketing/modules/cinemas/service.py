"""Fondasi baca data; mutasi dan aturan bisnis modul belum diimplementasikan."""

from cinema_ticketing.modules.cinemas.models import Cinema, Seat, Studio
from cinema_ticketing.modules.cinemas.repository import (
    CinemaRepository,
    SeatRepository,
    StudioRepository,
)
from cinema_ticketing.shared.service import ReadService


class CinemaService(ReadService[Cinema]):
    repository_type = CinemaRepository


class StudioService(ReadService[Studio]):
    repository_type = StudioRepository


class SeatService(ReadService[Seat]):
    repository_type = SeatRepository
