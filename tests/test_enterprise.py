import os
import unittest
from unittest.mock import patch

import httpx

from src import showcase
from src.enterprise import database


class EnterpriseAccess(unittest.IsolatedAsyncioTestCase):
    async def test_iap_and_site_scope(self):
        with patch.dict(os.environ, LSK_ENTERPRISE="1", REVIEW_PASSWORD="test"), patch(
                "src.enterprise.access.verify", side_effect=lambda value: value if value == "named-user" else None), patch(
                "src.enterprise.database.records", return_value={}) as records:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=showcase.app),
                                         base_url="https://test") as client:
                denied = await client.get("/", auth=("viewer", "test"))
                self.assertEqual(denied.status_code, 401)
                records.assert_not_called()
                who = await client.get("/whoami", headers={"X-Goog-IAP-JWT-Assertion": "named-user"})
                self.assertEqual(who.json(), {"subject": "named-user"})
                denied = await client.get("/case/OTHER", headers={"X-Goog-IAP-JWT-Assertion": "named-user"})
                self.assertEqual(denied.status_code, 404)
                records.assert_called_with("named-user", "OTHER")

    async def test_shared_budget_rejects_before_provider_call(self):
        with patch.dict(os.environ, LSK_ENTERPRISE="1"), patch(
                "src.enterprise.database.reserve", side_effect=database.QuotaExceeded):
            from fastapi import HTTPException

            with self.assertRaises(HTTPException) as result:
                showcase.reserve_review()
            self.assertEqual(result.exception.status_code, 429)
            self.assertEqual(result.exception.headers["Retry-After"], "60")


class VertexTools(unittest.TestCase):
    def test_gemini_receives_tool_evidence_and_returns_receipt(self):
        from src.llm import tool_chat, vertex_runtime

        tool = "read_billing_evidence"
        executed = []

        def invoke(model, payload):
            self.assertEqual(model, "gemini-2.5-flash")
            if not executed:
                self.assertEqual(payload["toolConfig"]["functionCallingConfig"]["mode"], "ANY")
                return {"responseId": "vertex-first", "candidates": [{"finishReason": "STOP", "content": {
                    "role": "model", "parts": [{"functionCall": {"name": tool, "id": "native-id", "args": {}},
                                               "thoughtSignature": "opaque"}]}}]}
            self.assertEqual(payload["contents"][-2]["parts"][0]["thoughtSignature"], "opaque")
            result = payload["contents"][-1]["parts"][0]["functionResponse"]
            self.assertEqual(result["id"], "native-id")
            self.assertEqual(result["response"]["facts"], ["Billing on hold"])
            return {"responseId": "vertex-final", "modelVersion": model, "candidates": [{
                "finishReason": "STOP", "content": {"parts": [{"text": '{"tools":["read_billing_evidence"]}'}]}}]}

        def execute(name):
            executed.append(name)
            return {"lines": ["Billing on hold"], "facts": []}

        trace = []
        with patch.object(vertex_runtime, "generate", side_effect=invoke):
            _, receipt = tool_chat.run("gemini-2.5-flash", "Why is billing held?", {tool: "Billing evidence"},
                                      execute, trace, "vertex_native")
        self.assertEqual(executed, [tool])
        self.assertEqual(trace[0]["provider_id"], "vertex-first")
        self.assertEqual(receipt["request_id"], "vertex-final")
