# Cinema Ticketing Management System

Boilerplate service dan database untuk proyek **Sistem Basis Data & Pemrograman Berorientasi
Objek**. Python 3.11+, PostgreSQL, **psycopg 3**, dan Pytest.

Semua query ditulis sebagai SQL eksplisit. Tidak ada ORM atau query builder.
Class di `models.py` adalah dataclass Python untuk membawa hasil query. Nama kolom, PK,
dan FK mengikuti [ERD final](docs/ERD_Final_Sistem_Ticketing_Bioskop.drawio); kolom legacy
versi sebelumnya dipertahankan di database untuk menjaga data yang sudah ada.

## Panduan tim

| Dokumen | Isi |
|---|---|
| [Desain boilerplate](docs/ARCHITECTURE.md) | Layer, dependency, kontrak target, dan status kode yang sudah ada |
| [Pembagian tugas](docs/TEAM_TASKS.md) | Ownership Yusep, Falih, Adam, Dimas serta checklist pekerjaan |
| [Workflow Git](docs/GIT_WORKFLOW.md) | Branch, PR, review, dan koordinasi migration |
| [Panduan pengembangan](docs/DEVELOPMENT.md) | Konvensi teknis dan batas transaksi |
| [Migration lokal](docs/MIGRATIONS.md) | Koneksi PostgreSQL, schema, dan perintah migration |
| [Log kontribusi](docs/CONTRIBUTION_LOG.md) | Tempat anggota mencatat bukti pekerjaannya sendiri |
| [Customer & Profile](docs/CUSTOMERS.md) | API, demo, validasi, hasil tes, dan batas integrasi domain Yusep |

**Status:** fondasi awal telah dilanjutkan dengan implementasi lokal customer/profile milik
Yusep: CRUD, pencarian/detail, aktif/nonaktif, transaksi gabungan, tes, dan demo.
Perubahan berada pada branch `feature/customer-management`, menunggu PR dan review tim.
Modul domain lainnya tetap pada baseline; lihat [panduan customer](docs/CUSTOMERS.md).

| Anggota | Domain utama | Branch fitur |
|---|---|---|
| Yusep | Core, database, shared, customer/profile; koordinator integrasi | `feature/customer-management` |
| Falih | Cinema, studio, seat, movie, showtime | `feature/cinema-showtime` |
| Adam | Booking, ticket, reservasi/cancel/expiry | `feature/booking-ticket` |
| Dimas | Payment, reports, SQL domain pembayaran/laporan | `feature/payment-reporting` |

## Menjalankan proyek

Jalankan dari direktori repository `system-ticketing-bioskop`.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
cp .env.example .env
python -m scripts.migrate
python -m scripts.seed
cinema-ticketing --check-db
cinema-ticketing --help
```

Windows: aktifkan venv menggunakan `.venv\Scripts\activate`. Jika memakai `uv`, buat venv
dengan `uv venv`, lalu instal menggunakan `uv pip install -e '.[dev]'`.

Default `.env.example` memakai PostgreSQL lokal pada `127.0.0.1:5432`, database
`postgres`, user `postgres`, tanpa password. Schema aplikasi wajib **`system_ticketing_bioskop`**.
Migration membuat schema jika belum ada. Semua koneksi aplikasi mengatur `search_path`
ke schema tersebut tanpa fallback ke `public`.

Compose tetap tersedia sebagai alternatif: jalankan `docker compose up -d --wait`, lalu
atur `DATABASE_URL=postgresql://cinema:cinema@localhost:5433/cinema_ticketing`.
Schema aplikasi tetap sama. Kredensial Compose khusus pengembangan lokal.

Lihat [panduan migrasi dan pemeriksaan ERD](docs/MIGRATIONS.md) untuk langkah lengkap.

`cinema-ticketing` tanpa argumen menampilkan bantuan dan tidak memerlukan database.
`--check-db` memeriksa koneksi PostgreSQL, bukan kelengkapan skema. Aplikasi tidak membuat
tabel saat startup. Semua operasi customer/profile dapat dipanggil melalui argumen CLI.
`main.py` mengatur eksekusi; definisi argumen dan handler ada di `cli/`. Domain lain tetap
menggunakan service Python sesuai tahap implementasinya.

