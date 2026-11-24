-- Establish a baseline before seat changes can be recorded.
LOCK TABLE studios, seats IN SHARE ROW EXCLUSIVE MODE;

CREATE TABLE studio_capacity_changes (
    studio_id BIGINT NOT NULL REFERENCES studios (studio_id) ON DELETE CASCADE,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    seat_delta BIGINT NOT NULL
);

CREATE INDEX ix_studio_capacity_changes_studio_time
    ON studio_capacity_changes (studio_id, changed_at) INCLUDE (seat_delta);

WITH baseline AS MATERIALIZED (SELECT clock_timestamp() AS captured_at)
INSERT INTO studio_capacity_changes (studio_id, changed_at, seat_delta)
SELECT st.studio_id, b.captured_at, COUNT(se.seat_id)
FROM studios AS st
CROSS JOIN baseline AS b
LEFT JOIN seats AS se ON se.studio_id = st.studio_id AND se.is_active
GROUP BY st.studio_id, b.captured_at;

CREATE FUNCTION initialize_studio_capacity() RETURNS trigger
LANGUAGE plpgsql SET search_path FROM CURRENT AS $$
BEGIN
    INSERT INTO studio_capacity_changes (studio_id, seat_delta) VALUES (NEW.studio_id, 0);
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_initialize_studio_capacity
    AFTER INSERT ON studios FOR EACH ROW EXECUTE FUNCTION initialize_studio_capacity();

CREATE FUNCTION record_studio_capacity_change() RETURNS trigger
LANGUAGE plpgsql SET search_path FROM CURRENT AS $$
DECLARE
    previous_studio BIGINT;
    current_studio BIGINT;
    recorded_at TIMESTAMPTZ := clock_timestamp();
BEGIN
    IF TG_OP <> 'INSERT' AND OLD.is_active THEN
        previous_studio := OLD.studio_id;
    END IF;
    IF TG_OP <> 'DELETE' AND NEW.is_active THEN
        current_studio := NEW.studio_id;
    END IF;

    IF previous_studio IS DISTINCT FROM current_studio THEN
        INSERT INTO studio_capacity_changes (studio_id, changed_at, seat_delta)
        SELECT change.studio_id, recorded_at, change.seat_delta
        FROM (VALUES (previous_studio, -1), (current_studio, 1)) AS change(studio_id, seat_delta)
        WHERE change.studio_id IS NOT NULL;
    END IF;
    RETURN NULL;
END;
$$;

CREATE TRIGGER trg_record_studio_capacity_change
    AFTER INSERT OR UPDATE OF studio_id, is_active OR DELETE ON seats
    FOR EACH ROW EXECUTE FUNCTION record_studio_capacity_change();
