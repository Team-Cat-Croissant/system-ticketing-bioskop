# Data dummy untuk laporan progres

Dataset ini berisi data fiktif untuk memperlihatkan isi tabel, relasi booking/tiket,
serta payment dan agregasi laporan. Nama/email memakai penanda `dummy_`,
`dummy.*@example.com`, `[DUMMY]`, kode booking `DUMMY-BK-*`, dan referensi payment
`DUMMY-PAY-*`. Nomor telepon juga merupakan contoh fiktif. Payment yang dibuat adalah
data contoh; tidak ada transaksi pelanggan nyata.

## Mengisi database

Gunakan koneksi database aplikasi di `.env`. Setelah migration tersedia, jalankan:

```bash
python -m scripts.seed_dummy
```

Sumber data yang dapat dibaca adalah [sql/dummy_data.sql](../sql/dummy_data.sql).
Runner Python mengeksekusi seluruh file dalam satu transaksi; kegagalan membatalkan
semua insert. File SQL memakai `SET LOCAL` dan harus dijalankan dalam satu transaksi
jika dibuka langsung melalui database client.

Script tidak menghapus data lama, mereset sequence, atau menimpa data yang ditemukan.
Pemanggilan ulang tidak menggandakan dataset dan mempertahankan perubahan status/data
yang dibuat setelah seed. Tanggal jadwal ditentukan saat insert pertama: dua jadwal
besok pukul 14.00 dan 18.00 WIB, serta satu jadwal kemarin pukul 14.00 WIB per studio.
Pemanggilan ulang tidak memajukan jadwal lama, memperpanjang reservasi, menggandakan
payment, atau memberi payment baru pada booking yang statusnya sudah diubah pengguna.
Booking `PENDING` memiliki hold awal 45 menit; lewat waktu itu, jalankan proses expiry
bila dibutuhkan. Ini adalah dataset untuk ditinjau, bukan scheduler yang menjaga data
selalu berada di masa depan.

## Isi dataset awal

| Tabel | Jumlah | Contoh/keterangan |
|---|---:|---|
| customers | 8 | Alya, Bima, Citra, Danu, Elma, Fajar, Gita, Hadi; Hadi nonaktif |
| profile | 6 | Profile Alya sampai Fajar; Gita dan Hadi tanpa profile |
| cinemas | 2 | `[DUMMY] Cinema Merdeka` (Bandung), `[DUMMY] Cinema Pelangi` (Jakarta) |
| studios | 4 | Dua per bioskop: REGULAR dan PREMIERE |
| seats | 96 | Per studio: A1–A8, B1–B8, C1–C8; C8 nonaktif |
| movies | 4 | Petualangan di Langit Senja, Misteri Stasiun Tua, Keluarga di Ujung Pekan, Misi Planet Biru |
| showtimes | 12 | Delapan SCHEDULED mendatang dan empat COMPLETED historis |
| bookings | 12 | Empat PENDING, empat PAID, dua CANCELLED, dua EXPIRED |
| tickets | 24 | Dua per booking: delapan RESERVED, delapan ISSUED, empat CANCELLED, empat EXPIRED |
| payments | 5 | Empat SUCCESS untuk booking PAID, satu FAILED pada booking PENDING |

Setiap booking memakai satu jadwal dan kursi studio yang sesuai. Harga REGULAR
Rp45.000/tiket dan PREMIERE Rp70.000/tiket; total booking dua kursi Rp90.000 atau
Rp140.000. Booking PAID memiliki satu payment SUCCESS sebesar total booking dan tiket
berstatus ISSUED dengan `issued_at` terisi. Payment `DUMMY-PAY-FAIL-001` sengaja gagal
agar rasio sukses tidak 100%. ID mengikuti sequence database, sehingga tidak diasumsikan
mulai dari 1. `schema_migrations` tidak diisi oleh seed karena merupakan metadata runner
migration.

## Yang dibuka saat melaporkan progres

Di database client, refresh schema `system_ticketing_bioskop`, lalu buka tabel
`customers`, `profile`, `cinemas`, `studios`, `seats`, `movies`, `showtimes`, `bookings`,
`tickets`, dan `payments`. Pilih filter penanda dummy supaya data lain tidak tercampur.

Untuk memperlihatkan customer dengan/tanpa profile:

```sql
SELECT c.customer_id, c.username, c.email, c.is_active, p.full_name
FROM system_ticketing_bioskop.customers c
LEFT JOIN system_ticketing_bioskop.profile p USING (customer_id)
WHERE c.username LIKE 'dummy\_%' ESCAPE '\'
ORDER BY c.customer_id;
```

Untuk memperlihatkan hubungan booking sampai film dan kursi:

```sql
SELECT b.booking_code, c.username, b.status AS booking_status,
       m.title, ci.name AS cinema, st.studio_name,
       sh.starts_at, s.seat_row, s.seat_number,
       t.status AS ticket_status, t.ticket_price, b.total_amount
FROM system_ticketing_bioskop.bookings b
JOIN system_ticketing_bioskop.customers c USING (customer_id)
JOIN system_ticketing_bioskop.tickets t USING (booking_id)
JOIN system_ticketing_bioskop.showtimes sh USING (showtime_id)
JOIN system_ticketing_bioskop.movies m USING (movie_id)
JOIN system_ticketing_bioskop.seats s USING (seat_id)
JOIN system_ticketing_bioskop.studios st ON st.studio_id = sh.studio_id
JOIN system_ticketing_bioskop.cinemas ci USING (cinema_id)
WHERE b.booking_code LIKE 'DUMMY-BK-%'
ORDER BY b.booking_code, t.ticket_id;
```

Untuk memperlihatkan payment beserta status booking dan tiket:

```sql
SELECT b.booking_code, b.status AS booking_status, b.total_amount,
       p.provider_reference, p.payment_method, p.amount AS payment_amount,
       p.status AS payment_status, p.paid_at,
       count(t.ticket_id) FILTER (WHERE t.status = 'ISSUED') AS issued_tickets
FROM system_ticketing_bioskop.bookings b
JOIN system_ticketing_bioskop.payments p USING (booking_id)
LEFT JOIN system_ticketing_bioskop.tickets t USING (booking_id)
WHERE b.booking_code LIKE 'DUMMY-BK-%'
GROUP BY b.booking_id, p.payment_id
ORDER BY b.booking_code, p.payment_id;
```

Agregasi laporan dapat dibaca langsung dari tabel dummy, misalnya pendapatan per hari
dan rasio payment:

```sql
SELECT (paid_at AT TIME ZONE 'Asia/Jakarta')::date AS hari,
       count(*) AS jumlah_payment_sukses, sum(amount) AS pendapatan
FROM system_ticketing_bioskop.payments
WHERE status = 'SUCCESS'
GROUP BY hari
ORDER BY hari;

SELECT count(*) AS percobaan,
       count(*) FILTER (WHERE status = 'SUCCESS') AS sukses,
       count(*) FILTER (WHERE status = 'FAILED') AS gagal,
       round(
           count(*) FILTER (WHERE status = 'SUCCESS')::numeric / count(*), 4
       ) AS rasio_sukses
FROM system_ticketing_bioskop.payments
WHERE provider_reference LIKE 'DUMMY-PAY-%';
```

Untuk demo end-to-end yang memakai service dan seluruh laporan tanpa menyimpan data,
jalankan `python -m scripts.demo_payment_report`. Ringkasan di atas menunjukkan data
contoh dan relasi; bukan transaksi pelanggan nyata.
