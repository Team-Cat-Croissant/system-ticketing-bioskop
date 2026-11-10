# SQL PostgreSQL

Owner domain SQL pembayaran/laporan: **Dimas**. Implementasi payment dan laporan beserta
bukti pengujiannya dijelaskan di [PAYMENTS.md](../docs/PAYMENTS.md); backlog ada di
[TEAM_TASKS.md](../docs/TEAM_TASKS.md).

Definisi skema yang dijalankan aplikasi ada dalam `migrations/*.sql`. Gunakan
`python -m scripts.migrate` untuk menerapkannya dan mencatat checksum. File yang sudah
diterapkan tidak boleh diubah; tambahkan migration berikutnya.

- `reports.sql`: empat query laporan yang dipakai `ReportRepository` — pendapatan harian,
  tiket per film, okupansi per jadwal, dan rasio keberhasilan payment. Query memakai JOIN,
  subquery, `FILTER`, `date_trunc`, dan agregasi.
- `ticket_studio_guard.sql`: referensi trigger setelah penyelarasan ERD pada migration 0004.
- `dummy_data.sql`: dataset dummy atomik/idempotent (customer, bioskop, jadwal, booking,
  tiket, dan payment) yang dijalankan `python -m scripts.seed_dummy`; rincian di
  [DUMMY_DATA.md](../docs/DUMMY_DATA.md).
- `../migrations/0005_payment_amount_guard.sql`: trigger yang menolak payment dengan nominal
  berbeda dari `bookings.total_amount`, termasuk INSERT langsung ke tabel `payments`.
- `../migrations/0006_payment_guard_update_lock.sql`: mengganti kunci trigger menjadi
  `FOR UPDATE` agar dua payment `SUCCESS` bersamaan tidak deadlock.

File referensi bukan pengganti migration. Query aplikasi ditulis langsung di
`src/cinema_ticketing/modules/*/repository.py`, sehingga isi `reports.sql` harus tetap
selaras dengan `modules/reports/repository.py`. Laporan hanya membaca data dan tidak
mengubah histori transaksi.
