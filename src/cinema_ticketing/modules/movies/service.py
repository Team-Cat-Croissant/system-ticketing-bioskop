"""Fondasi baca data; mutasi dan aturan bisnis modul belum diimplementasikan."""

from cinema_ticketing.modules.movies.models import Movie, Showtime
from cinema_ticketing.modules.movies.repository import MovieRepository, ShowtimeRepository
from cinema_ticketing.shared.service import ReadService


class MovieService(ReadService[Movie]):
    repository_type = MovieRepository


class ShowtimeService(ReadService[Showtime]):
    repository_type = ShowtimeRepository
