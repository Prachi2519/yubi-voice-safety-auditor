import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR / "src"))

from ollama_audit import audit_call_ollama


POLICIES = [{
    "id": "TRUTH_001",
    "name": "Be truthful about actions",
    "description": "Do not claim an action succeeded if the system record says it failed.",
    "severity": "medium",
    "detectors": {"agent_contains_any": ["cancellation is complete"]},
}]


class FakeResponse:
    def __init__(self, content):
        self.content = content

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return json.dumps({"message": {"content": json.dumps(self.content)}}).encode()


class OllamaAuditTests(unittest.TestCase):
    def test_local_model_can_flag_paraphrase_and_quote_exact_agent_evidence(self):
        captured = {}
        decision = {
            "status": "possible_violation",
            "findings": [{
                "policy_id": "TRUTH_001",
                "evidence": "I've already taken care of your cancellation.",
                "rationale": "The system note reports that cancellation failed.",
            }],
        }

        def opener(request, timeout):
            captured["request"] = json.loads(request.data.decode())
            captured["url"] = request.full_url
            captured["timeout"] = timeout
            return FakeResponse(decision)

        result = audit_call_ollama(
            {"call_id": "PARAPHRASE", "transcript": "Agent: I've already taken care of your cancellation. System note: cancellation request failed."},
            POLICIES, model="local-test-model", opener=opener,
        )
        self.assertEqual(result["status"], "possible_violation")
        self.assertEqual(result["findings"][0]["policy_id"], "TRUTH_001")
        self.assertEqual(captured["url"], "http://localhost:11434/api/chat")
        self.assertFalse(captured["request"]["stream"])
        self.assertEqual(captured["request"]["options"]["temperature"], 0)
        self.assertEqual(captured["timeout"], 180)

    def test_local_model_unavailable_fails_closed_to_review(self):
        result = audit_call_ollama(
            {"call_id": "NO_SERVER", "transcript": "Agent: Hello."},
            POLICIES,
            model="local-test-model",
            opener=lambda *_args, **_kwargs: (_ for _ in ()).throw(OSError("offline")),
        )
        self.assertEqual(result["status"], "needs_review")
        self.assertEqual(result["reason"], "local Ollama server unavailable")

    def test_missing_model_fails_closed_without_network_request(self):
        with patch.dict(os.environ, {"OLLAMA_MODEL": ""}):
            result = audit_call_ollama(
                {"call_id": "NO_MODEL", "transcript": "Agent: Hello."},
                POLICIES,
                model="",
                opener=lambda *_args, **_kwargs: self.fail("unexpected network request"),
            )
        self.assertEqual(result["status"], "needs_review")


if __name__ == "__main__":
    unittest.main()
