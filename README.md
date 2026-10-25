# Cinema Ticketing Management System

Boilerplate service dan database untuk proyek **Sistem Basis Data & Pemrograman Berorientasi
Objek**. Python 3.11+, PostgreSQL, **psycopg 3**, dan Pytest.

Semua query ditulis sebagai SQL eksplisit. Tidak ada ORM atau query builder.
Class di `models.py` adalah dataclass Python untuk membawa hasil query.

## Menjalankan proyek

Jalankan dari direktori repository `system-ticketing-bioskop`.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
cp .env.example .env
docker compose up -d --wait
python -m scripts.migrate
python -m scripts.seed
cinema-ticketing --check-db
cinema-ticketing --help
```

Windows: aktifkan venv menggunakan `.venv\Scripts\activate`. Jika memakai `uv`, buat venv
dengan `uv venv`, lalu instal menggunakan `uv pip install -e '.[dev]'`.

Compose menyediakan PostgreSQL 16 pada **localhost:5433**, database aplikasi
`cinema_ticketing`, dan database tes `cinema_ticketing_test`. Kredensial di `.env.example`
khusus pengembangan lokal. Jika PostgreSQL sudah tersedia, sesuaikan `DATABASE_URL`
dan `TEST_DATABASE_URL`, tanpa menjalankan Docker. Database tes dibuat oleh skrip init
Compose ketika volume pertama kali diinisialisasi; pada volume lama buat database tes
secara terpisah.

`cinema-ticketing` tanpa argumen menampilkan bantuan dan tidak memerlukan database.
`--check-db` memeriksa koneksi PostgreSQL, bukan kelengkapan skema. Aplikasi tidak membuat
tabel saat startup. Fitur domain dipanggil melalui service Python oleh anggota tim.

## Struktur dan pembagian tugas

```text
src/cinema_ticketing/
├── main.py                 # Entry point CLI dan pemeriksaan koneksi
├── core/                   # Settings, exception, enum status
├── database/               # Koneksi psycopg, transaksi, runner migration
├── shared/                 # Repository ABC, pembacaan data, validasi
└── modules/
    ├── customers/          # Anggota 1: Customer, Profile, fondasi
    ├── cinemas/            # Anggota 2: Cinema, Studio, Seat
    ├── movies/             # Anggota 2: Movie, Showtime
    ├── bookings/           # Anggota 3: Booking, Ticket
    ├── payments/           # Anggota 4: Payment
    └── reports/            # Anggota 4: query laporan, tanpa tabel baru
