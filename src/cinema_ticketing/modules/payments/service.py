"""Layanan payment: simulasi percobaan, validasi nominal, retry, dan transaksi atomik."""

from datetime import UTC, datetime
from decimal import Decimal

from psycopg.errors import CheckViolation, ForeignKeyViolation, UniqueViolation

from cinema_ticketing.core.enums import BookingStatus, PaymentStatus
from cinema_ticketing.core.exceptions import ConflictError, NotFoundError, ValidationError
from cinema_ticketing.modules.bookings.repository import BookingRepository
from cinema_ticketing.modules.bookings.service import BookingService
from cinema_ticketing.modules.payments.models import Payment, PaymentResult
from cinema_ticketing.modules.payments.repository import PaymentRepository
from cinema_ticketing.modules.payments.validators import (
    generate_payment_reference,
    validate_payment_amount,
    validate_payment_method,
    validate_payment_reference,
)
from cinema_ticketing.shared.limits import DEFAULT_PAGE_SIZE
from cinema_ticketing.shared.service import ReadService
from cinema_ticketing.shared.validators import validate_pagination


class PaymentService(ReadService[Payment]):
    """Pemilik transaksi payment → booking → ticket."""

    repository_type = PaymentRepository

    def process_payment(
        self,
        booking_id: int,
        amount: Decimal | int | str,
        payment_method: str,
        *,
        provider_reference: str | None = None,
        simulate_success: bool = True,
        paid_at: datetime | None = None,
    ) -> PaymentResult:
        """Mencatat satu percobaan pembayaran dan mengubah status secara atomik.

        Percobaan sukses menulis payment ``SUCCESS`` serta mengubah booking menjadi
        ``PAID`` dan tiket menjadi ``ISSUED`` dalam satu transaksi yang sama. Percobaan
        gagal hanya mencatat payment ``FAILED`` dan membiarkan booking tetap ``PENDING``
        agar dapat di-retry.

        Exception apa pun — termasuk kegagalan saat memperbarui booking/tiket —
        membatalkan seluruh perubahan (ACID rollback).
        """
        valid_amount = validate_payment_amount(amount)
        valid_method = validate_payment_method(payment_method)
        reference = (
            validate_payment_reference(provider_reference)
            if provider_reference is not None
            else generate_payment_reference()
        )
        effective_time = paid_at or datetime.now(UTC)
        status = PaymentStatus.SUCCESS if simulate_success else PaymentStatus.FAILED

        try:
            with self._database.transaction() as connection:
                booking_repo = BookingRepository(connection)
                payment_repo = self.repository_type(connection)

                booking = booking_repo.get(booking_id)
                if booking is None:
                    raise NotFoundError(f"Booking dengan ID {booking_id} tidak ditemukan.")

                if payment_repo.get_success_by_booking(booking_id) is not None:
                    raise ConflictError(
                        "Booking sudah memiliki pembayaran SUCCESS; pembayaran ulang ditolak."
                    )
                if booking.status != BookingStatus.PENDING:
                    raise ConflictError(
                        f"Booking berstatus {booking.status.value}, tidak dapat dibayar."
                    )
                if booking.expires_at <= effective_time:
                    raise ConflictError(
                        "Masa reservasi booking telah kadaluarsa, pembayaran ditolak."
                    )
                if valid_amount != booking.total_amount:
                    raise ValidationError(
                        "Nominal pembayaran harus sama dengan total booking "
                        f"({booking.total_amount})."
                    )

                # Percobaan dicatat lebih dahulu; bila mark_paid gagal, INSERT ini ikut
                # di-ROLLBACK sehingga tidak ada payment setengah jadi.
                payment = payment_repo.create(
                    booking_id=booking_id,
                    provider_reference=reference,
                    payment_method=valid_method,
                    amount=valid_amount,
                    status=status,
                    paid_at=effective_time if status == PaymentStatus.SUCCESS else None,
                )

                if status != PaymentStatus.SUCCESS:
                    return PaymentResult(payment=payment, booking=booking, tickets=[])

                paid = BookingService.mark_paid(connection, booking_id, paid_at=effective_time)
                return PaymentResult(
                    payment=payment,
                    booking=paid.booking,
                    tickets=paid.tickets,
                )

        except UniqueViolation as exc:
            constraint = getattr(exc.diag, "constraint_name", "")
            if constraint == "uq_payments_success_booking":
                raise ConflictError(
                    "Booking sudah memiliki pembayaran SUCCESS; pembayaran ulang ditolak."
                ) from exc
            if constraint == "uq_payments_reference":
                raise ConflictError(
                    f"Referensi pembayaran '{reference}' sudah pernah digunakan."
                ) from exc
            raise ConflictError("Operasi pembayaran melanggar batasan keunikan data.") from exc
        except CheckViolation as exc:
            message = getattr(exc.diag, "message_primary", "") or str(exc)
            raise ConflictError(f"Pelanggaran batasan data pembayaran: {message}") from exc
        except ForeignKeyViolation as exc:
            raise NotFoundError("Booking yang dirujuk pembayaran tidak ditemukan.") from exc

    def list_by_booking(
        self,
        booking_id: int,
        *,
        limit: int = DEFAULT_PAGE_SIZE,
        offset: int = 0,
    ) -> list[Payment]:
        """Riwayat percobaan pembayaran sebuah booking, terbaru lebih dahulu."""
        validate_pagination(limit, offset)
        with self._database.transaction() as connection:
            if BookingRepository(connection).get(booking_id) is None:
                raise NotFoundError(f"Booking dengan ID {booking_id} tidak ditemukan.")
            return self.repository_type(connection).list_by_booking(
                booking_id, limit=limit, offset=offset
            )
