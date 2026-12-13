# System Architecture

## High-Level Pipeline

```mermaid
flowchart LR
    A[Marketing Request\ndataset/marketing_requests.csv] --> B[Evidence Retrieval\ncode/da_evidence.py]
    B --> C[Temporal Cutoff & Reconciliation\nas_of filter + snapshot dedup]
    C --> D[Performance & Constraint Analysis\nprimary + secondary + caps + creative/OCR]
    D --> E[Deterministic Allocation\nwater-fill / full-budget / single-block]
    E --> F[A/B Comparison & Test Feasibility\nanalyzed pooling or proposed cost/deadline]
    F --> G[Output Generation\noutput.csv + traces/agent_trace.jsonl]
    G --> H[Independent Evaluator\ncode/evaluate.py -> evaluation/evaluation.md]
```

## Module Responsibilities

| Module | Role |
|---|---|
| `code/main.py` | CLI orchestrator supporting `--input`, `--output`, `--report-dir`, `--skip-agent`, `--skip-eval`. Runs `agent.run_agent()`, then `evaluate.evaluate()`. |
| `code/da_evidence.py` | Read-only SQLite connection pool (`uri=True`, `mode=ro`) across all 8 databases and 30 markdown campaign briefs. Exposes parameterized query helpers. |
| `code/agent.py` | Request parser, temporal evidence builder, snapshot/cohort deduplicator, creative gatekeeper, A/B analyzer/proposer, water-fill / full-budget / indivisible-block allocator, citation collector, and trace writer. |
| `code/creative_inspector.py` | Media analysis using Pillow (dimensions, brightness, contrast, sharpness, dominant colors, foreground luminance), `imageio-ffmpeg` + NumPy (frame extraction and grayscale scene diffs), and local Windows WinRT OCR (`Windows.Media.Ocr.OcrEngine`) with safe `unavailable` fallback on other OSes. |
| `code/llm.py` | Multi-provider LLM client with exact call/token/cost counters (unused when no API key is configured; never alters numbers). |
| `code/evaluate.py` | Standalone independent verifier running 3 global checks and 14 per-case checks (`pass` / `fail` / `incomplete`) from raw data. |
| `code/test_agent.py` & `code/test_evaluator.py` | Unit tests (4 checks) and adversarial defect-injection suite (33 checks + 20 clean-row false-positive check). |
| `code/final_verify.py`, `code/usage_report.py`, `code/manual_review.py`, `code/legacy_baseline.py` | End-to-end verification, asset coverage + token usage reporting, manual review extraction, and strict legacy baseline audit. |
