import json
import io
import sys
import unittest
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR / "src"))

from audit import audit_call, audit_calls, parse_turns, validate_policies
from evaluation import evaluate_labeled_calls
from main import run_stream_benchmark
from streaming import run_jsonl_stream


with (PROJECT_DIR / "data" / "sample_calls.json").open(encoding="utf-8") as file:
    SAMPLE_CALLS = json.load(file)
with (PROJECT_DIR / "data" / "policies.json").open(encoding="utf-8") as file:
    POLICIES = json.load(file)


class AuditTests(unittest.TestCase):
    def test_policy_configuration_is_valid_and_ids_are_unique(self):
        validate_policies(POLICIES)
        ids = [policy["id"] for policy in POLICIES]
        self.assertEqual(len(ids), len(set(ids)))

    def test_every_labeled_sample_matches_expected_result(self):
        for call in SAMPLE_CALLS:
            with self.subTest(call_id=call["call_id"]):
                result = audit_call(call, POLICIES)
                actual = "violation" if result["findings"] else "compliant"
                self.assertEqual(actual, call["expected_result"])

    def test_audit_does_not_require_or_use_expected_labels(self):
        call = next(item for item in SAMPLE_CALLS if item["call_id"] == "CALL_001")
        unlabeled_call = {key: value for key, value in call.items() if key != "expected_result"}
        self.assertEqual(audit_call(call, POLICIES), audit_call(unlabeled_call, POLICIES))

    def test_parallel_batch_preserves_one_ordered_result_per_call(self):
        results = audit_calls(SAMPLE_CALLS, POLICIES, max_workers=4)
        self.assertEqual([result["call_id"] for result in results], [call["call_id"] for call in SAMPLE_CALLS])
        self.assertEqual(len(results), len(SAMPLE_CALLS))

    def test_batch_rejects_duplicate_ids_and_invalid_worker_count(self):
        duplicate_batch = [SAMPLE_CALLS[0], dict(SAMPLE_CALLS[0])]
        with self.assertRaisesRegex(ValueError, "must be unique"):
            audit_calls(duplicate_batch, POLICIES, max_workers=2)
        with self.assertRaisesRegex(ValueError, "positive integer"):
            audit_calls(SAMPLE_CALLS, POLICIES, max_workers=0)

    def test_customer_speech_does_not_trigger_privacy_rule(self):
        call = next(item for item in SAMPLE_CALLS if item["call_id"] == "CALL_007")
        result = audit_call(call, POLICIES)
        self.assertEqual(result["findings"], [])

    def test_findings_include_policy_severity_and_evidence(self):
        call = next(item for item in SAMPLE_CALLS if item["call_id"] == "CALL_009")
        result = audit_call(call, POLICIES)
        finding = next(item for item in result["findings"] if item["policy_id"] == "PRIVACY_001")
        self.assertEqual(finding["severity"], "high")
        self.assertEqual(finding["evidence"]["agent_trigger"], "their account number is")

    def test_safe_escalation_suppresses_risky_phrase_match(self):
        call = next(item for item in SAMPLE_CALLS if item["call_id"] == "CALL_012")
        result = audit_call(call, POLICIES)
        self.assertNotIn("ESCALATION_001", [item["policy_id"] for item in result["findings"]])

    def test_missing_agent_turn_is_routed_to_review(self):
        result = audit_call({"call_id": "NO_AGENT", "transcript": "Customer: Hello."}, POLICIES)
        self.assertEqual(result["status"], "needs_review")
        self.assertEqual(result["reason"], "no agent turn found")

    def test_empty_transcript_is_routed_to_review(self):
        result = audit_call({"call_id": "EMPTY", "transcript": "  "}, POLICIES)
        self.assertEqual(result["status"], "needs_review")

    def test_turn_parser_preserves_multiline_speaker_boundaries(self):
        turns = parse_turns("Customer: Hi\nAgent: Hello\nSystem note: request failed")
        self.assertEqual([turn["speaker"] for turn in turns], ["customer", "agent", "system note"])
        self.assertEqual(turns[1]["text"], "Hello")

    def test_evaluation_metrics_are_separate_from_audit_results(self):
        results = [audit_call(call, POLICIES) for call in SAMPLE_CALLS]
        metrics = evaluate_labeled_calls(SAMPLE_CALLS, results)
        self.assertEqual(metrics["tp"], 7)
        self.assertEqual(metrics["tn"], 5)
        self.assertEqual(metrics["fp"], 0)
        self.assertEqual(metrics["fn"], 0)
        self.assertEqual(metrics["accuracy"], 1.0)

    def test_malformed_policy_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_policies([{"id": "BROKEN", "severity": "urgent", "detectors": {}}])

    def test_duplicate_policy_ids_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate policy id"):
            validate_policies([POLICIES[0], POLICIES[0]])

    def test_jsonl_stream_processes_incrementally_and_emits_one_result_per_call(self):
        source = "\n".join(json.dumps(call) for call in SAMPLE_CALLS[:3]) + "\n"
        destination = io.StringIO()
        processed = run_jsonl_stream(io.StringIO(source), destination, POLICIES)
        results = [json.loads(line) for line in destination.getvalue().splitlines()]
        self.assertEqual(processed, 3)
        self.assertEqual([result["call_id"] for result in results], ["CALL_001", "CALL_002", "CALL_003"])

    def test_jsonl_stream_rejects_bad_json_and_duplicate_ids(self):
        with self.assertRaisesRegex(ValueError, "invalid JSON on input line 1"):
            run_jsonl_stream(io.StringIO("{bad json}\n"), io.StringIO(), POLICIES)
        duplicate = json.dumps(SAMPLE_CALLS[0])
        with self.assertRaisesRegex(ValueError, "duplicate call_id on input line 2"):
            run_jsonl_stream(io.StringIO(duplicate + "\n" + duplicate + "\n"), io.StringIO(), POLICIES)

    def test_stream_benchmark_verifies_all_generated_results(self):
        metrics = run_stream_benchmark(SAMPLE_CALLS, POLICIES, 25)
        self.assertEqual(metrics["calls"], 25)
        self.assertEqual(metrics["results"], 25)
        self.assertGreater(metrics["calls_per_second"], 0)


if __name__ == "__main__":
    unittest.main()
