# Output CSV Schema

`output.csv` uses **UTF-8**, **LF (`\n`) line endings**, **compact single-line JSON** (`separators=(",", ":")`) in every `_json` column, numeric `0` for measured zero, and JSON `null` for unknown/pending numbers.

## Columns (8 Exact Order)

1. `case_id` — Request ID from `marketing_requests.csv`.
2. `allocations_json` — JSON array of `{ "ad_variant_id": str, "scope": { "scope_id": str }, "allocation_usd": float }`. Sum of `allocation_usd` + `unallocated_budget_usd` must equal `budget_usd` within `$0.01`.
3. `unallocated_budget_usd` — Remaining unallocated budget in USD (`>= 0.0`).
4. `decision_metrics_json` — JSON array of per-`(ad, scope)` records containing `spend_usd`, `qualifying_outcomes`, `primary` (`name`, `value`, `unit`, `status`), and `secondary` (`name`, `value`, `unit`, `status`, `operator`, `limit`, `meets_limit`).
5. `creative_recommendations_json` — JSON array of creative suggestions (`ad_variant_id`, `element`, `proposed_change`, `reference`, `reason`, `source_id`, plus optional `visual_verification`).
6. `comparisons_json` — JSON array of `analyzed` A/B findings (`comparison_id`, `arms`, `varied`, `held_fixed`, `finding`) or `proposed` future tests (`comparison_id: null`, `decision_rule`, plus `estimated_cost_usd`, `available_for_test_usd`, `fits_budget`, and `fits_deadline` when evidence exists).
7. `evidence_refs_json` — JSON array of `{ "source_id": str, "detail": str }` citing valid IDs present in the databases/requests.
8. `rationale` — Concise grounded summary (`<= 900` characters) naming the objective, secondary metric, funded plan, uncertainty, and exclusions.
