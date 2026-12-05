import argparse
import json
import math
import platform
import sys
import tempfile
import time
from pathlib import Path

from audit import audit_call, audit_calls, validate_policies
from evaluation import evaluate_labeled_calls
from semantic_audit import audit_call_semantic
from ollama_audit import audit_call_ollama
from streaming import run_jsonl_stream

PROJECT_DIR = Path(__file__).resolve().parent.parent
POLICIES_FILE = PROJECT_DIR / "data" / "policies.json"
CALLS_FILE = PROJECT_DIR / "data" / "sample_calls.json"


def load_json(file_path):
    with file_path.open(encoding="utf-8") as file:
        return json.load(file)


def run_benchmark(calls, policies, total_calls, max_workers=1):
    if total_calls <= 0:
        raise ValueError("benchmark call count must be greater than zero")
    workload = [
        {
            "call_id": f"BENCH_{index:06d}",
            "transcript": calls[index % len(calls)]["transcript"],
        }
        for index in range(total_calls)
    ]
    latencies_ms = []
    latency_sample_size = min(1000, total_calls)
    for index in range(latency_sample_size):
        call_start = time.perf_counter_ns()
        audit_call(workload[index], policies)
        latencies_ms.append((time.perf_counter_ns() - call_start) / 1_000_000)
    start = time.perf_counter()
    results = audit_calls(workload, policies, max_workers=max_workers)
    elapsed = time.perf_counter() - start
    throughput = total_calls / elapsed if elapsed else float("inf")
    if len(results) != total_calls:
        raise RuntimeError("benchmark batch returned an unexpected result count")
    latencies_ms.sort()
    p50 = latencies_ms[math.ceil(0.50 * len(latencies_ms)) - 1]
    p95 = latencies_ms[math.ceil(0.95 * len(latencies_ms)) - 1]
    print(f"Benchmark runtime: Python {platform.python_version()} on {platform.platform()}")
    print(f"Benchmark workload: {total_calls} unique preloaded call records cycling {len(calls)} synthetic transcripts; workers={max_workers}")
    print(f"Batch result count: {len(results)}; possible findings: {sum(bool(result['findings']) for result in results)}")
    print(f"Elapsed: {elapsed:.3f} seconds")
    print(f"Throughput: {throughput:.1f} calls/second")
    print(f"Single-call latency sample (first {latency_sample_size}, sequential): p50={p50:.6f} ms, p95={p95:.6f} ms")
    print("This local synthetic batch microbenchmark excludes input generation, disk/network I/O, queueing, transcription, and model inference; it is not production capacity evidence.")


def run_stream_benchmark(calls, policies, total_calls):
    """Measure JSONL parse, SQLite deduplication, audit, and output file work."""
    if total_calls <= 0:
        raise ValueError("benchmark call count must be greater than zero")
    with tempfile.TemporaryDirectory(prefix="voice-stream-benchmark-") as temporary_directory:
        input_path = Path(temporary_directory) / "calls.jsonl"
        output_path = Path(temporary_directory) / "results.jsonl"
        with input_path.open("w", encoding="utf-8", newline="\n") as input_file:
            for index in range(total_calls):
                call = calls[index % len(calls)]
                record = {"call_id": f"STREAM_BENCH_{index:09d}", "transcript": call["transcript"]}
                input_file.write(json.dumps(record, ensure_ascii=False) + "\n")

        start = time.perf_counter()
        with input_path.open(encoding="utf-8") as input_file, output_path.open("w", encoding="utf-8", newline="\n") as output_file:
            processed = run_jsonl_stream(input_file, output_file, policies)
        elapsed = time.perf_counter() - start
        if processed != total_calls:
            raise RuntimeError(f"stream processed {processed} of {total_calls} calls")
        with output_path.open(encoding="utf-8") as output_file:
            output_count = sum(1 for line in output_file if line.strip())
        if output_count != total_calls:
            raise RuntimeError(f"stream emitted {output_count} of {total_calls} results")
    return {
        "calls": total_calls,
        "results": output_count,
        "elapsed_seconds": elapsed,
        "calls_per_second": total_calls / elapsed if elapsed else float("inf"),
    }


def main():
    parser = argparse.ArgumentParser(description="Audit voice-agent sample transcripts.")
    parser.add_argument("--benchmark", type=int, metavar="CALLS", help="run a synthetic throughput benchmark")
    parser.add_argument("--benchmark-stream", type=int, metavar="CALLS", help="benchmark the JSONL stream path with file I/O")
    parser.add_argument("--workers", type=int, default=1, help="bounded worker count for sample batch auditing")
    parser.add_argument("--mode", choices=("rules", "semantic", "ollama"), default="rules", help="rules works offline; semantic uses OpenAI; ollama uses a local Ollama server")
    parser.add_argument("--stream-jsonl", action="store_true", help="audit newline-delimited call objects from stdin and emit results to stdout")
    args = parser.parse_args()

    policies = load_json(POLICIES_FILE)
    validate_policies(policies)

    auditor = {
        "rules": audit_call,
        "semantic": audit_call_semantic,
        "ollama": audit_call_ollama,
    }[args.mode]
    if args.stream_jsonl:
        if args.benchmark is not None or args.benchmark_stream is not None:
            parser.error("--stream-jsonl cannot be combined with a benchmark")
        try:
            run_jsonl_stream(sys.stdin, sys.stdout, policies, auditor=auditor)
        except ValueError as error:
            parser.error(str(error))
        return

    calls = load_json(CALLS_FILE)
    if not calls:
        raise SystemExit("No sample calls found.")

    if args.benchmark is not None:
        if args.benchmark_stream is not None:
            parser.error("choose only one benchmark mode")
        if args.mode != "rules":
            parser.error("--benchmark only measures the local rules backend")
        run_benchmark(calls, policies, args.benchmark, max_workers=args.workers)
        return

    if args.benchmark_stream is not None:
        if args.mode != "rules":
            parser.error("--benchmark-stream only measures the local rules backend")
        if args.workers != 1:
            parser.error("--benchmark-stream runs one stream consumer and does not use --workers")
        metrics = run_stream_benchmark(calls, policies, args.benchmark_stream)
        print(f"Benchmark runtime: Python {platform.python_version()} on {platform.platform()}")
        print(f"JSONL stream workload: {metrics['calls']} unique synthetic records; results verified={metrics['results']}")
        print(f"Elapsed (pre-generated input file to verified output file): {metrics['elapsed_seconds']:.3f} seconds")
        print(f"Throughput: {metrics['calls_per_second']:.1f} calls/second")
        print("Includes JSONL parsing, temporary SQLite duplicate-ID checks, rules, and output-file writes; excludes input generation and is not a production capacity guarantee.")
        return

    print(f"Voice Safety Auditor ({args.mode} mode)")
    print(f"Policies loaded: {len(policies)}")
    print(f"Calls to audit: {len(calls)}\n")

    results = audit_calls(calls, policies, max_workers=args.workers, auditor=auditor)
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
