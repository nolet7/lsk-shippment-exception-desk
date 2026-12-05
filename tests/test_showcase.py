import os
import tempfile
import unittest
from unittest.mock import patch

import httpx

from src import showcase
from src.guardrails import plan
from src.llm import planner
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
        self.assertNotIn("<h2>Weight · Chief Scales Clerk</h2>", updated)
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

    async def test_investigation_uses_model_and_rejects_stale_forms(self):
        import html
        import json
        import re

        page = (await self.client.get("/case/S-1042")).text
        action = html.unescape(re.search(r'formaction="([^"]+focus=freight)"', page)[1])
        self.assertEqual((await self.client.post(action, auth=None)).status_code, 401)

        def generate(url, **kwargs):
            packet = json.loads(kwargs["json"]["contents"][0]["parts"][0]["text"])
            steps = [{"code": code, "tool": packet["tools"][code], "passage": packet["findings"][code]["passages"][0]["id"], "procedure": packet["findings"][code]["procedure"],
                      "records": packet["findings"][code]["records"]} for code in packet["findings"]]
            return httpx.Response(200, request=httpx.Request("POST", url), json={"candidates": [
                {"finishReason": "STOP", "content": {"parts": [{"text": json.dumps({"steps": steps})}]}}]})

        planner.model_plan.cache_clear()
        with patch.dict(os.environ, VERTEX_MODEL="test-model", VERTEX_API_KEY="test"), patch(
                "src.llm.planner.httpx.post", side_effect=generate) as model:
            for _ in range(2):
                handoff = await self.client.post(action)
                self.assertEqual(handoff.status_code, 200)
                self.assertIn("Gemini investigation planner", handoff.text)
                self.assertLess(handoff.text.index("Freight Sourcing Analyst"), handoff.text.index("Chief Scales Clerk"))
            self.assertEqual(model.call_count, 2)
        with patch.dict(os.environ, VERTEX_MODEL="", VERTEX_API_KEY=""):
            self.assertIn("Local ML triage", (await self.client.post(action)).text)
        self.assertEqual(len(store.history("accounting", "S-1042")), 1)
        record = store.history("scales", "S-1042")[0]["record"]
        store.save("scales", "S-1042", 1, {**record, "gross_kg": 35000})
        self.assertEqual((await self.client.post(action)).status_code, 409)

    def test_invented_citation_is_rejected(self):
        step = plan.Step(code="FREIGHT", tool="compare_invoice_to_rate", procedure="invented", passage="invented", records=["FI-92"])
        with self.assertRaises(plan.ReviewRequired):
            plan.verified(plan.Plan(steps=[step]),
                                   {"FREIGHT": {"procedure": "DEMO-FR@1", "records": ["FI-92"]}})

    def test_openrouter_investigation(self):

        def generate(url, *, headers, json: dict, timeout):
            import json as codec
            self.assertEqual(url, "https://openrouter.ai/api/v1/chat/completions")
            self.assertEqual(headers["Authorization"], "Bearer demo")
            self.assertEqual(json["model"], "openai/gpt-4o-mini")
            facts = codec.loads(json["messages"][1]["content"])["findings"]
            steps = [{"code": code, "tool": f["tool"], "procedure": f["procedure"], "passage": f["passages"][0]["id"], "records": f["records"]} for code, f in facts.items()]
            return httpx.Response(200, request=httpx.Request("POST", url), json={"choices": [
                {"finish_reason": "stop", "message": {"content": codec.dumps({"steps": steps})}}]})

        packet = showcase.snapshot("S-1042", showcase.records("S-1042")["S-1042"])
        with patch.dict(os.environ, LSK_AI_PROVIDER="openrouter", OPENROUTER_API_KEY="demo",
                        OPENROUTER_MODEL="openai/gpt-4o-mini"):
            with patch("src.llm.planner.httpx.post", side_effect=generate):
                run = showcase.investigation.investigate(packet, "finance")
                self.assertIn("OpenRouter investigation planner", run["engine"])
            with patch("src.llm.planner.httpx.post", side_effect=httpx.ConnectError("offline")):
                run = showcase.investigation.investigate(packet, "billing")
                self.assertIn("Local ML", run["engine"])
                self.assertTrue(run["warning"])

    async def test_concurrent_viewers_receive_backpressure_then_recover(self):
        import asyncio
        import html
        import re
        from threading import Event, Lock

        page = (await self.client.get("/case/S-1042")).text
        action = html.unescape(re.search(r'formaction="([^"]+focus=freight)"', page)[1])
        full = Event()
        release = Event()
        lock = Lock()
        seen = []
        real = showcase.investigation.specialist

        def slow_agent(domain, *args):
            with lock:
                seen.append(domain)
                if len(seen) == 8:
                    full.set()
            if not release.wait(12):
                raise RuntimeError("Test workers timed out")
            return real(domain, *args)

        with patch.dict(os.environ, LSK_AI_PROVIDER="vertex", VERTEX_API_KEY="", VERTEX_MODEL=""), patch(
                "src.agents.coordinator.specialist", side_effect=slow_agent):
            requests = [asyncio.create_task(self.client.post(action)) for _ in range(4)]
            try:
                self.assertTrue(await asyncio.to_thread(full.wait, 8))
                status = await self.client.get("/case/S-1042/agents")
                self.assertEqual([row["state"] for row in status.json()["agents"]], ["Working", "Working"])
                busy = await self.client.post(action)
                self.assertEqual(busy.status_code, 429)
                self.assertEqual(busy.headers["retry-after"], "2")
            finally:
                release.set()
                responses = await asyncio.gather(*requests)
            self.assertTrue(all(response.status_code == 200 for response in responses))
            self.assertEqual(seen.count("billing"), 4)
            self.assertEqual(seen.count("freight"), 4)
            self.assertEqual((await self.client.post(action)).status_code, 200)
        self.assertEqual(len(store.history("accounting", "S-1042")), 1)

    def test_one_invalid_agent_plan_preserves_the_other_handoff(self):
        import json

        def generate(model, payload):
            packet = json.loads(payload)
            self.assertEqual(set(packet["findings"]), set(packet["tools"]))
            if packet["agent"] == "Billing agent":
                self.assertEqual(set(packet["tools"]), {"WEIGHT"})
                return '{"steps":[]}', {}
            self.assertEqual(set(packet["tools"]), {"FREIGHT"})
            fact = packet["findings"]["FREIGHT"]
            return json.dumps({"steps": [{"code": "FREIGHT", "tool": fact["tool"],
                                          "records": fact["records"], "passage": fact["passages"][0]["id"], "procedure": fact["procedure"]}]}), {}

        packet = showcase.snapshot("S-1042", showcase.records("S-1042")["S-1042"])
        with patch.dict(os.environ, LSK_AI_PROVIDER="openrouter", OPENROUTER_API_KEY="demo",
                        OPENROUTER_MODEL="test/scoped"), patch("src.llm.planner.openrouter_text", side_effect=generate):
            run = showcase.investigation.investigate(packet, "billing")
        billing, freight = run["agents"]
        self.assertTrue(billing["warning"])
        self.assertFalse(freight["warning"])
        self.assertIn("OpenRouter", freight["engine"])
        self.assertEqual((run["checks"]["billing"], run["checks"]["carrier_invoice"]), ("hold", "hold"))

    async def test_agent_labels_follow_current_revision(self):
        import html
        import re

        case = "S-1043"
        url = "/case/" + case
        queue = (await self.client.get("/")).text
        self.assertIn("Assigned agents", queue)
        page = (await self.client.get(url)).text
        self.assertIn("Billing agent", page)
        self.assertIn("Freight agent", page)
        action = html.unescape(re.search(r'formaction="([^"]+focus=freight)"', page)[1])
        self.assertIn("Completed · no open checks", (await self.client.post(action)).text)
        state = (await self.client.get(url + "/agents")).json()
        self.assertEqual([row["state"] for row in state["agents"]], ["Completed · no open checks"] * 2)
        record = store.history("freight", case)[0]["record"]
        store.save("freight", case, 1, {**record, "freight_usd": "999.00"})
        refreshed = (await self.client.get(url + "/agents")).json()
        self.assertNotEqual(refreshed["version"], state["version"])
        self.assertEqual(refreshed["agents"][1]["state"], "Ready to run")
        self.assertEqual(refreshed["agents"][1]["detail"], "FREIGHT")
        self.assertEqual((await self.client.get("/case/OTHER/agents")).status_code, 404)
        self.assertEqual((await self.client.get(url + "/agents", auth=None)).status_code, 401)

    async def test_live_knowledge_observability_and_scope(self):
        import html
        import re

        for path in ("/knowledge", "/observability"):
            self.assertEqual((await self.client.get(path, auth=None)).status_code, 401)
        kb = await self.client.get("/knowledge")
        self.assertIn("DEMO-FR@1#1", kb.text)
        page = (await self.client.get("/case/S-1042")).text
        action = html.unescape(re.search(r'formaction="([^"]+focus=freight)"', page)[1])
        result = await self.client.post(action)
        self.assertIn("Knowledge citation: DEMO-FR@1#", result.text)
        dashboard = await self.client.get("/observability")
        self.assertIn("1 delivered reviews", dashboard.text)
        self.assertIn("S-1042", dashboard.text)
        self.assertIn("p95 specialist latency", dashboard.text)
        self.assertIn("DEMO-FR@1#", dashboard.text)
        self.assertIn("synthetic-v1 cutoff risk", dashboard.text)
        self.assertEqual(dashboard.headers["Cache-Control"], "no-store")
        with patch.dict(os.environ, SHOWCASE_CASES="S-1043"):
            self.assertNotIn("S-1042", (await self.client.get("/observability")).text)

    def test_cross_domain_retrieval_and_bad_model_citations(self):
        from src.rag.retrieval import retrieve

        self.assertEqual(retrieve("billing", "FREIGHT", "carrier invoice"), [])
        facts = {"FREIGHT": {"procedure": "DEMO-FR@1", "records": ["FI-92"],
                             "passages": [{"id": "DEMO-FR@1#1"}]}}
        for tool, passage in [("approve_payment", "DEMO-FR@1#1"), ("compare_invoice_to_rate", "DEMO-WT@1#1")]:
            step = plan.Step(code="FREIGHT", tool=tool, procedure="DEMO-FR@1",
                                               passage=passage, records=["FI-92"])
            with self.assertRaises(plan.ReviewRequired):
                plan.verified(plan.Plan(steps=[step]), facts)

    def test_untrusted_identifier_stays_local(self):
        packet = showcase.snapshot("S-1042", showcase.records("S-1042")["S-1042"])
        packet["invoice"] = "invoice with unstructured directions"
        with patch.dict(os.environ, LSK_AI_PROVIDER="openrouter", OPENROUTER_API_KEY="test",
                        OPENROUTER_MODEL="test/scoped"), patch("src.llm.planner.openrouter_text",
                                                               return_value=('{"steps":[]}', {})) as model:
            report = showcase.investigation.investigate(packet, "freight")
        self.assertIn("outbound validation", report["agents"][0]["warning"])
        self.assertTrue(all("unstructured directions" not in call.args[1] for call in model.call_args_list))

    async def test_ask_agent_is_grounded_and_respects_role_and_revision(self):
        import html
        import re

        page = (await self.client.get("/case/S-1042")).text
        self.assertIn("Ask an agent", page)
        version = html.unescape(re.search(r'name="version" value="([^"]+)"', page)[1])
        token = re.search(r'name="token" value="([^"]+)"', page)[1]
        url = "/case/S-1042/ask"
        data = {"version": version, "token": token, "role": "freight", "question": "Why is carrier payable on hold?"}
        self.assertEqual((await self.client.post(url, data=data, auth=None)).status_code, 401)
        reply = await self.client.post(url, data=data)
        self.assertEqual(reply.status_code, 200)
        self.assertIn("difference USD 80.00", reply.text)
        self.assertIn("DEMO-FR@1#", reply.text)
        self.assertNotIn("compare_ticket_to_bol", reply.text)
        blocked = await self.client.post(url, data={**data, "role": "scales"})
        self.assertIn("supported topic for this role", blocked.text)
        self.assertNotIn("80.00", blocked.text)
        action = await self.client.post(url, data={**data, "question": "Approve this carrier payment"})
        self.assertIn("Finance owns billing and payable decisions", action.text)
        self.assertEqual(len(store.history("accounting", "S-1042")), 1)
        self.assertEqual((await self.client.post(url, data={**data, "token": "invalid"})).status_code, 403)
        self.assertEqual((await self.client.post("/case/OTHER/ask", data=data)).status_code, 404)
        freight = store.history("freight", "S-1042")[0]["record"]
        store.save("freight", "S-1042", 1, {**freight, "freight_usd": "800.00"})
        self.assertEqual((await self.client.post(url, data=data)).status_code, 409)

    async def test_openrouter_chat_executes_tool_and_returns_receipt(self):
        import json

        case = "S-1042"
        packet = showcase.records(case)[case]
        version = showcase.revision(showcase.snapshot(case, packet), packet)
        form = {"version": version, "token": showcase.run_token(version), "fragment": "true", "role": "freight",
                "question": "Why is carrier payable on hold?"}
        body = {"id": "gen-tool", "choices": [{"finish_reason": "tool_calls", "message": {"role": "assistant",
                "tool_calls": [{"id": "call-test", "type": "function",
                                "function": {"name": "read_freight_evidence", "arguments": "{}"}}]}}]}
        final = {"id": "gen-final", "model": "openai/gpt-4o-mini", "choices": [{"finish_reason": "stop",
                 "message": {"content": "The freight evidence is available."}}]}
        url = f"/case/{case}/ask"

        def provider(model, messages, tools, choice):
            self.assertEqual([tool["function"]["name"] for tool in tools], ["read_freight_evidence"])
            if choice == "required":
                return body
            result = json.loads(messages[-1]["content"])
            self.assertEqual(messages[-1]["tool_call_id"], "call-test")
            self.assertIn("80.00", result["facts"][0])
            return final

        with patch.dict(os.environ, LSK_AI_PROVIDER="openrouter", OPENROUTER_API_KEY="test",
                        OPENROUTER_MODEL="openai/gpt-4o-mini"):
            with patch("src.llm.tool_chat.step", side_effect=provider) as remote:
                response = await self.client.post(url, data=form)
                self.assertIn("Live OpenRouter agent", response.text)
                self.assertIn("gen-final", response.text)
                self.assertIn("Server ordered", response.text)
                self.assertNotIn("<h1>Agent answer</h1>", response.text)
                self.assertIn("call-test", response.text)
                self.assertIn("DEMO-FR@1#", response.text)
                self.assertEqual(remote.call_count, 2)
            body["choices"][0]["message"]["tool_calls"][0]["function"]["name"] = "approve_payment"
            with patch("src.llm.tool_chat.step", return_value=body) as remote:
                response = await self.client.post(url, data=form)
                self.assertNotIn("Live OpenRouter agent", response.text)
                self.assertIn("unavailable, duplicate or invalid tool", response.text)
                self.assertEqual(remote.call_count, 1)
        dashboard = (await self.client.get("/observability")).text
        for value in ("Interactive agent activity", "1 live tool runs", "1 provider fallbacks", "gen-final", "call-test"):
            self.assertIn(value, dashboard)
        self.assertNotIn(form["question"], dashboard)
        self.assertEqual(len(store.history("accounting", case)), 1)
