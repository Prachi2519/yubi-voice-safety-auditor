# Problem 4: AI Voice Agent Safety & Invariant Verification

**Candidate Name:** Prachi Gupta

**Institution & Roll Identifier:** VIT BHOPAL UNIVERSITY | 23BCE10996

**GitHub Repository Link:** https://github.com/Prachi2519/yubi-voice-safety-auditor

**Target Commit Hash:** c9bd78c

## 1. Problem Definition

The prototype audits speaker-labeled voice-agent transcripts for selected privacy, truthfulness, and safety-escalation violations. It does not process raw audio or live call streams.

## 2. Solution Approach with Use Case

The reviewer supplies a transcript with Customer, Agent, and optional System note turns. The offline auditor checks every configured policy, returns a possible finding with matched evidence, severity, and policy ID, and routes calls without an agent turn to review. A JSONL stream mode consumes calls incrementally. Optional semantic backends use OpenAI or a local Ollama server with structured output to assess broader wording; neither has been validated against a live model in this submission. Expected labels are used only by the separate offline evaluation step.

## 3. User Interface Design

The prototype is a command-line tool. `py src/main.py` audits the sample data; `.\run.ps1` builds and runs the Docker image on Windows.

## 4. System Architecture & Technical Approach

`src/main.py` loads JSON inputs, validates policy definitions, invokes the rules engine in `src/audit.py` or optional model backends, and reports results. `src/streaming.py` consumes JSONL one record at a time and uses a temporary SQLite index to reject duplicate IDs without holding the full call set in memory. The OpenAI backend uses the Responses API; the local backend uses Ollama's chat API. Both require structured output and validate known policy IDs plus exact Agent evidence. `src/evaluation.py` computes confusion counts, accuracy, precision, recall, and F1 after inference. Python 3.13.2 and its standard library are used; the container base is pinned by version and SHA-256 digest.

## 5. Invariants, Concurrency & Edge Conditions

The auditor does not receive expected labels. Finding IDs and severities come from validated policy definitions. Customer speech alone cannot trigger an agent finding. Empty transcripts or transcripts with no Agent turn are routed to review. Batch mode preserves input order, rejects duplicate call IDs, and has a bounded worker-pool option. JSONL mode processes incrementally, rejects duplicate IDs using a temporary disk-backed index, and flushes one result at a time. Tests cover labeled examples, alternate wording, safe escalation, turn boundaries, missing input, policy validation, batch ordering, duplicate IDs, evidence, evaluation separation, and mocked model responses. Neither model backend was live-tested. The stream consumer is not a durable production queue.

## 6. Empirical Benchmarks & Performance Metrics

The 12 hand-authored transcripts matched 12/12 labels (TP=7, FP=0, TN=5, FN=0; accuracy, precision, recall, and F1 were 100%). A batch stress run processed 100,000 unique records cycling those 12 transcripts in 1.120 seconds with one worker (89,312.1 audits/second) and 2.449 seconds with four workers (40,838.7/second). A sequential sample of 1,000 calls measured p50 0.0082 ms and p95 0.0192 ms per rule audit. The JSONL file-stream benchmark processed and verified 100,000 generated records in 2.601 seconds (38,446.3 calls/second), including JSONL parsing, temporary SQLite ID checks, rule audits, and output-file writes; input generation was excluded. Environment: Windows 11 build 26300, Python 3.13.2, Intel Core i5-1235U, 15.7 GB RAM. The initial Docker build took 48.1 seconds; the one-command build/run succeeded before this benchmark addition. The Ollama model was not downloaded, and neither model backend has a live benchmark. These synthetic figures are not production capacity guarantees.

## 7. Trade-Off Analysis & Scalability Limits

Configurable phrase rules are fast and inspectable but miss unseen language. Four threads were slower than one for these CPU-bound rules, so the bounded pool is not claimed to increase throughput. JSONL mode adds incremental ingestion with duplicate detection but has no durable acknowledgement, restart recovery, retry/dead-letter handling, or backpressure. The target averages 1.16 calls/second; these local synthetic runs exceed that arithmetic rate, but do not represent bursts, a durable service, transcription latency, or semantic model speed. Production would need a durable queue, bounded workers, failure recovery, and stage-by-stage load testing. Generalization and production capacity remain unverified.

## 8. AI Assistance Audit Log

OpenAI Codex (GPT-6) was used for implementation guidance and code suggestions. An early checker searched the full transcript and produced a privacy false positive from customer speech, while missing a differently worded cancellation claim. Regression examples exposed both issues; the checker was changed to parse speaker turns and evaluation labels were separated from inference. Optional OpenAI and local Ollama semantic backends were implemented, but neither was run against a live model during development. The rules detector and model backends need broader, independently labeled evaluation before production use.
