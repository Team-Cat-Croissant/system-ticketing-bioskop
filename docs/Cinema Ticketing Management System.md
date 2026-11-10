# PROJECT BRIEF
## Cinema Ticketing Management System
**Mata Kuliah:** Sistem Basis Data (SBD) & Pemrograman Berorientasi Objek (PBO)

**Platform:** Modul Python dan command-line\
**Bahasa:** Python 3.11+  
**Database:** PostgreSQL  
**Jumlah Anggota:** 4 Orang

---

## 1. Project Overview

Dokumen ini berisi target pengembangan tim, bukan pernyataan seluruh fitur sudah tersedia.
Revisi pembagian tugas hanya memperjelas ownership dan tidak mengerjakan implementasi
anggota mana pun, termasuk Yusep.

Cinema Ticketing Management System adalah sistem berbasis modul Python untuk mengelola operasional pemesanan tiket bioskop, mulai dari manajemen pelanggan, film, studio, jadwal tayang, pemilihan kursi, reservasi tiket, pembayaran, hingga laporan transaksi.

Sistem dikembangkan menggunakan pendekatan **Object-Oriented Programming (OOP)** dengan arsitektur modular, sehingga masing-masing fitur dapat dikembangkan secara independen oleh anggota kelompok.

Fokus utama proyek adalah:

- Implementasi basis data relasional yang ternormalisasi hingga 3NF.
- Penerapan CRUD pada entitas utama.
- Implementasi transaksi database ACID.
- Penerapan empat pilar OOP dan design pattern.
- Implementasi query kompleks, trigger/stored procedure, serta laporan agregasi.
- Pengujian unit dan integrasi sistem.

## 2. Technology Stack

| Komponen | Teknologi |
|---|---|
| Programming Language | Python 3.11+ |
| Entry Point | CLI pemeriksaan koneksi dan service Python |
| Relational Database | PostgreSQL |
| Database Driver | psycopg 3 dengan query SQL eksplisit |
| Database Migration | File SQL berurutan + runner Python |
| Unit Testing | Pytest |
| Dependency Management | pyproject.toml |
| Version Control | Git & GitHub |
| Architecture | Modular Service–Repository Pattern |

Sistem dijalankan secara lokal melalui service Python dan skrip command-line dan berkomunikasi langsung dengan PostgreSQL melalui psycopg dengan query SQL parameterized. REST API tidak diperlukan.

## 3. Database Design

Mengacu pada `ERD_Final_Sistem_Ticketing_Bioskop.drawio`, sistem menggunakan 10 tabel utama. Seluruh tabel,
sequence, function, trigger, dan riwayat migration proyek wajib berada dalam schema
`system_ticketing_bioskop`. Pada laptop lokal, schema tersebut berada di database `postgres`.

| Tabel | Fungsi |
|---|---|
| `customers` | Data akun pelanggan |
| `profile` | Informasi profil pelanggan |
| `cinemas` | Data cabang bioskop |
| `studios` | Data studio pada bioskop |
| `seats` | Data kursi fisik studio |
| `movies` | Katalog film |
| `showtimes` | Jadwal penayangan film |
| `bookings` | Pemesanan tiket |
| `tickets` | Tiket dan kursi yang dipesan |
| `payments` | Riwayat percobaan pembayaran |

**Relasi utama:**

- `customers` (1:1) `profile`
- `customers` (1:N) `bookings`
- `cinemas` (1:N) `studios`
- `studios` (1:N) `seats`
- `studios` (1:N) `showtimes`
- `movies` (1:N) `showtimes`
- `bookings` (1:N) `tickets`
- `bookings` (1:N) `payments`
- `showtimes` (1:N) `tickets`
- `seats` (1:N) `tickets` sepanjang riwayat jadwal

**Constraint penting:**

- `profile.customer_id` wajib FOREIGN KEY, UNIQUE, dan NOT NULL.
- Username dan email pelanggan wajib unik.
- Kode booking wajib unik.
- Nama studio unik dalam satu cabang bioskop.
- Posisi kursi `(studio_id, seat_row, seat_number)` wajib unik.
- Kombinasi `(showtime_id, seat_id)` tidak boleh memiliki lebih dari satu tiket aktif.
- Kursi yang dipesan harus berasal dari studio yang digunakan jadwal tayang.
- Seluruh monetary value wajib menggunakan NUMERIC(12,2), bukan FLOAT.
- Nama primary key mengikuti ERD, misalnya customer_id, booking_id, dan ticket_id.
- Tiket aktif memakai status RESERVED atau ISSUED.
- Seluruh tiket dalam satu booking wajib memakai showtime yang sama.
- Maksimal satu payment berstatus SUCCESS per booking.
- Harga, durasi, dan nominal pembayaran harus divalidasi.

## 4. Architecture & Code Structure

Menggunakan Feature-Based Modular Architecture dengan alur:

**Service → Repository → psycopg (SQL eksplisit) → PostgreSQL**

Struktur direktori:

- `src/cinema_ticketing/main.py` — Application entry point.
- `core/` — Konfigurasi, exception, enum.
- `database/` — Koneksi psycopg, transaksi, dan dataclass dasar.
- `modules/customers/` — Customer dan Profile.
- `modules/cinemas/` — Cinema, Studio, dan Seat.
- `modules/movies/` — Movie dan Showtime.
- `modules/bookings/` — Booking dan Ticket.
- `modules/payments/` — Payment.
- `modules/reports/` — Reporting dan analytics.
- `shared/` — Reusable components dan validators.
- `migrations/` — File SQL skema dan trigger yang diberi nomor versi.
- `sql/` — Trigger, procedure, complex queries.
- `tests/unit/` — Unit test.
- `tests/integration/` — Integration dan ACID test.
- `docs/` — ERD, UML, laporan, dan dokumentasi.
- `scripts/` — Database seeding.

Setiap modul fitur minimal memiliki:

- `models.py` — Dataclass pembawa data; relasi diakses melalui SQL JOIN.
- `repository.py` — Operasi database dengan query SQL eksplisit.
- `service.py` — Business rules dan orchestration.

Modul reports tidak wajib memiliki dataclass tersendiri karena menggunakan data dari tabel yang sudah ada.

## 5. Pembagian Tugas Anggota

| Anggota | Domain dan ownership | Deliverable target |
|---|---|---|
| Yusep | Core System & Customer Management: `core/`, `database/`, `shared/`, `customers/`; koordinator integrasi | Fondasi yang ditinjau, customer/profile service dan repository, migration terkait, unit/integration test |
| Falih | Cinema, Movie & Showtime Management: `cinemas/`, `movies/` | CRUD domain, harga, validasi jadwal, query ketersediaan kursi, unit/integration test |
| Adam | Booking & Ticket Transaction: `bookings/` | Reservasi, total harga, kode booking, cancel/expiry, transaksi ACID, concurrency/rollback test |
| Dimas | Payment & Reporting: `payments/`, `reports/`, `sql/` | Simulasi payment, retry, histori, status atomik, query laporan, trigger/procedure, integration test |

Path modul fitur berada di `src/cinema_ticketing/modules/`. Checklist, batas mutasi tabel,
kontrak lintas domain, dan urutan kerja ada di [TEAM_TASKS.md](TEAM_TASKS.md).
Desain layer serta inventaris baseline ada di [ARCHITECTURE.md](ARCHITECTURE.md).

Semua deliverable pada tabel adalah pekerjaan pemiliknya. Keberadaan contoh create/list,
constraint database, atau tes fondasi tidak menandakan seluruh tugas anggota telah selesai.
Yusep adalah koordinator integrasi; tugas Falih, Adam, dan Dimas tetap dikerjakan pemiliknya.

## 6. Transactional Business Flow (ACID)

Alur target berikut harus dikembangkan dan dibuktikan oleh pemilik domain masing-masing:

1. Customer memilih film, jadwal, dan kursi.
2. Sistem memvalidasi ketersediaan kursi pada jadwal tersebut.
3. Sistem memulai database transaction.
4. Sistem membuat satu record booking.
5. Sistem membuat tiket sesuai jumlah kursi.
6. Database memastikan kursi aktif tidak dipesan ganda.
7. Jika seluruh proses berhasil, transaksi di-COMMIT.
8. Jika salah satu proses gagal, seluruh perubahan di-ROLLBACK.
9. Customer melakukan simulasi pembayaran.
10. Ketika pembayaran berhasil, status payment, booking, dan ticket diperbarui secara atomik melalui satu transaksi database.

**Skenario yang wajib diuji:**

- Dua pelanggan memesan kursi yang sama secara bersamaan.
- Gagal membuat salah satu tiket saat booking multi-kursi.
- Pembayaran gagal.
- Pembayaran berhasil tetapi terjadi kesalahan ketika memperbarui status tiket.
- Reservasi melewati batas waktu.
- Booking dibatalkan sebelum pembayaran.

Seluruh operasi kritis harus menjaga prinsip Atomicity, Consistency, Isolation, dan Durability.

Untuk kebutuhan transaksi, gunakan PostgreSQL transaction dengan koneksi psycopg yang sama untuk seluruh repository dalam satu operasi. Repository tidak boleh melakukan commit sendiri ketika terlibat transaksi lintas tabel.

## 7. Minimum Functional Features

Operasi berikut ditargetkan untuk dikembangkan melalui service Python dan query SQL:

1. Pengelolaan Customer dan Profile.
2. Pengelolaan Cinema, Studio, dan Seat.
3. Pengelolaan Movie dan Showtime.
4. Booking dan pemilihan kursi.
5. Pemrosesan pembayaran simulasi.
6. Pengambilan riwayat tiket.
7. Laporan penjualan dan okupansi.
8. Skrip migrasi, seed, dan CLI pemeriksaan koneksi database.