```bash
python -m cinema_ticketing --help
python -m cinema_ticketing customer --help
python -m cinema_ticketing profile --help
python -m cinema_ticketing customer create-with-profile --username yusep --email yusep@example.com --full-name "Yusep"
python -m cinema_ticketing customer search --query yus --active true --limit 20
python -m cinema_ticketing customer detail --customer-id 1
python -m cinema_ticketing profile update --customer-id 1 --full-name "Yusep" --about "Mahasiswa PBO"
```

Ganti ID dengan `customer_id` dari hasil create. Perintah juga bisa dijalankan melalui
`cinema-ticketing ...` atau `python src/cinema_ticketing/main.py ...` dengan venv aktif.
Hasil operasi berbentuk JSON; daftar lengkap action dan aturan update ada di
[panduan customer/profile](docs/CUSTOMERS.md#argumen-cli-di-mainpy).

## Struktur dan pembagian tugas

```text
src/cinema_ticketing/
├── main.py                 # Entry point, konfigurasi, dan penanganan error CLI
├── cli/                    # Parser argumen, handler action, dan output JSON
├── core/                   # Yusep: settings, exception, enum
├── database/               # Yusep: koneksi, transaksi, migration
├── shared/                 # Yusep: kontrak dan helper bersama
└── modules/
    ├── customers/          # Yusep: Customer dan Profile
    ├── cinemas/            # Falih: Cinema, Studio, Seat
    ├── movies/             # Falih: Movie, Showtime
    ├── bookings/           # Adam: Booking, Ticket
    ├── payments/           # Dimas: Payment
    └── reports/            # Dimas: query laporan, tanpa tabel baru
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
- `migrations/0003_pin_trigger_search_path.sql`: schema tetap untuk pemanggilan trigger.
- `migrations/0004_align_final_erd.sql`: penyelarasan kolom dan aturan ERD final pengguna.
- `docs/ERD_Final_Sistem_Ticketing_Bioskop.drawio`: acuan ERD asli.
- `scripts/seed.py`: SQL pengisian data demo, termasuk `ON CONFLICT`.
- `sql/reports.sql`: contoh query JOIN dan agregasi.
- `tests/integration/`: contoh SQL untuk pengujian database.

Contoh query parameterized di repository:

```python
connection.execute(
    """
    INSERT INTO customers (username, email, phone)
    VALUES (%s, %s, %s)
    RETURNING customer_id, username, email, phone, created_at
    """,
    (username, email, phone),
)
```

Placeholder `%s` dan parameter dikirim terpisah. Jangan interpolasikan nilai input dengan
f-string atau operator `%`. Relasi ditelusuri menggunakan JOIN eksplisit; dataclass tidak
memiliki lazy loading, session tracking, atau operasi database otomatis.
Lihat [parameter query psycopg](https://www.psycopg.org/psycopg3/docs/basic/params.html).

## Cakupan baseline

Fondasi yang telah tersedia sebelum revisi desain:

- Sepuluh dataclass dan skema SQL dengan timestamp, `NUMERIC(12,2)` untuk uang,
  foreign key, unique, check constraint, serta status yang dibatasi CHECK.
- Partial unique index untuk satu tiket aktif per kursi/jadwal (`RESERVED` atau `ISSUED`).
- Trigger validasi studio kursi/jadwal, satu jadwal per booking, serta perlindungan histori.
- Constraint jadwal tidak bentrok dan satu payment SUCCESS per booking.
- `Database.transaction()`: satu koneksi bersama untuk semua repository dalam satu operasi,
  commit saat sukses, rollback saat exception, lalu koneksi ditutup.
- Repository abstrak dan helper eksekusi SQL; seluruh query ditulis literal per fitur.
- Contoh tambah dan daftar pelanggan melalui `CustomerService`, normalisasi email/telepon,
  dan penanganan email/username duplikat.
- Seed idempotent, migration SQL berurutan dengan checksum, tes dasar, dan GitHub Actions CI.

Customer/profile kini menyediakan CRUD, pencarian/detail, aktif/nonaktif, serta transaksi
gabungan. Penonaktifan mempertahankan profil dan histori; penghapusan customer yang memiliki
booking ditolak. API, tes, dan demo ada di [Customer & Profile](docs/CUSTOMERS.md).

Belum diimplementasikan pada domain lain: CRUD lengkap cinema/movie/showtime, pengelolaan
jadwal pada service, pemilihan kursi, lifecycle booking dan expiry, checkout, simulasi
pembayaran, riwayat tiket, laporan, serta seluruh skenario bisnis brief. Service baca domain
lain dan kerangka reports tetap perlu dilengkapi pemiliknya. Pemeriksaan customer aktif
saat booking perlu diintegrasikan dengan Adam.

Expiry harus mengubah status booking **dan tiket** secara atomik agar kursi dapat dipesan
ulang. Pembayaran juga harus memperbarui payment, booking, dan seluruh tiket dalam satu
transaksi. Query UPDATE nantinya harus menyertakan `updated_at = NOW()`.

## Contoh pemakaian baseline

```python
from cinema_ticketing.core.config import Settings
from cinema_ticketing.database.connection import Database
from cinema_ticketing.modules.customers.service import CustomerService

service = CustomerService(Database(Settings.from_env()))
customer = service.create("pelanggan_contoh", "contoh@example.com")
print(customer)
print(service.list(limit=20))
```

Jalankan dari root repository setelah menyiapkan `.env` dan menerapkan migrasi. Email dan username
pelanggan harus unik; gunakan nilai lain ketika mencoba membuat pelanggan berikutnya.
Service fitur lainnya masih menjadi fondasi untuk dilengkapi tim. Status per domain dan
batas pekerjaan terdapat di [ARCHITECTURE.md](docs/ARCHITECTURE.md); seluruh tugas target
anggota terdapat di [TEAM_TASKS.md](docs/TEAM_TASKS.md).

## Pengujian

```bash
ruff check .
ruff format --check .
pytest tests/unit
createdb -h 127.0.0.1 -p 5432 -U postgres cinema_ticketing_test
DATABASE_URL=postgresql://postgres@127.0.0.1:5432/cinema_ticketing_test python -m scripts.migrate
TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:5432/cinema_ticketing_test pytest
```

Integration test dilewati jika `TEST_DATABASE_URL` tidak tersedia. Jika diatur, database
harus sudah dimigrasikan; kegagalan koneksi atau skema membuat tes gagal. Gunakan database
terpisah dengan nama berakhiran `_test`. Fixture membungkus tes dengan transaksi luar dan
savepoint, lalu rollback.

## Migrasi SQL

```bash
# Tambahkan file berikutnya, misalnya migrations/0005_add_movie_language.sql.
python -m scripts.migrate
# Menjalankan ulang tidak mengulang migration yang sudah tercatat.
python -m scripts.migrate
```

Gunakan pola `NNNN_deskripsi.sql`, satu nomor unik per file. Runner mencatat filename dan
checksum dalam `system_ticketing_bioskop.schema_migrations`, mengunci proses migrasi dengan advisory lock, dan
menerapkan migration baru dalam satu transaksi. Kegagalan membatalkan seluruh batch.
File berisi DDL/DML biasa; jangan menambahkan BEGIN/COMMIT atau statement yang wajib
berjalan di luar transaksi, misalnya CREATE INDEX CONCURRENTLY.

Jangan mengubah file yang sudah diterapkan. Perubahan skema selanjutnya harus berupa
file SQL baru. Runner ini mendukung migrasi maju; pembalikan perubahan dibuat melalui
migration SQL baru yang ditinjau tim.

Jika tabel versi boilerplate Alembic sudah berada dalam schema tujuan, jalankan:

```bash
python -m pip install -e '.[dev]'
python -m scripts.migrate --adopt-alembic
```

Opsi tersebut mengenali revisi lama `0001`/`0002`, mencatat SQL padanannya, dan hanya
menjalankan migration yang belum ada. Tabel dan data dalam schema tujuan dipertahankan.
Tabel yang masih berada di `public` tidak otomatis dipindahkan; lihat panduan migrasi. URI lama
`postgresql+psycopg://` masih diterima untuk kompatibilitas; contoh baru memakai
`postgresql://`. SQLAlchemy dan Alembic tidak lagi menjadi dependency atau dipakai aplikasi.

Gunakan feature branch milik anggota dan PR ke `develop`; `main` menyimpan versi stabil.
Ikuti [workflow Git](docs/GIT_WORKFLOW.md) untuk review, proteksi branch, dan kondisi awal
remote. [Brief proyek](docs/Cinema%20Ticketing%20Management%20System.md) berisi target akhir
akademik, bukan daftar implementasi yang dinyatakan selesai.
