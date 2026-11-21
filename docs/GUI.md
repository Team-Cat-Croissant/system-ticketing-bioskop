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
| Dimas | Rencana: `pages/payments.py`, `pages/reports.py` | Pembayaran, retry/riwayat, filter tanggal dan empat laporan |

Path relatif terhadap `src/cinema_ticketing/gui/`. Halaman domain anggota lain saat ini
hanya menampilkan penanda **belum tersedia**; pekerjaan mereka belum diimplementasikan.
Falih menyediakan komponen denah; Adam menghubungkannya dengan pemilihan/ketersediaan
kursi saat reservasi.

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
