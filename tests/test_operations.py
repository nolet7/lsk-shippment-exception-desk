import os
import tempfile
import unittest
from unittest.mock import patch

import httpx

from src.app import reconcile, shipment
from src.operations import store, web


class ManualWorkflow(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, DB_PATH=tmp.name + "/test.db", OPERATIONS_PASSWORD="write", DEMO_API_KEY="read")
        env.start()
        self.addCleanup(env.stop)
        store.initialize()
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=web.app), base_url="http://test",
                                        auth=("operator", "write"))
        self.addAsyncCleanup(self.client.aclose)

    async def test_baseline_handoff_and_revision(self):
        path = "/api/registers/scales/S-1042"
        original = (await self.client.get(path)).json()[0]
        payload = {"expected_revision": 1, "record": {**original["record"], "gross_kg": 35000}}
        self.assertEqual((await self.client.put(path, json=payload)).json()["revision"], 2)
        self.assertEqual((await self.client.put(path, json=payload)).status_code, 409)
        self.assertEqual(len((await self.client.get(path)).json()), 2)
        store.initialize()
        result = reconcile(shipment("S-1042"))
        self.assertEqual((result["billing"], result["carrier_invoice"]), ("ready_for_review", "hold"))
        self.assertIn("scales-2", result["source_version"])
        packet = (await self.client.get("/api/source-packets/S-1042", headers={"X-API-Key": "read"})).json()
        self.assertNotIn("accounting", packet)
        journal = await self.client.get("/api/registers/accounting/S-1042")
        self.assertEqual(journal.json()[0]["record"]["billing"], "unreviewed")

    async def test_reader_and_inputs(self):
        for dept in store.REGISTERS:
            self.assertEqual((await self.client.get("/apps/" + dept)).status_code, 200)
        self.assertEqual((await self.client.get("/api/source-packets/S-1042")).status_code, 401)
        path = "/api/registers/scales/S-1042"
        bad = {"expected_revision": 1, "record": {"ticket": "T", "gross_kg": 1, "tare_kg": 2, "ticket_age_h": 1}}
        self.assertEqual((await self.client.put(path, json=bad)).status_code, 422)
        denied = await self.client.put(path, json=bad, auth=None, headers={"X-API-Key": "read"})
        self.assertEqual(denied.status_code, 401)
