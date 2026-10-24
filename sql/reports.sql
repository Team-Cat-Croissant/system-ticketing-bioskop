-- Contoh pendapatan dari pembayaran berhasil per hari (UTC).
SELECT date_trunc('day', created_at AT TIME ZONE 'UTC') AS day,
       SUM(amount) AS revenue
FROM payments
WHERE status = 'success'
GROUP BY day
ORDER BY day;

-- Contoh jumlah tiket dibayar per film, termasuk film tanpa penjualan.
SELECT m.id, m.title, COUNT(t.id) AS paid_tickets
FROM movies AS m
LEFT JOIN showtimes AS s ON s.movie_id = m.id
LEFT JOIN tickets AS t ON t.showtime_id = s.id AND t.status = 'paid'
GROUP BY m.id, m.title
ORDER BY paid_tickets DESC, m.id;
