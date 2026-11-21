# GUI desktop — Tkinter + ttk

GUI memanggil service yang sama dengan CLI. SQL, validasi domain, transaksi, serta skema
database tetap ditangani implementasi yang sudah ada. Tidak ada migration baru untuk GUI.

## Menjalankan aplikasi

Siapkan Python 3.11+, Tkinter, dependency proyek, `.env`, dan migration sesuai README.
Jalankan dari root repository agar `.env` yang benar terbaca:

```bash
python -m cinema_ticketing.gui
```

Alternatif setelah `python -m pip install -e '.[dev]'`: `cinema-ticketing-gui`.
CLI tetap tersedia melalui `python -m cinema_ticketing`.

Tkinter merupakan komponen instalasi Python/OS, bukan dependency pip. Periksa dengan
`python -m tkinter` pada desktop aktif. Linux mungkin memerlukan paket Tkinter/Tk dari
package manager distribusinya. Windows dan macOS perlu instalasi Python dengan dukungan Tk.

Pada workspace Linux Yusep, Python standalone 3.13.5 dalam `.venv` mengalami abort XCB saat
membuat `ttk.Entry`, termasuk pada program minimal. Python sistem 3.14.7 berhasil.
Environment `.venv-gui` sudah disiapkan terpisah:

```bash
.venv-gui/bin/python -m cinema_ticketing.gui
```

Untuk membuat ulang environment tersebut pada Linux dengan Python sistem yang mendukung Tk:

```bash
/usr/bin/python -m venv .venv-gui
.venv-gui/bin/python -m pip install -e '.[dev]'
.venv-gui/bin/python -m cinema_ticketing.gui
```

