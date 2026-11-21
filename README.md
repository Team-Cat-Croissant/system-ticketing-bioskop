# Cinema Ticketing Management System

Proyek **Sistem Basis Data & Pemrograman Berorientasi Objek** menggunakan Python 3.11+,
PostgreSQL, psycopg 3, dan Pytest. Aplikasi menyediakan **CLI** dan **GUI desktop Tkinter + ttk**
yang memakai service Python yang sama. Semua query menggunakan SQL eksplisit, tanpa ORM
atau query builder.

**Fitur yang sudah dapat digunakan:** CRUD customer dan profile, pencarian, pagination,
detail customer beserta profile, aktif/nonaktif pelanggan, serta create/update gabungan
dalam satu transaksi. Implementasi customer/profile telah digabungkan ke `main` bersama
perubahan cinema/studio/seat dan booking/ticket.

Service cinema/studio/seat, movie/showtime, reservasi, pembatalan, expiry, serta kontrak
status booking/ticket sudah tersedia melalui API Python. CLI menyediakan operasi
**customer, profile, cinema, studio, seat, movie, showtime, booking, ticket, payment,
dan report**. Simulasi pembayaran sukses/gagal, retry, riwayat percobaan, transaksi atomik
payment → booking → ticket, serta laporan pendapatan/tiket/okupansi/payment sudah
tersedia. Lihat [panduan payment dan laporan](docs/PAYMENTS.md).

**Status integrasi `main` — 21 November 2026:**

| Bagian | API Python dan CLI | GUI desktop | Penanggung jawab |
|---|---|---|---|
| Fondasi aplikasi dan Customer/Profile | Tersedia | Tersedia: navigasi, CRUD, pencarian, pagination, detail, aktif/nonaktif | Yusep |
| Cinema/Studio/Seat dan Movie/Showtime | Tersedia | Menu penanda; halaman belum diimplementasikan | Falih |
| Booking/Ticket | Tersedia | Menu penanda; halaman belum diimplementasikan | Adam |
| Payment | Tersedia | Tersedia: simulasi sukses/gagal, retry, detail, riwayat | Dimas |
| Reports | Tersedia | Tersedia: empat laporan dengan filter tanggal WIB | Dimas |

GUI Customer/Profile dan Payment/Reports sudah masuk `main`. Pembuatan master data dan
reservasi masih dilakukan melalui CLI/API Python sampai GUI Falih dan Adam tersedia.
Rincian ownership, tahap GUI, dan review tim ada di [pembagian tugas](docs/TEAM_TASKS.md).

