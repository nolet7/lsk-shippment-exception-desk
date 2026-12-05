"""Exercise both financial decisions against the seven published workshop scenarios."""
import os
import tempfile
import unittest
from unittest.mock import patch

from demos.load_shipments import SCENARIOS, records
from src import showcase
from src.agents.coordinator import investigate
from src.operations import store


class ShipmentAcceptance(unittest.TestCase):
    def test_seeded_cases_against_finance_answer_key(self):
        ready = "ready_for_review"
        expected = {
            "2001": ("hold", "hold", {"WEIGHT", "FREIGHT"}),
            "2002": (ready, "hold", {"FREIGHT"}),
            "2003": (ready, ready, set()),
            "2004": ("hold", ready, {"PRICE"}),
            "2005": ("hold", ready, {"TICKET"}),
            "2006": (ready, ready, set()),
            "2007": ("hold", ready, {"WEIGHT"}),
        }
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, DB_PATH=tmp + "/ledger",
                LSK_AI_PROVIDER="vertex", VERTEX_API_KEY="", VERTEX_MODEL="",
                SHOWCASE_CASES=",".join("DEMO-A-" + suffix for suffix in expected)):
            store.initialize()
            self.assertEqual(set(expected), {row[0] for row in SCENARIOS})
            for suffix, title, gross, freight, price in SCENARIOS:
                with self.subTest(scenario=title):
                    case = "DEMO-A-" + suffix
                    for dept, row in records(case, gross, freight, price).items():
                        store.save(dept, case, 0, row)
                    packet = showcase.records(case)[case]
                    handoff = investigate(showcase.snapshot(case, packet), "finance")
                    checks = handoff["checks"]
                    self.assertEqual((checks["billing"], checks["carrier_invoice"], set(checks["exceptions"])),
                                     expected[suffix])
                    self.assertTrue(all(fact["procedure"] and fact["records"] for fact in handoff["facts"]))
                    self.assertEqual(showcase.records(case)[case]["accounting"], packet["accounting"])
