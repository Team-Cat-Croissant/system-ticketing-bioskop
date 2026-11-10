# Migrasi ke schema system_ticketing_bioskop

Panduan ini menjelaskan fondasi migration yang sudah tersedia. Yusep mengoordinasikan
infrastruktur dan nomor migration; pemilik perubahan domain mengusulkan SQL-nya melalui
PR. Lihat [pembagian tugas](TEAM_TASKS.md) dan [desain boilerplate](ARCHITECTURE.md).

## Koneksi lokal laptop

| Pengaturan | Nilai |
|---|---|
| Host | `127.0.0.1` |
| Port | `5432` |
| Database | `postgres` |
| User | `postgres` |
| Password | Kosong pada instalasi lokal ini |
| Schema aplikasi | `system_ticketing_bioskop` |

Database dan schema adalah dua hal terpisah. Semua tabel proyek berada dalam
`postgres.system_ticketing_bioskop`, sehingga tidak bercampur dengan schema tugas lain.
Nama schema ditetapkan di kode, bukan opsi yang bebas diganti melalui `.env`.

## Menjalankan migration

Jalankan dari direktori repository:

```bash
cd system-ticketing-bioskop
source .venv/bin/activate
uv pip install -e '.[dev]'
# Jika belum ada .env, salin .env.example ke .env.
python -m scripts.migrate
cinema-ticketing --check-db
```

Isi `.env` untuk koneksi lokal:

```dotenv
DATABASE_URL=postgresql://postgres@127.0.0.1:5432/postgres
```

Untuk instalasi baru yang belum memiliki virtual environment, jalankan `uv venv` sebelum
aktivasi. Alternatif tanpa uv: `python3 -m venv .venv`, aktivasi, lalu
`python -m pip install -e '.[dev]'`.

Runner membuat schema jika belum ada, mengatur `search_path`, lalu menjalankan:

1. `0001_initial_schema.sql`: sepuluh tabel dan relasi FK berdasarkan brief.
2. `0002_ticket_studio_guard.sql`: function dan trigger validasi studio.
3. `0003_pin_trigger_search_path.sql`: pengaturan schema pada function agar trigger juga
   bekerja saat dipanggil dari database client dengan `search_path` berbeda.
4. `0004_align_final_erd.sql`: nama PK/kolom, tipe data, status, serta aturan integritas
   disesuaikan dengan `docs/ERD_Final_Sistem_Ticketing_Bioskop.drawio`.
5. `0005_payment_amount_guard.sql`: function dan trigger yang memastikan nominal payment
   sama dengan total booking.
6. `0006_payment_guard_update_lock.sql`: trigger nominal mengunci booking dengan
   `FOR UPDATE` agar dua payment SUCCESS bersamaan tidak deadlock.

Tabel `system_ticketing_bioskop.schema_migrations` mencatat file dan checksum. Menjalankan
ulang perintah yang sama tidak membuat ulang tabel. Satu batch gagal akan di-rollback.
File migration yang sudah diterapkan tidak boleh diubah; perubahan aturan dibuat sebagai
file bernomor berikutnya agar checksum tetap valid.

Data demo bersifat opsional:

```bash
python -m scripts.seed
python -m scripts.seed_dummy
```

`seed_dummy` mengisi dataset laporan progres (customer, bioskop, jadwal, booking, tiket,
dan payment) secara atomik dan idempotent; rinciannya ada di
[panduan data dummy](DUMMY_DATA.md).

## Memeriksa tabel dan relasi

```bash
psql -h 127.0.0.1 -p 5432 -U postgres -d postgres
```

Di dalam psql:

```sql
SET search_path TO system_ticketing_bioskop;
SHOW search_path;
```

```text
\dt system_ticketing_bioskop.*
\d system_ticketing_bioskop.tickets
```

Untuk menjalankan query tanpa mengubah search_path, tulis nama lengkap, misalnya
`SELECT * FROM system_ticketing_bioskop.customers;`.

Di database client, refresh daftar schema dan pilih `system_ticketing_bioskop` ketika
melihat tabel atau membuka fitur diagram/ERD. Relasi yang terbaca berasal dari foreign key
yang dibuat oleh migration. File gambar/diagram ERD tidak diimpor otomatis oleh runner;
nama kolom, tipe data, PK, dan FK harus diterjemahkan ke SQL migration.

Acuan kolom, tipe data, PK, dan FK adalah [ERD final pengguna](ERD_Final_Sistem_Ticketing_Bioskop.drawio).
Pengujian integrasi membaca file ini dan membandingkannya dengan katalog PostgreSQL.
Di database client pilih sepuluh tabel domain untuk diagram; `schema_migrations` adalah
metadata teknis runner.

Migration 0004 mempertahankan kolom teknis/legacy yang sudah ada (misalnya `updated_at`,
`profile.address`, dan `profile.birth_date`) agar tidak menghapus data versi sebelumnya.
Query serta dataclass aplikasi menggunakan kolom yang didefinisikan ERD. Alias `.id`
pada objek Python mengembalikan PK aslinya, misalnya `customer_id`; alias ini bukan kolom SQL.

Status mengikuti notasi ERD: booking `PENDING/PAID/CANCELLED/EXPIRED`, tiket
`RESERVED/ISSUED/CANCELLED/EXPIRED`, payment `PENDING/SUCCESS/FAILED`.
ERD tidak merinci nilai status jadwal; implementasi memakai `SCHEDULED/CANCELLED/COMPLETED`.
Aturan database mencakup satu jadwal per booking, satu payment SUCCESS per booking,
kursi aktif tidak ganda, studio kursi sesuai jadwal, dan larangan bentrok jadwal satu studio.

Perubahan selanjutnya ditambahkan melalui file berikutnya, misalnya `0007_add_movie_language.sql`.
Jika memakai data versi lama, username harus unik, booking_code paling panjang 24 karakter,
dan jadwal tidak boleh bertabrakan. Konflik data membuat migration gagal dan di-rollback;
runner tidak memotong data atau menghapus record otomatis.

## Database tes dan Docker

```bash
createdb -h 127.0.0.1 -p 5432 -U postgres cinema_ticketing_test
DATABASE_URL=postgresql://postgres@127.0.0.1:5432/cinema_ticketing_test python -m scripts.migrate
TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:5432/cinema_ticketing_test pytest
```

Jika memakai Compose sebagai alternatif server lokal, gunakan port `5433`, user/password
`cinema`, database `cinema_ticketing`. Schema tetap `system_ticketing_bioskop`.

## Instalasi lama

Runner hanya memeriksa tabel riwayat dalam schema tujuan. Objek dan data yang sudah ada
di `public` atau schema lain tidak otomatis dipindahkan atau dihapus. Jika memindahkan
instalasi lama, siapkan migration pemindahan berdasarkan objek yang benar-benar ada;
jangan menganggap pembuatan tabel baru sebagai pemindahan data lama.

`--adopt-alembic` hanya berlaku jika tabel dan revisi Alembic boilerplate sudah berada
dalam schema tujuan. Setelahnya runner menerapkan migration yang belum tercatat.
