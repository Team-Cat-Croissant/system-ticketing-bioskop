-- Kunci booking dengan FOR UPDATE agar dua percobaan SUCCESS bersamaan tidak
-- deadlock antara row lock trigger dan unique index payment sukses.
CREATE OR REPLACE FUNCTION validate_payment_amount() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    booking_total NUMERIC(12, 2);
BEGIN
    SELECT total_amount INTO booking_total
    FROM bookings
    WHERE booking_id = NEW.booking_id
    FOR UPDATE;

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
