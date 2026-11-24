# Cinema Ticketing Management System

Aplikasi desktop Tkinter dan CLI untuk mengelola bioskop, jadwal tayang, reservasi kursi,
simulasi pembayaran, dan laporan. Proyek menggunakan Python 3.11+ dan PostgreSQL.

## 1. Pasang uv dan siapkan proyek

Jika `uv` belum terpasang, gunakan perintah sesuai sistem operasi.
[Panduan instalasi uv](https://docs.astral.sh/uv/getting-started/installation/)

Linux atau macOS:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Windows PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Buka terminal baru, lalu jalankan perintah berikut. Jika repo sudah ada, langsung masuk
ke folder proyek dan jalankan `uv sync`.

```bash
uv --version
git clone https://github.com/Team-Cat-Croissant/system-ticketing-bioskop.git
cd system-ticketing-bioskop
uv sync
```

## 2. Siapkan PostgreSQL dan .env

Salin `.env.example` ke `.env` jika file tersebut belum ada.

```bash
cp .env.example .env
```

Di PowerShell, gunakan `Copy-Item .env.example .env`.

### Opsi A. Jalankan PostgreSQL dengan Docker

Pasang dan jalankan Docker terlebih dahulu. [Panduan instalasi Docker](https://docs.docker.com/get-docker/)

```bash
docker compose up -d --wait
```

Isi `.env` dengan URL berikut.

```dotenv
DATABASE_URL=postgresql://cinema:cinema@127.0.0.1:5433/cinema_ticketing
```

Jika sebelumnya sudah membuat kontainer PostgreSQL yang berjalan di port `5433`,
gunakan koneksi yang sudah ada.

### Opsi B. Gunakan PostgreSQL lokal

Jalankan server PostgreSQL dan buat database `cinema_ticketing`. Contoh dengan perintah
`createdb` yang tersedia bersama PostgreSQL. [Unduh PostgreSQL](https://www.postgresql.org/download/)

```bash
createdb -h 127.0.0.1 -p 5432 -U postgres cinema_ticketing
```

Isi `.env` sesuai user, kata sandi, dan port PostgreSQL lokal.

```dotenv
DATABASE_URL=postgresql://postgres:PASSWORD@127.0.0.1:5432/cinema_ticketing
```

## 3. Terapkan migration

Jalankan langkah ini saat menyiapkan database baru atau ketika ada migration baru.
GUI dan CLI memakai skema yang sudah disiapkan.

```bash
uv run python -c "
from pathlib import Path
from cinema_ticketing.core.config import Settings
from cinema_ticketing.database.connection import Database
from cinema_ticketing.database.migrations import apply_migrations

applied = apply_migrations(Database(Settings.from_env()), Path('migrations'))
print(', '.join(applied) or 'Skema sudah terbaru.')
"
uv run cinema-ticketing --check-db
```

Jika koneksi berhasil, CLI menampilkan `Koneksi PostgreSQL berhasil.`.
[Daftar migration](sql/README.md)

## 4. Isi data contoh (opsional)

```bash
uv run python -c "
from pathlib import Path
from cinema_ticketing.core.config import Settings
from cinema_ticketing.database.connection import Database

with Database(Settings.from_env()).transaction() as connection:
    connection.execute(Path('sql/dummy_data.sql').read_text(encoding='utf-8'), prepare=False)
"
```

## 5. Jalankan aplikasi

Gunakan GUI pada desktop dengan dukungan Tkinter.

```bash
uv run cinema-ticketing-gui
```

Jika Tkinter bermasalah di Linux, coba `uv sync --python /usr/bin/python3` dengan Python
sistem yang sudah mendukung Tkinter.

## Penggunaan CLI

Jalankan dari folder proyek. Untuk mengikuti contoh reservasi, isi data contoh pada
langkah 4. CLI menampilkan hasil dalam format JSON.

```bash
uv run cinema-ticketing --help
uv run cinema-ticketing booking create --help
```

### Pilih pelanggan, jadwal, dan kursi

```bash
uv run cinema-ticketing customer list --limit 5
uv run cinema-ticketing showtime list --limit 5
uv run cinema-ticketing showtime availability --showtime-id SHOWTIME_ID
```

Ganti `CUSTOMER_ID` dengan `customer_id` pelanggan aktif, `SHOWTIME_ID` dengan
`showtime_id` jadwal mendatang, dan `SEAT_ID` dengan `seat_id` kursi yang memiliki
`is_reserved: false`.

### Buat reservasi dan simulasikan pembayaran

```bash
uv run cinema-ticketing booking create --customer-id CUSTOMER_ID --showtime-id SHOWTIME_ID --seat-ids SEAT_ID
```

Ambil `booking_id` dan `total_amount` dari objek `booking` pada hasil reservasi.
Gunakan keduanya untuk mengganti `BOOKING_ID` dan `TOTAL_AMOUNT`.
Reservasi memerlukan jadwal berbayar. Masa berlaku berakhir saat batas reservasi
tercapai atau penayangan dimulai, sesuai waktu yang lebih dulu.

```bash
uv run cinema-ticketing payment process --booking-id BOOKING_ID --amount TOTAL_AMOUNT --method CASH --result success
uv run cinema-ticketing payment history --booking-id BOOKING_ID
uv run cinema-ticketing ticket list-by-booking --booking-id BOOKING_ID
```

Pembayaran sukses mengubah booking menjadi `PAID` dan tiket menjadi `ISSUED`.
Jadwal yang memiliki booking lunas tidak dapat dibatalkan.
Bioskop, studio, dan kursi dengan reservasi aktif atau booking lunas pada jadwal yang masih
berjalan atau mendatang tidak dapat dinonaktifkan. Jadwal hanya dapat ditandai selesai setelah
waktu tayang berakhir.

### Lihat laporan

Ganti `FROM_ISO` dan `TO_ISO` dengan waktu berformat `YYYY-MM-DDT00:00:00+07:00` untuk WIB.
Untuk melihat pembayaran hari ini, gunakan awal hari ini dan awal hari besok.

```bash
uv run cinema-ticketing report revenue --from FROM_ISO --to TO_ISO
```

Laporan lain tersedia lewat `report tickets`, `report occupancy`, dan `report payment-success`
dengan argumen waktu yang sama.