- [Instalasi dan konfigurasi](#instalasi-dan-konfigurasi)
- [GUI desktop Tkinter](#gui-desktop-tkinter)
- [Demo tanpa menyimpan data](#demo-tanpa-menyimpan-data)
- [Contoh penggunaan](#contoh-penggunaan)
- [Daftar seluruh action CLI](#daftar-seluruh-action-cli)
- [Error dan pemecahan masalah](#error-dan-pemecahan-masalah)
- [Pengujian](#pengujian)
- [Struktur proyek dan panduan tim](#struktur-proyek-dan-panduan-tim)

## Instalasi dan konfigurasi

Siapkan Python **3.11 atau lebih baru** dan server PostgreSQL yang sudah berjalan.
Untuk GUI, instalasi Python juga harus mendukung Tkinter dan memiliki desktop/display aktif.
Jalankan semua perintah berikut dari root repository `system-ticketing-bioskop`.

### 1. Ambil source code

Untuk instalasi baru, clone branch `main` yang berisi hasil integrasi:

```bash
git clone --branch main https://github.com/Team-Cat-Croissant/system-ticketing-bioskop.git
cd system-ticketing-bioskop
```

Jika repository sudah tersedia secara lokal, gunakan folder tersebut.

### 2. Buat virtual environment dan instal dependency

Linux/macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
```

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

Aktifkan kembali virtual environment setiap membuka terminal baru. Jika menggunakan
`uv`, alternatifnya adalah `uv venv`, aktivasi venv, lalu `uv pip install -e '.[dev]'`.

### 3. Atur koneksi PostgreSQL

Jika belum memiliki `.env`, salin `.env.example` menjadi `.env`:

```bash
cp .env.example .env
```

Di PowerShell, gunakan `Copy-Item .env.example .env`. Jika `.env` sudah ada, edit file
tersebut sesuai koneksi lokal. Contoh konfigurasi bawaan:

```dotenv
APP_NAME="Cinema Ticketing Management System"
DATABASE_URL=postgresql://postgres@127.0.0.1:5432/postgres
```

Sesuaikan user, password, host, port, dan nama database. Bila PostgreSQL memakai password,
formatnya adalah `postgresql://USER:PASSWORD@HOST:PORT/DATABASE`.
Database tujuan harus sudah tersedia; schema **`system_ticketing_bioskop`** dibuat oleh migration.

Sebagai alternatif server PostgreSQL lokal, gunakan Compose dari repository:

```bash
docker compose up -d --wait
```

Lalu ubah `.env` menjadi `DATABASE_URL=postgresql://cinema:cinema@localhost:5433/cinema_ticketing`.
Kredensial tersebut khusus lingkungan pengembangan Compose.

### 4. Jalankan migration dan periksa koneksi

```bash
python -m scripts.migrate
python -m cinema_ticketing --check-db
python -m cinema_ticketing --help
```

Koneksi yang berhasil menampilkan `Koneksi PostgreSQL berhasil.`. `--check-db` hanya
memeriksa koneksi; jalankan migration terlebih dahulu agar tabel tersedia.
Migration dapat dijalankan ulang dan hanya menerapkan file yang belum tercatat.

Seed bersifat opsional, berisi customer `demo`, cinema/studio, kursi, dan film contoh:

```bash
python -m scripts.seed
```

Untuk data dummy laporan progres yang mencakup master data, jadwal, booking, tiket,
payment, dan contoh agregasi laporan:

```bash
python -m scripts.seed_dummy
```

Dataset berisi 8 customer, 6 profile, 2 bioskop, 4 studio, 96 kursi, 4 film, 12 jadwal,
12 booking, 24 tiket, dan 5 payment. Empat booking berstatus PAID dengan payment SUCCESS dan
tiket ISSUED, empat PENDING dengan tiket RESERVED, dua CANCELLED, dua EXPIRED, dan satu
payment FAILED pada booking PENDING. Aman dijalankan ulang tanpa menggandakan data atau
mengembalikan perubahan data/status. Rincian dan query untuk melihatnya tersedia di
[panduan data dummy](docs/DUMMY_DATA.md).

Lihat [panduan migration](docs/MIGRATIONS.md) untuk instalasi lama, adopsi Alembic,
pemeriksaan schema, dan konfigurasi database tes.

## GUI desktop Tkinter

Setelah instalasi dependency, konfigurasi `.env`, dan migration, periksa dukungan Tkinter
lalu jalankan GUI dari root repository:

```bash
python -m tkinter
python -m cinema_ticketing.gui
```

`python -m tkinter` membuka jendela pemeriksaan; tutup jendela tersebut sebelum menjalankan
aplikasi. Tkinter disediakan oleh instalasi Python/OS, bukan paket pip. Di Linux, pasang
paket Tkinter/Tk sesuai distribusi jika modul belum tersedia.

Alternatif: jalankan `cinema-ticketing-gui` setelah `python -m pip install -e '.[dev]'`.
Perintah CLI tetap memakai `python -m cinema_ticketing`.

| Menu GUI | Operasi yang tersedia |
|---|---|
| Customer & Profile | Daftar/pencarian, pagination, tambah/edit customer dan profil, detail, aktif/nonaktif, hapus customer atau profil |
| Pembayaran | Daftar seluruh percobaan, filter ID booking, detail, simulasi sukses/gagal, dan retry |
| Laporan | Pendapatan harian, tiket per film, okupansi per jadwal, dan rasio keberhasilan pembayaran |

Untuk mencoba pembayaran melalui GUI:

1. Buat customer, jadwal mendatang, dan reservasi melalui CLI/API Python; simpan ID booking.
2. Buka **Pembayaran → + Pembayaran**, isi ID, lalu **Muat booking**. Nominal otomatis
   mengikuti total booking.
3. Pilih metode dan hasil simulasi, lalu **Proses simulasi**. Hasil gagal tercatat dan
   dapat di-retry; hasil sukses mengubah booking menjadi `PAID` dan tiket menjadi `ISSUED`.
4. Buka **Laporan**, pilih jenis dan rentang tanggal, lalu **Tampilkan**.

Filter tanggal GUI memakai WIB dan mencakup tanggal akhir. Pendapatan harian dikelompokkan
per hari UTC sesuai service, sedangkan waktu jadwal pada laporan okupansi ditampilkan
dalam WIB. Header dan keterangan laporan menjelaskan dasar waktunya.

Operasi GUI menyimpan perubahan ke database `.env`; pembayaran merupakan simulasi tanpa
penagihan uang sungguhan. Pekerjaan database berjalan di worker agar jendela tetap responsif.

Jika memakai environment `.venv-gui` yang dibuat dengan Python sistem, jalankan di Linux:

```bash
.venv-gui/bin/python -m cinema_ticketing.gui
```

Environment lokal tidak disertakan dalam repository. Lihat [panduan GUI](docs/GUI.md)
untuk membuatnya, mengatasi masalah Tk/X11 pada Python standalone lama, serta mempelajari
kontrak integrasi halaman dan pembagian pekerjaan.

## Demo tanpa menyimpan data

Setelah instalasi dan migration, jalankan:

```bash
python -m scripts.demo_customers
python -m scripts.demo_payment_report
```

Demo customer menjalankan create/update customer dan profile, pencarian, aktif/nonaktif,
penolakan profile ganda, serta penghapusan. Demo payment/report menjalankan reservasi,
payment sukses, payment gagal, retry, dan keempat laporan. Seluruh perubahan demo
di-rollback saat selesai; nomor sequence PostgreSQL dapat tetap bertambah.

## Contoh penggunaan

Bentuk umum perintah:

```text
python -m cinema_ticketing <modul> <action> [argumen]
```

Perintah yang setara dapat dijalankan dengan `cinema-ticketing ...` atau
`python src/cinema_ticketing/main.py ...`. Seluruh contoh berikut menggunakan
`python -m cinema_ticketing` dan menyimpan perubahan ke database yang diatur di `.env`.

### 1. Buat customer sekaligus profile

```bash
python -m cinema_ticketing customer create-with-profile \
  --username yusep \
  --email yusep@example.com \
  --phone +6281234567890 \
  --full-name "Yusep" \
  --description "Proyek bioskop" \
  --about "Mahasiswa PBO"
```

Di PowerShell, tulis perintah dalam satu baris atau gunakan backtick sebagai pengganti
backslash untuk melanjutkan baris. Username dan email harus unik; gunakan nilai berbeda
jika customer tersebut sudah pernah dibuat.

Contoh hasil JSON; ID dan waktu mengikuti database masing-masing:

```json
{
  "customer": {
    "customer_id": 1,
    "username": "yusep",
    "email": "yusep@example.com",
    "phone": "+6281234567890",
    "created_at": "2026-10-26T10:00:00+07:00",
    "is_active": true
  },
  "profile": {
    "profile_id": 1,
    "customer_id": 1,
    "full_name": "Yusep",
    "description": "Proyek bioskop",
    "about": "Mahasiswa PBO",
    "created_at": "2026-10-26T10:00:00+07:00"
  }
}
```

**Ganti `--customer-id 1` pada contoh berikut dengan `customer.customer_id` dari hasil create.**
Semua operasi profile juga memakai **customer ID**, bukan profile ID.

### 2. Lihat dan cari customer

```bash
python -m cinema_ticketing customer list --limit 20 --offset 0
python -m cinema_ticketing customer get --customer-id 1
python -m cinema_ticketing customer detail --customer-id 1
python -m cinema_ticketing customer find-email --email yusep@example.com
python -m cinema_ticketing customer search --query yus --active true --limit 20 --offset 0
python -m cinema_ticketing profile get --customer-id 1
```

`get` mengembalikan customer; `detail` menyertakan profile atau `null` bila belum ada.
`find-email` mencari email persis setelah normalisasi, sedangkan `search` mencari bagian
username/email tanpa membedakan huruf besar/kecil. Karakter `%` dan `_` dicari secara literal.

Filter pencarian `--active` menerima `true`, `false`, atau `all` (default). `list`
mencakup customer aktif dan nonaktif. Default pagination: limit `100`, offset `0`;
limit yang diizinkan `1–1000`. Hasil diurutkan berdasarkan customer ID.

### 3. Ubah data

**Update mengganti seluruh field input.** Saat update customer, `--phone` yang tidak
diberikan mengosongkan nomor telepon. Saat update profile, field profile yang tidak
diberikan dikosongkan menjadi `null`. Sertakan nilai yang ingin dipertahankan.

Ubah customer saja; profile tetap dipertahankan:

```bash
python -m cinema_ticketing customer update \
  --customer-id 1 --username yusep --email yusep@example.com --phone +6281234567890
```

Ubah profile saja:

```bash
python -m cinema_ticketing profile update \
  --customer-id 1 --full-name "Yusep" --description "Proyek bioskop" --about "Profil diperbarui"
```

Ubah customer dan profile dalam satu transaksi:

```bash
python -m cinema_ticketing customer update-with-profile \
  --customer-id 1 --username yusep --email yusep@example.com --phone +6281234567890 \
  --full-name "Yusep" --description "Proyek bioskop" --about "Mahasiswa PBO"
```

Jika customer belum memiliki profile, `update-with-profile` membuatnya. Jika salah satu
penulisan gagal, seluruh perubahan customer dan profile pada operasi tersebut di-rollback.

### 4. Nonaktifkan atau aktifkan customer

```bash
python -m cinema_ticketing customer deactivate --customer-id 1
python -m cinema_ticketing customer search --query yus --active false
python -m cinema_ticketing customer activate --customer-id 1
python -m cinema_ticketing customer set-active --customer-id 1 --active true
```

Penonaktifan mempertahankan data customer, profile, dan riwayat transaksi. Service booking
menolak reservasi baru untuk customer nonaktif.

### 5. Buat customer tanpa profile, lalu tambahkan profile

Alur alternatif ini membuat customer baru yang berbeda dari contoh sebelumnya:

```bash
python -m cinema_ticketing customer create --username pelanggan_baru --email baru@example.com
```

Ambil `customer_id` langsung dari JSON hasil create. Contoh berikut mengasumsikan ID
customer baru adalah `2`; sesuaikan dengan hasil sebenarnya:

```bash
python -m cinema_ticketing profile create --customer-id 2 --full-name "Pelanggan Baru"
python -m cinema_ticketing profile get --customer-id 2
```

Satu customer hanya boleh memiliki satu profile. Jika sudah ada, gunakan `profile update`.

### 6. Hapus profile atau customer

```bash
python -m cinema_ticketing profile delete --customer-id 2
python -m cinema_ticketing customer delete --customer-id 2
```

`profile delete` hanya menghapus profile. `customer delete` menghapus customer beserta
profile dalam satu transaksi. Customer yang memiliki riwayat booking tidak dapat dihapus;
gunakan `deactivate` untuk menonaktifkannya sambil mempertahankan histori.

### 7. Kelola bioskop, studio, dan denah kursi

```bash
# Tambah cabang bioskop baru
python -m cinema_ticketing cinema create --name "Grand Mall Cinema" --address "Jl. Boulevard No. 1" --city "Jakarta"

# Tambah studio di bioskop (cinema ID: 1)
python -m cinema_ticketing studio create --cinema-id 1 --studio-name "Studio 1" --studio-type "IMAX"

# Buat denah kursi otomatis baris A sampai D, masing-masing 10 kursi
python -m cinema_ticketing seat generate --studio-id 1 --rows "A-D" --seats-per-row 10 --seat-class "REGULAR"

# Tampilkan struktur denah kursi studio
python -m cinema_ticketing studio layout --studio-id 1

# Nonaktifkan bioskop (cascade soft-delete: bioskop, seluruh studio, dan kursinya nonaktif bersama)
python -m cinema_ticketing cinema deactivate --cinema-id 1
```

### 8. Kelola katalog film, jadwal tayang, dan ketersediaan kursi

```bash
# Tambah film baru ke katalog
python -m cinema_ticketing movie create --title "Inception" --duration-minutes 148 --genre "Sci-Fi" --age-rating "13+"

# Cari film aktif berdasarkan judul
python -m cinema_ticketing movie list --search "Inception"

# Buat jadwal tayang (ends_at otomatis dihitung: starts_at + 148 menit)
python -m cinema_ticketing showtime create \
  --movie-id 1 \
  --studio-id 1 \
  --starts-at "2026-12-01T14:00:00+07:00" \
  --base-price 50000

# Lihat ketersediaan kursi real-time jadwal (is_reserved berdasarkan tiket aktif)
python -m cinema_ticketing showtime availability --showtime-id 1

# Batalkan jadwal penayangan (otomatis membebaskan slot waktu studio)
python -m cinema_ticketing showtime cancel --showtime-id 1
```

### 9. Reservasi booking dan lihat tiket

Gunakan ID customer aktif, jadwal mendatang, dan kursi aktif dari studio jadwal yang sama.
Ganti ID contoh dengan hasil perintah sebelumnya:

```bash
python -m cinema_ticketing booking create \
  --customer-id 1 --showtime-id 1 --seat-ids 1 2 --expires-in-minutes 15
python -m cinema_ticketing booking detail --booking-id 1
python -m cinema_ticketing booking list --customer-id 1 --limit 20 --offset 0
python -m cinema_ticketing ticket list-by-booking --booking-id 1
python -m cinema_ticketing ticket list-by-showtime --showtime-id 1
python -m cinema_ticketing booking validate-payable --booking-id 1
python -m cinema_ticketing booking cancel --booking-id 1
python -m cinema_ticketing booking expire-stale --limit 100
```

Reservasi membuat booking `PENDING` dan tiket `RESERVED` dalam satu transaksi, maksimal
10 kursi unik. Durasi hold 1–60 menit (default 15). Kode booking dibuat otomatis atau
ditetapkan lewat `--booking-code`; gunakan `booking find-code --booking-code KODE` untuk
mencarinya. `cancel` membebaskan kursi. `expire` dan `expire-stale` hanya mengakhiri
reservasi yang batas waktunya sudah lewat berdasarkan waktu saat ini.
`expire-stale` menghasilkan JSON `{"expired_count": N}` dan memproses maksimal `--limit`
booking per pemanggilan; jalankan berkala sesuai kebutuhan.

`validate-payable` hanya memeriksa kelayakan pembayaran. Proses pembayaran dilakukan oleh
modul `payment`, dan daftar tiket mencakup seluruh status; gunakan
`showtime availability` untuk memeriksa kursi tersedia. Lihat [panduan booking](docs/BOOKINGS.md).

### Payment dan laporan

```bash
# Gunakan booking PENDING yang belum kedaluwarsa; nominal harus sama dengan totalnya.
# Simulasikan kegagalan terlebih dahulu, lalu periksa riwayat.
python -m cinema_ticketing payment process \
  --booking-id 1 --amount 100000 --method CARD --result failed
python -m cinema_ticketing payment history --booking-id 1
# Retry sukses pada booking yang sama.
python -m cinema_ticketing payment process \
  --booking-id 1 --amount 100000 --method CARD --result success
python -m cinema_ticketing payment get --payment-id 1
python -m cinema_ticketing payment list --limit 20

# Laporan memakai rentang waktu ISO-8601 dengan timezone.
python -m cinema_ticketing report revenue \
  --from 2026-11-01T00:00:00+07:00 --to 2026-12-01T00:00:00+07:00
python -m cinema_ticketing report tickets \
  --from 2026-11-01T00:00:00+07:00 --to 2026-12-01T00:00:00+07:00
python -m cinema_ticketing report occupancy \
  --from 2026-11-01T00:00:00+07:00 --to 2026-12-01T00:00:00+07:00
python -m cinema_ticketing report payment-success \
  --from 2026-11-01T00:00:00+07:00 --to 2026-12-01T00:00:00+07:00
```

Pembayaran sukses menulis satu payment `SUCCESS` dan mengubah booking menjadi `PAID`
serta seluruh tiket menjadi `ISSUED` dalam transaksi yang sama. Percobaan gagal hanya
mencatat payment `FAILED` sehingga booking tetap `PENDING` dan dapat di-retry. Satu booking
hanya boleh memiliki satu payment `SUCCESS`. Nominal harus sama dengan `total_amount`
booking; aturan ini dijaga service dan trigger database. Detail API, laporan, dan bukti
pengujian ada di [panduan payment](docs/PAYMENTS.md).

## Daftar seluruh action CLI

Tambahkan awalan `python -m cinema_ticketing` sebelum modul dan action pada tabel berikut.
Notasi `[]` menunjukkan argumen opsional; tanda tersebut tidak diketik di terminal.

| Modul dan action | Argumen |
|---|---|
| `customer create` | `--username USER --email EMAIL [--phone PHONE]` |
| `customer list` | `[--limit 100] [--offset 0]` |
| `customer get` | `--customer-id ID` |
| `customer detail` | `--customer-id ID` |
| `customer find-email` | `--email EMAIL` |
| `customer search` | `--query TEXT [--active all] [--limit 100] [--offset 0]` |
| `customer update` | `--customer-id ID --username USER --email EMAIL [--phone PHONE]` |
| `customer delete` | `--customer-id ID` |
| `customer activate` | `--customer-id ID` |
| `customer deactivate` | `--customer-id ID` |
| `customer set-active` | `--customer-id ID --active true` (atau `false`) |
| `customer create-with-profile` | Argumen `customer create`, ditambah field profile opsional |
| `customer update-with-profile` | Argumen `customer update`, ditambah field profile opsional |
| `profile create` | `--customer-id ID`, ditambah field profile opsional |
| `profile get` | `--customer-id ID` |
| `profile update` | `--customer-id ID`, ditambah field profile opsional |
| `profile delete` | `--customer-id ID` |
| `cinema create` | `--name NAME --address ADDRESS [--city CITY]` |
| `cinema list` | `[--city CITY] [--limit 100] [--offset 0]` |
| `cinema get` | `--cinema-id ID` |
| `cinema update` | `--cinema-id ID [--name NAME] [--address ADDRESS] [--city CITY]` |
| `cinema deactivate` | `--cinema-id ID` (cascade soft-delete) |
| `studio create` | `--cinema-id ID --studio-name NAME [--studio-type REGULAR]` |
| `studio list` | `--cinema-id ID [--active true|all]` |
| `studio get` | `--studio-id ID` |
| `studio update` | `--studio-id ID [--studio-name NAME] [--studio-type TYPE]` |
| `studio deactivate` | `--studio-id ID` |
| `studio layout` | `--studio-id ID` |
| `seat create` | `--studio-id ID --seat-row ROW --seat-number NUMBER [--seat-class REGULAR]` |
| `seat generate` | `--studio-id ID --rows RANGE_OR_LIST --seats-per-row NUMBER [--seat-class REGULAR]` |
| `seat list` | `--studio-id ID [--active true|all]` |
| `seat deactivate` | `--seat-id ID` |
| `movie create` | `--title TITLE --duration-minutes MINS [--genre GENRE] [--age-rating SU]` |
| `movie list` | `[--genre GENRE] [--search QUERY] [--limit 100] [--offset 0]` |
| `movie get` | `--movie-id ID` |
| `movie update` | `--movie-id ID [--title TITLE] [--duration-minutes MINS] [--genre GENRE] [--age-rating RATING]` |
| `movie deactivate` | `--movie-id ID` (soft-delete & batalkan jadwal mendatang) |
| `showtime create` | `--movie-id ID --studio-id ID --starts-at ISO_DATETIME --base-price PRICE [--ends-at ISO_DATETIME]` |
| `showtime list` | `[--movie-id ID] [--studio-id ID] [--limit 100] [--offset 0]` |
| `showtime get` | `--showtime-id ID` |
| `showtime cancel` | `--showtime-id ID` |
| `showtime complete` | `--showtime-id ID` |
| `showtime availability` | `--showtime-id ID` |
| `booking create` | `--customer-id ID --showtime-id ID --seat-ids ID [ID ...] [--expires-in-minutes 15] [--booking-code CODE]` |
| `booking list` | `[--customer-id ID] [--limit 100] [--offset 0]` |
| `booking get` | `--booking-id ID` |
| `booking detail` | `--booking-id ID` |
| `booking find-code` | `--booking-code CODE` |
| `booking cancel` | `--booking-id ID` |
| `booking expire` | `--booking-id ID` |
| `booking expire-stale` | `[--limit 100]` |
| `booking validate-payable` | `--booking-id ID` |
| `ticket get` | `--ticket-id ID` |
| `ticket list` | `[--limit 100] [--offset 0]` |
| `ticket list-by-booking` | `--booking-id ID` |
| `ticket list-by-showtime` | `--showtime-id ID` |
| `payment process` | `--booking-id ID --amount NOMINAL --method METHOD [--reference REF] [--result success|failed] [--paid-at ISO_DATETIME]` |
| `payment get` | `--payment-id ID` |
| `payment list` | `[--limit 100] [--offset 0]` |
| `payment history` | `--booking-id ID [--limit 100] [--offset 0]` |
| `report revenue` | `--from ISO_DATETIME --to ISO_DATETIME` |
| `report tickets` | `--from ISO_DATETIME --to ISO_DATETIME` |
| `report occupancy` | `--from ISO_DATETIME --to ISO_DATETIME` |
| `report payment-success` | `--from ISO_DATETIME --to ISO_DATETIME` |

Field profile opsional: `--full-name TEXT`, `--description TEXT`, `--about TEXT`.
Untuk bantuan setiap modul atau action:

```bash
python -m cinema_ticketing --help
python -m cinema_ticketing customer --help
python -m cinema_ticketing profile --help
python -m cinema_ticketing customer update-with-profile --help
python -m cinema_ticketing profile create --help
python -m cinema_ticketing cinema --help
python -m cinema_ticketing studio --help
python -m cinema_ticketing seat --help
python -m cinema_ticketing movie --help
python -m cinema_ticketing showtime --help
python -m cinema_ticketing showtime availability --help
python -m cinema_ticketing booking --help
python -m cinema_ticketing booking create --help
python -m cinema_ticketing ticket --help
python -m cinema_ticketing payment --help
python -m cinema_ticketing payment process --help
python -m cinema_ticketing report --help
python -m cinema_ticketing report revenue --help
```

`--check-db` digunakan sendiri dan tidak digabungkan dengan action modul mana pun.
Hasil operasi berupa JSON; pencarian email yang tidak ditemukan menghasilkan `null`.

## Error dan pemecahan masalah

| Pesan/kondisi | Tindakan |
|---|---|
| `No module named cinema_ticketing` | Aktifkan venv, lalu jalankan `python -m pip install -e '.[dev]'` dari root repository |
| `DATABASE_URL belum diatur` | Buat `.env` dan isi `DATABASE_URL`; jalankan perintah dari root repository |
| `Operasi PostgreSQL gagal` | Periksa server, user/password, host/port, nama database, lalu jalankan migration |
| Username/email sudah digunakan | Pakai nilai unik atau ubah customer yang sudah ada |
| Pelanggan/profile tidak ditemukan | Periksa `customer_id` dari hasil create atau `customer list` |
| Pelanggan sudah memiliki profile | Gunakan `profile update`, bukan `profile create` |
| Customer memiliki riwayat booking | Gunakan `customer deactivate` sebagai pengganti delete |
| Argumen wajib belum diberikan | Jalankan `<modul> <action> --help` untuk melihat argumen |
| `No module named tkinter` | Gunakan instalasi Python dengan dukungan Tkinter/Tk dari OS |
| GUI memerlukan desktop/display aktif | Jalankan pada sesi desktop; untuk tes headless gunakan virtual display |
| Tkinter mengalami crash XCB pada Python standalone lama | Periksa dengan program Tkinter minimal, lalu gunakan Python sistem yang mendukung Tk; lihat [panduan GUI](docs/GUI.md) |

Username wajib berisi 1–120 karakter. Email dinormalisasi ke lowercase dan dibatasi
160 karakter setelah normalisasi. Telepon opsional menerima 8–15 digit dengan awalan `+`
opsional. Nama lengkap/deskripsi profile maksimal 120 karakter dan about maksimal 200 karakter.

Error ditulis ke stderr. Exit code `0` berarti sukses, `1` berarti error domain,
konfigurasi, atau database, dan `2` berarti kesalahan argumen CLI.

## Pengujian

Pemeriksaan kode dan unit test:

```bash
ruff check .
ruff format --check .
pytest tests/unit -q
```

Untuk integration test, buat database terpisah dengan nama berakhiran `_test` dan
sesuaikan koneksinya. Contoh Linux/macOS memakai PostgreSQL lokal:

```bash
createdb -h 127.0.0.1 -p 5432 -U postgres cinema_ticketing_test
DATABASE_URL=postgresql://postgres@127.0.0.1:5432/cinema_ticketing_test python -m scripts.migrate
TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:5432/cinema_ticketing_test pytest -q
```

Jalankan `createdb` hanya jika database tes belum tersedia. Di PowerShell, atur variabel
lingkungan memakai `$env:DATABASE_URL` atau `$env:TEST_DATABASE_URL` sebelum perintah terkait.
Setelah migration database tes, kembalikan `DATABASE_URL` ke database aplikasi sebelum
menjalankan `pytest` agar kedua variabel tetap menunjuk database yang berbeda.

`TEST_DATABASE_URL` harus berbeda dari database aplikasi. Jika tidak diatur, integration
test dilewati. Jika diatur, koneksi dan skema harus tersedia. Fixture memakai transaksi
luar dan savepoint, kemudian rollback data tes. Nomor sequence dapat tetap bertambah.

Tes widget GUI juga memerlukan Tkinter dan display; tes tersebut dilewati jika tidak
tersedia. Pada Linux headless dengan Xvfb terpasang, jalankan suite melalui virtual display:

```bash
xvfb-run -a python -m pytest -q
```

Atur `TEST_DATABASE_URL` seperti contoh sebelumnya agar integration test ikut dijalankan.

**Verifikasi terbaru — 21 November 2026: 501 tes lulus**, termasuk 33 tes GUI/validasi,
integration test PostgreSQL pada database terpisah, serta alur GUI gagal → retry sukses →
booking `PAID`/tiket `ISSUED` → empat laporan. Lint dan format lolos. Verifikasi menggunakan
Python sistem, virtual display Weston/Xwayland, dan database tes yang dihapus setelah selesai.
Rincian bukti tersedia di [panduan GUI](docs/GUI.md#pengujian-dan-batas-verifikasi).

Suite juga mencakup pemesanan kursi dan payment bersamaan, trigger nominal, seed dummy,
serta agregasi laporan. Tes payment mencakup sukses, gagal, retry,
nominal tidak cocok, booking expired/cancelled, pembayaran ganda, referensi duplikat,
trigger INSERT langsung, serta rollback transaksi; tes laporan mencakup agregasi
pendapatan, tiket per film, okupansi, rasio payment, dan validasi rentang waktu.
Detail domain tersedia di [panduan customer/profile](docs/CUSTOMERS.md),
[panduan booking/ticket](docs/BOOKINGS.md), dan
[panduan payment/report](docs/PAYMENTS.md).

## Struktur proyek dan panduan tim

```text
src/cinema_ticketing/
├── main.py                 # Entry point, konfigurasi, penanganan error
├── cli/                    # Parser argumen, handler action, output JSON
├── gui/                    # Tkinter + ttk: kerangka, komponen, Customer, Payment, Reports
├── core/                   # Settings, exception, enum bersama
├── database/               # Koneksi, transaksi, runner migration
├── shared/                 # Kontrak repository, service baca, validator, batas input
└── modules/
    ├── customers/          # Customer dan Profile — Yusep
    ├── cinemas/            # Cinema, Studio, Seat — Falih
    ├── movies/             # Movie, Showtime — Falih
    ├── bookings/           # Booking, Ticket — Adam
    ├── payments/           # Payment — Dimas
    └── reports/            # Laporan — Dimas
migrations/                 # Migration SQL berurutan
scripts/                    # Migration, seed, demo customer/profile dan payment/report
sql/                        # Referensi query SQL laporan
tests/                      # Unit dan integration test PostgreSQL
docs/                       # Desain, ERD, kontrak, dan panduan tim
```

Alur aplikasi: **CLI atau GUI → Service → Repository → psycopg → PostgreSQL**.
Service menjalankan validasi dan menguasai transaksi. Repository menerima koneksi yang
sama dan menjalankan SQL parameterized. Model berupa dataclass dengan alias baca `.id`.
Nama field/PK/FK mengikuti [ERD final](docs/ERD_Final_Sistem_Ticketing_Bioskop.drawio).

Setiap perubahan skema memakai migration SQL baru dengan pola `NNNN_deskripsi.sql`.
Runner mencatat checksum dan menerapkan migration secara atomik. File yang sudah
diterapkan tidak boleh diedit; SQL fitur berada di `modules/*/repository.py`.

| Anggota | Domain utama | Branch fitur |
|---|---|---|
| Yusep | Core, database, shared, customer/profile; koordinator integrasi | `feature/customer-management` |
| Falih | Cinema, studio, seat, movie, showtime | `feature/cinema-showtime` |
| Adam | Booking, ticket, reservasi/cancel/expiry | `feature/booking-ticket` |
| Dimas | Payment, reports, SQL pembayaran/laporan | `feature/payment-reporting` |

Branch GUI yang sudah diintegrasikan ke `main`: `feature/customer-gui` (Yusep) dan
`feature/payment-report-gui` (Dimas). Rencana GUI Falih/Adam mengikuti domain pada tabel.

| Dokumen | Isi |
|---|---|
| [Customer & Profile](docs/CUSTOMERS.md) | API Python, kontrak operasi, transaksi, tes, batas integrasi |
| [Booking & Ticket](docs/BOOKINGS.md) | Reservasi, cancel/expiry, kontrak pembayaran, dan tes ACID |
| [Payment & Report](docs/PAYMENTS.md) | Simulasi payment, retry, transaksi atomik, laporan agregasi, dan tes |
| [GUI desktop](docs/GUI.md) | Setup Tkinter, Customer/Profile, Pembayaran/Laporan, pengujian, dan kontrak halaman |
| [Desain arsitektur](docs/ARCHITECTURE.md) | Lapisan aplikasi, dependency, dan status baseline |
| [Pembagian tugas](docs/TEAM_TASKS.md) | Ownership dan checklist pekerjaan anggota |
| [Workflow Git](docs/GIT_WORKFLOW.md) | Branch, PR, review, koordinasi migration |
| [Panduan pengembangan](docs/DEVELOPMENT.md) | Konvensi teknis dan batas transaksi |
| [Migration lokal](docs/MIGRATIONS.md) | Konfigurasi, migration, instalasi lama, pemeriksaan schema |
| [Log kontribusi](docs/CONTRIBUTION_LOG.md) | Bukti perubahan, commit, pengujian, dan review |
| [Brief proyek](docs/Cinema%20Ticketing%20Management%20System.md) | Target akhir akademik seluruh tim |

Gunakan feature branch dan ajukan PR ke `main` sesuai workflow tim. `main` menyimpan
hasil integrasi stabil; penggabungan branch tidak otomatis menandakan review formal tim
telah selesai. Branch fitur anggota dipertahankan sebagai bukti riwayat kontribusi.
