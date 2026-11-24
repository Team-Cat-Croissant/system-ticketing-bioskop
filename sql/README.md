# SQL PostgreSQL

[Cara menjalankan migration](../README.md#3-terapkan-migration) dan
[mengisi data contoh](../README.md#5-isi-data-contoh-opsional) ada di tutorial setup.

Runner mencatat checksum di `system_ticketing_bioskop.schema_migrations` dan
hanya menerapkan migration yang belum tercatat.

| Migration | Perubahan |
|---|---|
| [0001](../migrations/0001_initial_schema.sql) | Membuat 10 tabel domain dan relasinya. |
| [0002](../migrations/0002_ticket_studio_guard.sql) | Memvalidasi bahwa kursi dan jadwal tiket berada di studio yang sama. |
| [0003](../migrations/0003_pin_trigger_search_path.sql) | Menetapkan `search_path` pada fungsi trigger. |
| [0004](../migrations/0004_align_final_erd.sql) | Menyesuaikan kolom, tipe data, status, dan aturan integritas. |
| [0005](../migrations/0005_payment_amount_guard.sql) | Memeriksa nominal pembayaran terhadap total booking. |
| [0006](../migrations/0006_payment_guard_update_lock.sql) | Memperbarui penguncian saat dua percobaan pembayaran sukses diproses bersamaan. |
| [0007](../migrations/0007_staff_access.sql) | Menambah akun staf, sesi login, dan catatan aksi staf. |
| [0008](../migrations/0008_walk_in_bookings.sql) | Mendukung pemesanan pelanggan umum tanpa ID pelanggan. |
| [0009](../migrations/0009_reconcile_cancelled_showtimes.sql) | Menutup reservasi lama yang jadwalnya sudah dibatalkan. |
| [0010](../migrations/0010_studio_capacity_history.sql) | Mencatat kapasitas awal studio dan setiap perubahan kursi aktif untuk laporan okupansi. |

Tambahkan file bernomor berikutnya untuk perubahan skema agar checksum migration yang
sudah tercatat tetap valid.

Migration `0004` menyimpan referensi historis ke diagram ERD dari versi awal proyek.

Untuk instalasi Alembic revisi `0001` atau `0002`, tambahkan
`adopt_alembic=True` pada pemanggilan `apply_migrations`. Tabel lama dan
`alembic_version` harus berada di schema `system_ticketing_bioskop`.
