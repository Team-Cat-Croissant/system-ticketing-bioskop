# Kontrak pengembangan

## Batas setiap layer

1. View mengumpulkan input dan menampilkan hasil/error; tidak menjalankan SQL.
2. Service memvalidasi aturan bisnis dan membuka `Database.transaction()`.
3. Repository menerima session dari service, melakukan query atau `flush()`, tanpa commit.
4. Model menyimpan mapping dan constraint. SQL khusus PostgreSQL berada dalam migration.

Untuk operasi lintas tabel, buat seluruh repository menggunakan **session yang sama**:

```python
with database.transaction() as session:
    bookings = BookingRepository(session)
    tickets = TicketRepository(session)
    # Validasi dan tambahkan seluruh record dalam blok ini.
    # Exception apa pun akan membatalkan seluruh operasi.
```

Jangan memanggil service lain yang membuka transaksi baru di dalam transaksi berjalan.
Gunakan repository dengan session bersama atau helper domain yang menerima session.
Jangan mengandalkan lazy relationship setelah service mengembalikan objek detached;
gunakan eager loading atau DTO untuk detail yang membutuhkan relasi.

## Konvensi domain awal

- Booking: `pending`, `paid`, `cancelled`, `expired`.
- Ticket: `reserved`, `paid`, `cancelled`, `expired`.
- Payment: `pending`, `success`, `failed`; satu booking dapat memiliki beberapa percobaan.
- Status enum disimpan sebagai value lowercase, bukan nama enum Python.
- Gunakan `Decimal` dan `NUMERIC`, bukan float, untuk nilai uang.
- Tanggal transaksi memakai timezone; gunakan `datetime.now(timezone.utc)`.
- Tiket menyimpan harga saat pemesanan agar perubahan harga jadwal tidak mengubah histori.
- Tiket aktif dilindungi partial unique index; pre-check saja tidak cukup untuk concurrency.
- Hapus data transaksi melalui transisi status. Jangan menambahkan cascade delete pada histori.
- Email dinormalisasi ke lowercase melalui service; script impor juga harus memakainya.

Model dan field awal merupakan kontrak usulan berdasarkan brief. Koordinasikan perubahan
dengan ERD kelompok dan sertakan Alembic migration baru.

## Penerapan OOP

- Encapsulation: `Database`, repository, dan service membungkus state serta operasi.
- Abstraction: `Repository` mendefinisikan kontrak dengan abstract base class.
- Inheritance: repository fitur mewarisi `SQLAlchemyRepository`; view memakai `ModuleView`.
- Polymorphism: implementasi repository dapat diganti melalui `repository_type` pada service.
  Implementasi payment processor yang berbeda masih menjadi tugas modul pembayaran.

## Pekerjaan lanjutan

| Anggota | Fokus berikutnya |
|---|---|
| 1 | Lengkapi CRUD customer/profile, pencarian, detail, dan nonaktifkan customer |
| 2 | CRUD cinema/studio/seat/movie/showtime dan validasi bentrok jadwal |
| 3 | Booking atomik multi-kursi, expiry, cancel, dan tes concurrency |
| 4 | Payment atomik, retry pembayaran, query laporan, dan dashboard |

Semua anggota menambahkan tes modul, dokumentasi akademik, dan log kontribusi mingguan.
