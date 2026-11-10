# Desain boilerplate

## Tujuan dan batas pekerjaan

Repository menyediakan fondasi bagi empat pemilik domain untuk mengembangkan sistem
ticketing melalui Python, OOP, PostgreSQL, transaksi ACID, dan automated testing.
Desain ini menjelaskan pemisahan tanggung jawab serta hubungan antarmodul.

Revisi desain ini tidak menambah operasi bisnis, query fitur, migration, trigger, tes bisnis,
atau script demonstrasi milik anggota. Implementasi yang sudah ada berasal dari baseline
sebelumnya. [Pembagian tugas](TEAM_TASKS.md) adalah backlog anggota, bukan klaim fitur selesai.

Pembaruan setelah revisi desain: domain customer/profile milik Yusep telah digabungkan ke
`main`, termasuk CRUD, detail JOIN, pencarian, aktif/nonaktif, transaksi gabungan, serta
argumen CLI. Lihat [CUSTOMERS.md](CUSTOMERS.md) untuk kontrak, demo, bukti pengujian, dan
pekerjaan integrasi yang tersisa. Tabel baseline di bawah tetap mencatat kondisi sebelum
implementasi tersebut; bukti review formal dicatat di
[log kontribusi](CONTRIBUTION_LOG.md).

Pembaruan setelah revisi desain: domain payment/reporting milik Dimas telah digabungkan ke
`main` pada commit `5a59b92`, termasuk simulasi payment, transaksi atomik
payment→booking→tiket, trigger nominal, empat laporan agregasi, CLI `payment`/`report`,
serta demo end-to-end. Lihat [PAYMENTS.md](PAYMENTS.md) untuk kontrak, SQL, dan bukti
pengujian; penerimaan/review formal tim dicatat di [log kontribusi](CONTRIBUTION_LOG.md).

## Alur pemanggilan

**Script Python atau Pytest → Service → Repository → psycopg → PostgreSQL**

| Bagian | Tanggung jawab | Batas |
|---|---|---|
| `main.py` | Entry point, konfigurasi, eksekusi handler, pemeriksaan koneksi, dan error | Tidak mendaftarkan setiap action atau menjalankan aturan bisnis |
| `cli/parser.py` | Definisi action beserta handler, argumen bersama, validasi sintaks | Tidak membuka koneksi database |
| `cli/commands.py` | Handler kecil yang meneruskan input CLI ke service | Aturan bisnis tetap di service; SQL tetap di repository |
| `cli/output.py` | Serialisasi dataclass/datetime dan output JSON | Tidak mengubah data domain |
| `core/` | Settings, exception domain, dan enum bersama | Tidak mengandung SQL fitur |
| `database/` | Koneksi, batas transaksi, kontrak identitas record, runner migration | Tidak mengatur lifecycle booking/payment |
| `shared/` | Repository ABC, helper eksekusi query, service baca, validator bersama | Tidak membangun query otomatis atau menjalankan commit dari repository |
| `shared/limits.py`, `modules/customers/limits.py` | Batas input umum serta ukuran field domain customer/profile | Konstanta Python mengikuti skema; perubahan DDL tetap melalui migration |
| `modules/*/models.py` | Dataclass hasil query, enum status, alias identitas `.id` | Tidak mengakses database; relasi dibaca dengan JOIN eksplisit |
| `modules/*/repository.py` | SQL parameterized dan pembacaan/penulisan data domain | Menerima koneksi dari service; tidak membuka transaksi terpisah |
| `modules/*/service.py` | Validasi, kalkulasi, transisi status, orchestration operasi domain | Pemilik domain melengkapi aturan bisnisnya |
| `migrations/` | Versi DDL dan perubahan SQL yang dieksekusi runner | File yang telah diterapkan tidak diedit |
| `sql/` | Referensi/contoh SQL yang perlu ditinjau pemilik domain | Bukan jalur kedua untuk menerapkan perubahan skema |
| `tests/` | Pembuktian unit dan integrasi | Tes baseline tidak menyatakan seluruh alur bisnis selesai |
| `scripts/` | Migration dan seed yang tersedia; lokasi demo target tim | Demo end-to-end tetap pekerjaan anggota |

## Ownership direktori

```text
src/cinema_ticketing/
├── main.py                  # fondasi; koordinasi Yusep
├── cli/                     # Yusep: parser, handler, output terminal
├── core/                    # Yusep
├── database/                # Yusep
├── shared/                  # Yusep; kontrak disepakati semua anggota
└── modules/
    ├── customers/           # Yusep
    ├── cinemas/             # Falih
    ├── movies/              # Falih
    ├── bookings/            # Adam
    ├── payments/            # Dimas
    └── reports/             # Dimas; tanpa tabel domain baru
migrations/                  # pemilik perubahan + koordinasi Yusep
sql/                         # Dimas
tests/                       # masing-masing pemilik domain
scripts/                     # pemilik skenario; integrasi dikoordinasikan Yusep
docs/                        # acuan bersama; kontribusi dicatat per anggota
```

Struktur mengikuti repository yang benar-benar ada. `connection.py` menangani koneksi
psycopg; tidak ada lapisan pemetaan query otomatis. Runner adalah `scripts/migrate.py`,
dan seed tersedia di `scripts/seed.py`. Path pada lampiran tugas telah diselaraskan ke
struktur ini. Nilai uang memakai `Decimal`/`NUMERIC(12,2)`.

## Kontrak antarmodul yang perlu disepakati

Nama di bawah merupakan **usulan desain**, bukan operasi yang ditambahkan oleh revisi ini.
Tim menetapkan signature final sebelum mengembangkan fitur.

