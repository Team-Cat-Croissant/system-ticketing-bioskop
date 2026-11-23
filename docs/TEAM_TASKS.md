# Pembagian tugas tim

Dokumen ini menjadi acuan ownership dan pekerjaan anggota. **Yusep menangani Core System
& Customer Management serta menjadi koordinator integrasi**. Falih, Adam, dan Dimas
memiliki tanggung jawab penuh atas domain masing-masing.

Semua pekerjaan dilakukan melalui Python, OOP, SQL PostgreSQL, transaksi ACID, dan
Pytest. Hasil fitur didemonstrasikan melalui script Python dan automated testing.
Driver yang disepakati adalah **psycopg 3**; migration menggunakan file SQL berurutan.

Revisi ini hanya merapikan desain dan pembagian pekerjaan. Daftar di bawah adalah
pekerjaan anggota, bukan daftar fitur yang telah diselesaikan. Kode dasar yang sudah
ada sebelum revisi tetap tersedia sebagai referensi; penyelesaian tugas harus dibuktikan
melalui PR, review, pengujian, dan log kontribusi masing-masing.

## Ringkasan ownership

| Anggota | Domain | Direktori utama | Tabel yang dikelola | Branch fitur |
|---|---|---|---|---|
| Yusep | Core System & Customer Management | `core/`, `database/`, `shared/`, `modules/customers/`, runner migration | `customers`, `profile`; koordinasi skema bersama | `feature/customer-management` |
| Falih | Cinema, Movie & Showtime Management | `modules/cinemas/`, `modules/movies/` | `cinemas`, `studios`, `seats`, `movies`, `showtimes` | `feature/cinema-showtime` |
| Adam | Booking & Ticket Transaction | `modules/bookings/` | `bookings`, `tickets` | `feature/booking-ticket` |
| Dimas | Payment & Reporting | `modules/payments/`, `modules/reports/`, `sql/` | `payments`; membaca tabel lain untuk laporan | `feature/payment-reporting` |

Path pada tabel dihitung dari `src/cinema_ticketing/`, kecuali `sql/` dan runner
`scripts/migrate.py`. Setiap anggota juga memiliki tes dan dokumentasi untuk domainnya.
Ownership direktori tidak berarti anggota lain boleh mengubah kontraknya tanpa koordinasi.

## Tahap GUI Tkinter + ttk — 21 November 2026

GUI dibagi mengikuti ownership domain yang sudah ada. Kontrak teknis dan cara integrasi
tersedia di [GUI.md](GUI.md).

