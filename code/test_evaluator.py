#!/usr/bin/env python
"""Adversarial tests for the independent evaluator.

Each test injects one concrete defect into a real output row and asserts that the
specific independent check turns into ``fail``.  A final test confirms that clean
rows are not marked ``fail`` (no false positives).  This is what distinguishes a
real evaluator from one that only counts files.
"""

from __future__ import annotations

import copy
import csv
import json
import os
import random
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(BASE_DIR)
sys.path.insert(0, BASE_DIR)

import evaluate as E  # noqa: E402

OUTPUT = os.path.join(REPO_ROOT, "output.csv")
IDX = E.load_inputs()


def _rows():
    with open(OUTPUT, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _status(case_result, check):
    return next(r["status"] for r in case_result["results"] if r["check"] == check)


def _expect(row, check, label):
    res = E.evaluate_case(row, IDX)
    got = _status(res, check)
    assert got == "fail", f"{label}: expected {check} to fail, got {got}"
    print(f"  [caught] {label:42s} -> {check}=fail")
    return res


def _expect_incomplete(row, check, label):
    res = E.evaluate_case(row, IDX)
    got = _status(res, check)
    assert got == "incomplete", f"{label}: expected {check} incomplete, got {got}"
    print(f"  [honest] {label:42s} -> {check}=incomplete")


def run() -> int:
    rows = _rows()
    by_case = {r["case_id"]: r for r in rows}
    funded = next(r for r in rows if json.loads(r["allocations_json"]))
    req = IDX["req_by_case"][funded["case_id"]]
    ctx = E._ctx(req, IDX)
    n = 0

    # 1. budget no longer reconciles
    m = copy.deepcopy(funded)
    m["unallocated_budget_usd"] = str(float(m["unallocated_budget_usd"]) + 10)
    _expect(m, "budget_reconciliation", "unallocated budget tampered"); n += 1

    # 2. allocation in an ineligible scope
    target, ineligible = None, None
    for r in rows:
        if not json.loads(r["allocations_json"]):
            continue
        bad = [s["scope_id"] for s in IDX["scopes_by_case"][r["case_id"]]
               if s.get("eligible") != 1]
        if bad:
            target, ineligible = r, bad[0]
            break
    assert target is not None, "expected a case with an ineligible scope"
    m = copy.deepcopy(target)
    allocs = json.loads(m["allocations_json"])
    allocs[0]["scope"]["scope_id"] = ineligible
    m["allocations_json"] = json.dumps(allocs)
    _expect(m, "allocation_references", "allocation moved to ineligible scope"); n += 1

    # 3. allocation above the ad/scope dollar cap
    m = copy.deepcopy(funded)
    allocs = json.loads(m["allocations_json"])
    allocs[0]["allocation_usd"] = 10_000
    m["allocations_json"] = json.dumps(allocs)
    _expect(m, "ad_limit_capacity", "allocation above capacity cap"); n += 1

    # 4. duplicate allocation pair
    m = copy.deepcopy(funded)
    allocs = json.loads(m["allocations_json"])
    allocs.append(copy.deepcopy(allocs[0]))
    m["allocations_json"] = json.dumps(allocs)
    _expect(m, "allocation_references", "duplicate ad/scope allocation"); n += 1

    # 5. primary metric value tampered
    m = copy.deepcopy(funded)
    metrics = json.loads(m["decision_metrics_json"])
    i = next(i for i, x in enumerate(metrics) if x["primary"]["status"] == "confirmed")
    metrics[i]["primary"]["value"] = float(metrics[i]["primary"]["value"]) + 100
    m["decision_metrics_json"] = json.dumps(metrics)
    _expect(m, "primary_metric_consistency", "primary value inflated"); n += 1

    # 6. secondary metric value tampered
    m = copy.deepcopy(funded)
    metrics = json.loads(m["decision_metrics_json"])
    i = next(i for i, x in enumerate(metrics) if x["secondary"]["status"] == "confirmed")
    metrics[i]["secondary"]["value"] = (float(metrics[i]["secondary"]["value"]) + 10) % 100
    m["decision_metrics_json"] = json.dumps(metrics)
    _expect(m, "secondary_metric_consistency", "secondary rate tampered"); n += 1

    # 7. fabricated evidence reference
    m = copy.deepcopy(funded)
    refs = json.loads(m["evidence_refs_json"])
    refs.append({"source_id": "secondary-report_999999", "detail": "invented"})
    m["evidence_refs_json"] = json.dumps(refs)
    _expect(m, "evidence_references_resolve", "fabricated evidence source"); n += 1

    # 8. placeholder creative ad
    m = copy.deepcopy(funded)
    cre = json.loads(m["creative_recommendations_json"])
    assert cre, "funded case should have a creative recommendation"
    cre[0]["ad_variant_id"] = "ad_placeholder"
    m["creative_recommendations_json"] = json.dumps(cre)
    _expect(m, "creative_claims_supported", "placeholder creative ad"); n += 1

    # 9. analyzed comparison with a fake id
    m = copy.deepcopy(funded)
    comps = json.loads(m["comparisons_json"])
    comps.append({"status": "analyzed", "comparison_id": "ab-test_999999",
                  "arms": ["arm_01", "arm_02"], "varied": ["x"],
                  "held_fixed": ["y"], "finding": "invented"})
    m["comparisons_json"] = json.dumps(comps)
    _expect(m, "comparison_validity", "fake analyzed comparison"); n += 1

    # 10. rationale unrelated to the request
    m = copy.deepcopy(funded)
    m["rationale"] = "Spend it wherever."
    _expect(m, "rationale_supported", "unsupported rationale"); n += 1

    # 11. net-value spend with no signed contribution terms (synthetic stripped copy)
    nv_r = copy.deepcopy(by_case["case_59"])
    nv_metrics = json.loads(nv_r["decision_metrics_json"])
    nv_idx = copy.copy(IDX)
    nv_idx["req_by_case"] = dict(IDX["req_by_case"])
    nv_req = copy.deepcopy(IDX["req_by_case"]["case_59"])
    nv_req["question"] = "Allocate budget for qualifying orders with no signed finance terms."
    nv_req["outcome_value_usd"] = ""
    nv_idx["req_by_case"]["case_59"] = nv_req
    nv_idx["lim_by_pair"] = {}
    nv_a = {"ad_variant_id": nv_metrics[0]["ad_variant_id"],
            "scope": {"scope_id": nv_metrics[0]["scope"]["scope_id"]}, "allocation_usd": 10.0}
    nv_r["allocations_json"] = json.dumps([nv_a])
    nv_r["unallocated_budget_usd"] = str(round(float(nv_req["budget_usd"]) - 10.0, 2))
    res_nv = E.evaluate_case(nv_r, nv_idx)
    got = [s for s in ("objective_and_sample_support", "no_unsupported_spending")
           if _status(res_nv, s) == "fail"]
    assert got, "expected net-value spend without terms to fail"
    print(f"  [caught] {'net-value spend without terms':42s} -> {got[0]}=fail"); n += 1

    # 12. missing creative on a funded case is incomplete, not a fabricated pass
    m = copy.deepcopy(funded)
    m["creative_recommendations_json"] = "[]"
    _expect_incomplete(m, "creative_claims_supported", "no creative recommendation"); n += 1

    # 13. no false positives on clean rows
    random.seed(20261212)
    sample = random.sample(rows, 20)
    for r in sample:
        res = E.evaluate_case(r, IDX)
        assert res["verdict"] != "fail", f"clean case {r['case_id']} falsely failed: {res['reason']}"
    print(f"  [clean]  20 sampled clean rows -> 0 false failures"); n += 1

    # 14. a CRLF file violates the published line-ending contract
    import tempfile
    tmp = os.path.join(tempfile.mkdtemp(), "crlf.csv")
    try:
        with open(tmp, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=E.OUTPUT_COLUMNS)
            w.writeheader()
            w.writerows(rows)
        res = E.evaluate(tmp, IDX)
        enc = next(g for g in res["global_checks"] if g["check"] == "output_encoding")
        assert enc["status"] == "fail", f"CRLF file was not rejected: {enc}"
        print(f"  [caught] {'CRLF output file':42s} -> output_encoding=fail")
        n += 1
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

    # 15. missing test cost / fits_budget on test-price request (e.g. case_91)
    tp = copy.deepcopy(by_case["case_91"])
    comps = json.loads(tp["comparisons_json"])
    comps[0].pop("estimated_cost_usd", None)
    tp["comparisons_json"] = json.dumps(comps)
    _expect(tp, "comparison_validity", "missing test estimated_cost_usd"); n += 1

    # 16. wrong fits_deadline on deadline-constrained test request (e.g. case_426)
    dl_r = copy.deepcopy(by_case["case_426"])
    comps = json.loads(dl_r["comparisons_json"])
    comps[0]["fits_deadline"] = True  # actual is False (Dec 14 > Dec 13)
    dl_r["comparisons_json"] = json.dumps(comps)
    _expect(dl_r, "comparison_validity", "wrong test fits_deadline"); n += 1

    # 17. duplicate arm IDs in analyzed comparison (e.g. case_107)
    dup_a = copy.deepcopy(by_case["case_107"])
    comps = json.loads(dup_a["comparisons_json"])
    comps[0]["arms"] = ["arm_01", "arm_02", "arm_02"]
    dup_a["comparisons_json"] = json.dumps(comps)
    _expect(dup_a, "comparison_validity", "duplicate arm IDs in analyzed comparison"); n += 1

    # 18. analyzed comparison omits secondary violation (case_161 arm_02 10.13% > 10%)
    sv = copy.deepcopy(by_case["case_161"])
    comps = json.loads(sv["comparisons_json"])
    comps[0]["finding"] = "arm_01 [delivery_647]: 65 outcomes; arm_02 [delivery_648+delivery_649]: 203 outcomes (10.13% return rate)."
    sv["comparisons_json"] = json.dumps(comps)
    _expect(sv, "comparison_validity", "omitted secondary violation in finding"); n += 1

    # 19. case_58 arm_02 falsely reported as 0 outcomes without pending disclosure
    c58 = copy.deepcopy(by_case["case_58"])
    comps = json.loads(c58["comparisons_json"])
    comps[0]["finding"] = "arm_01: 55 outcomes (first_sandbox_publish_failure_rate 8.89%); arm_02: 0 qualifying outcomes (8.77%)."
    c58["comparisons_json"] = json.dumps(comps)
    _expect(c58, "comparison_validity", "pending AB outcomes hidden as 0"); n += 1

    # 20. case_643 worst-case 3% > 2% funded on ad_191
    c643 = copy.deepcopy(by_case["case_643"])
    c643["allocations_json"] = json.dumps([
        {"ad_variant_id": "ad_107", "scope": {"scope_id": "scope_1464"}, "allocation_usd": 70.0},
        {"ad_variant_id": "ad_191", "scope": {"scope_id": "scope_1464"}, "allocation_usd": 70.0},
    ])
    _expect(c643, "secondary_respected_in_plan", "case_643 worst-case >2% funded"); n += 1

    # 21. unsupported semantic creative claim ("strongest on-screen action")
    cr_bad = copy.deepcopy(by_case["case_71"])
    cre = json.loads(cr_bad["creative_recommendations_json"])
    cre[0]["proposed_change"] = "Open with the 00:33-00:35 scene, which carries the strongest on-screen action."
    cr_bad["creative_recommendations_json"] = json.dumps(cre)
    _expect(cr_bad, "creative_claims_supported", "unsupported on-screen action claim"); n += 1

    # 22. future-dated ad_limit relaxation ignored (only cutoff <= as_of limit governs)
    fut_r = copy.deepcopy(funded)
    fut_a0 = json.loads(fut_r["allocations_json"])[0]
    fut_sid = fut_a0["scope"]["scope_id"]
    fut_aid = fut_a0["ad_variant_id"]
    fut_idx = copy.copy(IDX)
    fut_idx["lim_by_pair"] = dict(IDX["lim_by_pair"])
    fut_idx["lim_by_pair"][(fut_sid, fut_aid)] = [
        {"limit_id": "lim_cur", "scope_id": fut_sid, "ad_id": fut_aid,
         "max_spend_usd": 5.0, "remaining_capacity": 10, "effective_on": "2025-01-01", "reported_on": "2025-01-01"},
        {"limit_id": "lim_fut", "scope_id": fut_sid, "ad_id": fut_aid,
         "max_spend_usd": 9999.0, "remaining_capacity": 999, "effective_on": "2099-01-01", "reported_on": "2099-01-01"},
    ]
    fut_a0["allocation_usd"] = 20.0
    fut_r["allocations_json"] = json.dumps([fut_a0])
    assert _status(E.evaluate_case(fut_r, fut_idx), "ad_limit_capacity") == "fail"
    print(f"  [caught] {'future-dated ad_limit relaxation ignored':42s} -> ad_limit_capacity=fail"); n += 1

    # 23. stale higher provisional limit superseded by conflicting newer signed limit
    conf_idx = copy.copy(IDX)
    conf_idx["lim_by_pair"] = dict(IDX["lim_by_pair"])
    conf_idx["lim_by_pair"][(fut_sid, fut_aid)] = [
        {"limit_id": "lim_old", "scope_id": fut_sid, "ad_id": fut_aid,
         "max_spend_usd": 9999.0, "remaining_capacity": 100, "effective_on": "2025-01-01", "reported_on": "2025-01-01"},
        {"limit_id": "lim_new", "scope_id": fut_sid, "ad_id": fut_aid,
         "max_spend_usd": 5.0, "remaining_capacity": 10, "effective_on": "2025-02-01", "reported_on": "2025-02-01"},
    ]
    assert _status(E.evaluate_case(fut_r, conf_idx), "ad_limit_capacity") == "fail"
    print(f"  [caught] {'stale higher limit superseded by newer':42s} -> ad_limit_capacity=fail"); n += 1

    # 24. zero fulfillment capacity blocks spend
    zcap_idx = copy.copy(IDX)
    zcap_idx["lim_by_pair"] = dict(IDX["lim_by_pair"])
    zcap_idx["lim_by_pair"][(fut_sid, fut_aid)] = [
        {"limit_id": "lim_zero", "scope_id": fut_sid, "ad_id": fut_aid,
         "max_spend_usd": 500.0, "remaining_capacity": 0, "effective_on": "2025-01-01", "reported_on": "2025-01-01"},
    ]
    assert _status(E.evaluate_case(fut_r, zcap_idx), "ad_limit_capacity") == "fail"
    print(f"  [caught] {'zero fulfillment capacity blocks spend':42s} -> ad_limit_capacity=fail"); n += 1

    # 25. aggregate scope cap violation across two ads in same scope
    sc_r = copy.deepcopy(by_case["case_638"])
    sc_allocs = json.loads(sc_r["allocations_json"])
    assert len(sc_allocs) >= 2
    sc_sid = sc_allocs[0]["scope"]["scope_id"]
    sc_idx = copy.copy(IDX)
    sc_idx["scopes_by_case"] = dict(IDX["scopes_by_case"])
    sc_idx["scopes_by_case"]["case_638"] = [
        dict(s, max_spend_usd=50.0) if s["scope_id"] == sc_sid else s
        for s in IDX["scopes_by_case"]["case_638"]
    ]
    sc_idx["lim_by_pair"] = {}
    assert _status(E.evaluate_case(sc_r, sc_idx), "ad_limit_capacity") == "fail"
    print(f"  [caught] {'aggregate scope cap violation':42s} -> ad_limit_capacity=fail"); n += 1

    # 26. secondary limit violation when settled rate exceeds ceiling (case_209 ad_54=80% vs >=80% / case_513)
    s_bad = copy.deepcopy(by_case["case_513"])
    s_allocs = json.loads(s_bad["allocations_json"])
    s_dm = json.loads(s_bad["decision_metrics_json"])
    bad_sec_cand = next(m for m in s_dm if m["secondary"]["meets_limit"] is False)
    s_bad["allocations_json"] = json.dumps([
        {"ad_variant_id": bad_sec_cand["ad_variant_id"], "scope": bad_sec_cand["scope"], "allocation_usd": 10.0}
    ])
    _expect(s_bad, "secondary_respected_in_plan", "settled secondary violation funded"); n += 1

    # 27. zero/missing denominator reported as 0% instead of unavailable/pending
    zden_r = copy.deepcopy(funded)
    zden_dm = json.loads(zden_r["decision_metrics_json"])
    zden_idx = copy.copy(IDX)
    zden_idx["sec_by_del"] = dict(IDX["sec_by_del"])
    for d in IDX["by_scope"].get(zden_dm[0]["scope"]["scope_id"], []):
        if d["ad_id"] == zden_dm[0]["ad_variant_id"]:
            zden_idx["sec_by_del"][d["delivery_id"]] = [
                {"report_id": "sr_z", "delivery_id": d["delivery_id"],
                 "metric": IDX["req_by_case"][funded["case_id"]]["secondary_metric"],
                 "numerator": 0, "denominator": 0, "reported_on": "2025-01-01", "settles_on": None}
            ]
    zden_dm[0]["secondary"]["value"] = 0.0
    zden_r["decision_metrics_json"] = json.dumps(zden_dm)
    assert _status(E.evaluate_case(zden_r, zden_idx), "secondary_metric_consistency") == "fail"
    print(f"  [caught] {'zero denominator disguised as 0%':42s} -> secondary_metric_consistency=fail"); n += 1

    # 28. ineligible delivery silently omitted from analyzed comparison (case_52)
    c52 = copy.deepcopy(by_case["case_52"])
    comps52 = json.loads(c52["comparisons_json"])
    comps52[0]["finding"] = comps52[0]["finding"].replace("excluded ineligible", "withheld").replace("ineligible", "other")
    c52["comparisons_json"] = json.dumps(comps52)
    _expect(c52, "comparison_validity", "ineligible delivery silently dropped"); n += 1

    # 29. creative_inspector segment cache collision check + missing media check
    import creative_inspector as CI
    vid_path = "media/github/automate-release-notes-1123269653856922.mp4"
    seg_a = CI.inspect_media(vid_path, segments=[{"segment_start_ms": 0, "segment_end_ms": 2000}])
    seg_b = CI.inspect_media(vid_path, segments=[{"segment_start_ms": 9000, "segment_end_ms": 11000}])
    assert seg_a["timestamps"] != seg_b["timestamps"], "creative segment cache collision detected!"
    miss_m = copy.deepcopy(funded)
    cre_m = json.loads(miss_m["creative_recommendations_json"])
    cre_m[0]["reference"] = "media/nonexistent/missing_asset_999.jpg"
    miss_m["creative_recommendations_json"] = json.dumps(cre_m)
    _expect(miss_m, "creative_claims_supported", "creative cites missing media file"); n += 1

    # 30. invalid JSON in allocations_json
    bad_j = copy.deepcopy(funded)
    bad_j["allocations_json"] = "{broken json"
    _expect(bad_j, "schema_and_json", "malformed allocations_json"); n += 1

    # 31. indivisible block multi-block & partial-block violations (case_477)
    blk_r = copy.deepcopy(by_case["case_477"])
    blk_r["allocations_json"] = json.dumps([
        {"ad_variant_id": "ad_12", "scope": {"scope_id": "scope_568"}, "allocation_usd": 73.0},
        {"ad_variant_id": "ad_13", "scope": {"scope_id": "scope_568"}, "allocation_usd": 57.0},
    ])
    blk_r["unallocated_budget_usd"] = "0.0"
    _expect(blk_r, "objective_and_sample_support", "indivisible block multi-block rejected"); n += 1
    part_r = copy.deepcopy(by_case["case_477"])
    part_a = json.loads(part_r["allocations_json"])
    part_a[0]["allocation_usd"] = 80.0
    part_r["allocations_json"] = json.dumps(part_a)
    part_r["unallocated_budget_usd"] = "50.0"
    _expect(part_r, "objective_and_sample_support", "indivisible block partial spend rejected"); n += 1

    # 32. snapshot double-counting in outcome_reports rejected by evaluator (case_470 & case_161)
    snap_r = copy.deepcopy(by_case["case_470"])
    snap_dm = json.loads(snap_r["decision_metrics_json"])
    snap_dm[0]["primary"]["value"] = 999.0  # inflated net_value from double-counted snapshot
    snap_r["decision_metrics_json"] = json.dumps(snap_dm)
    _expect(snap_r, "primary_metric_consistency", "inflated snapshot outcome rejected"); n += 1

    print(f"\n=== Evaluator adversarial suite passed ({n} checks) ===")
    return n


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
