# HackerRank Orchestrate — Evidence-Driven Marketing Budget Allocation Agent

A deterministic, auditable, zero-hallucination AI-engineering solution for the **HackerRank Orchestrate (December 2026)** challenge, paired with an independent raw-database evaluator, creative inspection pipeline, adversarial test suite, and complete technical documentation.

---

## Table of Contents

1. [Project Title and Description](#1-project-title-and-description)
2. [Overview](#2-overview)
3. [Problem Statement](#3-problem-statement)
4. [Why This Problem Matters](#4-why-this-problem-matters)
5. [Key Features](#5-key-features)
6. [Architecture Overview](#6-architecture-overview)
7. [End-to-End Workflow](#7-end-to-end-workflow)
8. [Technology Stack](#8-technology-stack)
9. [Database Overview](#9-database-overview)
10. [Evidence Validation and Temporal Cutoff Rules](#10-evidence-validation-and-temporal-cutoff-rules)
11. [Marketing Metrics and Calculations](#11-marketing-metrics-and-calculations)
12. [Budget Allocation and Constraints](#12-budget-allocation-and-constraints)
13. [A/B Testing Approach](#13-ab-testing-approach)
14. [Creative Asset Inspection](#14-creative-asset-inspection)
15. [Deterministic Decision Engine](#15-deterministic-decision-engine)
16. [Independent Evaluator](#16-independent-evaluator)
17. [Testing Strategy](#17-testing-strategy)
18. [Final Benchmark Results](#18-final-benchmark-results)
19. [Installation Instructions](#19-installation-instructions)
20. [Running the Project](#20-running-the-project)
21. [Running Tests](#21-running-tests)
22. [Output CSV Explanation](#22-output-csv-explanation)
23. [Known Limitations](#23-known-limitations)
24. [Project Structure](#24-project-structure)
25. [Future Improvements](#25-future-improvements)
26. [Author and Acknowledgements](#26-author-and-acknowledgements)

---

## 1. Project Title and Description

**`hackerrank-orchestre-2026`** is the complete verified codebase, evaluation framework, test suite, and documentation for **HackerRank Orchestrate December 2026 ("Are the Campaigns Working?")**. It determines how to allocate remaining marketing campaign budgets across **30 client campaigns** and **500 requests** using temporally valid SQLite evidence, hard financial and risk limits, real image/video analysis, and independently verified outputs.

---

## 2. Overview

Marketing agencies routinely face noisy, delayed, and partially settled performance telemetry: preliminary dashboard exports conflict with later signed reconciliations, A/B arms span mixed eligible and ineligible regions, ad-spending clearances carry future effective dates, and creative assets sometimes fail physical placement rules. This system automates budget allocation deterministically in Python while refusing unsupported spend whenever required evidence is missing, unsettled, negative-value, or non-compliant.

---

## 3. Problem Statement

Given 500 marketing requests (`dataset/marketing_requests.csv`), each specifying a `case_id`, `campaign_id`, cutoff `as_of`, `decision_deadline`, `budget_usd`, primary `objective` (`cost_per_outcome`, `max_confirmed_outcomes`, or `net_value`), qualifying `success_event`, and secondary metric guardrail (`<=` or `>=` percentage ceiling/floor), the agent must emit `output.csv` containing strictly validated JSON columns (`allocations_json`, `decision_metrics_json`, `creative_recommendations_json`, `comparisons_json`, `evidence_refs_json`), exact cent reconciliation (`unallocated_budget_usd`), and a concise grounded `rationale`.

See [docs/problem-statement.md](docs/problem-statement.md) for the complete problem breakdown.

---

## 4. Why This Problem Matters

Naively trusting unverified AI reasoning or aggregating uncleaned telemetry creates severe real-world failure modes:
- **Future data leakage** grants spend using clearances or outcomes that did not exist on the decision date (`as_of`).
- **Snapshot double-counting** overstates historical outcomes and flips money-losing placements into apparent winners (as observed in `case_470`).
- **Average-of-percentages traps** distort risk rates across unequal delivery sample sizes.
- **Unchecked creative assets** route spend to wrong-edition PDFs, wrong-colorway SKU stills, or non-compliant store addresses.

Solving these deterministically—with an evaluator that never imports the agent—ensures auditability, financial safety, and byte-level reproducibility.

---

## 5. Key Features

- **Strictly Cutoff-Filtered Evidence Retrieval** across all 8 SQLite tables (`delivery_date <= as_of`, `reported_on <= as_of`, `effective_on <= as_of`, settled vs. pending checks on `settles_on`).
- **Snapshot & Cohort Reconciliation** excluding `"Operational dashboard export"` rows when signed reconciliations exist, keeping latest replacement snapshots, and deduplicating revised same-denominator `secondary_reports` rows.
- **Dual-Ceiling Water-Filling + Specialized Booking Modes** enforcing per-`(ad, scope)` limits, aggregate scope caps (`case_scopes.max_spend_usd`), `remaining_capacity == 0` fulfillment hard stops, full-budget `net_value` alternatives, and indivisible single-block `max_confirmed_outcomes` reservations.
- **Strict Secondary Guardrail & Fixed-Cohort Worst-Case Enforcement** blocking unconfirmed, pending, or limit-violating placements rather than gambling budget.
- **A/B Arm Pooling & Cost/Deadline Test Feasibility** isolating eligible arm deliveries, disclosing excluded `eligible=0` runs, and computing `estimated_cost_usd`, `available_for_test_usd`, `fits_budget`, and `fits_deadline` from explicit rules without invention.
- **Real Media Inspection (`creative_inspector.py`)** combining Pillow pixel analysis, foreground SKU luminance checks, bundled `imageio-ffmpeg` + NumPy video frame extraction, and local Windows WinRT OCR (`Windows.Media.Ocr.OcrEngine`).
- **Independent Tri-State Evaluator (`code/evaluate.py`)** plus **33** adversarial mutation checks (`code/test_evaluator.py`) and zero-dependency raw-DB verification (`tests/independent_500_verifier.py`).
- **Zero Model Cost (`0` LLM calls, `0` tokens, `$0.0000`)** in the verified execution (`code/llm.py` remains optional for prose rewording only).

---

## 6. Architecture Overview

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

Full architectural notes are documented in [docs/architecture.md](docs/architecture.md) and [docs/solution-overview.md](docs/solution-overview.md).

---

## 7. End-to-End Workflow

`Marketing Request -> Evidence Retrieval -> Evidence Validation -> Performance Analysis -> Constraint Validation -> Budget Allocation -> Output Generation -> Independent Evaluation`

1. **`parse_marketing_requests` / `parse_request_row` (`code/agent.py`):** Loads each CSV row safely with date parsing (`as_of`, `decision_deadline`) and numeric defaults.
2. **Evidence Retrieval (`code/da_evidence.py`):** Queries `case_scopes`, `delivery_report`, `outcome_reports`, `secondary_reports`, `ad_limits`, `ab_tests`, `ads`, `video_segment_metrics`, and markdown campaign briefs in read-only SQLite mode.
3. **Evidence Validation:** Excludes post-`as_of` records, flags unsettled records (`settles_on > as_of` or `NULL`), selects the latest chronological `ad_limits` clearance, and reconciles outcome replacement snapshots and secondary cohort revisions.
4. **Performance Analysis:** Computes historical `spend_hist`, `qual_settled`, `cpo`, `net_value` contribution terms, pooled `secondary_agg`, and completed A/B arm statistics.
5. **Constraint Validation:** Enforces scope eligibility, `remaining_capacity != 0`, image OCR / pixel contrast placement gates, custom minimum settled sample floors (`>= 8` or higher if specified), and strict confirmed secondary compliance.
6. **Budget Allocation:** Allocates via full-budget alternative selection, indivisible complete-block selection, or capacity- and scope-capped proportional water-filling; rounds to cents and reconciles `unallocated_budget_usd`.
7. **Output Generation (`code/main.py`):** Writes UTF-8 LF `output.csv` and per-case trace records to `traces/agent_trace.jsonl`.
8. **Independent Evaluation (`code/evaluate.py`):** Recomputes every number independently from raw SQLite tables across 14 per-case checks and 3 global checks, writing `evaluation/evaluation.md` and `evaluation/eval_summary.json`.

---

## 8. Technology Stack

| Component | Technology / Role |
|---|---|
| Core Runtime | Python **3.10+** (verified on **CPython 3.14.7**) — standard library (`sqlite3`, `csv`, `json`, `re`, `math`, `datetime`, `argparse`) |
| Image Analysis | **Pillow (`>=10.0`)** — image metadata, brightness/contrast/sharpness, adaptive colors, `foreground_luminance()` |
| Video Frame Analysis | **imageio-ffmpeg (`>=0.4.9`)** + **NumPy (`>=1.24`)** — frame extraction at `video_segment_metrics` bounds & frame-difference detection |
| Image OCR (Windows) | Native **Windows WinRT OCR** (`Windows.Media.Ocr.OcrEngine` via `powershell.exe`) with clean `unavailable` fallback on non-Windows hosts |
| Optional Narrative Client | `code/llm.py` (`urllib` REST client supporting OpenAI, Anthropic, Google, OpenAI-compatible; **0 calls** in verified run) |

---

## 9. Database Overview

Eight SQLite databases store the campaign universe ([docs/database-design.md](docs/database-design.md), [docs/data-dictionary.md](docs/data-dictionary.md)):

| Database | Key Role in Decision Engine |
|---|---|
| `case_scopes.sqlite` | Maps `case_id -> scope_id`, audience/market attributes, `eligible` boolean flag, and aggregate `max_spend_usd` scope ceiling. |
| `ads.sqlite` | Maps `ad_id -> campaign_id`, `ad_copy`, `cta`, `media_path`, `ad_source`, and `brand`. |
| `delivery_report.sqlite` | Records historical deliveries (`delivery_id`, `scope_id`, `ad_id`, `delivery_date`, `spend_usd`, `impressions`, `clicks`). |
| `outcome_reports.sqlite` | Stores qualifying outcome snapshots, `reported_on`, `settles_on`, and `measurement_definition` (cumulative replacement vs. additive pilot). |
| `secondary_reports.sqlite` | Stores guardrail metric counts (`numerator`, `denominator`, `reported_on`, `settles_on`). |
| `ad_limits.sqlite` | Stores per-`(scope_id, ad_id)` dollar caps (`max_spend_usd`), fulfillment units (`remaining_capacity`), clearance dates, and signed finance/test/trafficking `reason` terms. |
| `ab_tests.sqlite` | Links `comparison_id` and `arm_id` to `delivery_id`, `changed_element`, and `held_fixed`. |
| `video_segment_metrics.sqlite` | Tracks timestamp ranges (`segment_start_ms`, `segment_end_ms`) and `cta_clicks` engagement per video delivery. |

---

## 10. Evidence Validation and Temporal Cutoff Rules

- **Future-Data Prevention:** Records with `delivery_date > as_of`, `reported_on > as_of`, or `effective_on > as_of` never enter computation (preventing 184 future/stale `ad_limits` leakage rows identified during audit).
- **Pending vs. Confirmed Separation:** Rows with `settles_on > as_of` or `count IS NULL` / `numerator IS NULL` remain pending (`null` in JSON) and never act as confirmed zeros or passing guardrails.
- **Snapshot & Revision Reconciliation:** Within each `(delivery_id, event)`, preliminary `"Operational dashboard export"` rows are dropped whenever signed rows exist, and cumulative replacement/return reconciliations supersede prior snapshots rather than summing. In `secondary_reports`, revised rows sharing identical `(delivery_id, metric, denominator)` keep only the latest `reported_on` report.

See [docs/evidence-validation.md](docs/evidence-validation.md).

---

## 11. Marketing Metrics and Calculations

- **Primary Efficiency Metrics (`_primary_block`):**
  - `cost_per_outcome` (CPA / CPO): $\text{round}(\text{spend\_hist} / \text{qual\_settled}, 2)$ USD when `qual_settled > 0`.
  - `max_confirmed_outcomes`: $\text{qual\_settled}$ count when `qual_settled > 0`.
  - `net_value`: $\text{round}((\text{unit\_contribution} - \text{incentive\_cost}) \times \text{qual\_settled} - \text{spend\_hist}, 2)$ USD, using signed terms from `question`, cutoff-valid `ad_limits.reason`, or `outcome_value_usd`.
- **Standard Analytics Context:** Delivery tables also expose `impressions`, `clicks`, and `spend_usd` (supporting CTR = $\text{clicks}/\text{impressions}$, CPC = $\text{spend}/\text{clicks}$, and conversion rate = $\text{outcomes}/\text{clicks}$ contextualization; net profit optimization models ROAS-style unit profitability via signed `net_value`).
- **Pooled Secondary Rate:** $\text{round}(100 \times \frac{\sum \text{numerator}_i}{\sum \text{denominator}_i}, 2)$ across valid deduplicated cohorts (`denominator > 0`).

See [docs/marketing-metrics.md](docs/marketing-metrics.md).

---

## 12. Budget Allocation and Constraints

1. **Eligibility & Capacity:** Only `eligible == 1` scopes with delivery by `as_of` are candidates. `ad_limits.remaining_capacity` represents **fulfillment units**, not dollars: a positive count does *not* limit spend in USD, while `<= 0` blocks funding completely.
2. **Caps Enforced:** Both per-`(ad, scope)` dollar ceilings (`ad_limits.max_spend_usd`) and aggregate scope ceilings (`case_scopes.max_spend_usd`) across all co-funded ads in the same scope are enforced.
3. **Allocation Strategies:**
   - **Full-Budget `net_value`:** Evaluates whole projected outcomes $\lfloor \text{budget} \times \frac{\text{qual\_settled}}{\text{spend\_hist}} \rfloor$ and selects at most one strictly positive net-value booking (or `$0` if all are negative).
   - **Indivisible Complete Blocks (`max_confirmed_outcomes`):** Selects at most one complete block at its exact signed block price fitting within budget.
   - **Proportional Water-Filling (`_water_fill`):** Distributes budget proportionally by efficiency weight until budget or pair/scope caps exhaust, then rounds to cents (`_finalize_allocations`) so `sum(allocation_usd) + unallocated_budget_usd == budget_usd`.

See [docs/allocation-algorithm.md](docs/allocation-algorithm.md).

---

## 13. A/B Testing Approach

- **Completed A/B Analysis (`96` cases):** Retrieves deliveries across all case scopes (`get_all_scopes`), deduplicates by unique `arm_id`, excludes `eligible=0` deliveries from pooled rates while explicitly disclosing them (`case_52`, `case_219`, `case_541`, `case_596`), reports primary outcomes/CPO and pooled secondary numerators/denominators/rates/verdicts (`case_161` `arm_02`: `57/545 = 10.46%` `FAILS <= 10% limit`), and preserves pending primary flags (`case_58` `arm_02`).
- **Proposed Future Tests:** Constructs controlled two-arm hypotheses keeping non-target variables fixed, and when pricing/capacity/review evidence is present (`20` cases), emits verified `estimated_cost_usd`, `available_for_test_usd`, `fits_budget`, and `fits_deadline`.

See [docs/experimentation.md](docs/experimentation.md).

---

## 14. Creative Asset Inspection

`code/creative_inspector.py` inspects real images and videos referenced by `ads.sqlite`:
- **Images:** Pillow measures size, brightness, contrast, sharpness, dominant colors, and non-white `foreground_luminance()` (used to distinguish dark vs. light-upper SKU stills in `case_78` / `case_588`).
- **Videos:** `imageio-ffmpeg` extracts frames at real `video_segment_metrics` bounds, cached strictly by `(media_path, seg_key)` to avoid cache collisions; frame diffs detect scene transitions while segment choices rely truthfully on observed `cta_clicks`.
- **OCR:** On Windows, `ocr_image()` runs native `Windows.Media.Ocr.OcrEngine` to verify storefront addresses / top-crop compliance (`case_638` approved via top-76% crop; `case_639` blocked at `$150` unallocated; `case_452`) and guide cover edition labels (`case_241`, `case_579`).

See [docs/creative-inspection.md](docs/creative-inspection.md).

---

## 15. Deterministic Decision Engine

Every run executes identically without randomness or LLM sampling (`0` LLM calls, `0` tokens, sorted candidate keys, deterministic Pillow/NumPy pixel math, deterministic file outputs). Re-running in a clean-room Windows virtual environment reproduced `output.csv` byte-for-byte (`SHA-256: f0d152f586b9f0840cd211ba77e9f035b81ba5ac3bf4ac0f5699d1469bdcf655`, `1,598,926` bytes).

---

## 16. Independent Evaluator

`code/evaluate.py` never imports `code/agent.py`. It reloads `dataset/` raw SQLite tables and evaluates every `output.csv` row using tri-state logic (`pass` / `fail` / `incomplete`) across **3 global checks** (header, UTF-8/LF/single-line JSON, 500-case coverage) and **14 per-case checks** (recomputing metrics, caps, block pricing, sample thresholds, A/B arm pools, test costs/deadlines, evidence references, creative support, and rationale alignment from raw records).

See [docs/evaluation-and-testing.md](docs/evaluation-and-testing.md).

---

## 17. Testing Strategy

- **Offline Synthetic Unit & Pipeline Tests (`tests/test_offline_unit.py`):** Runs with zero competition dataset using temporary SQLite databases and synthetic imagery.
- **Agent Unit Tests (`code/test_agent.py`):** `4 / 4` tests covering defaults, real requests, missing-evidence refusal, and determinism.
- **Adversarial Evaluator Mutation Suite (`code/test_evaluator.py`):** Injects **33** targeted defects (future limits, stale clearances, zero fulfillment units, aggregate scope caps, snapshot double-counting, disguised zero denominators, silent ineligible drops, indivisible block violations, semantic creative claims, CRLF encoding, etc.) plus 20 clean rows (`0` false failures).
- **Regression & Edge-Case Suites (`tests/independent_tests.py` & `tests/remediation_regression_tests.py`):** `16 / 16` edge-case checks and `7 / 7` regression groups covering every audited failure mode.
- **Standalone Zero-Import Raw-DB Verifier (`tests/independent_500_verifier.py`):** Independently validates all 500 rows of `output.csv` directly against disk `.sqlite` files.

---

## 18. Final Benchmark Results

| Metric | Result |
|---|---:|
| Marketing requests | 500 |
| Passed | 500 |
| Failed | 0 |
| Incomplete | 0 |
| Per-case evaluator checks | 14/14 |
| Global evaluator checks | 3/3 |
| Independent raw-DB verification | 500/500 |
| Total budget | $70,136.00 |
| Allocated budget | $63,468.15 |
| Unallocated budget | $6,667.85 |
| LLM calls in final execution | 0 |
| LLM tokens in final execution | 0 |

- **Zero Allocation Decisions:** Three requests legitimately allocate `$0` (`case_429` no qualifying candidate; `case_470` negative projected net value after snapshot reconciliation; `case_639` locked full-image conflicting storefront address).
- **Readiness Verdict:** **CONDITIONAL GO** (see [Known Limitations](#23-known-limitations) and [docs/final-results.md](docs/final-results.md)).

---

## 19. Installation Instructions

### Prerequisites
- Python **3.10+** (verified on **CPython 3.14.7**)
- Git

### 1. Clone and Set Up Virtual Environment

**Windows (PowerShell):**
```powershell
git clone https://github.com/mnp210/hackerrank-orchestre-2026.git
cd hackerrank-orchestre-2026
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux:**
```bash
git clone https://github.com/mnp210/hackerrank-orchestre-2026.git
cd hackerrank-orchestre-2026
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Populate Official Competition Dataset (Required for Full 500-Case Run)

Competition databases and third-party brand creatives are excluded from this repository ([dataset/README.md](dataset/README.md)). Copy `dataset/` from the official challenge repository before running full 500-request execution:

**Windows (PowerShell):**
```powershell
git clone https://github.com/interviewstreet/hackerrank-orchestrate-december26.git ..\upstream-orchestrate
Copy-Item -Recurse -Force ..\upstream-orchestrate\dataset\* .\dataset\
```

**macOS / Linux:**
```bash
git clone https://github.com/interviewstreet/hackerrank-orchestrate-december26.git ../upstream-orchestrate
cp -r ../upstream-orchestrate/dataset/* ./dataset/
```

---

## 20. Running the Project

Run from the repository root (requires `dataset/` populated):

```bash
# 1. Generate output.csv (500 cases) + traces/agent_trace.jsonl + run independent evaluation
python code/main.py

# 2. Run the standalone independent evaluator only
python code/evaluate.py

# 3. Run full end-to-end verification (agent + evaluator + 33 adversarial checks + 4 unit tests)
python code/final_verify.py

# 4. Regenerate evaluation/usage_report.md from measured runtime & asset sweeps
python code/usage_report.py
```

---

## 21. Running Tests

```bash
# Offline synthetic tests (works immediately WITHOUT downloading dataset/)
python tests/test_offline_unit.py

# Full-dataset suites (after populating dataset/ and generating output.csv)
python code/test_agent.py
python code/test_evaluator.py
python tests/independent_tests.py
python tests/remediation_regression_tests.py
python tests/independent_500_verifier.py
```

---

## 22. Output CSV Explanation

`output.csv` is written to the repository root in UTF-8 with LF line endings and one row per `case_id` (`500` data rows + header). See [examples/sample-input/](examples/sample-input/), [examples/sample-output/](examples/sample-output/), and [docs/data-dictionary.md](docs/data-dictionary.md) for the exact 8-column contract (`case_id`, `allocations_json`, `unallocated_budget_usd`, `decision_metrics_json`, `creative_recommendations_json`, `comparisons_json`, `evidence_refs_json`, `rationale`).

---

## 23. Known Limitations

1. **Two Semantic Video UI Checks Unverified (`case_268`, `case_627`):** Both requests depend on reading tiny ~5px UI dialog text (`setup dialog` vs. `Highlights section`) inside a `360x360` video. Local Windows WinRT OCR could not reliably read that modal text even at 4x Lanczos upscaling, and no vision LLM API credentials are configured. Both cases keep `visual_verification: "unverified"` rather than claiming unverified compliance.
2. **Windows WinRT OCR Platform Scope:** Image storefront/cover OCR gates (`case_638`, `case_639`, `case_241`, `case_579`) rely on native Windows `Windows.Media.Ocr.OcrEngine` via `powershell.exe`. On Linux/macOS, `ocr_image()` safely returns `status: "unavailable"`. Cross-platform pixel luminance checks (`case_78`, `case_588`) and copy checks (`case_452`) run everywhere via Pillow.
3. **Final Readiness Verdict:** Given the two unverified 360px video UI cases and Windows-only OCR verification, the audit issued **CONDITIONAL GO** rather than claiming unconditional perfection.

See [docs/limitations.md](docs/limitations.md) and [docs/debugging-and-remediation.md](docs/debugging-and-remediation.md).

---

## 24. Project Structure

```text
hackerrank-orchestre-2026/
├── README.md
├── LICENSE
├── .gitignore
├── requirements.txt
├── code/
│   ├── README.md
│   ├── agent.py                  # Deterministic allocation, snapshot/cohort dedup, AB & creative gates
│   ├── creative_inspector.py     # Pillow, ffmpeg/numpy video frames, WinRT OCR, foreground luminance
│   ├── da_evidence.py            # Read-only SQLite access layer across 8 databases & briefs
│   ├── evaluate.py               # Independent tri-state evaluator (14 per-case + 3 global checks)
│   ├── final_verify.py           # Master end-to-end verification script
│   ├── legacy_baseline.py        # Strict 17-check baseline audit helper
│   ├── llm.py                    # Optional multi-provider LLM client (0 calls in verified run)
│   ├── main.py                   # CLI entrypoint
│   ├── manual_review.py          # Generates evaluation/manual_review.md
│   ├── requirements.txt
│   ├── run_evaluation.py         # Wrapper delegating to evaluate.py
│   ├── test_agent.py             # 4 core agent unit tests
│   ├── test_evaluator.py         # 33 adversarial mutation checks + 20 clean-row checks
│   ├── usage_report.py           # Generates evaluation/usage_report.md
│   └── prompts/README.md
├── dataset/
│   └── README.md                 # Instructions to pull official upstream dataset
├── docs/                         # 15 deep-dive architecture, metric, testing, and glossary guides
├── evaluation/                   # Verified evaluation reports & metrics (500/0/0)
├── examples/                     # Synthetic CSV schema examples
├── tests/                        # Offline synthetic suite + portable full-dataset verifiers
└── assets/                       # Mermaid architecture, allocation, and ER diagram sources
```

---

## 25. Future Improvements

- Add optional open-source cross-platform OCR (e.g., local Tesseract / PaddleOCR) alongside WinRT OCR so Linux/macOS runs achieve full parity on storefront address and PDF edition gates.
- Add higher-resolution UI ROI detection or opt-in multimodal vision inspection for low-resolution screen-capture videos (`case_268`, `case_627`) with strict evidence logging.
- Integrate GitHub Actions CI running `tests/test_offline_unit.py` on Linux and Windows runners on every pull request.

---

## 26. Author and Acknowledgements

- **Author:** `mnp210` — Author-implemented solution code (`code/`), independent evaluator, verification suites (`tests/`), evaluation reports (`evaluation/`), and documentation (`docs/`, `README.md`).
- **Challenge Origin:** Built for the HackerRank Orchestrate December 2026 challenge (`interviewstreet/hackerrank-orchestrate-december26`). Competition schemas, synthetic datasets, and brand media remain the property of their respective owners and are excluded from this repository.
- **License:** [MIT License](LICENSE) (applies exclusively to author-created code, tests, examples, and documentation).