Pengembangan berfokus pada aturan bisnis, validasi input, serta hasil query yang dapat
diperiksa melalui pengujian dan skrip Python.

## 8. OOP Requirements

Sistem wajib menunjukkan penerapan empat pilar OOP:

- **Encapsulation:** Data dan operasi dikelola melalui class, dengan validasi dan aturan akses.
- **Abstraction:** Repository interface/abstract base class untuk operasi data yang sesuai.
- **Inheritance:** Base repository dan base service yang digunakan oleh beberapa modul.
- **Polymorphism:** Implementasi berbeda terhadap kontrak yang sama, misalnya metode pemrosesan pembayaran.

Design pattern utama: Repository Pattern dan Service Layer Pattern. Pattern tambahan hanya digunakan jika benar-benar relevan.

## 9. Testing Requirements

Setiap anggota bertanggung jawab menulis pengujian untuk modulnya sendiri.

Minimal meliputi:

- CRUD testing.
- Input validation testing.
- Business logic testing.
- Foreign key dan unique constraint testing.
- Booking transaction rollback.
- Double-booking concurrency testing.
- Payment transaction testing.
- Report aggregation testing.

Unit test menggunakan Pytest. Pengujian transaksi database menggunakan integration test dengan PostgreSQL test database terpisah.

## 10. Development Timeline

| Minggu | Target |
|---|---|
| 1 | Finalisasi ERD, normalisasi 3NF, setup project, database, kontrak service |
| 2 | Implementasi CRUD dan modul fitur masing-masing |
| 3 | Implementasi transaksi, integrasi modul, pengujian |
| 4 | Penyempurnaan, dokumentasi, demo, dan presentasi |

Setiap anggota wajib memperbarui log kontribusi mingguan dan melakukan commit pada repository GitHub.

## 11. Git Workflow

Acuan rinci: [GIT_WORKFLOW.md](GIT_WORKFLOW.md).

Branch utama:

- `main` — Versi aplikasi stabil.
Feature branch:

- `feature/customer-management` — Yusep
- `feature/cinema-showtime` — Falih
- `feature/booking-ticket` — Adam
- `feature/payment-reporting` — Dimas

Tidak ada push langsung ke `main`. Seluruh perubahan fitur melalui Pull Request ke `main`,
lolos tes, dan ditinjau minimal satu anggota lain sebelum digabung. Branch `develop`
tidak digunakan pada pelaksanaan proyek ini. Yusep mengoordinasikan integrasi. Branch
fitur anggota dipertahankan sebagai bukti riwayat kontribusi. Pengaturan proteksi branch
perlu diaktifkan admin repository.

Perubahan database wajib menggunakan file migrasi SQL berurutan yang dijalankan melalui runner Python. File migrasi yang sudah diterapkan tidak boleh diubah. Anggota tidak boleh mengubah skema utama secara sepihak tanpa koordinasi.

## 12. Academic Deliverables

Seluruh anggota berkontribusi dalam penyusunan dokumen akhir berikut:

1. Dokumen analisis kebutuhan dan proses bisnis.
2. ERD dan pembuktian normalisasi sampai 3NF.
3. DDL lengkap beserta PK, FK, UNIQUE, CHECK, dan constraint lain.
4. Kumpulan SQL JOIN, subquery, agregasi, dan penjelasannya.
5. Minimal satu trigger/stored procedure dan bukti penerapan ACID.
6. UML Class Diagram.
7. Source code lengkap di GitHub dengan riwayat commit.
8. Laporan penerapan empat pilar OOP dan design pattern.
9. Unit test untuk method kritis.
10. Log kontribusi kelompok per minggu.
11. Video demo 5–10 menit dan slide presentasi.

## 13. Definition of Done

Daftar berikut adalah kriteria hasil akhir yang perlu dibuktikan tim:

- Service dan skrip command-line dapat dijalankan secara lokal.
- Database PostgreSQL terhubung dengan baik.
- Seluruh tabel dan relasi sesuai ERD.
- CRUD entitas utama tersedia, dengan aturan pembatalan/soft delete untuk data transaksi yang harus mempertahankan riwayat.
- Relasi 1:1 Customer–Profile terimplementasi.
- Proses booking hingga pembayaran berjalan end-to-end.
- Double booking dicegah oleh mekanisme database.
- Rollback transaksi dapat didemonstrasikan.
- Laporan berdasarkan query agregasi tersedia.
- Unit test dan integration test kritis berhasil.
- Dokumentasi akademik dan kontribusi kelompok lengkap.

**Prioritas akhir:** Database correctness, transaction safety, OOP implementation, functional completeness, dan dokumentasi akademik.
