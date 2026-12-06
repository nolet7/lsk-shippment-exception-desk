"""Read-only, generation-pinned Operations snapshots for the serverless pilot."""
import io
import os
import sqlite3
from contextlib import closing, contextmanager
from urllib.parse import urlsplit

MAX_BYTES = 16 * 1024 * 1024


def download(uri):
    from google.api_core.exceptions import GoogleAPICallError
    from google.cloud import storage

    location = urlsplit(uri)
    if location.scheme != "gs" or not location.netloc or not location.path.strip("/"):
        raise sqlite3.OperationalError("Expected gs://bucket/snapshot.db")
    blob = storage.Client().bucket(location.netloc).blob(location.path.lstrip("/"))
    output = io.BytesIO()
    try:
        blob.reload(timeout=5, retry=None)
        if blob.size is None or blob.size > MAX_BYTES:
            raise sqlite3.OperationalError("Snapshot exceeds the pilot size limit")
        blob.download_to_file(output, if_generation_match=blob.generation, timeout=5, retry=None)
    except GoogleAPICallError as exc:
        raise sqlite3.OperationalError("Pilot snapshot unavailable") from exc
    return output.getvalue()


@contextmanager
def open_snapshot():
    uri = os.environ["LSK_PILOT_SNAPSHOT"]
    with closing(sqlite3.connect(":memory:")) as db:
        db.deserialize(download(uri))
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA query_only=ON")
        yield db
