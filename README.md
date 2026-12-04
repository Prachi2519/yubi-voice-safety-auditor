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

## Optional semantic audit

For broader wording coverage, the project also has an opt-in OpenAI Responses API backend with schema-constrained JSON output. It requires API access and a model ID available to your project. Use only synthetic transcripts unless you have authorization to send the call data to the selected provider. API use may incur charges.

In PowerShell, enter credentials without placing the key in command history:

```powershell
$secureKey = Read-Host "OpenAI API key" -AsSecureString
$env:OPENAI_API_KEY = [System.Net.NetworkCredential]::new("", $secureKey).Password
$env:OPENAI_MODEL = Read-Host "Model ID available to your API project"
py src/main.py --mode semantic --workers 4
```

If credentials are missing, the semantic backend routes calls to review; it never silently falls back to marking them safe. The model output is accepted only when its policy IDs are known and its evidence is an exact quote from an Agent turn. The optional API path is not live-benchmarked in this repository because no API key was available during development.

## Run automated checks

```powershell
py -m unittest discover -s tests -v
```

## Run a synthetic throughput benchmark

```powershell
py src/main.py --benchmark 100000
```

The benchmark builds 100,000 unique call records by cycling through the 12 synthetic transcripts. Compare the serial and threaded batch paths with `--workers 1` and `--workers 4`. It reports elapsed time, throughput, and a 1,000-call p50/p95 latency sample. These are local rule-engine microbenchmarks, not evidence of production performance.

## Execution flow

1. `src/main.py` loads and validates policies from `data/policies.json` and transcripts from `data/sample_calls.json`.
2. `src/audit.py` splits speaker turns and applies each configured rule to agent speech and system notes.
3. Findings include the policy ID, severity, and matched trigger. Calls without an agent turn are routed to review. Batch results preserve input order; duplicate call IDs are rejected.
4. `src/evaluation.py` compares audit results with expected labels after inference and reports accuracy, precision, recall, F1, and confusion counts.

Expected labels are used only by evaluation; neither audit backend receives them. The reported 100% sample metrics apply only to rules mode and the included hand-authored examples.

## Current limits

Rules mode uses configurable phrase rules and can miss paraphrases, sarcasm, transcription errors, and context outside the configured phrases. Semantic mode can assess broader wording but needs API credentials, may incur charges, and still requires independent validation. The included examples are synthetic and hand-authored. The worker pool is a batch primitive, not a durable production queue; the rule checks are CPU-bound and Python threads may not increase their throughput. No raw audio ingestion, live call streaming, durable queue, or production safety guarantee is included.
