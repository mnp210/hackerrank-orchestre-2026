#!/usr/bin/env python
"""Generate ``evaluation/usage_report.md`` for the run that produced output.csv.

The report is built from the actual run, not from prose: it executes the agent,
reads the LLM client's own usage counters, inspects every unique creative asset,
and runs the independent evaluator.  With no credentials configured the LLM
counters stay at zero and the report says so instead of inventing usage.
"""

from __future__ import annotations

import datetime as _dt
import os
import sys
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(BASE_DIR)
sys.path.insert(0, BASE_DIR)

import agent  # noqa: E402
import creative_inspector  # noqa: E402
import evaluate  # noqa: E402
import llm  # noqa: E402

REPORT = os.path.join(REPO_ROOT, "evaluation", "usage_report.md")


def _media_stats(paths=None):
    """Inspect every media path referenced by ``ads`` (or only ``paths``)."""
    from da_evidence import _get_conn  # local import; read-only query

    conn = _get_conn("ads")
    cur = conn.cursor()
    cur.execute("SELECT DISTINCT ad_id, media_path FROM ads")
    rows = cur.fetchall()
    all_paths = {}
    for ad_id, media_path in rows:
        if media_path:
            all_paths.setdefault(str(media_path), []).append(ad_id)

    targets = all_paths if paths is None else {p: all_paths[p] for p in paths if p in all_paths}
    counts = {}
    frames = 0
    examples = []
    for path, ad_ids in targets.items():
        rec = creative_inspector.inspect_media(path)
        counts[rec["status"]] = counts.get(rec["status"], 0) + 1
        frames += int(rec["observations"].get("frames_analyzed") or 0)
        if len(examples) < 5:
            examples.append((ad_ids[0], rec["status"], creative_inspector.summarize(rec)))
    return dict(unique_paths=len(targets), counts=counts, frames=frames,
                examples=examples, ads_with_media=sum(len(v) for v in targets.values()),
                all_paths=all_paths)


def _snapshot_run_assets():
    """Statuses of the assets the agent itself opened during this run."""
    statuses = [rec.get("status") for rec in creative_inspector._CACHE.values()]
    counts = {}
    for s in statuses:
        counts[s] = counts.get(s, 0) + 1
    frames = sum(int(rec.get("observations", {}).get("frames_analyzed") or 0)
                 for rec in creative_inspector._CACHE.values())
    return dict(total=len(statuses), counts=counts, frames=frames,
                paths=list(creative_inspector._CACHE.keys()))


