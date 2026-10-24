"""Fondasi baca data; mutasi dan aturan bisnis modul belum diimplementasikan."""

from cinema_ticketing.modules.payments.models import Payment
from cinema_ticketing.modules.payments.repository import PaymentRepository
from cinema_ticketing.shared.service import ReadService


class PaymentService(ReadService[Payment]):
    repository_type = PaymentRepository