| Anggota | Tugas GUI | Status |
|---|---|---|
| Yusep | Jendela utama, sidebar/navigasi, tema ttk, worker database, komponen tabel, halaman Customer/Profile lengkap | Implementasi lokal pada `feature/customer-gui`; menunggu review |
| Falih | Pengelolaan cinema/studio/seat, movie/showtime, komponen denah kursi | Implementasi pada `feature/cinema-showtime-gui` (digabung ke `main` pada PR #10) |
| Adam | Alur reservasi, pemilihan kursi terintegrasi SeatMap, detail/riwayat booking dan tiket, cancel/expiry; revisi filter selaras kolom, filter Status dinamis, email typeahead & cascading showtimes pada modal reservasi | Implementasi & revisi pada `feature/booking-gui` (`7637966`, `d5679bd`, `dab229d`); seluruh unit tests (14 GUI, 98 backend) lulus |
| Dimas | Pembayaran, retry/riwayat, serta empat laporan dengan filter tanggal | Implementasi pada `feature/payment-report-gui`; menunggu review |

GUI menggunakan service yang sudah ada; tidak menambah skema atau mengganti CLI.
Falih menyediakan komponen denah studio; Adam memakainya untuk interaksi pemesanan.
Setiap anggota bertanggung jawab atas pengujian dan dokumentasi halamannya.

Bagian GUI Dimas terhubung ke `PaymentService`, `BookingService`, dan `ReportService`.
Verifikasi 21 November 2026: **501 tes lulus**, termasuk 33 tes GUI/validasi dan alur
GUI gagal → retry sukses → empat laporan dengan PostgreSQL pada database tes terpisah.
Implementasi ini dibantu Codex atas permintaan Yusep; review formal Dimas/tim belum tercatat.

## Riwayat progres — 3 November 2026

*Snapshot historis. Status terkini ada pada bagian 10 November 2026 di bawah.*

Ringkasan ini berdasarkan kode yang telah masuk `main` hingga commit `e05b627`,
ditambah CLI booking/ticket pada branch `feature/booking-ticket-cli` (kemudian digabung
melalui PR #6). Status implementasi dibedakan dari penerimaan/review tim pada checklist
masing-masing anggota; keberadaan kode di `main` tidak menyatakan seluruh review telah selesai.

| Pemilik | Implementasi yang tersedia | Pekerjaan berikutnya |
|---|---|---|
| Yusep | Core/config, koneksi dan transaksi PostgreSQL, runner migration; CRUD customer/profile, pencarian/detail, aktif/nonaktif, validasi, transaksi gabungan, CLI, tes, dan demo | Finalisasi penerimaan/review tim dan koordinasi integrasi akhir |
| Falih | Cinema/studio/seat, denah kursi, movie/showtime, harga/durasi, validasi bentrok jadwal, ketersediaan kursi; CLI dan tes domain | Review tim serta regresi integrasi dengan booking/payment |
| Adam | Reservasi multi-kursi, snapshot harga, cancel/expiry, proteksi double booking, kontrak `mark_paid`, tes rollback/concurrency; CLI booking/ticket ditambahkan Yusep pada branch integrasi | Review CLI booking/ticket; kontrak `mark_paid` sudah dipakai PaymentService |
| Dimas | Simulasi payment sukses/gagal, validasi nominal/metode/referensi, retry dan riwayat, transaksi atomik payment→booking→tiket, trigger nominal, empat laporan agregasi, CLI payment/report, tes, demo, dan dokumentasi | Review tim formal dan demonstrasi integrasi end-to-end |

Alur pemesanan sampai pembayaran dan laporan telah tersambung dan digabungkan ke `main`
(commit `5a59b92`) menggunakan `BookingService.mark_paid` dengan koneksi transaksi yang
sama. Demonstrasi end-to-end tersedia melalui `python -m scripts.demo_payment_report`.
Prioritas berikutnya adalah review tim formal dan demonstrasi skenario sukses, gagal,
retry, rollback, serta laporan pada data bersama. CLI kini mencakup `customer`, `profile`,
`cinema`, `studio`, `seat`, `movie`, `showtime`, `booking`, `ticket`, `payment`, dan `report`.

**Verifikasi 3 November 2026:** `pytest -q` dengan PostgreSQL pada database terpisah
`cinema_ticketing_yusep_test` menghasilkan **374 passed** setelah penambahan CLI booking/ticket.
Tanpa `TEST_DATABASE_URL`, integration test dilewati. `ruff check .` dan
`ruff format --check .` lolos.
Pada snapshot ini, suite belum membuktikan mutasi payment atau reporting; keduanya
dibuktikan pada verifikasi 10 November 2026 di bagian berikutnya.

## Progres implementasi — 10 November 2026

Domain Payment & Reporting telah digabungkan ke `main` pada commit `5a59b92`.
Implementasi mencakup simulasi payment sukses/gagal, retry dan riwayat, satu payment
`SUCCESS` per booking, transaksi atomik payment → booking → tiket, trigger nominal payment,
empat laporan agregasi, CLI `payment`/`report`, tes trigger dan concurrency, demo
end-to-end, serta dokumentasi. Detail API, aturan, SQL, dan bukti pengujian ada di
[PAYMENTS.md](PAYMENTS.md). Penerimaan/review formal tim tetap dicatat di
[log kontribusi](CONTRIBUTION_LOG.md).

**Verifikasi 10 November 2026:** `pytest -q` dengan database PostgreSQL terpisah
`cinema_ticketing_dimas_test` menghasilkan **467 passed**; `ruff check .` dan
`ruff format --check .` lolos. Suite kini membuktikan mutasi payment, rollback,
trigger nominal melalui INSERT langsung, payment bersamaan, dan agregasi laporan,
bukan hanya pembacaan data.

## Yusep — Core System & Customer Management

**Batas kerja:** infrastruktur bersama dan domain pelanggan. Koordinator integrasi
meninjau hubungan antarmodul; pemilik domain lain tetap menulis implementasinya sendiri.

- [x] Meninjau dan memfinalkan struktur project, konfigurasi, exception, dan enum bersama.
- [x] Memfinalkan koneksi PostgreSQL dan batas transaksi psycopg.
- [x] Memfinalkan runner serta prosedur migration SQL pada schema `system_ticketing_bioskop`.
- [x] Melengkapi CRUD customer dan profile, pencarian, detail, dan penonaktifan pelanggan.
- [x] Menetapkan validasi username, email, telepon, dan data profile.
- [x] Memastikan aturan customer 1 ↔ 0..1 profile melalui FK, UNIQUE, dan transaksi yang sesuai.
- [x] Menulis unit test dan integration test untuk domain pelanggan dan fondasi terkait.
- [x] Mengoordinasikan kontrak bersama, urutan migration, review integrasi, dan konflik Git.

**Deliverables:** fondasi yang telah ditinjau, customer/profile service dan repository,
migration terkait, tes domain, serta catatan kontribusi Yusep. Implementasi telah tersedia
di `main`; bukti review formal dan hasil penerimaan tim dicatat di
[log kontribusi](CONTRIBUTION_LOG.md). Coretan baseline awal tidak lagi mewakili kondisi
sekarang karena CRUD customer/profile sudah lengkap.

**Pembaruan implementasi lokal, 26 Oktober 2026:** CRUD customer/profile, pencarian/detail,
aktif/nonaktif, validasi, transaksi gabungan, tes domain, dan demo telah tersedia pada
branch `feature/customer-management`. Semua operasi customer/profile juga tersedia sebagai
argumen CLI pada `main.py`. Suite penuh lulus 169 tes, termasuk regresi normalisasi email
Unicode dan validasi pagination bersama. Panduan serta batas
integrasi ada di [CUSTOMERS.md](CUSTOMERS.md). Checklist penerimaan di atas tetap menunggu
PR dan review tim; koordinasi integrasi serta aturan customer nonaktif saat booking
masih perlu disepakati bersama Adam. Fondasi yang sudah ada ditinjau melalui kode dan tes,
tanpa mengubah migration lama atau mengimplementasikan domain anggota lain.

## Falih — Cinema, Movie & Showtime Management

- [x] Melengkapi CRUD cinema, studio, seat, movie, dan showtime.
- [x] Mengelola posisi/kelas kursi dan menghasilkan data denah studio.
- [x] Menetapkan harga dasar tiket, durasi film, dan status jadwal.
- [x] Menulis validasi bentrok jadwal serta penanganan error constraint dari database.
- [x] Menyediakan query ketersediaan kursi per jadwal; status tiket dibaca dari domain Adam.
- [x] Menyediakan data film, studio, jadwal, kursi, dan harga yang dibutuhkan reservasi.
- [x] Menulis unit test dan integration test terkait jadwal, kursi, serta constraint domain.

**Deliverables:** cinema/movie/showtime services, repository dengan SQL eksplisit,
validasi bisnis, tes domain, dan catatan kontribusi Falih.

## Adam — Booking & Ticket Transaction

- [x] Membuat reservasi satu atau beberapa kursi pada satu jadwal.
- [x] Memvalidasi customer, jadwal, studio, ketersediaan kursi, dan waktu reservasi.
- [x] Menghitung total dan menyimpan snapshot harga pada `tickets.ticket_price`.
- [x] Membuat kode booking unik dan tiket berstatus `RESERVED` secara atomik.
- [x] Membatalkan serta mengakhiri masa reservasi; booking dan tiket berubah bersama.
- [x] Menangani konflik kursi, rollback multi-kursi, dan upaya reservasi bersamaan.
- [x] Menyepakati kontrak perubahan status booking/tiket bersama Dimas (implementasi `mark_paid` dipakai PaymentService pada branch `feature/payment-reporting`).
- [x] Menulis booking/ticket unit test, concurrent booking test, dan rollback test.
- [x] Mengembangkan GUI `BookingsPage` lengkap dengan tabel riwayat transaksi, paginasi $PAGE\_SIZE + 1$ dengan fallback halaman kosong, dan registrasi di `CinemaApp`.
- [x] Mengembangkan pencarian deterministik 4 mode (`Semua`, `Kode Booking`, `ID Pelanggan`, `ID Booking`) dengan pre-validasi format.
- [x] Mengembangkan modal `BookingDetailDialog` menampilkan rincian booking dan tabel seluruh tiket terkait.
- [x] Mengembangkan aksi siklus hidup: pembatalan reservasi `cancel_reservation` (status `PENDING` dengan prompt konfirmasi), kedaluwarsa `expire_booking` (validasi normalisasi UTC-aware), dan batch cleaner `expire_stale_bookings`.
- [x] Mengembangkan form reservasi `CreateReservationDialog` terintegrasi komponen `SeatMap` Falih, kuota 1–10 kursi, estimasi harga live, dan transaksi atomik ke `BookingService.create_reservation`.
- [x] Menulis unit test komprehensif `tests/unit/test_gui_bookings.py` (14 test cases) mencakup interaksi tombol `SeatMap` via `.invoke()`, paginasi, aksi status, dan penanganan `ConflictError`.

**Deliverables:** booking/ticket services, repository, aturan reservasi, bukti ACID,
tes concurrency/rollback, antarmuka GUI Booking & Tiket, unit test suite GUI, dan catatan kontribusi Adam.

## Dimas — Payment & Reporting

- [x] Membuat simulasi pembayaran berhasil/gagal dan memvalidasi nominal.
- [x] Mencatat beberapa percobaan pembayaran serta query riwayat transaksi.
- [x] Memperbarui payment, booking, dan tiket secara atomik ketika pembayaran berhasil.
- [x] Menangani retry, booking tidak valid/expired, serta batas satu payment `SUCCESS`.
- [x] Menghasilkan laporan pendapatan, tiket per film, okupansi, dan rasio keberhasilan payment.
- [x] Menulis SQL JOIN, subquery, dan agregasi yang digunakan service laporan.
- [x] Meninjau/melengkapi trigger atau stored procedure melalui migration baru yang disepakati.
- [x] Menulis payment/report unit test, integration test, dan bukti rollback pembayaran.

**Deliverables:** payment/report services, repository/query laporan, migration SQL terkait,
tes pembayaran/laporan, demo end-to-end, dan catatan kontribusi Dimas. Implementasi, aturan
bisnis, SQL, dan bukti pengujian dijelaskan di [PAYMENTS.md](PAYMENTS.md). Checklist ini
menandai implementasi yang telah digabungkan ke `main`; penerimaan akhir tetap menunggu
review tim formal.

## Batas lintas domain

| Kebutuhan | Penyedia | Pemakai | Kesepakatan |
|---|---|---|---|
| Data/keaktifan customer | Yusep | Adam | Adam membaca data pelanggan; mutasi pelanggan tetap milik Yusep |
| Jadwal, studio, kursi, harga | Falih | Adam | Validasi reservasi memakai jadwal/kursi yang konsisten dan harga snapshot |
| Ketersediaan kursi | Falih + Adam | Adam | Falih memiliki query; status/lifecycle tiket ditetapkan Adam |
| Booking/tiket yang dibayar | Adam | Dimas | Kontrak perubahan status disepakati; mutasi pembayaran memakai satu koneksi bersama |
| Hasil pembayaran | Dimas | Adam | `SUCCESS` menghasilkan booking `PAID` dan tiket `ISSUED` dalam transaksi yang sama |
| Data transaksi untuk laporan | Semua pemilik tabel | Dimas | Laporan membaca data; tidak mengubah histori transaksi |
| Skema dan enum bersama | Pemilik domain + Yusep | Semua | Nomor migration dan perubahan kontrak disepakati sebelum PR digabung |

Jangan memanggil service yang membuka koneksi baru dari dalam transaksi lintas domain.
Gunakan repository/helper dengan koneksi yang sama sesuai kontrak yang disepakati.

## Urutan pengerjaan

| Tahap | Penanggung jawab | Target sebelum tahap berikutnya |
|---|---|---|
| 1 | Yusep | Review fondasi, koneksi, runner migration, dan skema dasar yang sudah tersedia |
| 2 | Semua | Sepakati nama operasi, input/output, enum, error, dan pemilik transaksi |
| 3 | Yusep dan Falih | Lengkapi domain customer/profile serta cinema/movie/showtime |
| 4 | Adam | Lengkapi reservasi, cancel, expiry, dan pembuktian transaksi |
| 5 | Dimas | Lengkapi payment, laporan, dan SQL domain pembayaran |
| 6 | Semua | Integrasi dan demonstrasi skenario sukses, gagal, rollback, serta concurrency |

Anggota dapat merancang dan menguji domainnya secara paralel setelah kontrak disepakati.
Checklist hanya ditandai selesai oleh tim setelah ada bukti PR dan pengujian.

## Bukti kontribusi

Setiap anggota mencatat tanggal, deskripsi perubahan, commit/PR, pengujian, dan hasil review
di [log kontribusi](CONTRIBUTION_LOG.md). Penambahan kode, tes, dan demo fitur dilakukan
oleh pemilik tugas pada tahap implementasi masing-masing.
