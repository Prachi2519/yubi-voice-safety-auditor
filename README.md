# Yubi Voice Safety Auditor

A transcript-level prototype for reviewing selected voice-agent safety policies. It accepts labeled turns and reports possible policy findings with severity and matched evidence.

## One-command run

With Docker Desktop running, from the repository root in PowerShell run:

```powershell
.\run.ps1
```

This builds the Python image pinned by tag and digest, then runs the sample evaluation. On the author's Windows 11 laptop, the initial image build took 48.1 seconds and the sample run completed within the assignment's three-minute limit.

## Run locally

Requires Python 3.13.2. No third-party Python packages are used.

```powershell
py src/main.py
```

To audit a batch with a bounded worker pool:

```powershell
py src/main.py --workers 4
```

## Run automated checks

```powershell
py -m unittest discover -s tests -v
```

## Run a synthetic throughput benchmark

```powershell
py src/main.py --benchmark 100000
```

The benchmark cycles through the small synthetic call set. It reports elapsed time, throughput, and p50/p95 per-audit latency. These measurements are a local rule-engine microbenchmark, not evidence of production performance.

## Execution flow

1. `src/main.py` loads and validates policies from `data/policies.json` and transcripts from `data/sample_calls.json`.
2. `src/audit.py` splits speaker turns and applies each configured rule to agent speech and system notes.
3. Findings include the policy ID, severity, and matched trigger. Calls without an agent turn are routed to review. Batch results preserve input order; duplicate call IDs are rejected.
4. `src/evaluation.py` compares audit results with expected labels after inference and reports accuracy, precision, recall, F1, and confusion counts.

Expected labels are used only by evaluation; the auditor does not receive them.

## Current limits

The detector uses configurable phrase rules, not a semantic model. It can miss paraphrases, sarcasm, transcription errors, and context outside the configured phrases. The included examples are synthetic and hand-authored. The worker pool is a batch primitive, not a durable production queue; the rule checks are CPU-bound and Python threads may not increase their throughput. No raw audio ingestion, live call streaming, 100,000-call/day service benchmark, or production safety guarantee is included.
