# SQL PostgreSQL

Jalankan `python -m scripts.migrate` dari root proyek setelah mengatur `DATABASE_URL`
ke database tujuan. Runner membuat schema `system_ticketing_bioskop` jika diperlukan
dan menyimpan nama file serta checksum SHA-256 dalam
`system_ticketing_bioskop.schema_migrations`. Setiap batch diterapkan dalam satu
transaksi. Menjalankan ulang perintah pada skema terbaru akan menampilkan
`Skema sudah terbaru.`.

| Migration | Perubahan |
|---|---|
| [0001](../migrations/0001_initial_schema.sql) | Membuat 10 tabel domain dan relasinya. |
| [0002](../migrations/0002_ticket_studio_guard.sql) | Memvalidasi bahwa kursi dan jadwal tiket berada di studio yang sama. |
| [0003](../migrations/0003_pin_trigger_search_path.sql) | Menetapkan `search_path` pada fungsi trigger. |
| [0004](../migrations/0004_align_final_erd.sql) | Menyesuaikan kolom, tipe data, status, dan aturan integritas dengan [kontrak skema](../tests/integration/fixtures/schema_contract.json). |
| [0005](../migrations/0005_payment_amount_guard.sql) | Memeriksa nominal pembayaran terhadap total booking. |
| [0006](../migrations/0006_payment_guard_update_lock.sql) | Memperbarui penguncian saat dua percobaan pembayaran sukses diproses bersamaan. |

Tambahkan file bernomor berikutnya untuk perubahan skema agar checksum migration yang
sudah tercatat tetap valid.

Untuk mengadopsi instalasi Alembic boilerplate revisi `0001` atau `0002`, pastikan tabel
dan `alembic_version` berada di schema `system_ticketing_bioskop`, lalu jalankan
`python -m scripts.migrate --adopt-alembic`. Objek pada schema lain memerlukan pemindahan
terpisah. Data lama harus memenuhi aturan baru pada migration `0004`, termasuk username
unik, kode booking maksimal 24 karakter, dan jadwal yang tidak bertabrakan. Konflik data
membatalkan batch.

[dummy_data.sql](dummy_data.sql) menyediakan dataset contoh yang bisa dimuat ulang dengan
`python -m scripts.seed_dummy`. [ReportRepository](../src/cinema_ticketing/modules/reports/repository.py)
memuat query pendapatan harian, tiket per film, okupansi per jadwal, dan rasio keberhasilan pembayaran.
