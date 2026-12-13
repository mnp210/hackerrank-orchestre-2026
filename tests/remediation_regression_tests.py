"""Comprehensive regression tests for all remediation fixes."""
import csv
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "code"))

import agent
import evaluate

OUT = {r["case_id"]: r for r in csv.DictReader(open(os.path.join(ROOT, "output.csv"), encoding="utf-8"))}
REQS = {r["case_id"]: r for r in csv.DictReader(open(os.path.join(ROOT, "dataset", "marketing_requests.csv"), encoding="utf-8"))}

def test_20_price_and_deadline_cases():
    expected_q = {
        "case_91": (48.0, False), "case_113": (48.0, True),
        "case_121": (60.0, True), "case_122": (54.0, False),
        "case_153": (60.0, False), "case_182": (60.0, True),
        "case_233": (64.0, False), "case_352": (64.0, True),
        "case_374": (56.0, False), "case_414": (60.0, False),
        "case_446": (54.0, True), "case_490": (56.0, False),
        "case_592": (56.0, True), "case_598": (56.0, True),
    }
    for cid, (est, fits_b) in expected_q.items():
        c = json.loads(OUT[cid]["comparisons_json"])[0]
        assert abs(c["estimated_cost_usd"] - est) < 1e-6, f"{cid}: {c}"
        assert abs(c["available_for_test_usd"] - float(OUT[cid]["unallocated_budget_usd"])) < 1e-6, f"{cid}"
        assert c["fits_budget"] is fits_b, f"{cid}: fits_budget={c['fits_budget']}"
        assert "fits_deadline" not in c, f"{cid}: unexpected fits_deadline"

    expected_lim = {
        "case_50": (50.0, True, True),
        "case_88": (50.0, False, True),
        "case_138": (46.0, True, True),
        "case_426": (46.0, True, False),
        "case_433": (22.0, True, True),
        "case_459": (22.0, True, False),
    }
    for cid, (est, fits_b, fits_dl) in expected_lim.items():
        c = json.loads(OUT[cid]["comparisons_json"])[0]
        assert abs(c["estimated_cost_usd"] - est) < 1e-6, f"{cid}: {c}"
        assert c["fits_budget"] is fits_b, f"{cid}: fits_budget={c['fits_budget']}"
        assert c.get("fits_deadline") is fits_dl, f"{cid}: fits_deadline={c.get('fits_deadline')}"
    print("[PASS] all 20 test-price and deadline cases verified")

def test_96_analyzed_comparisons():
    cnt = 0
    for cid, row in OUT.items():
        sec_metric = REQS[cid]["secondary_metric"]
        for c in json.loads(row["comparisons_json"]):
            if c.get("status") == "analyzed":
                cnt += 1
                assert len(c["arms"]) == len(set(c["arms"])), f"{cid}: duplicate arms {c['arms']}"
                assert sec_metric in c["finding"], f"{cid}: finding omits {sec_metric}"
    assert cnt == 96, f"expected 96 analyzed, got {cnt}"
    # Specific checks: case_161 & case_58
    f161 = json.loads(OUT["case_161"]["comparisons_json"])[0]["finding"]
    assert "57/545 = 10.46%" in f161 and "FAILS" in f161, f161
    f58 = json.loads(OUT["case_58"]["comparisons_json"])[0]["finding"]
    assert "primary outcomes pending at cutoff" in f58, f58
    dm58 = {m["ad_variant_id"]: m for m in json.loads(OUT["case_58"]["decision_metrics_json"])}
    assert dm58["ad_184"]["primary"]["status"] == "pending", dm58["ad_184"]
    print("[PASS] all 96 analyzed comparisons + case_161 + case_58 verified")

def test_14_multi_delivery_comparisons():
    cases14 = ["case_52", "case_58", "case_107", "case_161", "case_219", "case_355",
               "case_412", "case_449", "case_457", "case_541", "case_565", "case_596", "case_638", "case_639"]
    inelig4 = {"case_52", "case_219", "case_541", "case_596"}
    for cid in cases14:
        c = json.loads(OUT[cid]["comparisons_json"])[0]
        assert c["arms"] == ["arm_01", "arm_02"], f"{cid}: {c['arms']}"
        if cid in inelig4:
            assert "excluded ineligible delivery" in c["finding"], f"{cid}: {c['finding']}"
    print("[PASS] all 14 multi-delivery arm comparisons verified")

