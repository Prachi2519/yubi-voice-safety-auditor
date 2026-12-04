# Problem 4: AI Voice Agent Safety & Invariant Verification

**Candidate Name:** Prachi Gupta
**Institution & Roll Identifier:** VIT BHOPAL UNIVERSITY | 23BCE10996  
**GitHub Repository Link:** (https://github.com/Prachi2519/yubi-voice-safety-auditor)
**Target Commit Hash:** [Commit SHA]

## 1. Problem Definition

The system audits voice-agent call transcripts for selected privacy, truthfulness, and escalation policy violations. The current prototype processes transcripts, not raw audio or live calls.

## 2. Solution Approach with Use Case

A call transcript is checked against policy rules. The program reports possible policy violations; a separate evaluation step compares results with expected labels in synthetic sample data. The current checks use phrases and patterns for a simple, dependency-free baseline. This is easy to run and inspect, but can miss paraphrases and misunderstand context.

## 3. User Interface Design

The prototype uses a command-line interface. A reviewer runs `py src/main.py` and sees findings for each sample call.

## 4. System Architecture & Technical Approach

`src/main.py` loads policy and call JSON files, then invokes `src/audit.py`. The auditor extracts agent speech and applies phrase-based rules. The sample data and policies are stored under `data/`. Python's standard library is used; there are no third-party runtime dependencies.

## 5. Invariants, Concurrency & Edge Conditions

Findings must use known policy IDs. Customer speech should not alone trigger a policy finding. Evaluation labels are used only for comparison, not to select which policy the auditor runs. Tests cover the labeled sample calls, customer mention of sensitive wording, and alternate cancellation wording. The current prototype does not provide production concurrency or latency guarantees.

## 6. Empirical Benchmarks & Performance Metrics

The development dataset contains eight synthetic calls. [Enter the observed correct count and accuracy after running the program and tests.] This small, hand-written dataset is not representative of production traffic. No 100,000-call-per-day throughput benchmark has been performed.

## 7. Trade-Off Analysis & Scalability Limits

Phrase-based checks are fast, transparent, and require no model service, but are brittle to varied wording and context. At ten times the target volume, the current single-process command-line prototype has not been benchmarked. A future design could use queued call records and independent workers, then measure throughput, backlog, and latency under load.

## 8. AI Assistance Audit Log

OpenAI Codex was used for implementation guidance and code suggestions. An early suggested checker scanned the full transcript and missed alternate cancellation wording. Testing exposed a false positive when sensitive wording appeared in the customer's speech and a false negative for different cancellation phrasing. The checker was revised to inspect agent speech and recognize an additional cancellation phrase. The current phrase-based approach still has limited coverage.
