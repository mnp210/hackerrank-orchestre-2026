#!/usr/bin/env python
"""Single entry point for the December 2026 Orchestrate solution.

    python code/main.py                 # reproduce ../output.csv, then evaluate it
    python code/main.py --skip-eval     # only regenerate the CSV
    python code/main.py --skip-agent    # only re-evaluate an existing CSV

The agent (``agent.py``) uses the supplied SQLite evidence, the real creative
assets under ``dataset/`` and an optional LLM client (``llm.py``).  The
evaluator (``evaluate.py``) is independent: it never imports the agent and
recomputes every number from the raw tables at each request's ``as_of`` cutoff.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(BASE_DIR)
sys.path.insert(0, BASE_DIR)

import agent  # noqa: E402
import evaluate  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Run the Orchestrate allocation agent and evaluator")
    ap.add_argument("--input", default=os.path.join(REPO_ROOT, "dataset", "marketing_requests.csv"),
                    help="requests CSV (default: dataset/marketing_requests.csv)")
    ap.add_argument("--output", default=os.path.join(REPO_ROOT, "output.csv"),
                    help="output CSV (default: <repo>/output.csv)")
    ap.add_argument("--report-dir", default=os.path.join(REPO_ROOT, "evaluation"),
                    help="directory for evaluation.md / eval_summary.json (default: <repo>/evaluation)")
    ap.add_argument("--skip-agent", action="store_true", help="do not regenerate the output CSV")
    ap.add_argument("--skip-eval", action="store_true", help="do not run the evaluator")
    args = ap.parse_args(argv)

    status = 0
    if not args.skip_agent:
        t0 = time.time()
        path = agent.run_agent(args.input, args.output)
        dt = time.time() - t0
        size = os.path.getsize(path)
        usage = agent.llm_mod.get_client().usage()
        print(f"[agent] wrote {path} in {dt:.1f}s ({size} bytes)")
        print(f"[agent] llm calls={usage['calls']} tokens={usage['total_tokens']} "
              f"cost=${usage['estimated_cost_usd']:.4f}")
        print(f"[agent] creative assets inspected: {len(agent.creative_inspector._CACHE)}")

    if not args.skip_eval:
        idx = evaluate.load_inputs()
        res = evaluate.evaluate(args.output, idx)
        os.makedirs(args.report_dir, exist_ok=True)
        evaluate.write_report(res, args.output,
                              os.path.join(args.report_dir, "evaluation.md"))
        summary = dict(rows=res["rows"], counts=res["counts"], per_check=res["per_check"],
                       global_checks=res["global_checks"],
                       numeric_failures=dict(res["numeric"]),
                       verdicts=[dict(case_id=v["case_id"], verdict=v["verdict"],
                                      failed=v.get("failed", []), incomplete=v.get("incomplete", []))
                                 for v in res["verdicts"]])
        with open(os.path.join(args.report_dir, "eval_summary.json"), "w",
                  encoding="utf-8", newline="\n") as f:
            json.dump(summary, f, indent=2)
        c = res["counts"]
        print(f"[eval] {res['rows']} cases -> {c['pass']} pass / {c['fail']} fail / "
              f"{c['incomplete']} incomplete")
        for g in res["global_checks"]:
            print(f"[eval] global {g['check']}: {g['status']} ({g['reason']})")
        if c["fail"]:
            status = 1
    return status


if __name__ == "__main__":
    sys.exit(main())
