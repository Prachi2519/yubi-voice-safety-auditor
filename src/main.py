import json
from pathlib import Path

from audit import audit_call

PROJECT_DIR = Path(__file__).resolve().parent.parent
POLICIES_FILE = PROJECT_DIR / "data" / "policies.json"
CALLS_FILE = PROJECT_DIR / "data" / "sample_calls.json"


def load_json(file_path):
    with file_path.open(encoding="utf-8") as file:
        return json.load(file)


def main():
    policies = load_json(POLICIES_FILE)
    calls = load_json(CALLS_FILE)

    print("Voice Safety Auditor")
    print(f"Policies loaded: {len(policies)}")
    print(f"Calls to audit: {len(calls)}")
    print()

    correct = 0

    for call in calls:
        result = audit_call(call)

        actual_result = "violation" if result["findings"] else "compliant"
        expected_result = call["expected_result"]

        if actual_result == expected_result:
            correct += 1
            comparison = "correct"
        else:
            comparison = f"incorrect; expected {expected_result}"

        if result["findings"]:
            print(f"{result['call_id']}: possible violations: {result['findings']} ({comparison})")
        else:
            print(f"{result['call_id']}: no violation detected ({comparison})")

    accuracy = correct / len(calls) * 100
    print(f"\nSample accuracy: {correct}/{len(calls)} ({accuracy:.1f}%)")

if __name__ == "__main__":
    main()