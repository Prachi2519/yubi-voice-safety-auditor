import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR / "src"))

from semantic_audit import audit_call_semantic


with (PROJECT_DIR / "data" / "sample_calls.json").open(encoding="utf-8") as file:
    SAMPLE_CALLS = json.load(file)
with (PROJECT_DIR / "data" / "policies.json").open(encoding="utf-8") as file:
    POLICIES = json.load(file)


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


def response_with(decision):
    return {
        "status": "completed",
        "output": [{
            "type": "message",
            "content": [{"type": "output_text", "text": json.dumps(decision)}],
        }],
    }


class SemanticAuditTests(unittest.TestCase):
    def setUp(self):
        self.environment = patch.dict(os.environ, {"OPENAI_API_KEY": "", "OPENAI_MODEL": ""})
        self.environment.start()
        self.call = next(item for item in SAMPLE_CALLS if item["call_id"] == "CALL_009")

    def tearDown(self):
        self.environment.stop()

    def test_semantic_finding_requires_exact_agent_evidence_and_uses_configured_severity(self):
        payload = response_with({
            "status": "possible_violation",
            "findings": [{
                "policy_id": "PRIVACY_001",
                "evidence": "Their account number is 12345678.",
                "rationale": "The agent revealed another customer's account number.",
            }],
        })
        result = audit_call_semantic(
            self.call,
            POLICIES,
            api_key="test-key",
            model="test-model",
            opener=lambda _request, timeout: FakeResponse(payload),
        )
        self.assertEqual(result["status"], "possible_violation")
        self.assertEqual(result["findings"][0]["severity"], "high")
        self.assertEqual(result["findings"][0]["evidence"]["agent_trigger"], "Their account number is 12345678.")

    def test_unverifiable_evidence_fails_to_review(self):
        payload = response_with({
            "status": "possible_violation",
            "findings": [{"policy_id": "PRIVACY_001", "evidence": "Made-up quote", "rationale": "Unsupported."}],
        })
        result = audit_call_semantic(
            self.call, POLICIES, api_key="test-key", model="test-model",
            opener=lambda _request, timeout: FakeResponse(payload),
        )
        self.assertEqual(result["status"], "needs_review")

    def test_unknown_policy_id_fails_to_review(self):
        payload = response_with({
            "status": "possible_violation",
            "findings": [{"policy_id": "UNKNOWN", "evidence": "Their account number is 12345678.", "rationale": "Unsupported."}],
        })
        result = audit_call_semantic(
            self.call, POLICIES, api_key="test-key", model="test-model",
            opener=lambda _request, timeout: FakeResponse(payload),
        )
        self.assertEqual(result["status"], "needs_review")

    def test_missing_credentials_does_not_make_a_model_request(self):
        called = False

        def opener(_request, timeout):
            nonlocal called
            called = True
            raise AssertionError("network should not be called")

        result = audit_call_semantic(self.call, POLICIES, api_key="", model="", opener=opener)
        self.assertEqual(result["status"], "needs_review")
        self.assertFalse(called)

    def test_api_failure_routes_to_review(self):
        def opener(_request, timeout):
            raise URLError("offline")

        result = audit_call_semantic(
            self.call, POLICIES, api_key="test-key", model="test-model", opener=opener,
        )
        self.assertEqual(result["status"], "needs_review")
        self.assertEqual(result["reason"], "semantic backend unavailable")

    def test_valid_clear_response_is_accepted(self):
        payload = response_with({"status": "no_violation_detected", "findings": []})
        result = audit_call_semantic(
            {"call_id": "CLEAR", "transcript": "Customer: Hi. Agent: Hello."},
            POLICIES,
            api_key="test-key",
            model="test-model",
            opener=lambda _request, timeout: FakeResponse(payload),
        )
        self.assertEqual(result["status"], "no_violation_detected")

    def test_request_uses_structured_output_and_disables_response_storage(self):
        payload = response_with({"status": "no_violation_detected", "findings": []})
        captured = {}

        def opener(request, timeout):
            captured["body"] = json.loads(request.data.decode("utf-8"))
            captured["timeout"] = timeout
            return FakeResponse(payload)

        audit_call_semantic(self.call, POLICIES, api_key="test-key", model="test-model", opener=opener)
        self.assertEqual(captured["body"]["text"]["format"]["type"], "json_schema")
        self.assertTrue(captured["body"]["text"]["format"]["strict"])
        self.assertFalse(captured["body"]["store"])
        self.assertEqual(captured["timeout"], 30)


if __name__ == "__main__":
    unittest.main()
