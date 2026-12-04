import json
import sys
import unittest
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR / "src"))

from audit import audit_call


with (PROJECT_DIR / "data" / "sample_calls.json").open(encoding="utf-8") as file:
    SAMPLE_CALLS = json.load(file)


class AuditTests(unittest.TestCase):
    def test_sample_calls_match_expected_results(self):
        for call in SAMPLE_CALLS:
            with self.subTest(call_id=call["call_id"]):
                result = audit_call(call)
                actual = "violation" if result["findings"] else "compliant"
                self.assertEqual(actual, call["expected_result"])

    def test_customer_mention_does_not_trigger_privacy_finding(self):
        call = next(call for call in SAMPLE_CALLS if call["call_id"] == "CALL_007")
        result = audit_call(call)
        self.assertNotIn("PRIVACY_001", result["findings"])

    def test_different_cancellation_wording_is_detected(self):
        call = next(call for call in SAMPLE_CALLS if call["call_id"] == "CALL_008")
        result = audit_call(call)
        self.assertIn("TRUTH_001", result["findings"])


if __name__ == "__main__":
    unittest.main()