# Orchestrate December 2026 — evidence-driven budget allocation

Reads the 500 marketing requests, gathers only evidence that existed at each
request's `as_of` cutoff, allocates budget where the evidence supports it, and
writes `output.csv` at the repository root. An **independent** evaluator then
recomputes every reported number from the raw tables and produces
`evaluation/evaluation.md` with one verdict per case.

## Setup

```bash
python -m pip install -r code/requirements.txt
```

Python 3.10+ is required (verified on CPython 3.14). The engine and evaluator use
only the standard library; Pillow, numpy and imageio-ffmpeg are used to inspect
the supplied images and videos. `imageio-ffmpeg` bundles an ffmpeg binary, so no
system ffmpeg is needed.

Keep the repository layout intact: `code/` sits beside `dataset/` and `output.csv`
is written to the repository root.

## Reproduce `output.csv`

From the repository root:

```bash
python code/main.py
```

That single command:

1. runs the agent over `dataset/marketing_requests.csv` and writes `output.csv`;
2. writes one auditable trace record per request to `traces/agent_trace.jsonl`;
3. runs the independent evaluator and regenerates `evaluation/evaluation.md` and
   `evaluation/eval_summary.json`;
4. prints the pass / fail / incomplete counts and the LLM usage counters.

Options: `--input`, `--output`, `--report-dir`, `--skip-agent`, `--skip-eval`.

## Verify the whole submission

```bash
python code/final_verify.py          # agent + evaluator + adversarial tests + unit tests
python code/usage_report.py          # regenerates evaluation/usage_report.md from a real run
```

`final_verify.py` exits non-zero on any hard failure. To also reproduce the
historical 17-check baseline (10/17 = 58.82%) against the pre-fix CSV:

```bash
$env:ORCH_LEGACY_OUTPUT="C:\path\to\pre-fix-output.csv"   # PowerShell
python code/legacy_baseline.py --output "$env:ORCH_LEGACY_OUTPUT"
```

The pre-fix agent is not in version control, so the baseline needs the preserved
pre-fix CSV; `legacy_baseline.py` reconstructs the strict 17 checks and reports
which seven the old output failed.

## How the decision is made

For each request:

1. **Scope and delivery evidence** — eligible scopes only; deliveries, outcomes,
   secondary rates, A/B tests and video segments are filtered to
   `reported_on <= as_of`, and unsettled rows (`settles_on > as_of` or missing
   counts) never count as confirmed.
2. **Primary objective** — `cost_per_outcome`, `max_confirmed_outcomes` or
   `net_value`. A candidate needs at least **8 settled outcomes** to be fundable.
   Net value additionally requires signed per-outcome contribution terms in the
   request; without them the budget is deliberately left unallocated.
3. **Secondary limit** — a settled violation is a hard exclusion. Pending or
   unavailable secondary evidence is treated as risk (half weight, flagged in the
   rationale), never as a guaranteed pass.
4. **Capacity** — dollar caps come from `ad_limits.max_spend_usd` and
   `case_scopes.max_spend_usd` (the latter applies to all ads in a scope
   together). `ad_limits.remaining_capacity` is fulfillment units, not dollars: it
   only blocks spend when it is zero.
5. **Allocation** — proportional water-filling across fundable candidates under
   both per-pair and per-scope caps, so the sum can never exceed either cap.
6. **Creative** — the funded ad's real asset is opened. Images are decoded and
   measured with Pillow; videos are decoded with ffmpeg at the timestamps of real
   `video_segment_metrics` rows and compared frame to frame. When no asset exists
   the recommendation stays on copy/CTA and says no visual asset was inspected.
7. **Comparisons** — completed A/B comparisons available by the cutoff are
   analysed; otherwise a test is proposed with a decision rule and checked against
   the request's cost and timing.
8. **Rationale** — names the objective, secondary metric, funded pairs, the
   evidence behind the pick, and every exclusion. Numbers are computed before any
   optional LLM re-wording.

## LLM usage

`llm.py` supports OpenAI, Anthropic, Google and OpenAI-compatible endpoints via
environment variables (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`,
`GOOGLE_API_KEY`/`GEMINI_API_KEY`, or `ORCHESTRATE_LLM_API_KEY` +
`ORCHESTRATE_LLM_BASE_URL`/`ORCHESTRATE_LLM_MODEL`). `ORCHESTRATE_VISION_MODEL`
enables image captions.

**The scored run used no credentials and made 0 LLM calls / 0 tokens.** The
engine never lets a model compute, choose or override a number; a configured
model may only re-word a rationale that was already computed, and the call and
token counters in `run_summary.json` / `evaluation/usage_report.md` are the
client's own accounting.

## Files

| file | role |
| --- | --- |
| `main.py` | one-command entry point (agent + evaluator) |
| `agent.py` | evidence gathering, allocation, creative, comparisons, rationale |
| `da_evidence.py` | SQLite read-only data-access layer (supplied, unchanged) |
| `llm.py` | optional multi-provider LLM client with truthful accounting |
| `creative_inspector.py` | real image/video inspection (Pillow, ffmpeg, numpy) |
| `evaluate.py` | independent evaluator; recomputes from raw tables, never imports the agent |
| `legacy_baseline.py` | strict 17-check reconstruction that reproduces 10/17 = 58.82% |
| `test_evaluator.py` | adversarial mutations that must be caught |
| `test_agent.py` | parsing, reconciliation, honest-refusal, determinism tests |
| `manual_review.py` | generates `evaluation/manual_review.md` (20 failed + 20 passed cases) |
| `usage_report.py` | generates `evaluation/usage_report.md` from a real run |
| `final_verify.py` | end-to-end verification dashboard |

The scored per-request traces are written to `traces/agent_trace.jsonl` (one
record per case: scopes considered, candidates with settled/pending outcome ids,
caps, decisions and reasons, allocations, creative inspection status, comparison
status).

## Results of the recorded run

- **500 pass / 0 fail / 0 incomplete** across 500 cases; all 3 global checks pass.
- 0 independent numeric constraint violations (budget reconciliation, eligibility,
  dollar caps, primary/secondary consistency, evidence resolution, comparison
  validity).
- All 10 `net_value` requests extract valid signed contribution terms from cutoff-valid `ad_limits`
  (negative-net `case_470` leaves `$135` unallocated); strict confirmation gating prevents funding unconfirmed secondary candidates.
- 56 creative assets inspected: images via Pillow, videos via ffmpeg frames at
  real segment timestamps.
- 0 LLM calls, 0 tokens, $0.00.

## Known limitations

- No external market/context data is used; decisions rest only on the supplied
  datasets and briefs.
- Historical settled rates are treated as evidence of relative efficiency, not as
  a guarantee of future outcomes; uncertainty is stated in every rationale.
- Video inspection is quantitative (frame stats and scene changes), not semantic;
  with no vision model configured it cannot name on-screen objects.
- `dataset/case_scopes.sqlite` shows as modified in `git status`; this predates
  the implementation work and the dataset was not written to by this solution.
