-- Penjaga integritas payment: nominal harus sama dengan total booking.
-- Trigger berjalan pada koneksi/transaksi yang sama dengan service payment.

CREATE OR REPLACE FUNCTION validate_payment_amount() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    booking_total NUMERIC(12, 2);
BEGIN
    -- Kunci booking agar total tidak berubah selama percobaan pembayaran dicatat.
    SELECT total_amount INTO booking_total
    FROM bookings
    WHERE booking_id = NEW.booking_id
    FOR SHARE;

    IF booking_total IS NULL THEN
        RAISE EXCEPTION 'Payment booking does not exist' USING ERRCODE = '23503';
    END IF;
    IF NEW.amount IS DISTINCT FROM booking_total THEN
        RAISE EXCEPTION 'Payment amount must equal booking total' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;

ALTER FUNCTION validate_payment_amount() SET search_path FROM CURRENT;

DROP TRIGGER IF EXISTS trg_payment_amount ON payments;
CREATE TRIGGER trg_payment_amount
BEFORE INSERT OR UPDATE OF booking_id, amount ON payments
FOR EACH ROW EXECUTE FUNCTION validate_payment_amount();
