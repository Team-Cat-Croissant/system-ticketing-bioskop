-- Referensi definisi akhir; perubahan skema dijalankan melalui scripts.migrate.
SET search_path TO system_ticketing_bioskop, pg_temp;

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

DROP TRIGGER IF EXISTS trg_ticket_studio ON tickets;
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

DROP TRIGGER IF EXISTS trg_seat_studio_immutable ON seats;
CREATE TRIGGER trg_seat_studio_immutable
BEFORE UPDATE OF studio_id ON seats
FOR EACH ROW EXECUTE FUNCTION prevent_referenced_studio_change();
DROP TRIGGER IF EXISTS trg_showtime_studio_immutable ON showtimes;
CREATE TRIGGER trg_showtime_studio_immutable
BEFORE UPDATE OF studio_id ON showtimes
FOR EACH ROW EXECUTE FUNCTION prevent_referenced_studio_change();
