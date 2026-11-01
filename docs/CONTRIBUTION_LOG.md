# Log kontribusi anggota

Isi oleh pelaksana pekerjaan berdasarkan commit/PR dan pengujian yang benar-benar ada.
Daftar tugas target berada di [TEAM_TASKS.md](TEAM_TASKS.md). Tidak ada pekerjaan anggota
yang ditandai selesai hanya karena fondasi repository atau dokumen desain tersedia.

| Tanggal | Anggota | Domain/perubahan | Commit/PR | Pengujian/bukti | Reviewer/hasil |
|---|---|---|---|---|---|
| 2026-10-26 | Falih | Sub-Project 1 cinema/studio/seat: model selaras skema + `StudioLayout`, repository CRUD/soft-delete/batch (`%s` parameterized), service validasi + transaksi atomik cascade soft-delete cinema→studio→kursi, `generate_layout`/`get_layout` denah kursi, translasi `UniqueViolation` → `ConflictError`; `tests/__init__.py` agar unit & integration boleh ber-nama file sama | `feature/cinema-showtime` 7636312, cb20224, 5f9b661, bc36581, bec70c6 | `ruff check .` dan `ruff format --check .` bersih; `pytest tests/unit tests/integration` 94 lulus di PostgreSQL 18 `cinema_ticketing_test` (termasuk cascade soft-delete, constraint unik studio/kursi, trigger `trg_seat_studio_immutable`) | Menunggu review tim |
| 2026-10-26 | Yusep (dibantu Codex) | Melengkapi customer/profile CRUD, pencarian/detail, aktif/nonaktif, transaksi gabungan, CLI modular, konstanta dan validator bersama, perbaikan panjang email Unicode, tes regresi dan demo; [rincian](CUSTOMERS.md) | [Commit pada branch feature/customer-management](https://github.com/Team-Cat-Croissant/system-ticketing-bioskop/commits/feature/customer-management); PR belum dibuat | Suite penuh terbaru: 169 passed; Ruff lint/format lolos; demo PostgreSQL sebelumnya berhasil, record tes/demo kembali nol | Review tim belum dilakukan; integrasi validasi booking menunggu koordinasi Adam |
| 2026-10-31 | Adam | Sub-Project 3 booking & ticket: model BookingWithTickets, BookingRepository & TicketRepository (batch creation, parameterized %s), BookingService transaksi atomik multi-kursi, snapshot harga, pembatalan & pembebasan kursi, sistem expiry, kontrak pembayaran mark_paid untuk Dimas, serta dokumentasi domain | `feature/booking-ticket` e5fbf0d, 6bed67e, a05502e, c597cb0, d8f5478, df2a457 | `ruff check .` dan `ruff format --check .` bersih; `pytest` 144 lulus (38 unit + 12 integration bookings meliputi atomic rollback, double-booking race condition, cancel release seat, batch expiry, contract mark_paid) di PostgreSQL cinema_ticketing_test | Direview Falih (request changes) |
| 2026-11-01 | Adam | Revisi PR #3 (review Falih): refactor query lintas domain ke Customer/Showtime/SeatRepository (bebas raw SQL di service), SeatRepository.get_many, multi-row batch insert tiket, enum status binding, docstring kode booking, dan penyesuaian status review kontrak Dimas | PR #3 `feature/booking-ticket` | `ruff check .` dan `ruff format --check .` bersih; `pytest` 144 lulus (unit & integration) di PostgreSQL 18 `cinema_ticketing_test` | Menunggu konfirmasi Falih & Dimas |

Gunakan nama Yusep, Falih, Adam, atau Dimas sesuai pelaksana. Catat review dan penyelesaian
konflik secara terpisah jika merupakan kontribusi tersendiri. Hindari mengatribusikan kode
baseline atau pekerjaan anggota lain sebagai implementasi pribadi.
