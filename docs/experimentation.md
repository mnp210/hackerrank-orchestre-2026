# Experimentation & A/B Comparison Engine

`build_comparisons()` in `code/agent.py` handles both historical experiment analysis (across all **96** requests with `ab_tests` records) and future test proposals with cost/deadline feasibility checks.

## 1. Analyzed A/B Comparisons

When `ab_tests.sqlite` has at least two arms with `reported_on <= as_of` for the request's scope deliveries:

1. **All-Scope Lookup & Unique Arm Grouping:** Queries `get_all_scopes(case_id)` and groups records by unique `arm_id` so multi-delivery arms (`arm_01`, `arm_02`) are never duplicated as repeated entries.
2. **Eligible vs. Ineligible Delivery Segregation:** Separates deliveries in `eligible == 1` scopes from `eligible == 0` scopes. If an arm mixes eligible and ineligible deliveries (`case_52`, `case_219`, `case_541`, `case_596`), only eligible deliveries enter pooled arm rates while the excluded `eligible=0` scope IDs, outcome counts, and spend are explicitly disclosed in `finding` and `evidence_refs_json`.
3. **Pooled Arm Primary & Secondary Metrics:** Applies `_filter_delivery_outcomes()` and `_secondary_agg()` across each arm's deliveries:
   - Reports qualifying outcomes, CPO, spend, and explicit `"primary outcomes pending at cutoff"` (`case_58` `arm_02`) rather than false `0` when unsettled.
   - Reports exact secondary numerator, denominator, percentage, and `meets` vs. `FAILS` against `secondary_limit_pct` (e.g., `case_161` `arm_02`: `57/545 = 10.46%` `FAILS <= 10% limit`).
4. **Confound Attribution Guard:** Only attributes lift to `changed_element` when the record holds non-target dimensions fixed.

## 2. Proposed Future A/B Tests & Feasibility (`_extract_test_feasibility`)

When no completed comparison is available at `as_of`, the agent proposes a two-arm test (`["current creative", "revised opening"]`) with an explicit decision rule requiring improvements in `objective` without violating `secondary_limit_pct` after both arms settle.

When the request or cutoff-valid `ad_limits` supply explicit cost or timing evidence (observed across **20** requests: 14 question-priced + 6 slot-priced/timed):
- **`estimated_cost_usd`:** Computed from explicit media-per-arm cost (`2 * arm_cost + setup_fee`), floor sample size * per-outcome charge, or per-arm test slot fee (`2 * per_arm + setup_fee`).
- **`available_for_test_usd`:** Uses `unallocated_budget_usd` (remaining budget after recommended rollout spend, e.g., when a request specifies rollout before testing).
- **`fits_budget`:** `available_for_test_usd >= estimated_cost_usd`.
- **`fits_deadline`:** Emitted only when daily assignment capacity, required sample size, review days, and result deadline are all present (`start_date + ceil(needed / daily_limit) + review_days <= deadline_dt`). Unknown fees or dates are never invented.
