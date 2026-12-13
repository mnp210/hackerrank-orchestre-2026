# Data Dictionary

## Input CSV (`dataset/marketing_requests.csv`)

| Field | Type | Description |
|---|---|---|
| `case_id` | string | Unique identifier for each scored marketing request (500 rows). |
| `campaign_id` | string | Client campaign identifier matching briefs and `ads`. |
| `question` | string | Natural-language brief containing constraints, pricing, booking rules, or audit parameters. |
| `as_of` | date (`YYYY-MM-DD`) | Strict cutoff date; no evidence published or effective after this date may be used. |
| `decision_deadline` | date (`YYYY-MM-DD`) | Deadline used in test feasibility evaluations. |
| `budget_usd` | float | Total remaining campaign budget available to allocate for this request. |
| `objective` | enum string | `cost_per_outcome`, `max_confirmed_outcomes`, or `net_value`. |
| `success_event` | string | Event name identifying qualifying outcomes in `outcome_reports`. |
| `outcome_value_usd` | float / empty | Fallback per-unit value when not specified in `question` or `ad_limits`. |
| `incentive_cost_usd` | float / empty | Per-outcome incentive cost deducted before computing `net_value`. |
| `secondary_metric` | string | Secondary metric name checked against `secondary_reports`. |
| `secondary_operator` | string | `<=` or `>=`. |
| `secondary_limit_pct` | float | Maximum or minimum allowed settled percentage rate for the secondary metric. |

## Output CSV (`output.csv`)

Exact header order (`OUTPUT_COLUMNS` in `code/agent.py`):

1. `case_id`
2. `allocations_json` — JSON array of `{"ad_variant_id", "scope": {"scope_id"}, "allocation_usd"}`.
3. `unallocated_budget_usd` — Numeric remainder rounded to 2 decimals (`budget_usd - sum(allocation_usd)`).
4. `decision_metrics_json` — JSON array of per-`(ad, scope)` objects with `spend_usd`, `qualifying_outcomes`, `primary` (`name`, `value`, `unit`, `status`), and `secondary` (`name`, `value`, `unit`, `status`, `operator`, `limit`, `meets_limit`).
5. `creative_recommendations_json` — JSON array of `{"ad_variant_id", "element", "proposed_change", "reference", "reason", "source_id"}` (plus `"visual_verification"` on visual-gate cases).
6. `comparisons_json` — JSON array of `"analyzed"` or `"proposed"` comparison objects.
7. `evidence_refs_json` — JSON array of `{"source_id", "detail"}` citations resolving to database IDs.
8. `rationale` — Grounded narrative explanation (`<= 900` characters).

Encoding contract: **UTF-8**, **LF (`\n`) line endings**, **compact single-line JSON** (`separators=(",", ":")`), JSON `null` for pending/unavailable numeric metrics, numeric `0` for confirmed zero.
