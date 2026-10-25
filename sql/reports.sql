-- Contoh pendapatan dari pembayaran berhasil per hari (UTC).
SET search_path TO system_ticketing_bioskop;

SELECT date_trunc('day', created_at AT TIME ZONE 'UTC') AS day,
       SUM(amount) AS revenue
FROM payments
WHERE status = 'SUCCESS'
GROUP BY day
ORDER BY day;

-- Contoh jumlah tiket dibayar per film, termasuk film tanpa penjualan.
SELECT m.movie_id, m.title, COUNT(t.ticket_id) AS paid_tickets
FROM movies AS m
LEFT JOIN showtimes AS s ON s.movie_id = m.movie_id
LEFT JOIN tickets AS t ON t.showtime_id = s.showtime_id AND t.status = 'ISSUED'
GROUP BY m.movie_id, m.title
ORDER BY paid_tickets DESC, m.movie_id;