def test_11_pending_secondary_cases():
    cases11 = ["case_85", "case_89", "case_128", "case_200", "case_222",
               "case_302", "case_399", "case_437", "case_561", "case_642", "case_643"]
    for cid in cases11:
        allocs = json.loads(OUT[cid]["allocations_json"])
        dm = {(m["ad_variant_id"], m["scope"]["scope_id"]): m for m in json.loads(OUT[cid]["decision_metrics_json"])}
        for a in allocs:
            m = dm[(a["ad_variant_id"], a["scope"]["scope_id"])]
            assert m["secondary"]["status"] == "confirmed" and m["secondary"]["meets_limit"] is True, f"{cid}: funded unconfirmed {a}"
        rat = OUT[cid]["rationale"].lower()
        assert "pending" in rat and "confirmed" in rat, f"{cid}: rationale={OUT[cid]['rationale']}"
    # Specifically verify case_643 excluded ad_191 with worst-case 3% > 2%
    assert "3%" in OUT["case_643"]["rationale"] and "ad_191" not in OUT["case_643"]["allocations_json"]
    print("[PASS] all 11 pending-secondary cases + case_643 worst-case block verified")

def test_24_creative_wording_and_visual_gates():
    for cid, row in OUT.items():
        assert "strongest on-screen action" not in row["creative_recommendations_json"].lower(), f"{cid}: unsupported action claim"
    for cid in ("case_268", "case_627"):
        cr = json.loads(OUT[cid]["creative_recommendations_json"])[0]
        assert cr.get("visual_verification") == "unverified", f"{cid}: {cr}"
        assert "unverified" in cr["reason"].lower(), f"{cid}: {cr}"
    cr638 = json.loads(OUT["case_638"]["creative_recommendations_json"])[0]
    assert cr638.get("visual_verification") == "ocr_verified" and "76%" in cr638["proposed_change"], cr638
    assert json.loads(OUT["case_639"]["allocations_json"]) == [] and float(OUT["case_639"]["unallocated_budget_usd"]) == 150.0
    assert [a["ad_variant_id"] for a in json.loads(OUT["case_78"]["allocations_json"])] == ["ad_219"]
    assert [a["ad_variant_id"] for a in json.loads(OUT["case_588"]["allocations_json"])] == ["ad_218"]
    assert [a["ad_variant_id"] for a in json.loads(OUT["case_241"]["allocations_json"])] == ["ad_211"]
    assert [a["ad_variant_id"] for a in json.loads(OUT["case_579"]["allocations_json"])] == ["ad_210"]
    assert [a["ad_variant_id"] for a in json.loads(OUT["case_452"]["allocations_json"])] == ["ad_72"]
    print("[PASS] 0 'strongest on-screen action' claims + all visual/OCR gate cases verified")

def test_10_net_value_and_10_indivisible_block_cases():
    nv_cases = ["case_59", "case_145", "case_245", "case_282", "case_291",
                "case_343", "case_346", "case_470", "case_518", "case_626"]
    for cid in nv_cases:
        dm = json.loads(OUT[cid]["decision_metrics_json"])
        assert all(m["primary"]["status"] == "confirmed" for m in dm), f"{cid}: {dm}"
        allocs = json.loads(OUT[cid]["allocations_json"])
        if cid == "case_470":
            assert allocs == [] and float(OUT[cid]["unallocated_budget_usd"]) == 135.0
        else:
            assert len(allocs) == 1 and float(OUT[cid]["unallocated_budget_usd"]) == 0.0
    blk_cases = ["case_54", "case_63", "case_197", "case_247", "case_307",
                 "case_308", "case_440", "case_477", "case_520", "case_586"]
    for cid in blk_cases:
        allocs = json.loads(OUT[cid]["allocations_json"])
        assert len(allocs) == 1, f"{cid}: expected single indivisible block, got {allocs}"
    print("[PASS] all 10 net_value cases (incl case_470 negative) + all 10 indivisible blocks verified")

def test_unequal_multi_delivery_pooling_unit():
    # Synthetic unequal multi-delivery arm test: 10/100 (10%) + 0/10 (0%) -> pooled 10/110 = 9.09%, NOT average (5%)
    s = agent._secondary_agg([
        {"metric": "m", "numerator": 10, "denominator": 100, "reported_on": "2026-01-01", "settles_on": None},
        {"metric": "m", "numerator": 0, "denominator": 10, "reported_on": "2026-01-01", "settles_on": None},
    ], "m", "2026-01-05", "<=", 10.0)
    assert s["value"] == 9.09 and s["meets"] is True, s
    print("[PASS] unequal multi-delivery pooling unit test verified")

if __name__ == "__main__":
    test_20_price_and_deadline_cases()
    test_96_analyzed_comparisons()
    test_14_multi_delivery_comparisons()
    test_11_pending_secondary_cases()
    test_24_creative_wording_and_visual_gates()
    test_10_net_value_and_10_indivisible_block_cases()
    test_unequal_multi_delivery_pooling_unit()
    print("\n=== ALL REMEDIATION REGRESSION TESTS PASSED ===")
