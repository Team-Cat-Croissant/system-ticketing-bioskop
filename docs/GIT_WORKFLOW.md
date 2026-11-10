# Workflow Git tim

## Branch dan pemilik

| Branch | Tujuan/pemilik |
|---|---|
| `main` | Versi stabil, integrasi perubahan yang telah ditinjau, dan hasil akhir |
| `feature/customer-management` | Yusep |
| `feature/cinema-showtime` | Falih |
| `feature/booking-ticket` | Adam |
| `feature/payment-reporting` | Dimas |
| `docs/*` | Penyelarasan dokumen/desain bersama |

Aturan tim: perubahan tidak di-push langsung ke `main`. Feature branch dibuat dari `main`,
lalu diajukan melalui Pull Request kembali ke `main`. Branch dokumentasi dapat di-push
untuk ditinjau tanpa mengubah branch stabil.

Branch integrasi `develop` tidak digunakan pada pelaksanaan proyek ini. PR fitur booking
dan payment telah digabung langsung ke `main` setelah pemeriksaan; riwayatnya tercatat di
[log kontribusi](CONTRIBUTION_LOG.md). Branch fitur keempat anggota
(`feature/customer-management`, `feature/cinema-showtime`, `feature/booking-ticket`,
`feature/payment-reporting`) dipertahankan di remote sebagai bukti riwayat kontribusi dan
tidak dihapus setelah merge. Aturan di dokumen ini tidak mengaktifkan proteksi GitHub
secara otomatis.

## Aturan PR

1. Pemilik domain mengerjakan tugas pada branch fiturnya sendiri.
2. Minimal satu anggota lain melakukan review sebelum merge. Yusep mengoordinasikan integrasi.
3. PR menyebutkan masalah, perubahan, pengujian, serta dampak terhadap kontrak/migration.
4. PR harus lolos pemeriksaan yang relevan. Jangan menggabungkan seluruh fitur tim dalam satu PR.
5. Perubahan lintas domain dibahas bersama pemilik terkait sebelum digabung.
6. Perubahan skema menggunakan migration SQL baru, dengan nomor yang dikoordinasikan Yusep.
7. File migration yang sudah diterapkan tidak diubah; schema tetap `system_ticketing_bioskop`.
8. Log kontribusi diperbarui oleh pelaksana perubahan dengan bukti commit/PR dan tes.

Contoh pesan conventional commit:

```text
feat(booking): implement seat reservation
fix(payment): handle failed transactions
test(booking): prevent duplicate seats
docs(team): clarify module ownership
```

Contoh tersebut adalah format pesan, bukan implementasi atau penandaan tugas selesai.

## Berkas bersama

| Berkas/bagian | Cara koordinasi |
|---|---|
| `core/`, `database/`, `shared/` | Perubahan kontrak ditinjau Yusep dan pemakai terdampak |
| `migrations/` | Pemilik domain mengusulkan SQL; Yusep mengoordinasikan urutan |
| Status booking/ticket/payment | Adam dan Dimas menyepakati transisi serta pemilik transaksi |
| Ketersediaan kursi | Falih dan Adam menyepakati status aktif serta query baca |
| `docs/` | Dokumen diperbarui bersama implementasi, tanpa mengklaim tugas anggota lain selesai |

Pengaktifan branch protection, implementasi fitur, dan merge PR tetap tindakan
tim/koordinator pada tahap masing-masing; revisi desain tidak melakukannya.
