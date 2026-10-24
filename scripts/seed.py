"""Seed minimal dan idempotent; jalankan setelah alembic upgrade head."""

from sqlalchemy import select

from cinema_ticketing.core.config import Settings
from cinema_ticketing.database.models import Cinema, Customer, Movie, Seat, Studio
from cinema_ticketing.database.session import Database


def main() -> None:
    database = Database(Settings.from_env())
    try:
        with database.transaction() as session:
            if session.scalar(select(Customer).where(Customer.email == "demo@example.com")) is None:
                session.add(Customer(name="Pelanggan Demo", email="demo@example.com"))
            cinema = session.scalar(select(Cinema).where(Cinema.name == "Cinema Demo"))
            if cinema is None:
                cinema = Cinema(name="Cinema Demo", address="Jl. Kampus No. 1")
                session.add(cinema)
                session.flush()
            studio = session.scalar(
                select(Studio).where(Studio.cinema_id == cinema.id, Studio.name == "Studio 1")
            )
            if studio is None:
                studio = Studio(cinema_id=cinema.id, name="Studio 1")
                session.add(studio)
                session.flush()
            existing = set(
                session.execute(
                    select(Seat.seat_row, Seat.seat_number).where(Seat.studio_id == studio.id)
                ).all()
            )
            for row in "ABC":
                for number in range(1, 6):
                    if (row, number) not in existing:
                        session.add(Seat(studio_id=studio.id, seat_row=row, seat_number=number))
            if session.scalar(select(Movie).where(Movie.title == "Film Demo")) is None:
                session.add(Movie(title="Film Demo", duration_minutes=120))
        print("Seed selesai: pelanggan demo, satu cinema/studio, 15 kursi, dan satu film.")
    finally:
        database.close()


if __name__ == "__main__":
    main()
