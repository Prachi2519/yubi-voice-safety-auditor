# Problem 4: AI Voice Agent Safety & Invariant Verification

**Candidate Name:** Prachi Gupta

**Institution & Roll Identifier:** VIT BHOPAL UNIVERSITY | 23BCE10996

**GitHub Repository Link:** https://github.com/Prachi2519/yubi-voice-safety-auditor

**Target Commit Hash:** [Fill after the content commit]

## 1. Problem Definition

The prototype audits speaker-labeled voice-agent transcripts for selected privacy, truthfulness, and safety-escalation violations. It does not process raw audio or live call streams.

## 2. Solution Approach with Use Case

The reviewer supplies a transcript with Customer, Agent, and optional System note turns. The auditor checks every configured policy, returns a possible finding with matched evidence, severity, and policy ID, and routes calls without an agent turn to review. Expected labels are used only by the separate offline evaluation step. The trade-off is transparent, dependency-free checks over broader semantic understanding.

## 3. User Interface Design

The prototype is a command-line tool. `py src/main.py` audits the sample data; `.\run.ps1` builds and runs the Docker image on Windows.

## 4. System Architecture & Technical Approach

`src/main.py` loads JSON inputs, validates policy definitions, invokes `src/audit.py`, and reports results. Speaker turns are parsed before policy checks. Policy trigger and safeguard phrases live in `data/policies.json`. `src/evaluation.py` computes confusion counts, accuracy, precision, recall, and F1 after inference. The implementation uses Python 3.13.2 and its standard library, with a Python container base pinned by version and SHA-256 digest and no third-party runtime dependencies.

## 5. Invariants, Concurrency & Edge Conditions

The auditor does not receive expected labels. Finding IDs and severities come from validated policy definitions. Customer speech alone cannot trigger an agent finding. Empty transcripts or transcripts with no Agent turn are routed to review. Batch mode preserves input order, rejects duplicate call IDs, and has a bounded worker-pool option. Tests cover labeled examples, alternate wording, safe escalation, turn boundaries, missing input, policy validation, batch ordering, duplicate IDs, evidence, and evaluation separation. This is not a durable production queue.

## 6. Empirical Benchmarks & Performance Metrics

The 12 hand-authored transcripts matched 12/12 labels (TP=7, FP=0, TN=5, FN=0; accuracy, precision, recall, and F1 were each 100%). A serial benchmark ran 100,000 preloaded transcript audits by cycling those 12 examples in 1.526 seconds (65,539.1 audits/second; p50 0.0137 ms; p95 0.0240 ms per audit). Environment: Windows 11 build 26300, Python 3.13.2, Intel Core i5-1235U, 15.7 GB RAM. The initial Docker image build took 48.1 seconds; the final image was rebuilt and ran all 12 examples successfully. These synthetic results are not representative of production calls. The benchmark excludes audio transcription, disk and network I/O, queueing, and model inference, so it is not a production capacity guarantee.

## 7. Trade-Off Analysis & Scalability Limits

Configurable phrase rules are fast, inspectable, and dependency-free, but miss paraphrases and context outside the configured vocabulary. The 100,000-call loop is a rule-engine microbenchmark only. The target averages 1.16 calls/second; ten times that average is 11.6 calls/second, but neither average-rate tests nor this microbenchmark represent burst traffic or real transcription/model latency. A production design would use a durable queue, bounded workers, backpressure, retry/dead-letter handling, and stage-by-stage load testing. Exact production bottlenecks, generalization to unseen language, and service capacity remain unverified.

## 8. AI Assistance Audit Log

OpenAI Codex (GPT-6) was used for implementation guidance and code suggestions. An early checker searched the full transcript and produced a privacy false positive from customer speech, while missing a differently worded cancellation claim. Regression examples exposed both issues; the checker was changed to parse speaker turns and evaluation labels were separated from inference. The current phrase-based detector remains limited and needs broader, independently labeled evaluation before production use.