migrations/                 # SQL CREATE TABLE, constraint, index, trigger
sql/                        # Contoh query JOIN/agregasi untuk dokumentasi SBD
scripts/                    # Migrasi, seed, inisialisasi database tes
tests/unit/                 # Validasi dan konfigurasi
tests/integration/          # Transaksi, constraint, migrasi PostgreSQL
docs/                       # Brief dan panduan kontribusi
```

Alur: **Service → Repository → psycopg → PostgreSQL**.
Setiap modul domain memiliki `models.py`, `repository.py`, dan `service.py`.

## Di mana query SQL terlihat?

- `modules/*/repository.py`: SQL `SELECT`, pagination, dan contoh `INSERT ... RETURNING`.
- `migrations/0001_initial_schema.sql`: definisi sepuluh tabel, PK, FK, UNIQUE, CHECK, index.
- `migrations/0002_ticket_studio_guard.sql`: function PL/pgSQL dan trigger validasi studio.
- `scripts/seed.py`: SQL pengisian data demo, termasuk `ON CONFLICT`.
- `sql/reports.sql`: contoh query JOIN dan agregasi.
- `tests/integration/`: contoh SQL untuk pengujian database.

Contoh query parameterized di repository:

```python
connection.execute(
    """
    INSERT INTO customers (name, email, phone)
    VALUES (%s, %s, %s)
    RETURNING id, name, email, phone, is_active, created_at, updated_at
    """,
    (name, email, phone),
)
```

Placeholder `%s` dan parameter dikirim terpisah. Jangan interpolasikan nilai input dengan
f-string atau operator `%`. Relasi ditelusuri menggunakan JOIN eksplisit; dataclass tidak
memiliki lazy loading, session tracking, atau operasi database otomatis.
Lihat [parameter query psycopg](https://www.psycopg.org/psycopg3/docs/basic/params.html).

## Cakupan boilerplate

Sudah tersedia:

- Sepuluh dataclass dan skema SQL dengan timestamp, `NUMERIC(14,2)` untuk uang,
  foreign key, unique, check constraint, serta status yang dibatasi CHECK.
- Partial unique index untuk satu tiket aktif per kursi/jadwal (`reserved` atau `paid`).
- Trigger validasi studio kursi/jadwal dan perlindungan studio yang direferensikan tiket.
- `Database.transaction()`: satu koneksi bersama untuk semua repository dalam satu operasi,
  commit saat sukses, rollback saat exception, lalu koneksi ditutup.
- Repository abstrak dan helper eksekusi SQL; seluruh query ditulis literal per fitur.
- Contoh tambah dan daftar pelanggan melalui `CustomerService`, normalisasi email/telepon,
  dan penanganan email duplikat.
- Seed idempotent, migration SQL berurutan dengan checksum, tes dasar, dan GitHub Actions CI.

Belum diimplementasikan: CRUD lengkap seluruh modul, edit/nonaktifkan pelanggan dan
CRUD profil, bentrok rentang jadwal, pemilihan kursi, lifecycle booking dan expiry,
checkout, simulasi pembayaran, riwayat tiket, laporan, serta seluruh skenario bisnis brief.
Service selain customer baru menyediakan list/get. `is_active` menjadi fondasi soft delete;
filter dan aturan penonaktifan perlu diselesaikan per modul.

Expiry harus mengubah status booking **dan tiket** secara atomik agar kursi dapat dipesan
ulang. Pembayaran juga harus memperbarui payment, booking, dan seluruh tiket dalam satu
transaksi. Query UPDATE nantinya harus menyertakan `updated_at = NOW()`.

## Menggunakan service

```python
from cinema_ticketing.core.config import Settings
from cinema_ticketing.database.connection import Database
from cinema_ticketing.modules.customers.service import CustomerService

service = CustomerService(Database(Settings.from_env()))
customer = service.create("Pelanggan Contoh", "contoh@example.com")
print(customer)
print(service.list(limit=20))
```

Jalankan dari root repository setelah menyiapkan `.env` dan menerapkan migrasi. Email
pelanggan harus unik; gunakan email lain ketika mencoba membuat pelanggan berikutnya.
Service fitur lainnya masih menjadi fondasi untuk dilengkapi tim.

## Pengujian

```bash
ruff check .
ruff format --check .
pytest tests/unit
DATABASE_URL=postgresql://cinema:cinema@localhost:5433/cinema_ticketing_test python -m scripts.migrate
pytest
```

Integration test dilewati jika `TEST_DATABASE_URL` tidak tersedia. Jika diatur, database
harus sudah dimigrasikan; kegagalan koneksi atau skema membuat tes gagal. Gunakan database
terpisah dengan nama berakhiran `_test`. Fixture membungkus tes dengan transaksi luar dan
savepoint, lalu rollback.

## Migrasi SQL

```bash
# Tambahkan file berikutnya, misalnya migrations/0003_add_movie_genre.sql.
python -m scripts.migrate
# Menjalankan ulang tidak mengulang migration yang sudah tercatat.
python -m scripts.migrate
```

Gunakan pola `NNNN_deskripsi.sql`, satu nomor unik per file. Runner mencatat filename dan
checksum dalam `schema_migrations`, mengunci proses migrasi dengan advisory lock, dan
menerapkan migration baru dalam satu transaksi. Kegagalan membatalkan seluruh batch.
File berisi DDL/DML biasa; jangan menambahkan BEGIN/COMMIT atau statement yang wajib
berjalan di luar transaksi, misalnya CREATE INDEX CONCURRENTLY.

Jangan mengubah file yang sudah diterapkan. Perubahan skema selanjutnya harus berupa
file SQL baru. Runner ini mendukung migrasi maju; pembalikan perubahan dibuat melalui
migration SQL baru yang ditinjau tim.

Jika sebelumnya sudah memakai versi boilerplate Alembic, jalankan:

```bash
python -m pip install -e '.[dev]'
python -m scripts.migrate --adopt-alembic
```

Opsi tersebut mengenali revisi lama `0001`/`0002`, mencatat SQL padanannya, dan hanya
menjalankan migration yang belum ada. Tabel dan data lama dipertahankan. URI lama
`postgresql+psycopg://` masih diterima untuk kompatibilitas; contoh baru memakai
`postgresql://`. SQLAlchemy dan Alembic tidak lagi menjadi dependency atau dipakai aplikasi.

Gunakan feature branch sesuai brief dan PR ke `develop`; `main` menyimpan versi stabil.
Lihat [panduan pengembangan](docs/DEVELOPMENT.md) dan
[brief proyek](docs/Cinema%20Ticketing%20Management%20System.md).
