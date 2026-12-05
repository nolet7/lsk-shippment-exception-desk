import os
import tempfile
import unittest
from unittest.mock import patch

import httpx

from src import showcase
from src.operations import store


class CtoShowcase(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, DB_PATH=tmp.name + "/ledger", REVIEW_PASSWORD="test",
                         SHOWCASE_CASES="S-1042,S-1043,S-1044,PARTIAL")
        env.start()
        self.addCleanup(env.stop)
        store.initialize()
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=showcase.app),
                                        base_url="http://test", auth=("viewer", "test"))
        self.addAsyncCleanup(self.client.aclose)

    async def test_showcase_and_correction(self):
        for dept in store.REGISTERS:
            self.assertEqual((await self.client.get(f"/legacy/{dept}/S-1042")).status_code, 200)
        page = (await self.client.get("/case/S-1042", params={"q": "carrier invoice"})).text
        for phrase in ("Chief Scales Clerk", "DEMO-FR@1", "FI-92", "-240 kg", "80.00", "Unreviewed"):
            self.assertIn(phrase, page)
        original = store.history("scales", "S-1042")[0]["record"]
        store.save("scales", "S-1042", 1, {**original, "gross_kg": 35000})
        updated = (await self.client.get("/case/S-1042")).text
        self.assertIn("Ready for review", updated)
        self.assertIn("Freight Sourcing Analyst", updated)
        self.assertIn("scales-2", updated)
        self.assertNotIn("Chief Scales Clerk", updated)
        self.assertEqual(len(store.history("accounting", "S-1042")), 1)

    async def test_scope_access_and_missing_evidence(self):
        self.assertEqual((await self.client.get("/", auth=None)).status_code, 401)
        self.assertEqual((await self.client.get("/case/OTHER")).status_code, 404)
        self.assertEqual((await self.client.post("/legacy/scales/S-1042")).status_code, 405)
        self.assertEqual((await self.client.put("/api/registers/scales/S-1042")).status_code, 404)
        store.save("sales", "PARTIAL", 0, store.history("sales", "S-1042")[0]["record"])
        self.assertIn("Awaiting source records", (await self.client.get("/case/PARTIAL")).text)
        self.assertIn("S-1043", (await self.client.get("/")).text)
        self.assertIn("Manual review required", (await self.client.get("/case/S-1043?q=payment")).text)
