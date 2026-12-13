# Independent Evaluation & Testing Strategy

Verification is strictly independent from budget generation and combines four independent layers.

## 1. Independent Evaluator (`code/evaluate.py`)
`evaluate.py` imports **zero** functions or data structures from `code/agent.py`. It loads `dataset/*.sqlite` and `dataset/marketing_requests.csv` directly and uses **tri-state verdicts** (`pass`, `fail`, `incomplete`):
- **3 Global Checks:**
  1. `output_header`: Exact 8-column header order.
  2. `output_encoding`: Valid UTF-8, LF (`\n`) line endings (no CRLF), single-line JSON cells.
  3. `case_coverage`: Exact 500 unique `case_id` rows matching `marketing_requests.csv`.
- **14 Per-Case Checks:**
  1. `schema_and_json`
  2. `budget_reconciliation`
  3. `allocation_references`
  4. `scope_eligibility`
  5. `ad_limit_capacity` (per-pair & aggregate scope caps, cutoff-valid limits, zero fulfillment units)
  6. `primary_metric_consistency` (recomputing outcomes after snapshot deduplication & `ad_limits` `net_value` terms)
  7. `secondary_metric_consistency` (recomputing cohort-deduplicated numerator/denominator rates)
  8. `secondary_respected_in_plan` (blocking settled violations & cohort worst-case failures)
  9. `evidence_references_resolve` (validating every cited `source_id` exists in the raw tables)
  10. `creative_claims_supported` (rejecting placeholder ads, missing media paths, wrong campaigns, or unsupported `"strongest on-screen action"` claims)
  11. `comparison_validity` (pooled arm recomputation, ineligible delivery disclosures, duplicate arm bans, test cost & deadline feasibility math)
  12. `rationale_supported` (checking objective, secondary metric, funded ads, pending disclosures)
  13. `objective_and_sample_support` (minimum settled outcomes incl. custom floors, indivisible single-block enforcement, signed `net_value` terms)
  14. `no_unsupported_spending`

## 2. Adversarial Defect-Injection Suite (`code/test_evaluator.py`)
Runs **33 concrete adversarial mutations** against `output.csv` (tampered unallocated budget, ineligible scope move, cap violation, future-dated limit relaxation, stale higher provisional limit, zero fulfillment capacity, aggregate scope cap breach, snapshot double-counting, zero denominator disguised as `0%`, silent ineligible delivery drop, duplicate arms, missing test cost/deadline, unsupported creative text, cache collision, malformed JSON, indivisible multi-block/partial-block, etc.) plus a **20-row clean-sample check** (`0` false failures).

## 3. Unit, Regression, Raw-DB & Clean-Room Suites
- **`code/test_agent.py` (4 unit tests):** Default parsing, real case execution, missing-evidence refusal, and determinism.
- **`tests/test_offline_unit.py` (5 synthetic checks):** Runs completely offline without the competition dataset using temporary SQLite DBs and synthetic images.
- **`tests/independent_tests.py` (16 edge-case checks)** and **`tests/remediation_regression_tests.py` (7 regression groups):** Validate boundary inputs, cutoff leaks, all 20 test-pricing/deadline cases, 96 analyzed comparisons, 14 multi-delivery comparisons, 11 pending-secondary cases, 10 `net_value` cases, 10 indivisible blocks, and visual/OCR gates.
- **`tests/independent_500_verifier.py`:** Standalone zero-project-import SQLite verifier validating all 500 `output.csv` rows directly against disk databases.
- **Clean-Room Reproduction (`Windows`, `CPython 3.14.7`):** Fresh virtual environment installing only `requirements.txt` reproduced `output.csv` byte-for-byte (`SHA-256: f0d152f586b9f0840cd211ba77e9f035b81ba5ac3bf4ac0f5699d1469bdcf655`).
