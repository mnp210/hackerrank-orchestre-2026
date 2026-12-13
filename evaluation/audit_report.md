# Audit report — December 2026 Orchestrate

This report records what the original submission actually did, what was rebuilt,
and how the final numbers were verified. It is written from executed checks, not
from the earlier summary files that shipped with the starter repo (those files
claimed a 100% pass rate while the agent was returning `pending` for every
metric).

## PHASE A — audit of the original solution

The original `code/` was reproduced from the checkout and run against the
supplied inputs. Findings:

| claim in the original report | verified reality |
| --- | --- |
| "100% pass rate across all 17 checks" | The shipped `evaluate.py` imported `process_request` from the agent, so it judged the agent with its own code. It had already been loosened: seven checks treated `pending` / `unavailable` as passes. |
| "evidence-driven, 0 LLM calls" | True: 0 LLM calls. But there was no retrieval of creative evidence at all. |
| "creative recommendations" | Every one of the 500 rows emitted `ad_variant_id: "ad_placeholder"` with `reference: null`. |
| "primary metric computed from performance records" | The CPO join compared `outcome.delivery_id == ad_id` (delivery ids never equal ad ids), so it matched 0 of 4 delivery/ad pairs. All 1,107 decision metrics were `pending`. |
| "budget allocation" | Every funded placement received exactly `$20`; 31.6% of the aggregate budget was allocated and no case left budget unallocated. |
| "ad limits respected" | 37 cases allocated to placements whose effective dollar cap was `0`. |
| tooling | `code/main.py` was 0 bytes and `code/run_evaluation.py` had a syntax error (`def print_per_check breakdown):`). |

A faithful reconstruction of the strict 17 checks (`code/legacy_baseline.py`)
reproduces the historical **10/17 = 58.82%** on the preserved pre-fix CSV. The
seven checks that fail on all 500 rows are: `performance_records`,
`recommendations_evidence`, `metrics_and_time_periods`,
`primary_objective_respected`, `secondary_metric_cap`,
`no_missing_required_fields`, and `missing_data`. The other ten pass on all 500
rows (schema, JSON validity, budget arithmetic, brief retrieval, and the three
robustness checks).

Conclusion: the original evaluator was not independent, and the 58.82% score is
the honest score of the pre-fix output under the strict checks — not a defect in
the dataset.

## PHASE B — LLM integration

`code/llm.py` implements a configurable client for OpenAI, Anthropic, Google and
OpenAI-compatible endpoints, with optional vision captions. It counts calls,
input/output tokens and estimated cost itself.

The scored run had **no credentials configured**, so it made **0 calls, 0 tokens,
$0.00**. That number is reported as zero rather than fabricated. When a model *is*
configured, it may only re-word a rationale whose numbers were already computed;
it cannot choose, change or override an allocation, a metric value or a limit.
The evaluator never relies on the model: remove the client and every number is
unchanged.

## PHASE C — creative inspection

`code/creative_inspector.py` opens the real asset at `ads.media_path`:

- **Images** are decoded with Pillow and measured: dimensions, aspect ratio,
  brightness, contrast, sharpness, dominant colours.
- **Videos** are decoded with the bundled `imageio-ffmpeg` binary at the real
  `video_segment_metrics` timestamps, then compared frame-to-frame with numpy for
  scene changes. Each record lists the timestamps analysed.
- Records carry the asset path, status, observations, timestamps, linked segment
  metrics, limitations and inspection method.

During the scored run **56 unique assets** behind funded placements were opened
(32 images, 24 videos, 72 video frames). A coverage sweep of every media path
referenced by any ad opened **80/80** files (52 images, 28 videos, 84 frames).
When an ad has no media file, the recommendation falls back to the supplied copy
and CTA and states that no visual asset was inspected — it never claims an
inspection that did not happen.

## PHASE D — evaluation

`code/evaluate.py` is independent: it imports nothing from the agent and
recomputes every value from the raw SQLite tables at the request's `as_of` cutoff.
It uses tri-state results (`pass` / `fail` / `incomplete`), so missing evidence is
never silently counted as a pass.

Fourteen per-case checks: schema/JSON, budget reconciliation, allocation
references, scope eligibility, ad/scope dollar caps, primary consistency,
secondary consistency, secondary respected in the plan, evidence resolution,
creative support, comparison validity, rationale support, objective/sample
support, and no unsupported spending. Three global checks: header, encoding
(UTF-8 + LF + single-line JSON), and case coverage.

Running the first independent version exposed three real defects in the rebuilt
agent, which were fixed and re-verified:

1. Outcome and secondary rows with `reported_on > as_of` were counted (future
   leakage). Now excluded everywhere, including A/B tests and video segments.