| Pemilik | Operasi target | Input utama | Hasil/kegagalan yang perlu disepakati |
|---|---|---|---|
| Yusep | Kelola customer/profile | Identitas, username, email, data profile | Record/ID; validasi, duplikat, tidak ditemukan |
| Falih | Daftar jadwal dan kursi tersedia | Movie/studio/showtime, waktu | Jadwal, studio, seat ID, harga; bentrok/tidak aktif |
| Adam | Reservasi kursi | Customer ID, showtime ID, seat IDs | Booking, kode, total, expiry, tiket; konflik kursi/rollback |
| Adam | Cancel/expire booking | Booking ID dan waktu operasi | Booking/tiket berubah bersama; transisi tidak sah |
| Dimas | Proses percobaan payment | Booking ID, nominal, metode, referensi, hasil simulasi | Payment attempt; sukses/gagal, retry, booking tidak valid |
| Dimas | Laporan | Rentang waktu dan filter domain | Baris agregasi; rentang/filter tidak valid |

Gunakan ID entitas dari ERD, bukan objek service lintas modul yang menyimpan koneksi.
Hasil query berupa dataclass atau struktur data laporan yang disepakati. Exception domain
berasal dari `core/exceptions.py`; detail error SQL diterjemahkan oleh pemilik service.

## Transaksi dan ketergantungan

Satu operasi bisnis atomik memiliki satu pemilik transaksi. Semua repository yang terlibat
menerima koneksi yang sama. `Database.transaction()` melakukan commit saat blok berhasil,
rollback saat terjadi exception, lalu menutup koneksi.

| Operasi target | Pemilik transaksi | Tabel yang terlibat |
|---|---|---|
| Customer dan profile dibuat/diubah bersama | Yusep | `customers`, `profile` |
| Reservasi multi-kursi | Adam | `bookings`, `tickets`; membaca customer, showtime, seat |
| Cancel/expiry | Adam | `bookings`, `tickets` |
| Konfirmasi pembayaran | Dimas, dengan kontrak status dari Adam | `payments`, `bookings`, `tickets` |
| Laporan | Dimas | Query baca pada tabel terkait |

Constraint database adalah lapisan penjaga integritas. Pemilik service tetap harus
mengembangkan validasi, penanganan konflik, transisi status, dan tes skenario bisnis.
Status tiket aktif adalah `RESERVED/ISSUED`, booking dibayar adalah `PAID`, dan payment
berhasil adalah `SUCCESS`.

## Database dan sumber acuan

Schema wajib: `system_ticketing_bioskop`. Koneksi aplikasi mengatur `search_path`
per transaksi. Konfigurasi lokal serta cara migration ada di [MIGRATIONS.md](MIGRATIONS.md).
Nama field, tipe, PK, dan FK mengikuti [ERD final](ERD_Final_Sistem_Ticketing_Bioskop.drawio).

Kolom teknis/legacy dari baseline tetap dipertahankan oleh migration sebelumnya. Mengubah
kolom tersebut adalah pekerjaan skema tersendiri yang perlu disepakati pemilik domain.

## Status baseline sebelum revisi desain

*Tabel ini adalah snapshot sebelum revisi desain dan tidak mencerminkan status terkini.
Status implementasi sekarang ada di [TEAM_TASKS.md](TEAM_TASKS.md) bagian 10 November 2026
serta [CONTRIBUTION_LOG.md](CONTRIBUTION_LOG.md).*

| Bagian | Yang sudah ada | Yang belum dibuktikan selesai |
|---|---|---|
| Infrastruktur | Settings, koneksi, transaction context, CLI check, migration, seed, CI | Review/finalisasi anggota sesuai pembagian tugas |
| Customer | Dataclass, query baca, contoh create, validasi dasar | CRUD lengkap, profile service, pencarian/detail, nonaktifkan |
| Cinema/movie/showtime | Dataclass, repository dan service baca dasar | CRUD dan orchestration/validasi service lengkap |
| Booking/ticket | Dataclass, repository dan service baca dasar | Reservasi, kalkulasi, cancel, expiry, tes concurrency bisnis |
| Payment | Dataclass, repository dan service baca dasar | Simulasi, retry, nominal, orchestration status atomik |
| Reports | Kerangka constructor dan contoh SQL | Service laporan, hasil agregasi terverifikasi |
| Skema dan tes | Migration serta tes fondasi/constraint terhadap ERD | Pembuktian seluruh alur target end-to-end |

Keberadaan class, constraint, atau contoh query bukan bukti bahwa seluruh tugas pemilik
domain telah selesai. Status implementasi hanya diperbarui berdasarkan hasil kerja tim.

## Diagram pendukung

| Berkas | Makna |
|---|---|
| [Application flow](Application_Flow_Ticketing_Bioskop.drawio) | Rancangan hubungan pemanggil Python, domain, dan layer akses data |
| [Alur pemesanan](User_Flow_Pemesanan_Tiket_Bioskop.drawio) | Skenario target pemesanan melalui script/test |
| [Use case](Use_Case_Diagram_Ticketing_Bioskop.drawio) | Kebutuhan stakeholder domain untuk demonstrasi Python |
| [Transaksi ACID](Transaction_Flow_ACID_Ticketing_Bioskop.drawio) | Rancangan batas transaksi reservasi dan pembayaran |

Keempat diagram alur menggambarkan target pengembangan. ERD adalah acuan struktur data;
diagram alur tidak menyatakan operasi bisnisnya sudah diimplementasikan.
