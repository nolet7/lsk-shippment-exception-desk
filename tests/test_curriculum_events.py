import json
import os
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from labs.curriculum.events import SCHEMA, flush, handle
from src.operations import store
from src.pipeline.checks import reconcile


class CorrectionReplay(unittest.TestCase):
    def test_atomic_replay_and_finance_separation(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, DB_PATH=f"{tmp}/operations.db"):
            store.initialize()
            with closing(store.connect()) as db:
                db.executescript(SCHEMA)
                raw = Path("data/curriculum_events.jsonl").read_bytes().splitlines()
                self.assertEqual([handle(db, row) for row in raw], ["accepted", "duplicate", "quarantined"])
                modified = json.loads(raw[0])
                modified["record"]["gross_kg"] += 1
                self.assertEqual(handle(db, json.dumps(modified).encode()), "quarantined")
                self.assertEqual(len(store.history("scales", "S-1042")), 2)
                self.assertEqual(len(store.history("accounting", "S-1042")), 1)
                case = {"id": "S-1042", "source_version": "test"}
                for item in store.source_packet("S-1042").values():
                    case.update(item["record"])
                result = reconcile(case)
                self.assertEqual(result["billing"], "ready_for_review")
                self.assertEqual(result["carrier_invoice"], "hold")
                published = {}

                def unavailable(key, record):
                    raise OSError("projection unavailable")

                with self.assertRaises(OSError):
                    flush(db, unavailable)
                flush(db, published.__setitem__)
                flush(db, published.__setitem__)
                self.assertEqual(list(published), ["S-1042-2"])
