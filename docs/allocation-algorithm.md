# Allocation Algorithm

## Decision Pipeline Flowchart

```mermaid
flowchart TD
    S[Candidate Ad + Scope] --> E1{Scope eligible == 1\nand delivered <= as_of?}
    E1 -- No --> X1[Exclude candidate]
    E1 -- Yes --> E2{Cap > 0 and\nremaining_capacity != 0?}
    E2 -- No --> X2[Block capacity == 0]
    E2 -- Yes --> E3{Creative / OCR / pixel\ngate passes?}
    E3 -- No --> X3[Block non-compliant asset]
    E3 -- Yes --> E4{Secondary rate\nconfirmed & meets limit?}
    E4 -- No --> X4[Reject pending / violated secondary]
    E4 -- Yes --> E5{Settled outcomes >= min_sample\nand objective valid?}
    E5 -- No --> X5[Exclude insufficient evidence]
    E5 -- Yes --> F[Fundable Candidate Queue]
    F --> M{Objective / Rule Mode}
    M -- full-budget net_value --> FB[Select single max positive net-value booking]
    M -- indivisible block --> IB[Select single max projected complete block]
    M -- standard --> WF[Proportional water-fill under pair + scope caps]
```

## Constraint & Allocation Modes (`code/agent.py`)

### 1. Candidate Gate (`_candidate_decision` & `_check_creative_gate`)
Every `(ad_id, scope_id)` pair with an eligible scope (`eligible == 1`) and at least one delivery by `as_of` must pass:
- **Positive Cap & Non-Zero Capacity:** `_capacity()` sets `cap = min(ad_limit.max_spend_usd, case_scopes.max_spend_usd)` (defaulting to `budget` if uncapped). Crucially, `ad_limits.remaining_capacity` is measured in **fulfillment units**, not dollars: a positive unit count does *not* cap dollar spend, whereas `remaining_capacity <= 0` hard-blocks the candidate (`cap = 0.0`).
- **Creative / Visual Gate:** Checks OCR store address/crop constraints, PDF cover edition labels, copy/city requirements, and foreground pixel luminance SKU constraints when active handoff or request rules require them.
- **Strict Secondary Confirmation:** Candidates whose secondary metric is `pending`, `unavailable`, or violates `secondary_limit_pct` receive zero budget (`fund = False`). Fixed-cohort worst-case unresolved audits (`_parse_worst_case_audit`, e.g., `case_642`, `case_643`) explicitly flag whether worst-case outcomes exceed the limit.
- **Settled Sample Floor (`_min_sample_for`):** Defaults to `MIN_SAMPLE = 8` settled outcomes, increasing automatically when the question states `"Require at least N confirmed outcomes"`.
- **Efficiency Weight:**
  - `cost_per_outcome` / `max_confirmed_outcomes`: $\text{weight} = \frac{\text{qual\_settled}}{\text{spend\_hist}}$
  - `net_value`: $\text{weight} = \frac{\text{unit\_value} - \text{incentive}}{\text{cpo}} - 1.0$, requiring positive net contribution per dollar and signed contribution terms.

### 2. Full-Budget Alternative Mode (`net_value`)
When `objective == "net_value"` and `"full-budget alternative"` (or `"at most one ... unallocated"`) appears in `question`, at most **one** fundable candidate receives the booking:
$$\text{projected\_outcomes} = \left\lfloor \text{budget} \times \frac{\text{qual\_settled}}{\text{spend\_hist}} \right\rfloor$$
$$\text{projected\_net} = \text{projected\_outcomes} \times (\text{unit\_value} - \text{incentive}) - \text{budget}$$
Only the highest strictly positive (`net > 0`) candidate is funded; otherwise `$0` is allocated (as verified in `case_470`).

### 3. Indivisible Block Mode (`max_confirmed_outcomes`)
When `objective == "max_confirmed_outcomes"` and `"book at most one complete block"` or `"no partial blocks"` appears, the engine evaluates each fundable block whose exact signed block price (`cand["cap"]`) satisfies $0 < \text{cap} \le \text{budget}$ and chooses at most one complete block maximizing $\lfloor \text{cap} \times \frac{\text{qual\_settled}}{\text{spend\_hist}} \rfloor$.

### 4. Standard Proportional Water-Filling (`_water_fill`)
Iteratively allocates remaining budget proportionally to candidate weights while clamping each step by:
- Per-`(ad, scope)` headroom (`c["cap"] - alloc[key]`), and
- Aggregate per-scope headroom (`case_scopes.max_spend_usd - scope_used[sid]`).

### 5. Cent Reconciliation (`_finalize_allocations`)
Rounds amounts to cents, drops sub-`$1.00` dust entries, clamps any rounding overrun above `budget`, and computes `unallocated_budget_usd = round(budget - sum(allocations), 2)` so reconciliation holds to the exact cent.
