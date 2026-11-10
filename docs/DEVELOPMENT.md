# Kontrak pengembangan

Desain layer dan status baseline ada di [ARCHITECTURE.md](ARCHITECTURE.md). Ownership serta
backlog bernama ada di [TEAM_TASKS.md](TEAM_TASKS.md). Dokumen ini hanya menetapkan konvensi
untuk pekerjaan anggota; tidak menyatakan tugas domain telah diimplementasikan.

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

## Schema wajib

Seluruh koneksi dan migration memakai `system_ticketing_bioskop`. `Database.transaction()`
mengatur search_path per transaksi tanpa fallback `public`; migration membuat schema dan
menyimpan riwayat di dalamnya. Jangan menambahkan `SET search_path TO public` pada query
aplikasi. SQL yang dijalankan langsung dari client perlu nama tabel lengkap atau
`SET search_path TO system_ticketing_bioskop`.

## Menulis query

Tuliskan SQL secara utuh dalam `repository.py` masing-masing fitur. Base `SQLRepository`
hanya membantu mengeksekusi `get_query`/`list_query` serta mengubah hasil menjadi dataclass;
tidak ada query builder atau pembuatan SQL berdasarkan class model.

```python
connection.execute(
    """
    UPDATE customers
    SET username = %s, updated_at = NOW()
    WHERE customer_id = %s
    """,
    (username, customer_id),
)
```

Gunakan parameter `%s` untuk nilai, bukan f-string. Untuk identifier dinamis yang benar-benar
diperlukan gunakan `psycopg.sql.Identifier`. Tulis JOIN secara eksplisit saat mengambil
relasi; tidak ada lazy loading. Repository dapat memakai `class_row` untuk dataclass atau
`dict_row` untuk hasil laporan.

## Konvensi domain awal

- Booking: `PENDING`, `PAID`, `CANCELLED`, `EXPIRED`.
- Ticket: `RESERVED`, `ISSUED`, `CANCELLED`, `EXPIRED`.
- Payment: `PENDING`, `SUCCESS`, `FAILED`; satu booking dapat memiliki beberapa percobaan.
- Status disimpan sebagai string uppercase sesuai ERD. Saat menulis SQL, kirim `status.value`.
- Gunakan `Decimal` dan `NUMERIC` untuk uang, serta datetime dengan timezone.
- Harga pada tiket menyimpan harga saat pemesanan untuk mempertahankan histori.
- Tiket aktif dilindungi partial unique index; pre-check saja tidak cukup untuk concurrency.
- Hapus transaksi melalui transisi status. Hindari cascade delete pada histori.
- Username dan email wajib unik; email dinormalisasi ke lowercase melalui service; script impor juga harus memakainya.
- Setiap query UPDATE harus mengatur `updated_at = NOW()` jika record berubah.

Acuan field adalah `docs/ERD_Final_Sistem_Ticketing_Bioskop.drawio`. Koordinasikan perubahan
ERD kelompok dan tambahkan file `migrations/NNNN_deskripsi.sql` berikutnya. Jangan mengubah
migration yang sudah diterapkan, termasuk file trigger.

Nama primary key SQL bersifat spesifik entitas (`customer_id`, `booking_id`, dan lainnya).
Properti `.id` pada dataclass adalah alias baca untuk pemanggil Python. Kolom legacy
tambahan tidak dihapus oleh migration, tetapi query aplikasi mengikuti ERD final.

## Penerapan OOP

- Encapsulation: `Database`, repository, dan service membungkus state serta operasi.
- Abstraction: `Repository` mendefinisikan kontrak abstract base class.
- Inheritance: repository fitur mewarisi `SQLRepository`; service fitur mewarisi `ReadService`.
- Polymorphism: implementasi repository diganti melalui `repository_type` pada service.
  `PaymentService` memakai satu simulasi processor internal; integrasi processor eksternal
  tidak termasuk cakupan implementasi proyek ini.

Dataclass tidak menggantikan aturan bisnis. Service tetap menjadi tempat validasi,
perhitungan, transisi status, dan orchestration transaksi.

## Pekerjaan dan integrasi anggota

| Pemilik | Fokus | Koordinasi lintas domain |
|---|---|---|
| Yusep | Core, database, shared, customer/profile | Kontrak bersama, migration, review integrasi |
| Falih | Cinema, studio, kursi, movie, showtime | Data jadwal/ketersediaan kursi untuk Adam |
| Adam | Booking/ticket, reservasi, cancel, expiry | Kontrak perubahan status bersama Dimas |
| Dimas | Payment, retry, histori, query laporan | Mutasi payment/booking/ticket dalam satu transaksi |

Checklist dan deliverable lengkap hanya ditetapkan di [TEAM_TASKS.md](TEAM_TASKS.md).
Setiap anggota menulis tes domain serta [log kontribusinya](CONTRIBUTION_LOG.md).
Gunakan [workflow Git](GIT_WORKFLOW.md); penggabungan memerlukan PR dan review anggota lain.