2. The per-scope `max_spend_usd` cap was applied per ad instead of to the sum of
   ads in that scope. Now enforced across the scope in the water-fill.
3. `ad_limits.remaining_capacity` was treated as a dollar cap. It is fulfillment
   units (the worked sample funds $55 where capacity is 12); it now only blocks
   spend when it is zero.

Adversarial tests (`code/test_evaluator.py`) inject **33 concrete checks** (including
budget tampering, ineligible scopes, future-dated/stale/conflicting ad limits, zero
fulfillment capacity, aggregate scope caps, duplicate allocations, inflated
primary/secondary values, zero denominators, pending/violated secondary rates,
snapshot double-counting, indivisible block violations, fabricated evidence ids,
placeholder creatives, missing media, fake comparisons, unsupported creative claims,
unsupported rationales, net-value spend without signed terms, and a CRLF output
file). Twenty clean rows produce zero false failures.

Manual review (`evaluation/manual_review.md`) covers 20 failed legacy cases (raw
fields showing why each fails) and 20 passed new cases (reported vs recomputed
primary and secondary values all match, with the creative inspection status).

Final verdicts: **500 pass / 0 fail / 0 incomplete**; 0 hard numeric constraint
failures. All 10 `net_value` cases now extract valid signed contribution terms
from cutoff-valid `ad_limits.reason` rows (leaving negative-net `case_470`
honestly unallocated), and strict confirmation gating prevents funding any
candidate with unconfirmed or violating secondary metrics.

## PHASE E — allocation logic

A candidate is fundable only when:

- its deliveries exist by the cutoff and the scope is eligible;
- it has at least **8 settled** qualifying outcomes (or higher when the request specifies `"Require at least N confirmed outcomes"`; pending counts do not count);
- its settled secondary rate meets the limit (pending/unavailable secondary metrics are never treated as passing or zero);
- creative placement rules checked against available evidence (local WinRT OCR for storefront addresses and guide edition labels, non-white foreground luminance for SKU presentation) are satisfied;
- for `net_value`, signed per-outcome contribution terms exist in the request or cutoff-valid `ad_limits`.

Budget is distributed by proportional water-filling under both the per-pair cap
(`ad_limits.max_spend_usd`) and the per-scope aggregate cap
(`case_scopes.max_spend_usd`), with single full-budget alternative selection for
applicable `net_value` requests and single complete-block selection for
indivisible-block `max_confirmed_outcomes` requests. Dollars are never invented to
fill a budget.

## PHASE F — final verification

`python code/final_verify.py` runs the agent, the evaluator, the adversarial
suite and the agent tests, and optionally the legacy baseline. Latest result:

- 500 requests processed in ~33 s; `output.csv` 500 rows, 8 columns, UTF-8, LF.
- **500 pass / 0 fail / 0 incomplete**; 3/3 global checks pass.
- 0 failures on every numeric constraint (budget, eligibility, caps, primary,
  secondary, evidence, comparisons).
- 56 assets inspected during the run; 80/80 coverage sweep.
- LLM calls 0, tokens 0, cost $0.00.
- Scored traces: `traces/agent_trace.jsonl`, one record per case with scopes,
  candidates, settled/pending outcome ids, caps, decisions, allocations,
  creative inspection status and comparison status.

### Files changed

Rebuilt or added under `code/`: `agent.py`, `evaluate.py`, `creative_inspector.py`,
`llm.py`, `main.py`, `run_evaluation.py`, `final_verify.py`, `legacy_baseline.py`,
`test_evaluator.py`, `test_agent.py`, `manual_review.py`, `usage_report.py`,
`README.md`, `requirements.txt`. Removed stale artifacts: `run_test.py`,
`evidence_log.jsonl`, `traces_summary.json`, `evaluation.md`, `usage_report.md`
inside `code/` (superseded by `evaluation/`).

Generated reports: `evaluation/evaluation.md`, `evaluation/eval_summary.json`,
`evaluation/usage_report.md`, `evaluation/manual_review.md`,
`evaluation/audit_report.md`. Generated data: `output.csv`,
`traces/agent_trace.jsonl`.

`code/da_evidence.py` and `dataset/` were not modified by this work.

### Remaining limitations

- No external market or seasonality data is used; all decisions rest on the
  supplied tables and briefs.
- Historical settled rates are evidence of relative efficiency, not a guarantee;
  uncertainty is stated in each rationale.
- Video inspection is quantitative (frame statistics and scene changes). Without
  a configured vision model it cannot name on-screen objects.
- The pre-fix agent is not in version control, so the 58.82% reproduction needs
  the preserved pre-fix CSV (`ORCH_LEGACY_OUTPUT`).
- `dataset/case_scopes.sqlite` appears modified in `git status` from before this
  work; the solution only ever opens the dataset read-only.
