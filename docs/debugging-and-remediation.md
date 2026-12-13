# Debugging & Iterative Remediation Log

The project progressed through verified engineering iterations from an initial baseline (`10/17 = 58.82%` strict score) to `479 pass / 0 fail / 21 incomplete`, then `490 / 0 / 10`, and finally **500 pass / 0 fail / 0 incomplete**:

## Stage 1 — Rebuilding the Broken Starter
Audit of the pre-fix submission revealed a 0-byte `main.py`, a `delivery_id == ad_id` join mismatch returning `pending` on all metrics, placeholder creative IDs (`ad_placeholder`), `$20` flat allocations violating `$0` caps on 37 cases, and an evaluator importing `agent.py`. Rebuilding the evidence pipeline, independent tri-state evaluator (`evaluate.py`), Pillow/ffmpeg inspection, and temporal cutoffs moved the score to **479 pass / 0 fail / 21 incomplete** (also eliminating 184 future/stale `ad_limits` rows and `_CACHE` segment collisions).

## Stage 2 — Remediating Experimentation, Secondary Safety & Creative Disclosures (`490 / 0 / 10`)
A targeted scoring audit uncovered four systemic gaps:
1. Omission of `estimated_cost_usd`, `available_for_test_usd`, `fits_budget`, and `fits_deadline` across 20 test-feasible requests.
2. Omission of per-arm secondary metrics, duplicate `arm_02` entries, and silent dropping of ineligible deliveries in `ab_tests` comparisons (`96` analyzed, `14` multi-delivery, `case_58` pending masked as `0`).
3. Funding unconfirmed secondary-metric candidates at half weight (`11` cases, notably `case_643` funding `ad_191` despite 3% worst-case > 2% ceiling) and omitting pending status in `rationale`.
4. Claiming `"strongest on-screen action"` for CTA-click-selected video segments (`24` cases).

Fixing these strictly brought all 11 secondary-metric cases into compliance (`case_643` blocks `ad_191`), yielding `490 pass / 0 fail / 10 incomplete`.

## Stage 3 — Raw-DB Deep Dive to Final Verified State (`500 / 0 / 0`)
Direct inspection of raw SQLite rows resolved the final defects:
1. **`ad_limits` Signed Finance Terms (10 `net_value` cases):** All 10 cases contained valid `"Contribution is $X.XX per qualifying order"` clauses inside cutoff-valid `ad_limits.reason` (alongside future next-cycle revisions filtered by `as_of`).
2. **`outcome_reports` Snapshot Replacement & Dashboard Leakage:** Deduped cumulative replacement/return reconciliations and excluded preliminary `"Operational dashboard export"` rows when signed rows existed (crucially correcting `case_470` from a false `+$131.50` sum to its true negative net value `-$232.47` / `-$286.47`, leaving `$135.00` unallocated).
3. **`secondary_reports` Cohort Revisions:** Deduplicated same-denominator updates per `(delivery_id, metric)`, fixing `case_161`, `case_209`, `case_380`, and `case_513`.
4. **Indivisible Block Bookings (10 cases) & Custom Sample Floors (40 cases):** Enforced single complete fixed-price block selection (`max_confirmed_outcomes`) and `"Require at least N confirmed outcomes"` thresholds.
5. **Local WinRT OCR & Pixel Luminance Gates (`case_638`, `case_639`, `case_241`, `case_579`, `case_78`, `case_588`, `case_452`):** Applied verifiable local OCR and pixel contrast gates while keeping 360px unreadable UI dialogs (`case_268`, `case_627`) transparently marked `visual_verification: "unverified"`.
