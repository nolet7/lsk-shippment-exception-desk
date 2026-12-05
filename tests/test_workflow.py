import os
import tempfile
import unittest
from unittest.mock import patch

import httpx

from src.app import assistant, evidence, priority, reconcile, risk, rules, shipment


class Workflow(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        config = patch.dict(os.environ, DB_PATH=self.temp.name + "/demo.db", DEMO_API_KEY="test")
        config.start()
        self.addCleanup(config.stop)

    def test_two_separate_holds(self):
        out = reconcile(shipment("S-1042"))
        self.assertEqual((out["net_kg"], out["weight_delta_kg"], out["freight_delta_usd"]), (19760, -240, "80.00"))
        self.assertEqual((out["billing"], out["carrier_invoice"]), ("hold", "hold"))

    def test_freight_alone(self):
        s = shipment("S-1043")
        s["freight_usd"] = "880.00"
        out = reconcile(s)
        self.assertEqual((out["billing"], out["carrier_invoice"]), ("ready_for_review", "hold"))

    def test_ticket_and_price(self):
        self.assertEqual(set(reconcile(shipment("S-1044"))["exceptions"]), {"PRICE", "TICKET"})

    def test_tolerance_boundary(self):
        s = shipment("S-1043")
        s["gross_kg"] -= 100
        self.assertFalse(reconcile(s)["exceptions"])
        s["gross_kg"] -= 1
        self.assertIn("WEIGHT", reconcile(s)["exceptions"])

    def test_evidence_scope(self):
        s = shipment("S-1042")
        self.assertEqual(evidence(s, "carrier invoice lane rate")["ref"], "DEMO-FR@1")
        self.assertEqual(evidence(s, "weather forecast")["status"], "review")
        self.assertEqual(evidence(shipment("S-1043"), "freight")["status"], "review")

    def test_risk(self):
        self.assertGreater(priority(shipment("S-1042"))["probability_open_at_cutoff"],
                           priority(shipment("S-1043"))["probability_open_at_cutoff"])

    async def test_contracts(self):
        for app, verb, endpoint in [(rules, "GET", "checks"), (risk, "GET", "risk"), (assistant, "POST", "evidence")]:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                path = "/v1/shipments/S-1042/" + endpoint
                args = {"json": {"question": "freight"}} if verb == "POST" else {}
                self.assertEqual((await client.request(verb, path, **args)).status_code, 401)
                client.headers["X-API-Key"] = "test"
                self.assertEqual((await client.request(verb, path, **args)).status_code, 200)
                self.assertEqual((await client.request(verb, path.replace("S-1042", "unknown"), **args)).status_code, 404)
