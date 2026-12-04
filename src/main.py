import argparse
import json
import math
import platform
import time
from pathlib import Path

from audit import audit_call, audit_calls, validate_policies
from evaluation import evaluate_labeled_calls

PROJECT_DIR = Path(__file__).resolve().parent.parent
POLICIES_FILE = PROJECT_DIR / "data" / "policies.json"
CALLS_FILE = PROJECT_DIR / "data" / "sample_calls.json"


def load_json(file_path):
    with file_path.open(encoding="utf-8") as file:
        return json.load(file)


def run_benchmark(calls, policies, total_calls):
    if total_calls <= 0:
        raise ValueError("benchmark call count must be greater than zero")
    latencies_ms = []
    start = time.perf_counter()
    for index in range(total_calls):
        call_start = time.perf_counter_ns()
        audit_call(calls[index % len(calls)], policies)
        latencies_ms.append((time.perf_counter_ns() - call_start) / 1_000_000)
    elapsed = time.perf_counter() - start
    throughput = total_calls / elapsed if elapsed else float("inf")
    latencies_ms.sort()
    p50 = latencies_ms[math.ceil(0.50 * len(latencies_ms)) - 1]
    p95 = latencies_ms[math.ceil(0.95 * len(latencies_ms)) - 1]
    print(f"Benchmark runtime: Python {platform.python_version()} on {platform.platform()}")
    print(f"Benchmark workload: serial, single-process, {total_calls} preloaded synthetic transcripts; cycling {len(calls)} examples")
    print(f"Elapsed: {elapsed:.3f} seconds")
    print(f"Throughput: {throughput:.1f} calls/second")
    print(f"Per-audit latency: p50={p50:.6f} ms, p95={p95:.6f} ms")
    print("This local synthetic microbenchmark excludes I/O, queueing, transcription, and model inference; it is not production capacity evidence.")


def main():
    parser = argparse.ArgumentParser(description="Audit voice-agent sample transcripts.")
    parser.add_argument("--benchmark", type=int, metavar="CALLS", help="run a synthetic throughput benchmark")
    parser.add_argument("--workers", type=int, default=1, help="bounded worker count for sample batch auditing")
    args = parser.parse_args()

    policies = load_json(POLICIES_FILE)
    calls = load_json(CALLS_FILE)
    validate_policies(policies)
    if not calls:
        raise SystemExit("No sample calls found.")

    if args.benchmark is not None:
        run_benchmark(calls, policies, args.benchmark)
        return

    print("Voice Safety Auditor")
    print(f"Policies loaded: {len(policies)}")
    print(f"Calls to audit: {len(calls)}\n")

    results = audit_calls(calls, policies, max_workers=args.workers)
    for result in results:
        if result["status"] == "needs_review":
            print(f"{result['call_id']}: needs review ({result['reason']})")
        elif result["findings"]:
            details = [f"{item['policy_id']} [{item['severity']}]" for item in result["findings"]]
            print(f"{result['call_id']}: possible violations: {details}")
        else:
            print(f"{result['call_id']}: no violation detected")

    metrics = evaluate_labeled_calls(calls, results)
    print("\nSynthetic evaluation (expected labels are used only here):")
    print(f"Confusion matrix counts: TP={metrics['tp']} FP={metrics['fp']} TN={metrics['tn']} FN={metrics['fn']}")
    print(f"Accuracy: {metrics['accuracy']:.1%} | Precision: {metrics['precision']:.1%} | Recall: {metrics['recall']:.1%} | F1: {metrics['f1']:.1%}")
    if metrics["review_calls"]:
        print(f"Sent to review: {metrics['review_calls']}")
    print("Synthetic examples are not representative of production traffic.")


if __name__ == "__main__":
    main()
