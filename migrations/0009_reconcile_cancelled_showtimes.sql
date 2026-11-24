-- Reconcile pending reservations created before schedule cancellation released them.
WITH cancelled AS (
    UPDATE bookings b SET status = 'CANCELLED', updated_at = NOW()
    WHERE b.status = 'PENDING' AND EXISTS (
        SELECT 1
        FROM tickets t JOIN showtimes s USING (showtime_id)
        WHERE t.booking_id = b.booking_id AND s.status = 'CANCELLED'
    )
    RETURNING b.booking_id
)
UPDATE tickets t SET status = 'CANCELLED', updated_at = NOW()
FROM cancelled c
WHERE t.booking_id = c.booking_id AND t.status = 'RESERVED';
