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

## Progres implementasi — 3 November 2026

Ringkasan ini berdasarkan kode yang telah masuk `main` hingga commit `e05b627`,
ditambah CLI booking/ticket pada branch `feature/booking-ticket-cli` yang menunggu review.
Status implementasi dibedakan dari penerimaan/review tim pada checklist masing-masing
anggota; keberadaan kode di `main` tidak menyatakan seluruh review telah selesai.

| Pemilik | Implementasi yang tersedia | Pekerjaan berikutnya |
|---|---|---|
| Yusep | Core/config, koneksi dan transaksi PostgreSQL, runner migration; CRUD customer/profile, pencarian/detail, aktif/nonaktif, validasi, transaksi gabungan, CLI, tes, dan demo | Finalisasi penerimaan/review tim dan koordinasi integrasi akhir |
| Falih | Cinema/studio/seat, denah kursi, movie/showtime, harga/durasi, validasi bentrok jadwal, ketersediaan kursi; CLI dan tes domain | Review tim serta regresi integrasi dengan booking/payment |
| Adam | Reservasi multi-kursi, snapshot harga, cancel/expiry, proteksi double booking, kontrak `mark_paid`, tes rollback/concurrency; CLI booking/ticket ditambahkan Yusep (dibantu Codex) pada branch integrasi | Review CLI dan konfirmasi kontrak pembayaran bersama Dimas |
| Dimas | Model serta repository/service baca payment; referensi SQL laporan | Simulasi pembayaran, validasi nominal, retry/riwayat, transaksi atomik payment→booking→ticket, implementasi laporan, tes domain, dan CLI payment/report |

Alur pemesanan sampai pembayaran dan laporan belum lengkap. Prioritas integrasi berikutnya
adalah implementasi payment/report oleh Dimas menggunakan koneksi transaksi yang sama
dengan kontrak booking Adam, kemudian pengujian skenario sukses, gagal, retry, dan rollback.
CLI saat ini mencakup `customer`, `profile`, `cinema`, `studio`, `seat`, `movie`, `showtime`,
`booking`, dan `ticket`. CLI booking/ticket menyediakan reservasi, pembacaan dan pencarian,
cancel, expiry, pemeriksaan kelayakan pembayaran, serta daftar tiket per booking/jadwal.

**Verifikasi 3 November 2026:** `pytest -q` dengan PostgreSQL pada database terpisah
`cinema_ticketing_yusep_test` menghasilkan **374 passed** setelah penambahan CLI booking/ticket.
Tanpa `TEST_DATABASE_URL`, integration test dilewati. `ruff check .` dan
`ruff format --check .` lolos.
Suite ini belum membuktikan mutasi payment atau reporting yang belum diimplementasikan.

## Yusep — Core System & Customer Management

**Batas kerja:** infrastruktur bersama dan domain pelanggan. Koordinator integrasi
meninjau hubungan antarmodul; pemilik domain lain tetap menulis implementasinya sendiri.

- [ ] Meninjau dan memfinalkan struktur project, konfigurasi, exception, dan enum bersama.
- [ ] Memfinalkan koneksi PostgreSQL dan batas transaksi psycopg.
- [ ] Memfinalkan runner serta prosedur migration SQL pada schema `system_ticketing_bioskop`.
- [ ] Melengkapi CRUD customer dan profile, pencarian, detail, dan penonaktifan pelanggan.
- [ ] Menetapkan validasi username, email, telepon, dan data profile.
- [ ] Memastikan aturan customer 1 ↔ 0..1 profile melalui FK, UNIQUE, dan transaksi yang sesuai.
- [ ] Menulis unit test dan integration test untuk domain pelanggan dan fondasi terkait.
- [ ] Mengoordinasikan kontrak bersama, urutan migration, review integrasi, dan konflik Git.

**Deliverables:** fondasi yang telah ditinjau, customer/profile service dan repository,
migration terkait, tes domain, serta catatan kontribusi Yusep. Contoh create/list pelanggan
yang telah ada dalam baseline belum mewakili CRUD lengkap atau pekerjaan Yusep yang selesai.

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
- [ ] Menyepakati kontrak perubahan status booking/tiket bersama Dimas (implementasi mark_paid telah siap, menunggu konfirmasi Dimas di PR #3).
- [x] Menulis booking/ticket unit test, concurrent booking test, dan rollback test.

**Deliverables:** booking/ticket services, repository, aturan reservasi, bukti ACID,
tes concurrency/rollback, dan catatan kontribusi Adam.

## Dimas — Payment & Reporting

- [ ] Membuat simulasi pembayaran berhasil/gagal dan memvalidasi nominal.
- [ ] Mencatat beberapa percobaan pembayaran serta query riwayat transaksi.
- [ ] Memperbarui payment, booking, dan tiket secara atomik ketika pembayaran berhasil.
- [ ] Menangani retry, booking tidak valid/expired, serta batas satu payment `SUCCESS`.
- [ ] Menghasilkan laporan pendapatan, tiket per film, okupansi, dan rasio keberhasilan payment.
- [ ] Menulis SQL JOIN, subquery, dan agregasi yang digunakan service laporan.
- [ ] Meninjau/melengkapi trigger atau stored procedure melalui migration baru yang disepakati.
- [ ] Menulis payment/report unit test, integration test, dan bukti rollback pembayaran.

**Deliverables:** payment/report services, repository/query laporan, migration SQL terkait,
tes pembayaran/laporan, dan catatan kontribusi Dimas. Contoh query dan trigger dalam baseline
merupakan bahan awal yang perlu ditinjau, bukan pengganti deliverable anggota.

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
