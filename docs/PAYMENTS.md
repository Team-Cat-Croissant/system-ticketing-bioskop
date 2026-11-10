# Payment & Reporting

Dokumen ini menjelaskan implementasi domain **Payment & Reporting** (Dimas): API Python,
aturan bisnis, transaksi ACID, laporan agregasi, CLI, dan bukti pengujian. Backlog dan
ownership ada di [TEAM_TASKS.md](TEAM_TASKS.md); kontrak booking ada di
[BOOKINGS.md](BOOKINGS.md).

## Batas domain

| Bagian | Isi |
|---|---|
| `modules/payments/models.py` | `Payment`, `PaymentResult` |
| `modules/payments/repository.py` | INSERT payment, baca per ID, riwayat per booking, payment sukses |
| `modules/payments/service.py` | Simulasi sukses/gagal, validasi nominal/status, transaksi atomik |
| `modules/payments/validators.py` | Nominal, metode, dan referensi provider |
| `modules/reports/models.py` | Baris hasil agregasi laporan |
| `modules/reports/repository.py` | SQL JOIN, subquery, dan agregasi |
| `modules/reports/service.py` | Validasi rentang waktu dan orchestration laporan |
| `modules/reports/validators.py` | Rentang waktu wajib timezone-aware dan berurutan |
| `migrations/0005_payment_amount_guard.sql` | Trigger nominal payment = total booking |
| `migrations/0006_payment_guard_update_lock.sql` | Kunci booking `FOR UPDATE` agar payment bersamaan tidak deadlock |
| `sql/reports.sql` | Referensi keempat query laporan |

Modul reports tidak memiliki tabel sendiri; laporan membaca tabel transaksi yang sudah ada.

## Siklus payment

Status payment: `PENDING`, `SUCCESS`, `FAILED`. Simulasi hanya menulis `SUCCESS` atau
`FAILED`; `PENDING` disediakan untuk integrasi provider eksternal di masa depan.

| Aksi | Payment | Booking | Ticket |
|---|---|---|---|
| Simulasi sukses | `SUCCESS`, `paid_at` terisi | `PENDING` → `PAID` | `RESERVED` → `ISSUED`, `issued_at` terisi |
| Simulasi gagal | `FAILED`, `paid_at` NULL | tetap `PENDING` | tetap `RESERVED` |
| Retry setelah gagal | percobaan baru | tetap `PENDING` sampai sukses | tetap `RESERVED` |
| Sukses kedua | ditolak | tetap `PAID` | tetap `ISSUED` |

Satu booking hanya boleh memiliki satu payment `SUCCESS`. Aturan ini dijaga partial unique
index `uq_payments_success_booking` dan pre-check service. Beberapa payment `FAILED`
diperbolehkan sebagai riwayat retry.

## API Python

```python
from decimal import Decimal

from cinema_ticketing.core.config import Settings
from cinema_ticketing.database.connection import Database
from cinema_ticketing.modules.payments.service import PaymentService

database = Database(Settings.from_env())
service = PaymentService(database)

# Percobaan sukses: payment SUCCESS + booking PAID + tiket ISSUED dalam satu transaksi.
result = service.process_payment(
    booking_id=1,
    amount=Decimal("100000.00"),
    payment_method="CARD",
    provider_reference="REF-DEMO-1",  # opsional; otomatis jika None
    simulate_success=True,
)
print(result.payment.status)  # PaymentStatus.SUCCESS
print(result.booking.status)  # BookingStatus.PAID
print(result.tickets)  # tiket ISSUED

# Percobaan gagal: booking tetap PENDING dan dapat di-retry.
failed = service.process_payment(1, "100000", "EWALLET", simulate_success=False)

history = service.list_by_booking(1, limit=20, offset=0)
payment = service.get(history[0].payment_id)
all_payments = service.list(limit=100, offset=0)
```

### Aturan validasi

- Nominal wajib positif, maksimal dua desimal, dan tidak melebihi `NUMERIC(12,2)`.
- Nominal harus **sama persis** dengan `bookings.total_amount`.
- Metode pembayaran wajib 1–24 karakter; disimpan uppercase.
- Referensi provider maksimal 100 karakter, tanpa spasi, dan unik. Jika kosong, service
  membuat referensi `PAY-<waktu>-<acak>`.
- Booking harus ada, berstatus `PENDING`, dan belum melewati `expires_at`.
- Booking yang sudah `PAID`, `CANCELLED`, `EXPIRED`, atau sudah memiliki payment `SUCCESS`
  ditolak dengan `ConflictError`.
- `ValidationError` dipakai untuk input nominal/metode/referensi yang tidak valid;
  `NotFoundError` untuk booking yang tidak ditemukan.

### Rollback dan ACID

Service membuka **satu** `Database.transaction()`. Payment dicatat lebih dahulu, lalu
`BookingService.mark_paid(connection, ...)` mengubah booking dan tiket pada koneksi yang
sama. Jika salah satu langkah gagal, seluruh INSERT/UPDATE di-ROLLBACK sehingga tidak ada
payment setengah jadi. Trigger migration 0005 (dikunci ulang pada migration 0006) juga
menolak nominal yang tidak sama dengan total booking walaupun INSERT dilakukan langsung
ke tabel `payments`, serta menyerialkan dua percobaan pembayaran pada booking yang sama.

