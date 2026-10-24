"""Validate ticket studio and protect referenced studio assignments.

Revision ID: 0002
Revises: 0001
"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

# SQL dibekukan di migration ini agar versi lama tetap reproducible.
TRIGGER_SQL = """
-- Studio kursi harus sama dengan studio jadwal, termasuk untuk tiket historis.
CREATE FUNCTION validate_ticket_studio() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    seat_studio integer;
    showtime_studio integer;
BEGIN
    -- Shared row locks mencegah parent dipindahkan saat tiket sedang dibuat.
    SELECT studio_id INTO seat_studio FROM seats WHERE id = NEW.seat_id FOR SHARE;
    SELECT studio_id INTO showtime_studio FROM showtimes WHERE id = NEW.showtime_id FOR SHARE;
    IF seat_studio IS NULL OR showtime_studio IS NULL OR seat_studio <> showtime_studio THEN
        RAISE EXCEPTION 'Seat must belong to the showtime studio' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_ticket_studio
BEFORE INSERT OR UPDATE OF seat_id, showtime_id ON tickets
FOR EACH ROW EXECUTE FUNCTION validate_ticket_studio();

CREATE FUNCTION prevent_referenced_studio_change() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.studio_id IS DISTINCT FROM OLD.studio_id THEN
        IF TG_TABLE_NAME = 'seats' THEN
            IF EXISTS (SELECT 1 FROM tickets WHERE seat_id = OLD.id) THEN
                RAISE EXCEPTION 'Cannot move a seat referenced by tickets' USING ERRCODE = '23514';
            END IF;
        ELSIF TG_TABLE_NAME = 'showtimes' THEN
            IF EXISTS (SELECT 1 FROM tickets WHERE showtime_id = OLD.id) THEN
                RAISE EXCEPTION 'Cannot move a showtime referenced by tickets'
                    USING ERRCODE = '23514';
            END IF;
        END IF;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_seat_studio_immutable
BEFORE UPDATE OF studio_id ON seats
FOR EACH ROW EXECUTE FUNCTION prevent_referenced_studio_change();

CREATE TRIGGER trg_showtime_studio_immutable
BEFORE UPDATE OF studio_id ON showtimes
FOR EACH ROW EXECUTE FUNCTION prevent_referenced_studio_change();
"""


def upgrade() -> None:
    op.execute(TRIGGER_SQL)


def downgrade() -> None:
    op.execute("DROP TRIGGER trg_showtime_studio_immutable ON showtimes")
    op.execute("DROP TRIGGER trg_seat_studio_immutable ON seats")
    op.execute("DROP TRIGGER trg_ticket_studio ON tickets")
    op.execute("DROP FUNCTION prevent_referenced_studio_change()")
    op.execute("DROP FUNCTION validate_ticket_studio()")
