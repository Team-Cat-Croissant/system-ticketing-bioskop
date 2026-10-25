# SQL PostgreSQL

Owner domain SQL pembayaran/laporan: **Dimas**. Query dan trigger contoh di direktori ini
sudah ada dalam baseline. Peninjauan, pelengkapan, dan pembuktian pemakaiannya merupakan
pekerjaan anggota sesuai [TEAM_TASKS.md](../docs/TEAM_TASKS.md).

Definisi skema yang dijalankan aplikasi ada dalam `migrations/*.sql`. Gunakan
`python -m scripts.migrate` untuk menerapkannya dan mencatat checksum. File yang sudah
diterapkan tidak boleh diubah; tambahkan migration berikutnya.

- `reports.sql`: contoh query JOIN dan agregasi untuk dokumentasi SBD.
- `ticket_studio_guard.sql`: referensi trigger setelah penyelarasan ERD pada migration 0004.

File referensi bukan pengganti migration. Query aplikasi ditulis langsung di
`src/cinema_ticketing/modules/*/repository.py`. Laporan aplikasi dan query subquery masih
perlu dilengkapi anggota 4.
