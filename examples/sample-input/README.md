# Sample Input Format

`marketing_requests_example.csv` illustrates the exact 13-column CSV schema expected by `code/main.py` using synthetic placeholder values (the actual 500 competition requests are excluded per dataset redistribution rules).

| Column | Example | Purpose |
|---|---|---|
| `case_id` | `case_demo_01` | Request identifier joining to `case_scopes` |
| `campaign_id` | `campaign_demo` | Links to campaign brief markdown & `ads` |
| `question` | `Allocate remaining...` | Client constraints, booking rules, test prices, cohort audits |
| `as_of` | `2026-08-15` | Strict temporal cutoff date (`YYYY-MM-DD`) |
| `decision_deadline` | `2026-08-20` | Target campaign decision / readout deadline |
| `budget_usd` | `100.0` | Maximum spend available in USD |
| `objective` | `cost_per_outcome` | One of `cost_per_outcome`, `max_confirmed_outcomes`, `net_value` |
| `success_event` | `confirmed_order` | Outcome event name in `outcome_reports` |
| `outcome_value_usd` | *(optional)* | Fallback signed per-outcome contribution in USD |
| `incentive_cost_usd` | *(optional)* | Per-outcome incentive deducted in `net_value` calculations |
| `secondary_metric` | `return_rate` | Metric name in `secondary_reports` |
| `secondary_operator` | `<=` | Limit comparator (`<=` or `>=`) |
| `secondary_limit_pct` | `8.0` | Percentage limit enforced on settled secondary rate |
