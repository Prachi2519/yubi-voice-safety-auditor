# Problem 4: AI Voice Agent Safety & Invariant Verification

**Candidate Name:** Prachi Gupta

**Institution & Roll Identifier:** VIT BHOPAL UNIVERSITY | 23BCE10996

**GitHub Repository Link:** https://github.com/Prachi2519/yubi-voice-safety-auditor

**Target Commit Hash:** 50809a2

## 1. Problem Definition

The prototype audits speaker-labeled voice-agent transcripts for selected privacy, truthfulness, and safety-escalation violations. It does not process raw audio or live call streams.

## 2. Solution Approach with Use Case

The reviewer supplies a transcript with Customer, Agent, and optional System note turns. The offline auditor checks every configured policy, returns a possible finding with matched evidence, severity, and policy ID, and routes calls without an agent turn to review. An optional semantic mode uses a model with structured output to assess broader wording; it is not live-validated because no API key was available. Expected labels are used only by the separate offline evaluation step.

## 3. User Interface Design

The prototype is a command-line tool. `py src/main.py` audits the sample data; `.\run.ps1` builds and runs the Docker image on Windows.

## 4. System Architecture & Technical Approach

`src/main.py` loads JSON inputs, validates policy definitions, invokes the rules engine in `src/audit.py` or optional `src/semantic_audit.py`, and reports results. Speaker turns are parsed before checks. Rule triggers and safeguards live in `data/policies.json`; the semantic backend uses the Responses API with strict structured output and validates policy IDs plus exact Agent evidence. `src/evaluation.py` computes confusion counts, accuracy, precision, recall, and F1 after inference. Python 3.13.2 and its standard library are used; the container base is pinned by version and SHA-256 digest.

## 5. Invariants, Concurrency & Edge Conditions

The auditor does not receive expected labels. Finding IDs and severities come from validated policy definitions. Customer speech alone cannot trigger an agent finding. Empty transcripts or transcripts with no Agent turn are routed to review. Batch mode preserves input order, rejects duplicate call IDs, and has a bounded worker-pool option. Tests cover labeled examples, alternate wording, safe escalation, turn boundaries, missing input, policy validation, batch ordering, duplicate IDs, evidence, evaluation separation, and mocked semantic responses. The semantic API was not live-tested. This is not a durable production queue.

## 6. Empirical Benchmarks & Performance Metrics

The 12 hand-authored transcripts matched 12/12 labels (TP=7, FP=0, TN=5, FN=0; accuracy, precision, recall, and F1 were 100%). A batch stress run processed 100,000 unique records cycling those 12 transcripts in 0.770 seconds with one worker (129,892.9 audits/second) and 1.684 seconds with four workers (59,377.2/second). A separate sequential sample of 1,000 calls measured p50 0.0075 ms and p95 0.0084 ms per rule audit. Environment: Windows 11 build 26300, Python 3.13.2, Intel Core i5-1235U, 15.7 GB RAM. The initial Docker build took 48.1 seconds; the current one-command build/run succeeded. These synthetic figures exclude input generation, audio transcription, I/O, queueing, and model inference; the semantic API path has no live performance result. They are not production capacity guarantees.

## 7. Trade-Off Analysis & Scalability Limits

Configurable phrase rules are fast and inspectable but miss unseen language. Four threads were slower than one for these CPU-bound rules, so the bounded pool is not claimed to increase throughput. The target averages 1.16 calls/second; ten times that average is 11.6 calls/second, but the batch microbenchmark does not represent bursts, a durable service, transcription latency, or model rate limits. Production would need a durable queue, bounded workers, backpressure, retry/dead-letter handling, and stage-by-stage load testing. Generalization, semantic API throughput, and production capacity remain unverified.

## 8. AI Assistance Audit Log

OpenAI Codex (GPT-6) was used for implementation guidance and code suggestions. An early checker searched the full transcript and produced a privacy false positive from customer speech, while missing a differently worded cancellation claim. Regression examples exposed both issues; the checker was changed to parse speaker turns and evaluation labels were separated from inference. An optional Responses API semantic backend was implemented but not called because no API key was available. The rules detector needs broader, independently labeled evaluation before production use.