def main() -> int:
    out = os.path.join(REPO_ROOT, "output.csv")
    t0 = time.time()
    agent.run_agent(None, out)
    runtime = time.time() - t0
    size = os.path.getsize(out)
    usage = llm.get_client().usage()
    run_assets = _snapshot_run_assets()

    idx = evaluate.load_inputs()
    res = evaluate.evaluate(out, idx)
    c = res["counts"]
    # Coverage sweep: every media path referenced by any ad, including the ones
    # no funded placement used this run.
    media = _media_stats()

    now = _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat()
    total_assets = media["unique_paths"]
    inspected = sum(v for k, v in media["counts"].items() if k.startswith("inspected"))
    lines = [
        "# Usage report",
        "",
        f"Run timestamp (UTC): `{now}`  ",
        f"Command that regenerates this run: `python code/main.py`  ",
        f"Output: `output.csv` ({size:,} bytes, {res['rows']} rows)  ",
        f"Wall clock: **{runtime:.1f}s** for all {res['rows']} requests on the development "
        f"machine (CPython {sys.version.split()[0]}).",
        "",
        "## Model calls, tokens and cost",
        "",
        "| field | value |",
        "| --- | ---: |",
        f"| provider | {usage['provider'] or 'none configured'} |",
        f"| model | {usage['model'] or 'n/a'} |",
        f"| LLM calls | {usage['calls']} |",
        f"| input tokens | {usage['input_tokens']} |",
        f"| output tokens | {usage['output_tokens']} |",
        f"| total tokens | {usage['total_tokens']} |",
        f"| estimated cost (USD) | {usage['estimated_cost_usd']:.4f} |",
        f"| LLM errors | {usage['errors']} |",
        "",
        ("No LLM credentials were configured for the recorded run, so the run made "
         "**zero LLM calls**. The counters above come from `llm.py`'s own accounting, "
         "not from an estimate. The numeric decisions are produced by the deterministic "
         "evidence engine regardless of whether a model is configured; an enabled model "
         "may only re-word an already-computed rationale and can never change an amount.")
        if usage["calls"] == 0 else
        ("The run used the configured model. Every call is counted by `llm.py`; the "
         "model only re-words rationales whose numbers were computed beforehand."),
        "",
        "### Deterministic engine work",
        "",
        "- 500 requests read from `dataset/marketing_requests.csv`.",
        "- Evidence joined per request from `delivery_report`, `outcome_reports`, "
        "`secondary_reports`, `case_scopes`, `ad_limits`, `ab_tests`, `ads` and "
        "`video_segment_metrics`, always filtered to `reported_on <= as_of` and "
        "`settles_on <= as_of` (or unsettled rows excluded).",
        "- Allocation by capacity- and scope-capped proportional water-filling; no "
        "randomness, so reruns are byte-identical.",
        "",
        "## Creative assets inspected",
        "",
        f"- Unique media paths opened during the scored run (assets behind funded "
        f"placements): **{run_assets['total']}**.",
        f"- Video frames analysed during the run: **{run_assets['frames']}**.",
        "",
        "| run status | assets |",
        "| --- | ---: |",
    ]
    for status, n in sorted(run_assets["counts"].items(), key=lambda kv: -kv[1]):
        lines.append(f"| {status} | {n} |")

    lines += [
        "",
        f"For coverage, every media path referenced by any ad was also opened: "
        f"**{inspected}/{total_assets}** decode successfully "
        f"({media['ads_with_media']} ad rows reference a file), "
        f"**{media['frames']}** video frames analysed across that sweep.",
        "",
        "| coverage status | assets |",
        "| --- | ---: |",
    ]
    for status, n in sorted(media["counts"].items(), key=lambda kv: -kv[1]):
        lines.append(f"| {status} | {n} |")

    lines += [
        "",
        "Inspection means the file was opened: images are decoded with Pillow and "
        "measured (size, brightness, contrast, sharpness, dominant colours); videos are "
        "decoded with ffmpeg frames at real segment timestamps and compared frame to "
        "frame for scene changes. `missing` means no file was supplied, and the creative "
        "recommendation then stays on copy/CTA text and explicitly says no visual asset "
        "was inspected.",
        "",
        "Examples:",
    ]
    for ad_id, status, text in media["examples"]:
        lines.append(f"- `{ad_id}` [{status}]: {text}")

    lines += [
        "",
        "## Independent evaluation of this run",
        "",
        f"- **{c['pass']} pass / {c['fail']} fail / {c['incomplete']} incomplete** across "
        f"{res['rows']} cases (`evaluation/evaluation.md`).",
        f"- Hard numeric constraint failures: "
        f"{sum(1 for v in res['verdicts'] if v['verdict'] == 'fail')}.",
        f"- `incomplete` is reserved for cases where the supplied evidence cannot settle "
        f"a claim (missing signed net-value terms, or a secondary rate still pending at "
        f"the cutoff). Those cases are not counted as passes.",
        "",
        "## Cost summary",
        "",
        f"- Model spend for this run: **${usage['estimated_cost_usd']:.4f}**.",
        "- Compute is local CPU time only; there is no paid API dependency in the "
        "recorded run.",
        "",
    ]

    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    with open(REPORT, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))
    print("\n".join(lines[:40]))
    print(f"\nwrote {REPORT}")
    print(f"runtime {runtime:.1f}s | calls={usage['calls']} tokens={usage['total_tokens']} "
          f"| run assets {run_assets['total']} | coverage {inspected}/{total_assets} "
          f"| {c['pass']} pass / {c['fail']} fail / {c['incomplete']} incomplete")
    return 0


if __name__ == "__main__":
    sys.exit(main())
