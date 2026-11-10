-- Query laporan yang dipakai ReportRepository.
-- Semua parameter waktu dikirim dari service sebagai parameter %s.
SET search_path TO system_ticketing_bioskop;

-- 1. Pendapatan payment SUCCESS per hari (UTC).
SELECT (date_trunc('day', paid_at AT TIME ZONE 'UTC') AT TIME ZONE 'UTC') AS day,
       COUNT(*) AS payment_count,
       COALESCE(SUM(amount), 0) AS revenue
FROM payments
WHERE status = 'SUCCESS'
  AND paid_at >= %s
  AND paid_at < %s
GROUP BY day
ORDER BY day;

-- 2. Tiket ISSUED dan pendapatan per film; film tanpa penjualan tetap muncul.
SELECT m.movie_id,
       m.title,
       COUNT(t.ticket_id) FILTER (WHERE t.status = 'ISSUED') AS paid_tickets,
       COALESCE(SUM(t.ticket_price) FILTER (WHERE t.status = 'ISSUED'), 0) AS revenue
FROM movies AS m
LEFT JOIN showtimes AS s
    ON s.movie_id = m.movie_id
   AND s.starts_at >= %s
   AND s.starts_at < %s
   AND s.status <> 'CANCELLED'
LEFT JOIN tickets AS t ON t.showtime_id = s.showtime_id
GROUP BY m.movie_id, m.title
ORDER BY paid_tickets DESC, m.movie_id;

-- 3. Okupansi tiket ISSUED terhadap kursi aktif studio per jadwal.
SELECT s.showtime_id,
       m.title AS movie_title,
       st.studio_name,
       c.name AS cinema_name,
       s.starts_at,
       COALESCE(seat_counts.total_seats, 0) AS total_seats,
       COALESCE(ticket_counts.sold_tickets, 0) AS sold_tickets,
       CASE
           WHEN COALESCE(seat_counts.total_seats, 0) = 0 THEN 0
           ELSE LEAST(
               ROUND(
                   COALESCE(ticket_counts.sold_tickets, 0)::numeric
                   / seat_counts.total_seats,
                   4
               ),
               1
           )
       END AS occupancy_ratio
FROM showtimes AS s
JOIN movies AS m ON m.movie_id = s.movie_id
JOIN studios AS st ON st.studio_id = s.studio_id
JOIN cinemas AS c ON c.cinema_id = st.cinema_id
LEFT JOIN (
    SELECT studio_id, COUNT(*) AS total_seats
    FROM seats
    WHERE is_active
    GROUP BY studio_id
) AS seat_counts ON seat_counts.studio_id = s.studio_id
LEFT JOIN (
    SELECT showtime_id, COUNT(*) AS sold_tickets
    FROM tickets
    WHERE status = 'ISSUED'
    GROUP BY showtime_id
) AS ticket_counts ON ticket_counts.showtime_id = s.showtime_id
WHERE s.starts_at >= %s
  AND s.starts_at < %s
  AND s.status <> 'CANCELLED'
ORDER BY s.starts_at, s.showtime_id;

-- 4. Rasio keberhasilan percobaan payment pada rentang created_at.
SELECT COUNT(*) AS total_attempts,
       COUNT(*) FILTER (WHERE status = 'SUCCESS') AS success_count,
       COUNT(*) FILTER (WHERE status = 'FAILED') AS failed_count,
       COUNT(*) FILTER (WHERE status = 'PENDING') AS pending_count,
       CASE
           WHEN COUNT(*) = 0 THEN 0
           ELSE ROUND(
               COUNT(*) FILTER (WHERE status = 'SUCCESS')::numeric / COUNT(*),
               4
           )
       END AS success_ratio
FROM payments
WHERE created_at >= %s
  AND created_at < %s;
