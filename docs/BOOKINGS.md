# Domain Booking & Ticket Transaction

Dokumentasi teknis untuk domain pemesanan tiket bioskop (`modules/bookings/`), dikembangkan oleh **Adam** pada branch `feature/booking-ticket`.

---

## 1. Arsitektur & Prinsip Desain

Domain ini mengikuti pola **Modular Service–Repository** dengan fokus pada:
- **Clean Code & Simplicity**: Menggunakan SQL parameterized (`%s`) eksplisit tanpa ORM atau stored procedure yang rumit.
- **Prinsip OOP**:
  - *Encapsulation*: `BookingService` mengenkapsulasi seluruh alur validasi, perhitungan harga snapshot, dan batas transaksi ACID.
  - *Abstraction*: `BookingRepository` dan `TicketRepository` mengimplementasikan antarmuka repositori abstrak (`SQLRepository[T]`).
  - *Inheritance*: Model mewarisi `Record`, repositori mewarisi `SQLRepository`, dan service mewarisi `ReadService`.
  - *Polymorphism*: Repository dapat dipertukarkan melalui property `repository_type` pada class service.

---

## 2. Model & Agregat Data

- **`Booking`**: Entitas utama transaksi pemesanan (kode unik, ID pelanggan, total nominal, batas kedaluwarsa, status).
- **`Ticket`**: Entitas tiket per kursi per jadwal (snapshot harga saat pemesanan, status, waktu pencetakan tiket).
- **`BookingWithTickets`**: Composite Value Object yang menggabungkan record booking beserta seluruh tiket yang dimilikinya.

---

## 3. Siklus Hidup Status (State Transitions)

### Status Booking
| Status | Penjelasan | Transisi Valid |
|---|---|---|
| `PENDING` | Reservasi dibuat, menunggu pembayaran sebelum `expires_at` | → `PAID`, `CANCELLED`, `EXPIRED` |
| `PAID` | Pembayaran berhasil dikonfirmasi | Status final (tidak dapat dibatalkan melalui cancel reservasi) |
| `CANCELLED` | Dibatalkan oleh pelanggan sebelum pembayaran | Status final, kursi otomatis bebas |
| `EXPIRED` | Melewati batas waktu `expires_at` tanpa pembayaran | Status final, kursi otomatis bebas |

### Status Tiket
| Status | Penjelasan | Pengaruh ke Ketersediaan Kursi |
|---|---|---|
| `RESERVED` | Kursi sedang di-hold untuk booking `PENDING` | **Terkunci** (dilindungi partial unique index `uq_tickets_active_showtime_seat`) |
| `ISSUED` | Tiket resmi diterbitkan setelah booking `PAID` | **Terkunci** permanen untuk jadwal tersebut |
| `CANCELLED` | Tiket dibatalkan | **Bebas** (dapat dipesan kembali) |
| `EXPIRED` | Tiket kadaluarsa | **Bebas** (dapat dipesan kembali) |

---

## 4. Jaminan Transaksi ACID

1. **Atomicity**:
   - Pembuatan booking dan seluruh tiketnya berjalan dalam satu blok `with Database.transaction() as connection:`.
   - Jika salah satu kursi gagal (misal: duplikat, tidak aktif, atau beda studio), seluruh operasi di-ROLLBACK secara otomatis.
2. **Consistency**:
   - Database trigger `validate_ticket_studio` memastikan seluruh kursi tiket berasal dari studio yang sama dengan jadwal tayang.
   - Partial unique index `uq_tickets_active_showtime_seat` memastikan satu kursi hanya memiliki maksimal satu tiket aktif (`RESERVED` atau `ISSUED`).
3. **Isolation**:
   - PostgreSQL menangani transaksi dengan level isolasi Read Committed.
   - Konflik pemesanan ganda simultan (*race condition*) secara otomatis memicu `UniqueViolation`, yang diterjemahkan service menjadi `ConflictError`.
4. **Durability**:
   - Perubahan data disimpan permanen pada disk PostgreSQL setelah `COMMIT`.

---

## 5. Kontrak Integrasi Lintas Domain

### A. Pelanggan (Yusep)
- `BookingService` membaca status pelanggan melalui `customers` table. Pelanggan yang nonaktif (`is_active = false`) akan ditolak saat mencoba reservasi.

### B. Bioskop, Jadwal & Kursi (Falih)
- `BookingService` memeriksa bahwa jadwal penayangan berstatus `SCHEDULED` dan waktu tayang belum lewat.
- Kursi fisik divalidasi harus aktif dan berada di studio yang sesuai dengan jadwal penayangan.
- Snapshot harga tiket disimpan pada kolom `tickets.ticket_price` menggunakan `showtimes.base_price`.

### C. Pembayaran (Dimas)
Ketika pembayaran berhasil, modul Payment memanggil helper classmethod:

```python
with database.transaction() as connection:
    # 1. Catat payment SUCCESS di domain Dimas...
    
    # 2. Perbarui booking & tiket menggunakan koneksi transaksi yang SAMA:
    paid_booking = BookingService.mark_paid(connection, booking_id, paid_at=now)
```

Helper ini memperbarui `bookings.status = 'PAID'` dan seluruh `tickets.status = 'ISSUED'` serta mengisi `tickets.issued_at = paid_at` secara atomik tanpa membuka koneksi baru.

---

## 6. Contoh Penggunaan Service Python

```python
from datetime import UTC, datetime
from decimal import Decimal
from cinema_ticketing.core.config import Settings
from cinema_ticketing.database.connection import Database
from cinema_ticketing.modules.bookings.service import BookingService

db = Database(Settings.from_env())
booking_service = BookingService(db)

# 1. Membuat reservasi 2 kursi (A1 dan A2)
detail = booking_service.create_reservation(
    customer_id=1,
    showtime_id=1,
    seat_ids=[1, 2],
    expires_in_minutes=15,
)
print("Booking Code:", detail.booking.booking_code)
print("Total Harga :", detail.booking.total_amount)
print("Jumlah Tiket:", len(detail.tickets))

# 2. Melihat detail pemesanan
info = booking_service.get_detail(detail.booking.booking_id)

# 3. Membatalkan reservasi (kursi langsung bebas)
cancelled = booking_service.cancel_reservation(detail.booking.booking_id)
print("Status Booking:", cancelled.booking.status)

# 4. Membersihkan reservasi kadaluarsa (batch housekeeping)
expired_count = booking_service.expire_stale_bookings()
print(f"Berhasil mengkadaluarsakan {expired_count} booking.")
```