## Laporan

`ReportService` menyediakan empat laporan dengan parameter `start` dan `end`
(timezone-aware, `start < end`; `end` eksklusif):

```python
from datetime import UTC, datetime, timedelta

from cinema_ticketing.modules.reports.service import ReportService

now = datetime.now(UTC)
service = ReportService(database)
revenue = service.revenue_by_day(now - timedelta(days=30), now + timedelta(days=1))
tickets = service.tickets_per_movie(now - timedelta(days=30), now + timedelta(days=1))
occupancy = service.occupancy_by_showtime(now - timedelta(days=1), now + timedelta(days=30))
ratio = service.payment_success_ratio(now - timedelta(days=30), now + timedelta(days=1))
```

| Laporan | Sumber dan agregasi | Catatan |
|---|---|---|
| `revenue_by_day` | `payments SUCCESS`, `SUM(amount)` per hari UTC | Hanya payment dengan `paid_at` di rentang |
| `tickets_per_movie` | `movies LEFT JOIN showtimes LEFT JOIN tickets` | Film tanpa penjualan tetap muncul dengan 0 |
| `occupancy_by_showtime` | subquery kursi aktif + subquery tiket `ISSUED` | Rasio dibulatkan 4 desimal dan dibatasi maksimal 1 |
| `payment_success_ratio` | `COUNT(*) FILTER` atas seluruh percobaan | Berdasarkan `payments.created_at` di rentang |

Query lengkap ada di [sql/reports.sql](../sql/reports.sql). Laporan hanya membaca data dan
tidak mengubah histori transaksi.

## CLI

```bash
python -m cinema_ticketing payment process \
  --booking-id 1 --amount 100000 --method CARD --result success
python -m cinema_ticketing payment process \
  --booking-id 1 --amount 100000 --method CARD --result failed --reference REF-DEMO-1
python -m cinema_ticketing payment history --booking-id 1
python -m cinema_ticketing payment get --payment-id 1
python -m cinema_ticketing payment list --limit 20

python -m cinema_ticketing report revenue \
  --from 2026-11-01T00:00:00+07:00 --to 2026-12-01T00:00:00+07:00
python -m cinema_ticketing report tickets \
  --from 2026-11-01T00:00:00+07:00 --to 2026-12-01T00:00:00+07:00
python -m cinema_ticketing report occupancy \
  --from 2026-11-01T00:00:00+07:00 --to 2026-12-01T00:00:00+07:00
python -m cinema_ticketing report payment-success \
  --from 2026-11-01T00:00:00+07:00 --to 2026-12-01T00:00:00+07:00
```

Hasil CLI berupa JSON. `--result` default `success`; `--paid-at` opsional untuk menguji
waktu pembayaran tertentu. Rentang laporan wajib menyertakan timezone; `report` menolak
rentang kosong atau terbalik.

## Demo end-to-end

```bash
python -m scripts.demo_payment_report
```

Demo membuat customer, cinema/studio/kursi, film/jadwal, dua reservasi, payment sukses,
payment gagal, retry, lalu menampilkan keempat laporan. Seluruh perubahan dijalankan pada
satu koneksi dan selalu di-rollback, sehingga database tidak menyimpan data demo.

## Integrasi lintas domain

- **Adam → Dimas:** `BookingService.mark_paid(connection, booking_id, paid_at=...)` adalah
  kontrak yang dipakai PaymentService. Kontrak ini idempoten untuk booking yang sudah
  `PAID` dan menolak booking `EXPIRED`/`CANCELLED`.
- **Dimas → Adam:** PaymentService hanya memanggil helper dengan koneksi transaksi yang
  sama; tidak memanggil service yang membuka koneksi baru dan tidak menulis SQL booking
  di dalam service payment.
- **Falih → Dimas:** laporan membaca `showtimes`, `studios`, `cinemas`, dan `seats` tanpa
  mengubah data domain tersebut.

## Pengujian

- `tests/unit/test_payments.py`: model, normalisasi status, nominal, metode, referensi.
- `tests/unit/test_reports.py`: model laporan dan validasi rentang waktu.
- `tests/integration/test_payments.py`: sukses, gagal, retry, nominal tidak cocok, booking
  expired/cancelled, payment ganda, referensi duplikat, rollback saat update booking/tiket
  gagal, trigger nominal melalui INSERT langsung, dua payment `SUCCESS` bersamaan,
  pagination, dan not-found.
- `tests/integration/test_reports.py`: agregasi pendapatan, tiket per film, okupansi,
  rasio payment, filter rentang, dan validasi rentang.
- `tests/integration/test_cli.py`: alur CLI payment/report end-to-end.
- `tests/integration/test_migrations.py`: migration 0005–0006 repeatable dan termasuk
  dalam adopsi skema lama.
- `scripts/demo_payment_report.py`: demo booking → payment → report dalam satu transaksi
  yang di-rollback.

Validasi terakhir: **467 tes lulus** dengan PostgreSQL test database terpisah, termasuk tes
dataset dummy yang memeriksa payment dan keempat laporan; `ruff check .` dan
`ruff format --check .` lolos.
