-- Apply as a database owner. Create lsk_runtime and lsk_ingest login roles separately.
BEGIN;
CREATE TABLE IF NOT EXISTS sites (id text PRIMARY KEY);
CREATE TABLE IF NOT EXISTS reviewer_sites (
    subject text NOT NULL, site_id text NOT NULL REFERENCES sites, PRIMARY KEY(subject, site_id)
);
CREATE TABLE IF NOT EXISTS shipments (
    id text PRIMARY KEY CHECK (id ~ '^[A-Za-z0-9_-]{1,80}$'),
    site_id text NOT NULL REFERENCES sites
);
CREATE INDEX IF NOT EXISTS shipments_by_site ON shipments(site_id, id);
CREATE TABLE IF NOT EXISTS shipment_entries (
    shipment_id text NOT NULL REFERENCES shipments,
    register text NOT NULL CHECK (register IN ('sales','dispatch','scales','freight','accounting')),
    revision integer NOT NULL CHECK (revision > 0),
    body jsonb NOT NULL,
    PRIMARY KEY(shipment_id, register, revision)
);
CREATE OR REPLACE VIEW latest_entries AS
SELECT DISTINCT ON (shipment_id, register) shipment_id, register, revision, body
FROM shipment_entries ORDER BY shipment_id, register, revision DESC;
CREATE TABLE IF NOT EXISTS review_events (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    created timestamptz NOT NULL DEFAULT now(),
    subject text NOT NULL,
    shipment_id text NOT NULL REFERENCES shipments,
    outcome text NOT NULL,
    reports jsonb NOT NULL
);
CREATE INDEX IF NOT EXISTS review_events_by_shipment ON review_events(shipment_id, id DESC);
CREATE TABLE IF NOT EXISTS review_quota (
    minute timestamptz NOT NULL, bucket text NOT NULL, used integer NOT NULL,
    PRIMARY KEY (minute, bucket)
);
CREATE OR REPLACE FUNCTION reserve_review(subject_id text, user_cap integer, global_cap integer)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,public AS $$
DECLARE
    current_minute timestamptz := date_trunc('minute', now());
BEGIN
    BEGIN
        INSERT INTO public.review_quota AS quota VALUES (current_minute, 'principal:' || subject_id, 1)
        ON CONFLICT (minute,bucket) DO UPDATE SET used=quota.used+1
        WHERE quota.used < user_cap;
        IF NOT FOUND THEN RAISE SQLSTATE 'LSK01'; END IF;
        INSERT INTO public.review_quota AS quota VALUES (current_minute, 'global', 1)
        ON CONFLICT (minute,bucket) DO UPDATE SET used=quota.used+1
        WHERE quota.used < global_cap;
        IF NOT FOUND THEN RAISE SQLSTATE 'LSK01'; END IF;
        RETURN true;
    EXCEPTION WHEN SQLSTATE 'LSK01' THEN
        RETURN false;
    END;
END;
$$;
REVOKE ALL ON FUNCTION reserve_review(text,integer,integer) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION reserve_review(text,integer,integer) TO lsk_runtime;
GRANT SELECT ON reviewer_sites, shipments, latest_entries, review_events TO lsk_runtime;
GRANT INSERT ON review_events TO lsk_runtime;
GRANT SELECT ON sites, shipments, shipment_entries TO lsk_ingest;
GRANT INSERT ON shipments, shipment_entries TO lsk_ingest;
COMMIT;
