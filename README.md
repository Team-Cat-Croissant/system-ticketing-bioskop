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

## 4. Buat akun staf

Setelah migration `0007` diterapkan, atur `STAFF_ADMIN_DATABASE_URL` di terminal
operator ke URL akun PostgreSQL pemilik tabel staf di database yang sama. Buat akun
yang diperlukan. CLI akan meminta password 12–256 karakter secara interaktif.

```bash
uv run cinema-ticketing staff create --username kasir --role cashier
uv run cinema-ticketing staff create --username operasional --role operations_admin
uv run cinema-ticketing staff create --username manajer --role manager
```

Gunakan `staff deactivate --username USERNAME` untuk menonaktifkan akun dan mencabut
sesinya. Hapus variabel `STAFF_ADMIN_DATABASE_URL` dari terminal setelah selesai.

| Peran | Akses |
| --- | --- |
| Petugas / Kasir | Cari, tambah, dan edit pelanggan atau profil. Lihat katalog, buat atau batalkan reservasi, proses pembayaran, dan lihat tiket. |
| Admin Operasional | Kelola bioskop, studio, kursi, film, dan jadwal. Lihat booking, proses reservasi kedaluwarsa, dan kelola status atau penghapusan pelanggan. |
| Manajer | Baca laporan agregat. |

GUI dan CLI memeriksa izin di service. PostgreSQL mencatat identitas staf pada aksi
booking, pembayaran, penerbitan tiket, dan perubahan jadwal. Setup desktop ini memakai
koneksi database langsung pada komputer tepercaya. Untuk perangkat staf yang tidak
tepercaya, tempatkan service dan kredensial PostgreSQL di backend yang dikendalikan operator.

## 5. Isi data contoh (opsional)

```bash
uv run python -c "
from pathlib import Path
from cinema_ticketing.core.config import Settings
from cinema_ticketing.database.connection import Database

with Database(Settings.from_env()).transaction() as connection:
    connection.execute(Path('sql/dummy_data.sql').read_text(encoding='utf-8'), prepare=False)
"
```

## 6. Jalankan aplikasi

Gunakan GUI pada desktop dengan dukungan Tkinter, lalu masuk memakai akun staf.

```bash
uv run cinema-ticketing-gui
```

Kasir membuka **Jual Tiket**, memilih film, jadwal, dan kursi, lalu memeriksa
ringkasan. **Pelanggan umum** bisa langsung memesan. Untuk mencatat transaksi di
riwayat pelanggan terdaftar, pilih opsi pelanggan terdaftar dan masukkan emailnya.
Pilih **Bayar sekarang** atau **Simpan reservasi** untuk membayar nanti.

Jika Tkinter bermasalah di Linux, coba `uv sync --python /usr/bin/python3` dengan Python
sistem yang sudah mendukung Tkinter.

## Penggunaan CLI

Jalankan dari folder proyek. Untuk mengikuti contoh reservasi, isi data contoh pada
langkah 5. CLI meminta username dan password untuk setiap operasi data. Tambahkan
`--staff USERNAME` sebelum nama modul untuk mengisi username dari command. Hasil operasi
ditampilkan dalam format JSON.

```bash
uv run cinema-ticketing --help
uv run cinema-ticketing booking create --help
```

### Pilih jadwal dan kursi

Gunakan akun kasir untuk contoh reservasi dan pembayaran berikut.

```bash
uv run cinema-ticketing showtime list --limit 5
uv run cinema-ticketing showtime availability --showtime-id SHOWTIME_ID
```

Ganti `SHOWTIME_ID` dengan ID jadwal mendatang dan `SEAT_ID` dengan ID kursi yang
memiliki `is_reserved: false`.

### Buat reservasi dan simulasikan pembayaran

```bash
uv run cinema-ticketing booking create --walk-in --showtime-id SHOWTIME_ID --seat-ids SEAT_ID
```

Untuk pelanggan terdaftar, cari ID lewat `uv run cinema-ticketing customer list --limit 5`
dan ganti `--walk-in` dengan `--customer-id CUSTOMER_ID`.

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

Gunakan akun manajer. Ganti `FROM_ISO` dan `TO_ISO` dengan waktu berformat
`YYYY-MM-DDT00:00:00+07:00` untuk WIB.
Untuk melihat pembayaran hari ini, gunakan awal hari ini dan awal hari besok.

```bash
uv run cinema-ticketing report revenue --from FROM_ISO --to TO_ISO
```

Laporan lain tersedia lewat `report tickets`, `report occupancy`, dan `report payment-success`
dengan argumen waktu yang sama.

Okupansi historis memakai kapasitas saat jadwal mulai. Jadwal mendatang memakai
kapasitas saat ini. Untuk jadwal sebelum pencatatan dimulai, jumlah tiket terjual
tetap tampil dan kapasitas ditandai **Tidak diketahui**. Di CLI, kapasitas dan
rasio tampil sebagai `null` untuk jadwal tersebut.

## Unit test

Jalankan suite dari folder proyek. Test memakai mock untuk service dan koneksi database,
sehingga dapat berjalan tanpa PostgreSQL.

```bash
uv run --locked --extra dev python -m pytest -q
```

Pytest melewati test widget jika Tkinter atau display tidak tersedia. Di Linux tanpa
desktop, pasang Tkinter untuk Python sistem dan Xvfb, lalu gunakan perintah CI ini.

```bash
xvfb-run -a uv run --locked --extra dev --python /usr/bin/python3 -m pytest -q
```
