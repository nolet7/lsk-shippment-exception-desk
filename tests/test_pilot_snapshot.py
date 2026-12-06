import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src import showcase
from src.operations import pilot_snapshot, store


class PilotSnapshot(unittest.TestCase):
    def test_published_bytes_are_used_read_only(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(
                "os.environ", DB_PATH=str(Path(temp) / "ledger.db"), LSK_PILOT_SNAPSHOT="gs://test/pilot.db"):
            store.initialize()
            content = Path(temp, "ledger.db").read_bytes()
            with patch("src.operations.pilot_snapshot.download", return_value=content):
                observed = showcase.records("S-1042")["S-1042"]
                self.assertIn("freight", observed)
                with pilot_snapshot.open_snapshot() as connection, self.assertRaises(sqlite3.OperationalError):
                    connection.execute("DELETE FROM entries")
