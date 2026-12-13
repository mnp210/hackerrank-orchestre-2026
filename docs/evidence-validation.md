# Evidence Validation & Temporal Cutoff Rules

To guarantee zero future-data leakage and eliminate snapshot double-counting, both `code/agent.py` and independently `code/evaluate.py` apply identical cutoff semantics across all tables relative to each request's `as_of` date.

## Date Fields Enforced

| Table | Field | Enforcement Rule |
|---|---|---|
| `delivery_report` | `delivery_date` | Only deliveries with `delivery_date <= as_of` enter candidate aggregation. |
| `outcome_reports` | `reported_on` | Reports with `reported_on > as_of` are excluded as future data. |
| `outcome_reports` | `settles_on` | Reports with `settles_on > as_of` or `count IS NULL` are marked `pending`, never added to `qual_settled`. |
| `secondary_reports` | `reported_on` | Reports with `reported_on > as_of` are excluded. |
| `secondary_reports` | `settles_on` | Reports with `settles_on > as_of` or `numerator IS NULL` mark `pending = True` rather than contributing to numerator/denominator or masquerading as `0%`. |
| `ad_limits` | `reported_on`, `effective_on` | Limits where `reported_on > as_of` or `effective_on > as_of` are excluded. Among remaining valid limits for `(scope_id, ad_id)`, the latest clearance by `(effective_on, reported_on, limit_id)` supersedes older provisional quotes. |
| `ab_tests` | `reported_on` | Completed comparisons with `reported_on > as_of` are excluded. |
| `video_segment_metrics` | `reported_on` | Segment rows with `reported_on > as_of` are excluded. |

## Snapshot Replacement & Cohort Deduplication

Real-world campaign telemetry frequently issues updated reconciliations on the same delivery cohort:

1. **Outcome Snapshot Reconciliation (`_filter_delivery_outcomes`):**
   - If any settled outcome row for `(delivery_id, event)` contains `"Signed"`, preliminary `"Operational dashboard export"` rows are excluded.
   - If any settled row states `"replacing the cumulative snapshot"` or `"originally credited orders were returned and removed"`, only the single latest settled replacing row by `(reported_on, report_id)` is kept for that `(delivery_id, event)`.
   - Additive `"Final attributed outcome for the randomized placement pilot..."` rows are preserved and summed across deliveries.
2. **Secondary Cohort Deduplication (`_secondary_agg`):**
   - Settled `secondary_reports` rows for the same `(delivery_id, metric)` sharing an identical positive `denominator` represent updated adjudications of the same cohort; only the latest row by `(reported_on, report_id)` is retained so numerators are never double-counted while preserving additive summation across *distinct* deliveries.
