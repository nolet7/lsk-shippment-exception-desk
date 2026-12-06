import json
import os
import unittest
from unittest.mock import patch

import httpx

from capstone.accrual.service import DATA, CloseRequest, app, close


class FreightAccrual(unittest.IsolatedAsyncioTestCase):
    def test_historical_cutoff_and_late_invoice(self):
        request = CloseRequest.model_validate_json(DATA.read_text())
        preview = close(request)
        self.assertEqual(preview["proposed_usd"], "1050.05")
        cases = {row["shipment"]: row for row in preview["shipments"]}
        self.assertEqual(cases["A-1001"]["revision"], 1)
        self.assertEqual(cases["A-1002"]["status"], "already_invoiced")
        self.assertEqual(cases["A-1003"]["status"], "manual_review_missing_evidence")
        self.assertEqual(cases["A-1004"]["status"], "out_of_period_or_cancelled")

    async def test_protected_api_and_conflicting_revision(self):
        request = json.loads(DATA.read_text())
        headers = {"x-api-key": "demo-key"}
        with patch.dict(os.environ, LSK_ACCRUAL_API_KEY="demo-key"):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client:
                url = "/v1/accrual/preview"
                self.assertEqual((await client.post(url, json=request)).status_code, 401)
                response = await client.post(url, json=request, headers=headers)
                self.assertEqual(response.json()["proposed_usd"], "1050.05")
                request["records"].append({**request["records"][0], "agreed_usd": "951.00"})
                self.assertEqual((await client.post(url, json=request, headers=headers)).status_code, 409)