Masalah serupa pada build standalone lama tercatat di
[issue upstream Python standalone](https://github.com/astral-sh/python-build-standalone/issues/503).
Gunakan interpreter dengan Tk yang berfungsi; tidak perlu mengubah logika aplikasi.

## Bagian Yusep yang tersedia

- Jendela utama, navigasi halaman, tema ttk, status, indikator proses, dan cek koneksi.
- Komponen `DataTable` dengan scrollbar horizontal/vertikal.
- Daftar customer aktif maupun nonaktif, 25 baris per halaman.
- Pencarian username/email, tombol Cari/Enter, reset, dan pagination hasil pencarian.
- Tambah customer saja atau customer dan profile secara atomik.
- Detail customer/profile dan form edit yang diisi menggunakan data terbaru dari service.
- Edit customer saja, atau customer/profile secara atomik. Profile yang belum ada dibuat
  oleh `update_with_profile` jika opsi profil dicentang.
- Aktif/nonaktif, hapus customer beserta profile, serta hapus profile secara terpisah.
- Konfirmasi perubahan status/penghapusan dan pesan error domain/database.

Field wajib: username dan email. Telepon dan field profile bersifat opsional.
Update mengganti seluruh field yang dikirim. Form mengisi nilai lama agar field yang
tidak diedit tetap tersimpan. Mengosongkan field opsional menghapus nilainya.
Jika **Sertakan perubahan profil** tidak dicentang, profil lama tetap dipertahankan;
penghapusan profil dilakukan melalui tombol **Hapus Profil** pada dialog detail.
Customer dengan riwayat booking ditolak penghapusannya oleh service; gunakan nonaktifkan.

Saat service menolak input, form tetap terbuka dengan nilai yang sudah diketik.
Saat query gagal, data tabel sebelumnya tetap ditampilkan. Tombol Muat ulang mencoba
permintaan kembali. GUI tidak menampilkan detail exception database/kredensial.

## Pembagian pekerjaan GUI

| Anggota | Direktori/komponen | Pekerjaan |
|---|---|---|
| Yusep | `app.py`, `navigation.py`, `theme.py`, `tasks.py`, `components/table.py`, `pages/customers.py` | Kerangka, integrasi, komponen bersama, Customer/Profile; implementasi lokal tersedia |
| Falih | Rencana: `pages/cinemas.py`, `pages/movies.py`, `pages/showtimes.py`, `components/seat_map.py` | Bioskop/studio/kursi, film/jadwal, serta komponen denah studio |
| Adam | Rencana: `pages/bookings.py`, `pages/tickets.py` | Pilih customer/jadwal/kursi, reservasi, detail tiket, cancel/expiry |
| Dimas | `pages/payments.py`, `pages/reports.py` | Pembayaran, retry/riwayat, filter tanggal dan empat laporan; implementasi tersedia |

Path relatif terhadap `src/cinema_ticketing/gui/`. Halaman domain Falih dan Adam saat ini
hanya menampilkan penanda **belum tersedia**; GUI mereka belum diimplementasikan.
Falih menyediakan komponen denah; Adam menghubungkannya dengan pemilihan/ketersediaan
kursi saat reservasi.

## Bagian Dimas yang tersedia

Menu **Pembayaran** menyediakan seluruh percobaan pembayaran dengan pagination 25 baris.
Masukkan ID booking lalu **Cari riwayat** untuk melihat percobaan booking tertentu;
**Semua** menghapus filter. Detail pembayaran menampilkan nominal, metode, status,
referensi, waktu pencatatan, dan waktu bayar.

Alur pembayaran:

1. Klik **+ Pembayaran**, isi ID booking, lalu **Muat booking**. Tombol **Bayar / Retry booking**
   pada baris riwayat juga memuat ulang booking tersebut dari service.
2. Nominal otomatis memakai `booking.total_amount` dan tidak diedit pada GUI.
3. Pilih metode `CASH`, `BANK_TRANSFER`, `QRIS`, atau `CARD`, serta hasil simulasi
   **Berhasil** atau **Gagal**. Referensi opsional; kosongkan untuk membuat referensi baru.
4. Klik **Proses simulasi** dan konfirmasi. Ini mencatat percobaan pada database, tanpa
   menghubungi penyedia pembayaran atau menagih uang sungguhan.
5. Percobaan `FAILED` ditampilkan dan dapat di-retry. Referensi form dikosongkan setelah
   percobaan tercatat agar retry mendapat referensi baru. Riwayat dimuat ulang.
6. Hasil `SUCCESS` menampilkan booking `PAID` dan jumlah tiket yang diterbitkan, lalu
   menonaktifkan tombol proses pada form itu. Service tetap menjaga batas satu payment
   `SUCCESS` per booking, kedaluwarsa/status booking, nominal, dan keunikan referensi.

Booking yang dimuat dengan status selain `PENDING` tetap dapat dilihat, tetapi tombol
proses dinonaktifkan. Masa berlaku diperiksa kembali oleh service ketika pembayaran diproses.

Mengubah ID booking menghapus nominal/booking yang telah dimuat untuk mencegah pembayaran
ke booking sebelumnya. Jika operasi ditolak service, nilai form tetap tersedia untuk
diperbaiki. Mengubah input tidak mengubah data sampai operasi dikonfirmasi.

Menu **Laporan** menyediakan:

| Jenis | Dasar filter | Hasil |
|---|---|---|
| Pendapatan harian | Waktu bayar payment `SUCCESS` | Tanggal UTC, jumlah pembayaran, pendapatan |
| Tiket per film | Waktu mulai showtime | Film, jumlah tiket `ISSUED`, pendapatan tiket |
| Okupansi per jadwal | Waktu mulai showtime | Bioskop/studio/jadwal, kursi aktif, tiket terjual, persentase okupansi |
| Keberhasilan pembayaran | Waktu pencatatan payment | Total percobaan, `SUCCESS`/`FAILED`/`PENDING`, persentase keberhasilan |

Isi **Dari** dan **Sampai** dalam format `YYYY-MM-DD`. Keduanya adalah tanggal kalender
WIB, dan tanggal akhir ikut dihitung: misalnya 21–21 November dikirim sebagai
`2026-11-21T00:00:00+07:00` sampai sebelum `2026-11-22T00:00:00+07:00`.
Pendapatan harian tetap dikelompokkan berdasarkan UTC sesuai kontrak service; header
tabel menjelaskan hal tersebut. Waktu mulai pada laporan okupansi ditampilkan dalam WIB.
Filter baru diterapkan setelah **Tampilkan** atau Enter. Jika query gagal, tabel dan
periode hasil sebelumnya dipertahankan; hasil kosong menghapus baris sebelumnya.

## Kontrak integrasi halaman

1. Satu aplikasi memiliki satu `Tk()` dan satu `mainloop()`, dikelola `CinemaApp`.
2. Halaman berupa `ttk.Frame` dengan constructor `(parent, app)`. Gunakan `Toplevel` untuk
   dialog. Jangan membuat `Tk()` atau `mainloop()` baru pada halaman.
3. Gunakan `app.database` untuk membangun service. GUI tidak berisi SQL atau aturan bisnis.
4. Snapshot seluruh nilai widget di thread utama sebelum mengirim pekerjaan melalui
   `app.tasks.submit(work, on_success)`. Fungsi `work` hanya menjalankan service/perhitungan;
   jangan membaca/menulis widget atau memanggil `after()` dari worker.
5. Callback `on_success(result)` berjalan di thread utama dan boleh memperbarui widget.
   Error worker diteruskan ke `app.show_error`. Satu operasi aktif pada satu waktu; kontrol
   interaktif dinonaktifkan selama operasi berjalan, dan penutupan aplikasi menunggu selesai.
6. Halaman boleh menyediakan `on_show()` untuk memuat data. Halaman dibuat sekali dan
   digunakan ulang oleh navigasi. Jangan menjalankan query langsung dalam constructor.
7. Gunakan tema dari `theme.py`; tabel dapat menggunakan `components.table.DataTable`.

Untuk mengintegrasikan halaman yang sudah dibuat, ganti entri penanda terkait pada
`CinemaApp.__init__` dengan factory halaman aktual. Jangan mendaftarkan key yang sama dua kali:

```python
from cinema_ticketing.gui.navigation import PageSpec
from cinema_ticketing.gui.pages.bookings import BookingsPage

self.navigation.register(PageSpec("bookings", "Booking & Tiket", BookingsPage))
```

Contoh pemanggilan service dari metode halaman (nilai widget dibaca sebelum worker):

```python
booking_id = int(self.booking_id.get())
self.app.tasks.submit(
    lambda: self.service.get_detail(booking_id),
    self.show_booking,
)
```

Tangani kegagalan parsing input GUI sebelum submit dengan pesan yang jelas.
Koordinasikan perubahan komponen bersama dengan Yusep.

## Pengujian dan batas verifikasi

```bash
python -m pytest tests/unit/test_gui.py -q
python -m pytest tests/unit/test_gui_payments_reports.py -q
python -m pytest tests/integration/test_gui_payments_reports.py -q
python -m pytest tests/unit -q
ruff check .
ruff format --check .
```

Tes GUI menggunakan service pengganti, tanpa menulis ke PostgreSQL. Tes worker berjalan
tanpa display; tes widget memerlukan Tk/display aktif dan dilewati jika tidak tersedia.
Pada CI Linux yang headless, gunakan virtual display seperti `xvfb-run -a python -m pytest`.

Verifikasi lokal 21 November 2026: seluruh **351 unit test lulus**, termasuk 11 tes GUI,
menggunakan Python sistem dengan virtual display Weston/Xwayland. Sebelumnya, 340 unit
test lama juga lulus di environment proyek sebelumnya. Ruff lint/format lolos.
GUI juga berhasil membaca customer dari PostgreSQL lokal dan tampilan daftar/form ditinjau
secara visual. Pengujian penyimpanan melalui GUI memakai service pengganti; pengujian
integrasi PostgreSQL untuk domain tetap berada di `tests/integration/`.

Verifikasi lanjutan bagian Dimas, 21 November 2026: **501 tes lulus** menggunakan Python
sistem, virtual display Weston/Xwayland, dan PostgreSQL pada database tes baru yang
terpisah. Suite mencakup 33 tes GUI/validasi, ditambah pengujian end-to-end GUI dengan
service/database asli untuk FAILED → retry SUCCESS → booking PAID/tiket ISSUED → empat
laporan. Database tes dihapus setelah selesai. Ruff lint/format lolos.
Daftar pembayaran, form simulasi, dan keempat laporan juga ditinjau secara visual
menggunakan data dummy pada database preview terpisah yang kemudian dihapus.
Tes widget dan integration test dilewati jika display atau `TEST_DATABASE_URL` tidak tersedia.
