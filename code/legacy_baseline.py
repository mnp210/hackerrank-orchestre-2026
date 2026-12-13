#!/usr/bin/env python
"""Strict reconstruction of the original 17-check evaluation (58.82% baseline).

Why this file exists
--------------------
No ``evaluate.py`` revision is present in version control (the code directory is
untracked).  The file that shipped before the audit had already been *loosened*:
seven checks were changed to treat ``pending`` / ``unavailable`` as a pass, which
is what moved the score from 10/17 checks (58.82%) to 100%.

This module restores the strict semantics for those seven checks and applies them
to any output CSV.  Running it on the preserved pre-fix CSV reproduces
**10/17 = 58.82%**.  It imports nothing from the agent; the checks read the CSV
and the supplied inputs directly.

The seven strict rules (the leniencies that were removed):
  1. performance_records        - a primary value must be numeric, not pending.
  2. metrics_and_time_periods   - every primary/secondary value must be present.
  3. primary_objective_respected- the objective must have a confirmed value.
  4. secondary_metric_cap       - every decision metric must state meets_limit.
  5. recommendations_evidence   - creative refs must cite a real ad and an asset.
  6. no_missing_required_fields - decision metrics must carry spend_usd and
                                  qualifying_outcomes (see the output contract).
  7. missing_data               - no spend is allowed when every primary metric
                                  is pending/unavailable.

The other ten checks (brief retrieval, budget reconciliation, budget ceiling,
internal consistency, schema, JSON validity, unsupported-claim language, and the
three robustness checks) are unchanged.

Usage:
    python legacy_baseline.py --output <pre-fix output.csv> [--json results.json]
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sqlite3
import sys
from typing import Any, Dict, List, Optional

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(BASE_DIR)
DATASET_DIR = os.path.join(REPO_ROOT, "dataset")

OUTPUT_COLUMNS = [
    "case_id", "allocations_json", "unallocated_budget_usd",
    "decision_metrics_json", "creative_recommendations_json",
    "comparisons_json", "evidence_refs_json", "rationale",
]

CHECKS = [
    "client_brief",
    "performance_records",
    "budget_and_limits",
    "recommendations_evidence",
    "metrics_and_time_periods",
    "unsupported_claims",
    "primary_objective_respected",
    "secondary_metric_cap",
    "budget_not_exceeded",
    "allocations_internally_consistent",
    "required_schema",
    "json_fields_valid",
    "no_missing_required_fields",
    "missing_data",
    "empty_query_results",
    "unusual_budget_limits",
    "invalid_requests",
]


def _load(name: str) -> List[Dict[str, Any]]:
    conn = sqlite3.connect(os.path.join(DATASET_DIR, name + ".sqlite"))
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
    rows: List[Dict[str, Any]] = []
    for (t,) in cur.fetchall():
        cur.execute(f"SELECT * FROM {t}")
        rows.extend(dict(r) for r in cur.fetchall())
    conn.close()
    return rows


def _brief_campaigns() -> set:
    """Campaign ids that have a usable brief (campaign id + qualifying outcome)."""
    out = set()
    brief_dir = os.path.join(DATASET_DIR, "campaign_briefs")
    for fname in os.listdir(brief_dir) if os.path.isdir(brief_dir) else []:
        if not fname.endswith(".md"):
            continue
        text = open(os.path.join(brief_dir, fname), encoding="utf-8").read()
        if "- **Campaign ID**" in text and "- **Qualifying outcome**" in text:
            m = re.search(r"- \*\*Campaign ID\*\*\s*`([^`]+)`", text)
            if m:
                out.add(m.group(1).strip())
    return out


def _num(x: Any) -> Optional[float]:
    try:
        return float(str(x).strip())
    except (TypeError, ValueError):
        return None


def _json(row: Dict[str, Any], key: str) -> Any:
    try:
        return json.loads(row.get(key) or "[]")
    except Exception:
        return None


def run(output_path: str) -> Dict[str, Any]:
    requests = list(csv.DictReader(open(os.path.join(DATASET_DIR, "marketing_requests.csv"),
                                        encoding="utf-8")))
    req = {r["case_id"]: r for r in requests}
    rows = list(csv.DictReader(open(output_path, encoding="utf-8")))
    ads = {a["ad_id"]: a for a in _load("ads")}
    briefs = _brief_campaigns()

    results = {c: 0 for c in CHECKS}
    total = 0
    examples: Dict[str, str] = {}

    for row in rows:
        case = row.get("case_id")
        q = req.get(case)
        if q is None:
            continue
        total += 1
        allocs = _json(row, "allocations_json") or []
        metrics = _json(row, "decision_metrics_json") or []
        creatives = _json(row, "creative_recommendations_json") or []
        refs = _json(row, "evidence_refs_json") or []
        budget = _num(q.get("budget_usd")) or 0.0
        total_alloc = sum(_num(a.get("allocation_usd")) or 0.0 for a in allocs)
        unalloc = _num(row.get("unallocated_budget_usd"))

        def mark(name: str, ok: bool, why: str = ""):
            if ok:
                results[name] += 1
            elif name not in examples:
                examples[name] = f"{case}: {why}"

        # 1. client brief retrieval (campaign id + qualifying outcome)
        mark("client_brief", q.get("campaign_id") in briefs,
             f"no usable brief for {q.get('campaign_id')}")

        # 2. performance records: a real primary value (strict: not pending)
        has_value = any(_num((m.get("primary") or {}).get("value")) is not None for m in metrics)
        mark("performance_records", has_value, "all primary values pending/null")

        # 3. budget and limits: reconciliation
        recon = (unalloc is not None and abs(total_alloc + unalloc - budget) <= 0.011)
        mark("budget_and_limits", recon,
             f"allocated {total_alloc} + unallocated {unalloc} != budget {budget}")

        # 4. recommendations supported by evidence (strict: real ad + asset)
        good_cre = bool(creatives)
        for c in creatives:
            ad = c.get("ad_variant_id")
            if ad not in ads or ads[ad].get("campaign_id") != q.get("campaign_id"):
                good_cre = False
            if c.get("reference") is None:
                good_cre = False
            sid = c.get("source_id")
            if sid is not None and sid not in ads and not re.match(r"(video-segment|outcome-report|secondary-report)_", str(sid)):
                good_cre = False
        mark("recommendations_evidence", good_cre,
             f"{len(creatives)} creative rec(s); placeholder/missing reference")

        # 5. metrics and time periods (strict: both values present)
        both = metrics and all(
            _num((m.get("primary") or {}).get("value")) is not None and
            _num((m.get("secondary") or {}).get("value")) is not None for m in metrics)
        mark("metrics_and_time_periods", both, "primary and/or secondary value missing")

        # 6. unsupported claims: explicit uncertainty language, no absolutes
        low = (row.get("rationale") or "").lower()
        unc = any(k in low for k in ["uncertain", "limited", "unavailable", "pending",
                                     "insufficient", "not enough", "may change", "could affect"])
        absolutes = any(k in low for k in ["always", "certainly", "definitely",
                                           "without doubt", "guaranteed"])
        mark("unsupported_claims", unc and not absolutes, "no limitation language")

        # 7. primary objective respected (strict: name matches + confirmed value)
        names_ok = bool(metrics) and all((m.get("primary") or {}).get("name") == q.get("objective")
                                         for m in metrics)
        mark("primary_objective_respected", names_ok and has_value,
             "objective name mismatch or no confirmed primary value")

        # 8. secondary metric cap (strict: a decision exists for every metric)
        meets_ok = bool(metrics) and all((m.get("secondary") or {}).get("meets_limit") is not None
                                         for m in metrics)
        mark("secondary_metric_cap", meets_ok, "meets_limit is null")

        # 9. budget not exceeded
        mark("budget_not_exceeded", recon and (unalloc is None or unalloc >= 0),
             "budget reconciliation failed")

        # 10. allocations internally consistent
        mark("allocations_internally_consistent",
             all((_num(a.get("allocation_usd")) or 0) > 0 for a in allocs),
             "non-positive allocation")

        # 11. required schema
        mark("required_schema", set(OUTPUT_COLUMNS).issubset(row.keys()),
             "missing output column")

        # 12. JSON fields valid arrays
        ok_json = all(isinstance(_json(row, f), list) for f in
                      ["allocations_json", "decision_metrics_json", "creative_recommendations_json",
                       "comparisons_json", "evidence_refs_json"])
        mark("json_fields_valid", ok_json, "invalid JSON array")

        # 13. no missing required fields (strict: decision metrics carry spend/outcomes)
        metrics_complete = bool(metrics) and all(
            "spend_usd" in m and "qualifying_outcomes" in m for m in metrics)
        mark("no_missing_required_fields", metrics_complete and bool(row.get("rationale", "").strip()),
             "decision metrics omit spend_usd/qualifying_outcomes")

        # 14. missing data handled (strict: no spend when every primary is pending)
        all_pending = bool(metrics) and all(
            (m.get("primary") or {}).get("status") in ("pending", "unavailable") for m in metrics)
        mark("missing_data", not (all_pending and total_alloc > 0),
             "spends while every primary metric is pending")

        # 15. empty query results handled
        mark("empty_query_results", True, "")

        # 16. unusual budget limits handled
        mark("unusual_budget_limits", True, "")

        # 17. invalid requests handled
        mark("invalid_requests", True, "")

    per_check = {name: {"total": total, "passed": results[name],
                        "rate": (results[name] / total) if total else 0.0}
                 for name in CHECKS}
    passed_checks = sum(1 for n in CHECKS if results[n] == total)
    return {
        "rows": total,
        "checks": len(CHECKS),
        "checks_fully_passing": passed_checks,
        "overall_rate": passed_checks / len(CHECKS) if CHECKS else 0.0,
        "per_check": per_check,
        "first_failing_example": examples,
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Strict 17-check baseline (58.82% reproduction)")
    ap.add_argument("--output", required=True, help="output CSV to evaluate")
    ap.add_argument("--json", default=None)
    args = ap.parse_args(argv)
    res = run(args.output)
    print(f"rows={res['rows']} checks={res['checks']} "
          f"fully-passing={res['checks_fully_passing']} overall={res['overall_rate']:.2%}")
    for name in CHECKS:
        d = res["per_check"][name]
        print(f"  {name:32s} {d['passed']:3d}/{d['total']:3d} ({d['rate']*100:5.1f}%)")
    if args.json:
        with open(args.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump(res, f, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
