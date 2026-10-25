-- Acuan: docs/ERD_Final_Sistem_Ticketing_Bioskop.drawio.
-- Gunakan RENAME/ALTER/ADD agar record dan foreign key lama tetap dipertahankan.
-- Kolom teknis/legacy yang tidak ada di diagram tidak dihapus untuk menjaga data lama.

DROP TRIGGER trg_ticket_studio ON tickets;
DROP TRIGGER trg_seat_studio_immutable ON seats;
DROP TRIGGER trg_showtime_studio_immutable ON showtimes;

ALTER TABLE customers RENAME COLUMN id TO customer_id;
ALTER TABLE customers RENAME COLUMN name TO username;
ALTER TABLE profile RENAME COLUMN id TO profile_id;
ALTER TABLE cinemas RENAME COLUMN id TO cinema_id;
ALTER TABLE studios RENAME COLUMN id TO studio_id;
ALTER TABLE studios RENAME COLUMN name TO studio_name;
ALTER TABLE seats RENAME COLUMN id TO seat_id;
ALTER TABLE movies RENAME COLUMN id TO movie_id;
ALTER TABLE showtimes RENAME COLUMN id TO showtime_id;
ALTER TABLE bookings RENAME COLUMN id TO booking_id;
ALTER TABLE bookings RENAME COLUMN code TO booking_code;
ALTER TABLE tickets RENAME COLUMN id TO ticket_id;
ALTER TABLE tickets RENAME COLUMN price TO ticket_price;
ALTER TABLE payments RENAME COLUMN id TO payment_id;
ALTER TABLE payments RENAME COLUMN reference TO provider_reference;
ALTER TABLE payments RENAME COLUMN method TO payment_method;

ALTER TABLE customers ALTER COLUMN customer_id TYPE BIGINT;
ALTER TABLE profile ALTER COLUMN profile_id TYPE BIGINT, ALTER COLUMN customer_id TYPE BIGINT;
ALTER TABLE cinemas ALTER COLUMN cinema_id TYPE BIGINT;
ALTER TABLE studios ALTER COLUMN studio_id TYPE BIGINT, ALTER COLUMN cinema_id TYPE BIGINT;
ALTER TABLE seats ALTER COLUMN seat_id TYPE BIGINT, ALTER COLUMN studio_id TYPE BIGINT;
ALTER TABLE movies ALTER COLUMN movie_id TYPE BIGINT;
ALTER TABLE showtimes ALTER COLUMN showtime_id TYPE BIGINT,
    ALTER COLUMN movie_id TYPE BIGINT, ALTER COLUMN studio_id TYPE BIGINT;
ALTER TABLE bookings ALTER COLUMN booking_id TYPE BIGINT, ALTER COLUMN customer_id TYPE BIGINT;
ALTER TABLE tickets ALTER COLUMN ticket_id TYPE BIGINT, ALTER COLUMN booking_id TYPE BIGINT,
    ALTER COLUMN showtime_id TYPE BIGINT, ALTER COLUMN seat_id TYPE BIGINT;
ALTER TABLE payments ALTER COLUMN payment_id TYPE BIGINT, ALTER COLUMN booking_id TYPE BIGINT;

ALTER SEQUENCE customers_id_seq AS BIGINT;
ALTER SEQUENCE profile_id_seq AS BIGINT;
ALTER SEQUENCE cinemas_id_seq AS BIGINT;
ALTER SEQUENCE studios_id_seq AS BIGINT;
ALTER SEQUENCE seats_id_seq AS BIGINT;
ALTER SEQUENCE movies_id_seq AS BIGINT;
ALTER SEQUENCE showtimes_id_seq AS BIGINT;
ALTER SEQUENCE bookings_id_seq AS BIGINT;
ALTER SEQUENCE tickets_id_seq AS BIGINT;
ALTER SEQUENCE payments_id_seq AS BIGINT;

ALTER TABLE customers ALTER COLUMN email TYPE VARCHAR(160), ALTER COLUMN phone TYPE VARCHAR(20),
    ADD CONSTRAINT uq_customers_username UNIQUE (username);
ALTER TABLE profile ADD COLUMN full_name VARCHAR(120), ADD COLUMN description VARCHAR(120),
    ADD COLUMN about VARCHAR(200);
ALTER TABLE cinemas ADD COLUMN city VARCHAR(80);
ALTER TABLE studios ALTER COLUMN studio_name TYPE VARCHAR(50),
    ADD COLUMN studio_type VARCHAR(30) NOT NULL DEFAULT 'REGULAR';
ALTER TABLE seats ALTER COLUMN seat_row TYPE VARCHAR(3), ALTER COLUMN seat_number TYPE SMALLINT,
    ADD COLUMN seat_class VARCHAR(16) NOT NULL DEFAULT 'REGULAR';
ALTER TABLE movies ADD COLUMN genre VARCHAR(60);
ALTER TABLE bookings ALTER COLUMN booking_code TYPE VARCHAR(24),
    ALTER COLUMN total_amount TYPE NUMERIC(12,2);
ALTER TABLE showtimes ALTER COLUMN base_price TYPE NUMERIC(12,2),
    ADD COLUMN status VARCHAR(16) NOT NULL DEFAULT 'SCHEDULED';
UPDATE showtimes SET status = 'CANCELLED' WHERE NOT is_active;
ALTER TABLE showtimes ADD CONSTRAINT ck_showtimes_status
    CHECK (status IN ('SCHEDULED', 'CANCELLED', 'COMPLETED'));
