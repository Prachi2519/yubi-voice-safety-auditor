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

## Continuous JSONL input

For a long-running producer or a JSONL file, pass one call object per line on standard input. The process handles each record as it arrives and writes one result line immediately. Call IDs are checked with a temporary disk-backed SQLite index; input and result batches are not accumulated in memory.

```powershell
'{"call_id":"STREAM_001","transcript":"Customer: Did you cancel it? Agent: Your cancellation is done. System note: cancellation request failed."}' | py src/main.py --stream-jsonl
```

This is a single-process stream consumer, not a durable queue. If the process or machine stops, the upstream producer must replay unacknowledged records. The current stream path processes one call at a time and does not claim a production service-level guarantee.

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

## Optional local semantic audit (no API key)

For broader wording assessment without a paid API, install and start [Ollama](https://ollama.com/), download a model that fits your machine, then set its local model name. In PowerShell:

```powershell
$env:OLLAMA_MODEL = Read-Host "Installed local Ollama model name"
py src/main.py --mode ollama
```

The default endpoint is `http://localhost:11434`; override it with `OLLAMA_HOST` if needed. This backend requests inference from the configured local Ollama server and does not need an OpenAI key. Model download and local inference need disk space, memory, and compute. Its generalization and throughput have not been validated until measured with a fixed model and an independently labeled test set. Calls are routed to review if the local server fails or output evidence cannot be verified.

## Run automated checks

```powershell
py -m unittest discover -s tests -v
```

## Run a synthetic throughput benchmark

```powershell
py src/main.py --benchmark 100000
```

The benchmark builds 100,000 unique call records by cycling through the 12 synthetic transcripts. Compare the serial and threaded batch paths with `--workers 1` and `--workers 4`. It reports elapsed time, throughput, and a 1,000-call p50/p95 latency sample. These are local rule-engine microbenchmarks, not evidence of production performance.

To measure the JSONL stream path, including temporary SQLite duplicate-ID checks and file input/output, run:

```powershell
py src/main.py --benchmark-stream 100000
```

This pre-generates the input file, times the streaming audit, and verifies the output count. On the author's Windows 11 / Python 3.13.2 laptop, 100,000 records completed in 2.601 seconds (38,446 calls/second). It remains a local synthetic benchmark, not a durable-service or production-capacity result.

## Execution flow

1. `src/main.py` loads and validates policies from `data/policies.json` and transcripts from `data/sample_calls.json`.
2. `src/audit.py` splits speaker turns and applies each configured rule to agent speech and system notes. `src/streaming.py` accepts JSONL incrementally and writes results as they arrive.
3. Findings include the policy ID, severity, and matched trigger. Calls without an agent turn are routed to review. Batch results preserve input order; duplicate call IDs are rejected.
4. `src/evaluation.py` compares audit results with expected labels after inference and reports accuracy, precision, recall, F1, and confusion counts.

Expected labels are used only by evaluation; no audit backend receives them. The reported 100% sample metrics apply only to rules mode and the included hand-authored examples.

## Current limits

Rules mode uses configurable phrase rules and can miss paraphrases, sarcasm, transcription errors, and context outside the configured phrases. The local Ollama and OpenAI semantic backends can assess broader wording but still require independent validation; OpenAI usage may incur charges. The included examples are synthetic and hand-authored. JSONL mode consumes a stream in one process but is not a durable production queue; the rule checks are CPU-bound and Python threads may not increase their throughput. No raw audio ingestion, telephony integration, durable queue, or production safety guarantee is included.
