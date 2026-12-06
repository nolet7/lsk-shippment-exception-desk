import tempfile
import unittest

from labs.curriculum.agent_lab import direct, memory
from labs.curriculum.prompts import decoded, evaluate, fixture_provider


class AgentLab(unittest.TestCase):
    def test_memory_is_scoped_and_expires(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = f"{tmp}/memory.db"
            scope = {"subject": "alice", "site": "north", "case": "S-1042", "role": "freight"}
            memory(path, **scope, topic="FREIGHT", now=10)
            self.assertIsNone(memory(path, **{**scope, "subject": "bob"}, now=11))
            self.assertIsNone(memory(path, **{**scope, "site": "south"}, now=11))
            self.assertIsNone(memory(path, **{**scope, "case": "S-1043"}, now=11))
            self.assertEqual(memory(path, **scope, now=12), "FREIGHT")
            self.assertIsNone(memory(path, **scope, now=310))
            with self.assertRaises(ValueError):
                memory(path, **scope, topic="PRICE", now=311)

    def test_guardrail_and_prompt_report(self):
        self.assertIsNone(direct("billing", "carrier accessorial invoice")["citation"])
        with self.assertRaises(ValueError):
            decoded('{"code":"FREIGHT"}', {"PRICE": "approved"})
        reports = list(evaluate(fixture_provider))
        self.assertEqual([row["variant"] for row in reports], ["zero_shot", "few_shot", "revision_pass"])
        self.assertTrue(all(row["cases"] == 8 and row["input_tokens"] == 0 for row in reports))
