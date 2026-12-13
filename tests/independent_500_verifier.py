#!/usr/bin/env python3
"""Standalone raw-DB independent verifier for all 500 rows in output.csv.

Imports ZERO project code (no agent.py, evaluate.py, da_evidence.py, creative_inspector.py).
Reads dataset/marketing_requests.csv and raw SQLite databases directly.
"""
from __future__ import annotations

import csv
import json
import os
import re
import sqlite3
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATASET = os.path.join(ROOT, "dataset")
OUTPUT = os.path.join(ROOT, "output.csv")

EXPECTED_COLS = [
    "case_id", "allocations_json", "unallocated_budget_usd",
    "decision_metrics_json", "creative_recommendations_json",
    "comparisons_json", "evidence_refs_json", "rationale",
]


def load_table(db_name: str, table: str | None = None):
    p = os.path.abspath(os.path.join(DATASET, db_name))
    con = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    if table is None:
        table = con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' LIMIT 1").fetchone()[0]
    rows = [dict(r) for r in con.execute(f"SELECT * FROM {table}")]
    con.close()
    return rows


def main() -> int:
    # 1. File encoding & LF check
    raw = open(OUTPUT, "rb").read()
    assert b"\r\n" not in raw, "CRLF detected in output.csv"
    text = raw.decode("utf-8")
    lines = text.splitlines()
    assert len(lines) == 501, f"Expected 501 lines, got {len(lines)}"

    with open(os.path.join(DATASET, "marketing_requests.csv"), encoding="utf-8") as f:
        reqs = list(csv.DictReader(f))
    req_by_id = {r["case_id"]: r for r in reqs}
    assert len(req_by_id) == 500

    with open(OUTPUT, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == EXPECTED_COLS, f"Header mismatch: {reader.fieldnames}"
        out_rows = list(reader)
    assert len(out_rows) == 500
    assert {r["case_id"] for r in out_rows} == set(req_by_id.keys())

    # 2. Load raw DBs
    scopes = load_table("case_scopes.sqlite", "case_scopes")
    ads = {a["ad_id"]: a for a in load_table("ads.sqlite", "ads")}
    deliveries = load_table("delivery_report.sqlite")
    outcomes = load_table("outcome_reports.sqlite", "outcome_reports")
    secs = load_table("secondary_reports.sqlite", "secondary_reports")
    lims = load_table("ad_limits.sqlite", "ad_limits")
    ab_tests = load_table("ab_tests.sqlite", "ab_tests")
    vid_segs = load_table("video_segment_metrics.sqlite")

    valid_ids = set(req_by_id.keys()) | set(ads.keys())
    for s in scopes:
        valid_ids.add(s["scope_id"])
    for d in deliveries:
        valid_ids.add(d["delivery_id"])
    for o in outcomes:
        valid_ids.add(o["report_id"])
    for s in secs:
        valid_ids.add(s["report_id"])
    for l in lims:
        valid_ids.add(l["limit_id"])
    for a in ab_tests:
        valid_ids.add(a["comparison_id"])
    for v in vid_segs:
        valid_ids.add(v["segment_report_id"])

    scopes_by_case = {}
    scope_by_id = {}
    for s in scopes:
        scopes_by_case.setdefault(s["case_id"], []).append(s)
        scope_by_id[s["scope_id"]] = s
    del_by_scope = {}
    for d in deliveries:
        del_by_scope.setdefault(d["scope_id"], []).append(d)
    out_by_del = {}
    for o in outcomes:
        out_by_del.setdefault(o["delivery_id"], []).append(o)
    sec_by_del = {}
    for s in secs:
        sec_by_del.setdefault(s["delivery_id"], []).append(s)
    lim_by_pair = {}
    for l in lims:
        lim_by_pair.setdefault((l["scope_id"], l["ad_id"]), []).append(l)

    failures = []
    for row in out_rows:
        cid = row["case_id"]
        req = req_by_id[cid]
        as_of = req["as_of"]
        budget = float(req["budget_usd"])

        # JSON checks
        allocs = json.loads(row["allocations_json"])
        dm = json.loads(row["decision_metrics_json"])
        cre = json.loads(row["creative_recommendations_json"])
        comps = json.loads(row["comparisons_json"])
        refs = json.loads(row["evidence_refs_json"])
        unalloc = float(row["unallocated_budget_usd"])

        if len(row["rationale"]) > 900:
            failures.append(f"{cid}: rationale length {len(row['rationale'])} > 900")

        # Budget reconciliation
        alloc_sum = round(sum(float(a["allocation_usd"]) for a in allocs), 2)
        if abs((alloc_sum + unalloc) - budget) > 0.015:
            failures.append(f"{cid}: budget mismatch {alloc_sum} + {unalloc} != {budget}")

        # Eligible scopes & deliveries
        elig_scopes = {s["scope_id"]: s for s in scopes_by_case.get(cid, []) if s.get("eligible") == 1}
        valid_dels = {}
        for sid in elig_scopes:
            for d in del_by_scope.get(sid, []):
                if d["delivery_date"] <= as_of:
                    valid_dels.setdefault((d["ad_id"], sid), []).append(d)

        per_scope_spend = {}
        for a in allocs:
            aid = a["ad_variant_id"]
            sid = a["scope"]["scope_id"]
            amt = float(a["allocation_usd"])
            if amt < 1.0:
                failures.append(f"{cid}: sub-$1 allocation {amt}")
            if sid not in elig_scopes:
                failures.append(f"{cid}: allocated to ineligible scope {sid}")
            if (aid, sid) not in valid_dels:
                failures.append(f"{cid}: no delivery by cutoff for {aid}@{sid}")
            if ads.get(aid, {}).get("campaign_id") != req["campaign_id"]:
                failures.append(f"{cid}: ad {aid} wrong campaign")
            # Capacity check
            vlims = [
                l for l in lim_by_pair.get((sid, aid), [])
                if (not l["reported_on"] or l["reported_on"] <= as_of)
                and (not l["effective_on"] or l["effective_on"] <= as_of)
            ]
            if vlims:
                latest_l = max(vlims, key=lambda l: (l["effective_on"] or "", l["reported_on"] or "", l["limit_id"] or ""))
                if latest_l["remaining_capacity"] is not None and float(latest_l["remaining_capacity"]) <= 0:
                    failures.append(f"{cid}: funded zero-capacity {aid}@{sid}")
                if latest_l["max_spend_usd"] is not None and amt > float(latest_l["max_spend_usd"]) + 0.011:
                    failures.append(f"{cid}: {aid}@{sid} ${amt} > ad cap ${latest_l['max_spend_usd']}")
            per_scope_spend[sid] = per_scope_spend.get(sid, 0.0) + amt

        for sid, tot in per_scope_spend.items():
            smax = elig_scopes[sid].get("max_spend_usd")
            if smax is not None and tot > float(smax) + 0.011:
                failures.append(f"{cid}: scope {sid} spend ${tot} > scope cap ${smax}")

        # Raw secondary & outcome check against decision_metrics_json
        sec_metric = req["secondary_metric"]
        sec_op = req["secondary_operator"]
        sec_lim = float(req["secondary_limit_pct"])
        se = req["success_event"]
        dm_map = {(m["ad_variant_id"], m["scope"]["scope_id"]): m for m in dm}

        for a in allocs:
            m = dm_map.get((a["ad_variant_id"], a["scope"]["scope_id"]))
            if not m or m["secondary"]["status"] != "confirmed" or m["secondary"]["meets_limit"] is not True:
                failures.append(f"{cid}: funded unconfirmed/failing secondary on {a['ad_variant_id']}")

        for (aid, sid), m in dm_map.items():
            dlist = valid_dels.get((aid, sid), [])
            raw_qual = 0
            for d in dlist:
                matched = [
                    o for o in out_by_del.get(d["delivery_id"], [])
                    if ((se and o["event"] == se) or (not se and o["stage"] == "outcome"))
                    and (not o["reported_on"] or o["reported_on"] <= as_of)
                    and o["count"] is not None
                    and (not o["settles_on"] or o["settles_on"] <= as_of)
                ]
                if matched:
                    if any("signed" in (o["measurement_definition"] or "").lower() for o in matched):
                        nd = [o for o in matched if "operational dashboard export" not in (o["measurement_definition"] or "").lower()]
                        if nd:
                            matched = nd
                    rep = [
                        o for o in matched
                        if "replacing the cumulative snapshot" in (o["measurement_definition"] or "").lower()
                        or "originally credited orders were returned and removed" in (o["measurement_definition"] or "").lower()
                    ]
                    if rep:
                        matched = [max(rep, key=lambda o: (o["reported_on"] or "", o["report_id"] or ""))]
                    raw_qual += sum(int(o["count"]) for o in matched)
            if int(m["qualifying_outcomes"]) != raw_qual:
                failures.append(f"{cid} {aid}@{sid}: qual {m['qualifying_outcomes']} != raw {raw_qual}")

            # Secondary raw dedup check
            sec_cand = []
            for d in dlist:
                for s in sec_by_del.get(d["delivery_id"], []):
                    if s["metric"] != sec_metric:
                        continue
                    if s["reported_on"] and s["reported_on"] > as_of:
                        continue
                    if s["numerator"] is None or (s["settles_on"] and s["settles_on"] > as_of):
                        continue
                    if s["denominator"] and float(s["denominator"]) > 0:
                        sec_cand.append(s)
            ded = {}
            for s in sec_cand:
                k = (s["delivery_id"], float(s["denominator"]))
                prev = ded.get(k)
                if prev is None or (s["reported_on"] or "", s["report_id"] or "") >= (prev["reported_on"] or "", prev["report_id"] or ""):
                    ded[k] = s
            snum = sum(float(s["numerator"]) for s in ded.values())
            sden = sum(float(s["denominator"]) for s in ded.values())
            if sden > 0:
                sval = round(100.0 * snum / sden, 2)
                if m["secondary"]["value"] is None or abs(float(m["secondary"]["value"]) - sval) > 0.015:
                    failures.append(f"{cid} {aid}@{sid}: sec {m['secondary']['value']} != raw {sval}")

        # Check all evidence_refs exist
        for r in refs:
            if r.get("source_id") not in valid_ids:
                failures.append(f"{cid}: unknown evidence ref {r.get('source_id')}")
        if "strongest on-screen action" in row["creative_recommendations_json"].lower():
            failures.append(f"{cid}: unsupported 'strongest on-screen action'")

    if failures:
        print("FAILURES:")
        for fl in failures[:30]:
            print(" ", fl)
        return 1
    print("INDEPENDENT RAW-DB VERIFICATION PASSED: 500/500 rows verified cleanly with 0 failures.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
