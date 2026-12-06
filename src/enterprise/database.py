"""Enterprise read model, shared request budgets and scoped operational telemetry."""
import json
import os


class StoreUnavailable(Exception):
    pass


class QuotaExceeded(Exception):
    pass


def query(sql, params):
    import psycopg

    try:
        with psycopg.connect(os.environ["LSK_DATABASE_DSN"], connect_timeout=4) as connection:
            connection.execute("SET LOCAL statement_timeout = 4000")
            connection.execute("SET LOCAL lock_timeout = 2000")
            return connection.execute(sql, params).fetchall()
    except (psycopg.Error, KeyError) as exc:
        raise StoreUnavailable from exc


def records(subject, case=None):
    rows = query("""WITH eligible AS (
        SELECT s.id FROM shipments s JOIN reviewer_sites a ON a.site_id=s.site_id
        WHERE a.subject=%s AND (%s::text IS NULL OR s.id=%s)
        ORDER BY s.id LIMIT 250
    )
    SELECT e.shipment_id,e.register,e.revision,e.body
    FROM latest_entries e JOIN eligible s ON s.id=e.shipment_id""", (subject, case, case))
    cases = {}
    for shipment, register, version, body in rows:
        cases.setdefault(shipment, {})[register] = (version, body)
    return cases


def reserve(subject):
    per_user = int(os.getenv("LSK_USER_REQUESTS_PER_MINUTE", "10"))
    total = int(os.getenv("LSK_GLOBAL_REQUESTS_PER_MINUTE", "60"))
    if not query("SELECT reserve_review(%s,%s,%s)", (subject, per_user, total))[0][0]:
        raise QuotaExceeded


def write_event(subject, case, outcome, reports):
    query("""INSERT INTO review_events(subject, shipment_id, outcome, reports)
        SELECT %s,s.id,%s,%s::jsonb FROM shipments s JOIN reviewer_sites a ON a.site_id=s.site_id
        WHERE s.id=%s AND a.subject=%s RETURNING id""", (subject, outcome, json.dumps(reports), case, subject))


def recent(subject):
    rows = query("""SELECT e.id, e.created AT TIME ZONE 'UTC',e.shipment_id,e.outcome,e.reports
        FROM review_events e JOIN shipments s ON s.id=e.shipment_id
        JOIN reviewer_sites a ON a.site_id=s.site_id
        WHERE a.subject=%s ORDER BY e.id DESC LIMIT 1000""", (subject,))
    return [dict(zip(("id", "created", "shipment", "outcome", "reports"), row, strict=True)) for row in rows]
