# Marketing Metrics & Calculations

This document explains both how standard marketing analytics concepts relate to the dataset schema and the exact formulas computed in `code/agent.py` and verified by `code/evaluate.py`.

## Dataset Analytics Concepts vs. Engine Calculations

The `delivery_report` and downstream tables contain funnel counts (`impressions`, `clicks`, `spend_usd`, qualifying outcomes `count`, secondary `numerator`/`denominator`):

- **CTR (Click-Through Rate):** $\text{clicks} / \text{impressions}$ (present on delivery records; useful context, never conflated with downstream conversion outcomes).
- **CPC (Cost Per Click):** $\text{spend\_usd} / \text{clicks}$.
- **Conversion Rate:** $\text{qualifying\_outcomes} / \text{clicks}$ (or outcomes per impression).
- **CPA / CPO (Cost Per Outcome / Acquisition):** $\text{spend\_usd} / \text{qual\_settled}$. This is the exact primary metric for `cost_per_outcome` requests.
- **ROAS (Return on Ad Spend):** $\text{revenue} / \text{spend\_usd}$. While ROAS frames overall efficiency, `net_value` requests in this challenge explicitly optimize dollar profit after per-order incentive and media spend (see below).

## Exact Implemented Formulas

### 1. Primary Objectives (`_primary_block`)
For a candidate `(ad_id, scope_id)` with historical spend $S = \sum \text{spend\_usd}$ and settled outcomes $Q = \sum \text{qual\_settled}$:
- **`cost_per_outcome` (`USD`):**
  $$\text{CPO} = \text{round}\left(\frac{S}{Q}, 2\right) \quad \text{if } Q > 0$$
- **`max_confirmed_outcomes` (`count`):**
  $$V = Q \quad \text{if } Q > 0$$
- **`net_value` (`USD`):** Requires signed per-unit contribution value $u$ (resolved from explicit per-ad/uniform terms in `question`, cutoff-valid `ad_limitsFinance` `"Contribution is $u per qualifying order"`, or `outcome_value_usd`) and request incentive $c$:
  $$\text{Net Value} = \text{round}\big((u - c) \times Q - S, 2\big)$$
If $Q = 0$: status is `"pending"` when unsettled outcome rows exist (`qual_pending > 0` or `has_pending_outcomes`), otherwise `"unavailable"`, and JSON value is `null` (never numeric `0`).

### 2. Secondary Metrics (`_secondary_agg`)
Across deduplicated settled cohort rows with valid denominators $d_i > 0$:
$$\text{Rate (\%)} = \text{round}\left(100.0 \times \frac{\sum n_i}{\sum d_i}, 2\right)$$
- Numerators and denominators are **always pooled before division**, never averaged as row percentages (e.g., `10/100` + `0/10` evaluates to `10/110 = 9.09%`, not `(10%+0%)/2 = 5.0%`).
- If $\sum d_i = 0$ and pending rows exist (`numerator IS NULL` or `settles_on > as_of`), `value` is `null` and `status` is `"pending"`.
- If denominator $\le 0$ or no settled rows exist, `status` is `"unavailable"` and `value` is `null`.
- Confirmed compliance checks `value <= limit` (when `operator == "<="`) or `value >= limit` (when `operator == ">="`).
