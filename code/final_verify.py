#!/usr/bin/env python
"""End-to-end verification (PHASE F).

Runs, in order:

1. the agent over all 500 requests -> ``output.csv``
2. the independent evaluator -> pass / fail / incomplete counts
3. the evaluator's adversarial mutation suite (injected defects must be caught)
4. the agent unit tests
5. the strict 17-check legacy baseline (58.82%) when a pre-fix CSV is available
   via ``ORCH_LEGACY_OUTPUT``

Exit code is 0 only when every hard check passes.

    python code/final_verify.py
    $env:ORCH_LEGACY_OUTPUT="C:\\path\\to\\pre-fix.csv"; python code/final_verify.py
"""

from __future__ import annotations

import os
import subprocess
import sys
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(BASE_DIR)
sys.path.insert(0, BASE_DIR)

import agent  # noqa: E402
import evaluate  # noqa: E402

PY = sys.executable


def _run(script: str, *args: str) -> int:
    cmd = [PY, os.path.join(BASE_DIR, script), *args]
    return subprocess.call(cmd, cwd=REPO_ROOT)


def main() -> int:
    print("=" * 72)
    print("ORCHESTRATE DECEMBER 2026 - FINAL VERIFICATION")
    print("=" * 72)
    problems = []

    # 1. agent
    t0 = time.time()
    out = agent.run_agent(None, os.path.join(REPO_ROOT, "output.csv"))
    dt = time.time() - t0
    usage = agent.llm_mod.get_client().usage()
    assets = len(agent.creative_inspector._CACHE)
    print(f"\n[1] agent: {out}")
    print(f"    runtime {dt:.1f}s | llm calls={usage['calls']} "
          f"tokens={usage['total_tokens']} cost=${usage['estimated_cost_usd']:.4f}")
    print(f"    creative assets inspected: {assets}")
    if not os.path.exists(out):
        problems.append("output.csv was not written")

    # 2. independent evaluator
    print("\n[2] independent evaluator")
    idx = evaluate.load_inputs()
    res = evaluate.evaluate(out, idx)
    os.makedirs(os.path.join(REPO_ROOT, "evaluation"), exist_ok=True)
    evaluate.write_report(res, out, os.path.join(REPO_ROOT, "evaluation", "evaluation.md"))
    c = res["counts"]
    print(f"    {res['rows']} cases -> {c['pass']} pass / {c['fail']} fail / "
          f"{c['incomplete']} incomplete")
    for g in res["global_checks"]:
        print(f"    global {g['check']}: {g['status']} - {g['reason']}")
        if g["status"] == "fail":
            problems.append(f"global {g['check']}")
    if c["fail"]:
        for v in res["verdicts"]:
            if v["verdict"] == "fail":
                print(f"    FAIL {v['case_id']}: {v['reason'][:300]}")
        problems.append(f"{c['fail']} failing cases")

    # 3. adversarial evaluator tests
    print("\n[3] evaluator adversarial suite")
    if _run("test_evaluator.py") != 0:
        problems.append("adversarial evaluator tests failed")

    # 4. agent unit tests
    print("\n[4] agent unit tests")
    if _run("test_agent.py") != 0:
        problems.append("agent tests failed")

    # 5. legacy baseline
    legacy = os.environ.get("ORCH_LEGACY_OUTPUT")
    print("\n[5] legacy 17-check baseline")
    if legacy and os.path.exists(legacy):
        if _run("legacy_baseline.py", "--output", legacy) != 0:
            problems.append("legacy baseline could not run")
    else:
        print("    skipped: set ORCH_LEGACY_OUTPUT to a pre-fix output CSV")
        print("    (the pre-fix agent is not in version control, so this baseline"
              " needs the preserved CSV)")

    print("\n" + "=" * 72)
    if problems:
        print("VERIFICATION FAILED:")
        for p in problems:
            print(f"  - {p}")
        return 1
    print(f"VERIFICATION PASSED: {c['pass']} pass / 0 fail / {c['incomplete']} incomplete")
    print(f"LLM calls: {usage['calls']} | tokens: {usage['total_tokens']} | "
          f"assets inspected: {assets}")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    sys.exit(main())
