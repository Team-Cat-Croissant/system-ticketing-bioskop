# Cinema Ticketing Management System

Boilerplate aplikasi desktop untuk proyek **Sistem Basis Data & Pemrograman Berorientasi
Objek**. Python 3.11+, Tkinter + ttk, PostgreSQL, SQLAlchemy 2.0, Alembic, dan Pytest.

## Menjalankan proyek

Jalankan dari direktori repository `system-ticketing-bioskop`.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
cp .env.example .env
docker compose up -d --wait
alembic upgrade head
python -m scripts.seed
cinema-ticketing --check-db
cinema-ticketing
```

Windows: aktifkan venv menggunakan `.venv\Scripts\activate`. Jika memakai `uv`, buat venv
dengan `uv venv`, lalu instal menggunakan `uv pip install -e '.[dev]'`.

Tkinter merupakan paket sistem, bukan dependency pip. Pada Ubuntu/Debian gunakan
`sudo apt install python3-tk` untuk versi Python yang dipakai. Gunakan instalasi Python
dengan dukungan Tk dan sesi desktop aktif untuk membuka GUI.

Compose menyediakan PostgreSQL 16 pada **localhost:5433**, database aplikasi
`cinema_ticketing`, dan database tes `cinema_ticketing_test`. Kredensial di `.env.example`
khusus pengembangan lokal. Jika PostgreSQL sudah tersedia, cukup sesuaikan `DATABASE_URL`
dan `TEST_DATABASE_URL`, tanpa menjalankan Docker. Database tes dibuat oleh skrip init
Compose ketika volume pertama kali diinisialisasi; pada volume lama buat database tes
secara terpisah.

GUI dapat dibuka sebelum database tersedia; tombol pelanggan memerlukan koneksi dan
migrasi. `--check-db` hanya memeriksa koneksi, bukan kelengkapan skema. Aplikasi tidak
membuat tabel otomatis saat startup.

## Struktur dan pembagian tugas

```text
src/cinema_ticketing/
├── main.py                 # Entry point GUI dan pemeriksaan koneksi
├── core/                   # Settings, exception, enum status
├── database/               # Base, registry model, engine, session
├── shared/                 # Repository ABC, service dasar, validasi, frame GUI
├── modules/
│   ├── customers/          # Anggota 1: Customer, Profile, fondasi
│   ├── cinemas/            # Anggota 2: Cinema, Studio, Seat
│   ├── movies/             # Anggota 2: Movie, Showtime
│   ├── bookings/           # Anggota 3: Booking, Ticket
│   ├── payments/           # Anggota 4: Payment
│   └── reports/            # Anggota 4: query laporan, tanpa tabel baru
└── ui/                     # Window utama dan delapan tab navigasi
migrations/                 # Versi skema Alembic
sql/                        # Referensi query SQL dan trigger
scripts/                    # Seed dan inisialisasi database tes
tests/unit/                 # Validasi dan konfigurasi
tests/integration/          # Transaksi dan constraint PostgreSQL
docs/                       # Brief dan panduan kontribusi
```

Alur: **GUI → Service → Repository → SQLAlchemy → PostgreSQL**.
Setiap modul domain memiliki `models.py`, `repository.py`, `service.py`, dan `views.py`.

## Cakupan boilerplate

Sudah tersedia:

- Sepuluh model ORM dan relasinya, timestamp, `NUMERIC(14,2)` untuk uang, enum status,
  foreign key, unique dan check constraint.
- Migrasi awal serta partial unique index yang mencegah dua tiket aktif pada kursi dan
  jadwal yang sama. Status `reserved` dan `paid` dianggap aktif.
- Trigger yang memvalidasi studio kursi terhadap jadwal, serta menolak pemindahan
  kursi/jadwal ke studio lain setelah direferensikan tiket.
- Batas transaksi commit/rollback di `Database.transaction()`. Repository tidak commit.
- Repository abstrak dan implementasi SQLAlchemy, service dasar list/get, validasi input.
- Contoh tambah dan daftar pelanggan melalui GUI, termasuk normalisasi email/telepon
  dan penanganan email duplikat. Maksimal 100 pelanggan ditampilkan pada contoh GUI.
- Delapan tab navigasi. Tab selain Customer masih berupa placeholder yang ditandai.
- Seed data lokal yang dapat dijalankan ulang, tes dasar, dan workflow CI.

Belum diimplementasikan: CRUD lengkap seluruh modul, edit/nonaktifkan pelanggan dan
CRUD profil, bentrok rentang jadwal, form pemilihan kursi, lifecycle booking dan expiry,
checkout, simulasi pembayaran, riwayat tiket, laporan, serta pengujian seluruh skenario
bisnis brief. Service modul selain customer baru menyediakan operasi baca. Tambahkan
aturan bisnis di service, bukan di view atau repository. `is_active` disediakan sebagai
fondasi soft delete; filtering dan aturan penonaktifan perlu diselesaikan per modul.

Expiry tidak terjadi otomatis ketika waktu lewat: service booking nantinya harus mengubah
status booking **dan tiket** secara atomik agar kursi dapat dipesan ulang. Service pembayaran
juga harus memperbarui payment, booking, dan semua tiket dalam transaksi yang sama.
Contoh GUI memakai panggilan database sinkron; pengembangan berikutnya dapat memindahkan
operasi lambat ke worker dengan session tersendiri dan pembaruan UI melalui `after()`.

## Pengujian

```bash
ruff check .
ruff format --check .
pytest tests/unit
# Gunakan database terpisah dengan nama berakhiran _test:
DATABASE_URL=postgresql+psycopg://cinema:cinema@localhost:5433/cinema_ticketing_test alembic upgrade head
pytest
```

Integration test dilewati jika `TEST_DATABASE_URL` tidak tersedia. Jika diatur, database
harus sudah dimigrasikan; kegagalan koneksi atau skema akan membuat tes gagal. Fixture
membungkus setiap tes dalam transaksi luar dengan savepoint, lalu rollback. Jangan
menggunakan database aplikasi untuk integration test.

## Migrasi dan kontribusi

```bash
alembic revision --autogenerate -m "describe schema change"
# Review upgrade/downgrade sebelum dijalankan.
alembic upgrade head
alembic check
```

Migrasi harus menyimpan definisi skema versi tersebut; jangan mengimpor metadata model
terkini untuk `create_all()` dari dalam migration. Trigger tidak terdeteksi autogenerate,
sehingga perubahannya harus ditulis manual melalui migration baru.

Gunakan feature branch sesuai brief dan PR ke `develop`; `main` menyimpan versi stabil.
Lihat [panduan pengembangan](docs/DEVELOPMENT.md) dan
[brief proyek](docs/Cinema%20Ticketing%20Management%20System.md).

Referensi: [transaksi SQLAlchemy](https://docs.sqlalchemy.org/en/20/orm/session_basics.html)
dan [migrasi Alembic](https://alembic.sqlalchemy.org/en/latest/tutorial.html).
