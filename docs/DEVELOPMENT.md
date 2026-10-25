# Kontrak pengembangan

## Batas setiap layer

1. CLI atau skrip memanggil service dan menampilkan hasil/error; tidak memuat aturan bisnis.
2. Service memvalidasi aturan bisnis dan membuka `Database.transaction()`.
3. Repository menerima koneksi dari service dan menjalankan SQL eksplisit, tanpa commit.
4. Model berupa dataclass; definisi tabel, constraint, index, dan trigger ada di migration SQL.

Untuk operasi lintas tabel, buat seluruh repository menggunakan **koneksi yang sama**:

```python
with database.transaction() as connection:
    bookings = BookingRepository(connection)
    tickets = TicketRepository(connection)
    # Jalankan seluruh query reservasi dalam blok ini.
    # Exception apa pun membatalkan seluruh perubahan.
```

Jangan memanggil service lain yang membuka koneksi/transaksi baru dari dalam transaksi
berjalan. Gunakan repository atau helper domain dengan koneksi bersama.

## Menulis query

Tuliskan SQL secara utuh dalam `repository.py` masing-masing fitur. Base `SQLRepository`
hanya membantu mengeksekusi `get_query`/`list_query` serta mengubah hasil menjadi dataclass;
tidak ada query builder atau pembuatan SQL berdasarkan class model.

```python
connection.execute(
    """
    UPDATE customers
    SET name = %s, updated_at = NOW()
    WHERE id = %s
    """,
    (name, customer_id),
)
```

Gunakan parameter `%s` untuk nilai, bukan f-string. Untuk identifier dinamis yang benar-benar
diperlukan gunakan `psycopg.sql.Identifier`. Tulis JOIN secara eksplisit saat mengambil
relasi; tidak ada lazy loading. Repository dapat memakai `class_row` untuk dataclass atau
`dict_row` untuk hasil laporan.

## Konvensi domain awal

- Booking: `pending`, `paid`, `cancelled`, `expired`.
- Ticket: `reserved`, `paid`, `cancelled`, `expired`.
- Payment: `pending`, `success`, `failed`; satu booking dapat memiliki beberapa percobaan.
- Status disimpan sebagai string lowercase. Saat menulis SQL, kirim `status.value`.
- Gunakan `Decimal` dan `NUMERIC` untuk uang, serta datetime dengan timezone.
- Harga pada tiket menyimpan harga saat pemesanan untuk mempertahankan histori.
- Tiket aktif dilindungi partial unique index; pre-check saja tidak cukup untuk concurrency.
- Hapus transaksi melalui transisi status. Hindari cascade delete pada histori.
- Email dinormalisasi ke lowercase melalui service; script impor juga harus memakainya.
- Setiap query UPDATE harus mengatur `updated_at = NOW()` jika record berubah.

Field awal merupakan kontrak usulan berdasarkan brief. Koordinasikan perubahan dengan
ERD kelompok dan tambahkan file `migrations/NNNN_deskripsi.sql` berikutnya. Jangan mengubah
migration yang sudah diterapkan, termasuk file trigger.

## Penerapan OOP

- Encapsulation: `Database`, repository, dan service membungkus state serta operasi.
- Abstraction: `Repository` mendefinisikan kontrak abstract base class.
- Inheritance: repository fitur mewarisi `SQLRepository`; service fitur mewarisi `ReadService`.
- Polymorphism: implementasi repository diganti melalui `repository_type` pada service.
  Variasi payment processor masih menjadi tugas modul pembayaran.

Dataclass tidak menggantikan aturan bisnis. Service tetap menjadi tempat validasi,
perhitungan, transisi status, dan orchestration transaksi.

## Pekerjaan lanjutan

| Anggota | Fokus berikutnya |
|---|---|
| 1 | Lengkapi CRUD customer/profile, pencarian, detail, nonaktifkan customer |
| 2 | CRUD cinema/studio/seat/movie/showtime dan validasi bentrok jadwal |
| 3 | Booking atomik multi-kursi, expiry, cancel, dan tes concurrency |
| 4 | Payment atomik, retry pembayaran, query laporan, dashboard |

Semua anggota menambahkan tes modul, dokumentasi akademik, dan log kontribusi mingguan.