ALTER TABLE tickets ALTER COLUMN ticket_price TYPE NUMERIC(12,2), ADD COLUMN issued_at TIMESTAMPTZ;
ALTER TABLE payments ALTER COLUMN provider_reference TYPE VARCHAR(100),
    ALTER COLUMN payment_method TYPE VARCHAR(24), ALTER COLUMN amount TYPE NUMERIC(12,2),
    ADD COLUMN paid_at TIMESTAMPTZ;

ALTER TABLE bookings DROP CONSTRAINT ck_bookings_booking_status;
ALTER TABLE tickets DROP CONSTRAINT ck_tickets_ticket_status;
ALTER TABLE payments DROP CONSTRAINT ck_payments_payment_status;
DROP INDEX uq_tickets_active_showtime_seat;

UPDATE bookings SET status = upper(status);
UPDATE tickets SET status = CASE WHEN status = 'paid' THEN 'ISSUED' ELSE upper(status) END;
UPDATE payments SET status = upper(status);
ALTER TABLE bookings ALTER COLUMN status TYPE VARCHAR(16), ALTER COLUMN status SET DEFAULT 'PENDING',
    ADD CONSTRAINT ck_bookings_booking_status CHECK (status IN ('PENDING','PAID','CANCELLED','EXPIRED'));
ALTER TABLE tickets ALTER COLUMN status TYPE VARCHAR(16), ALTER COLUMN status SET DEFAULT 'RESERVED',
    ADD CONSTRAINT ck_tickets_ticket_status CHECK (status IN ('RESERVED','ISSUED','CANCELLED','EXPIRED'));
ALTER TABLE payments ALTER COLUMN status TYPE VARCHAR(16), ALTER COLUMN status SET DEFAULT 'PENDING',
    ADD CONSTRAINT ck_payments_payment_status CHECK (status IN ('PENDING','SUCCESS','FAILED'));

CREATE UNIQUE INDEX uq_tickets_active_showtime_seat ON tickets (showtime_id, seat_id)
    WHERE status IN ('RESERVED', 'ISSUED');
CREATE UNIQUE INDEX uq_payments_success_booking ON payments (booking_id) WHERE status = 'SUCCESS';

-- Rentang numerik satu titik mewakili kesamaan studio; rentang waktu memakai [mulai, akhir).
-- Semua operator GiST ini bawaan PostgreSQL sehingga tidak memerlukan extension tambahan.
ALTER TABLE showtimes DROP CONSTRAINT uq_showtimes_studio_id;
ALTER TABLE showtimes ADD CONSTRAINT ex_showtimes_no_overlap EXCLUDE USING gist (
    numrange(studio_id::numeric, studio_id::numeric, '[]') WITH &&,
    tstzrange(starts_at, ends_at, '[)') WITH &&
) WHERE (status <> 'CANCELLED');

DO $$
BEGIN
    IF EXISTS (
        SELECT booking_id FROM tickets GROUP BY booking_id HAVING count(DISTINCT showtime_id) > 1
    ) THEN
        RAISE EXCEPTION 'Existing booking contains tickets for multiple showtimes';
    END IF;
END;
$$;

CREATE OR REPLACE FUNCTION validate_ticket_studio() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    seat_studio bigint;
    showtime_studio bigint;
BEGIN
    -- Kunci booking untuk menserialkan penambahan tiket pada checkout yang sama.
    PERFORM 1 FROM bookings WHERE booking_id = NEW.booking_id FOR UPDATE;
    SELECT studio_id INTO seat_studio FROM seats WHERE seat_id = NEW.seat_id FOR SHARE;
    SELECT studio_id INTO showtime_studio FROM showtimes WHERE showtime_id = NEW.showtime_id FOR SHARE;
    IF seat_studio IS NULL OR showtime_studio IS NULL OR seat_studio <> showtime_studio THEN
        RAISE EXCEPTION 'Seat must belong to the showtime studio' USING ERRCODE = '23514';
    END IF;
    IF EXISTS (
        SELECT 1 FROM tickets WHERE booking_id = NEW.booking_id
        AND showtime_id <> NEW.showtime_id AND ticket_id <> NEW.ticket_id
    ) THEN
        RAISE EXCEPTION 'All tickets in a booking must use the same showtime' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_ticket_studio
BEFORE INSERT OR UPDATE OF booking_id, seat_id, showtime_id ON tickets
FOR EACH ROW EXECUTE FUNCTION validate_ticket_studio();

CREATE OR REPLACE FUNCTION prevent_referenced_studio_change() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.studio_id IS DISTINCT FROM OLD.studio_id THEN
        IF TG_TABLE_NAME = 'seats' THEN
            IF EXISTS (SELECT 1 FROM tickets WHERE seat_id = OLD.seat_id) THEN
                RAISE EXCEPTION 'Cannot move a seat referenced by tickets' USING ERRCODE = '23514';
            END IF;
        ELSIF TG_TABLE_NAME = 'showtimes' THEN
            IF EXISTS (SELECT 1 FROM tickets WHERE showtime_id = OLD.showtime_id) THEN
                RAISE EXCEPTION 'Cannot move a showtime referenced by tickets'
                    USING ERRCODE = '23514';
            END IF;
        END IF;
    END IF;
    RETURN NEW;
END;
$$;
ALTER FUNCTION validate_ticket_studio() SET search_path FROM CURRENT;
ALTER FUNCTION prevent_referenced_studio_change() SET search_path FROM CURRENT;

CREATE TRIGGER trg_seat_studio_immutable
BEFORE UPDATE OF studio_id ON seats
FOR EACH ROW EXECUTE FUNCTION prevent_referenced_studio_change();
CREATE TRIGGER trg_showtime_studio_immutable
BEFORE UPDATE OF studio_id ON showtimes
FOR EACH ROW EXECUTE FUNCTION prevent_referenced_studio_change();
