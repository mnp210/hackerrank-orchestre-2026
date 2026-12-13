"""Independent end-to-end test suite for HackerRank Orchestrate Dec 2026."""
import csv
import json
import os
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "code"))

import agent
import evaluate
import creative_inspector

results = []

def run_test(name, fn):
    try:
        fn()
        results.append((name, "PASS", ""))
        print(f"[PASS] {name}")
    except AssertionError as e:
        results.append((name, "FAIL", str(e)))
        print(f"[FAIL] {name}: {e}")
    except Exception as e:
        results.append((name, "ERROR", f"{type(e).__name__}: {e}"))
        print(f"[ERROR] {name}: {type(e).__name__}: {e}")

# 1. Input validation
def test_empty_request():
    out = agent.process_request({})
    assert out["case_id"] == "case_XX"
    assert float(out["unallocated_budget_usd"]) == 0.0
    assert json.loads(out["allocations_json"]) == []

def test_missing_fields_and_invalid_budget():
    out = agent.process_request({"case_id": "case_bad", "budget_usd": "not_a_number"})
    assert float(out["unallocated_budget_usd"]) == 0.0
    assert json.loads(out["allocations_json"]) == []

def test_negative_budget():
    out = agent.process_request({
        "case_id": "case_01", "campaign_id": "campaign_03",
        "as_of": "2026-06-05", "budget_usd": "-50", "objective": "cost_per_outcome"
    })
    assert float(out["unallocated_budget_usd"]) == 0.0
    assert json.loads(out["allocations_json"]) == []

def test_unknown_campaign_id():
    out = agent.process_request({
        "case_id": "case_999999", "campaign_id": "campaign_unknown",
        "as_of": "2026-06-05", "budget_usd": "100", "objective": "cost_per_outcome"
    })
    assert float(out["unallocated_budget_usd"]) == 100.0
    assert json.loads(out["allocations_json"]) == []

# 2. Temporal & Evidence Retrieval
def test_future_delivery_cutoff():
    # case_01 with as_of way in the past (2020-01-01) -> no deliveries
    out = agent.process_request({
        "case_id": "case_01", "campaign_id": "campaign_03",
        "as_of": "2020-01-01", "budget_usd": "100", "objective": "cost_per_outcome"
    })
    assert float(out["unallocated_budget_usd"]) == 100.0
    assert json.loads(out["allocations_json"]) == []

def test_future_ad_limits_leakage():
    # case_50 has as_of=2026-01-27, ad-limit_10 (2026-01-26) max_spend=47, ad-limit_11 (2026-01-28) max_spend=42
    # Check whether agent.py filters ad-limit_11 (future!)
    reqs = {r["case_id"]: r for r in agent.parse_marketing_requests()}
    r50 = reqs["case_50"]
    ev = agent.build_candidates(agent.parse_request_row(r50))
    c_ad01 = [c for c in ev["candidates"] if c["ad_id"] == "ad_01" and c["scope_id"] == "scope_287"]
    assert len(c_ad01) == 1
    cap = c_ad01[0]["cap"]
    assert cap == 47.0, f"Temporal leakage! Expected cap=47.0 (as_of=2026-01-27), got cap={cap} (leaked 2026-01-28 limit)"

# 3. Allocation edge cases
def test_zero_budget():
    out = agent.process_request({
        "case_id": "case_01", "campaign_id": "campaign_03",
        "as_of": "2026-06-05", "budget_usd": "0", "objective": "cost_per_outcome"
    })
    assert json.loads(out["allocations_json"]) == []
    assert float(out["unallocated_budget_usd"]) == 0.0

def test_water_fill_caps():
    c1 = {"ad_id": "a1", "scope_id": "s1", "scope": {"max_spend_usd": 50.0}, "cap": 40.0}
    c2 = {"ad_id": "a2", "scope_id": "s1", "scope": {"max_spend_usd": 50.0}, "cap": 40.0}
    c3 = {"ad_id": "a3", "scope_id": "s2", "scope": {"max_spend_usd": 30.0}, "cap": 100.0}
    alloc = agent._water_fill(200.0, [(c1, 1.0), (c2, 1.0), (c3, 1.0)])
    rows, unalloc = agent._finalize_allocations(200.0, [(c1, alloc[id(c1)]), (c2, alloc[id(c2)]), (c3, alloc[id(c3)])])
    s1_sum = sum(r["allocation_usd"] for r in rows if r["scope"]["scope_id"] == "s1")
    s2_sum = sum(r["allocation_usd"] for r in rows if r["scope"]["scope_id"] == "s2")
    assert s1_sum <= 50.0 + 1e-6, f"s1 exceeded cap: {s1_sum}"
    assert s2_sum <= 30.0 + 1e-6, f"s2 exceeded cap: {s2_sum}"
    assert round(s1_sum + s2_sum + unalloc, 2) == 200.0

def test_fulfillment_capacity_zero():
    cap, _ = agent._capacity({"max_spend_usd": 100.0}, {"max_spend_usd": 50.0, "remaining_capacity": 0}, 100.0)
    assert cap == 0.0

def test_fulfillment_capacity_units_not_dollars():
    cap, _ = agent._capacity({"max_spend_usd": 100.0}, {"max_spend_usd": 60.0, "remaining_capacity": 12}, 100.0)
    assert cap == 60.0

# 4. Metrics & Secondary aggregation edge cases
def test_secondary_null_and_zero_den():
    # Null numerator must not become 0
    s_null = agent._secondary_agg(
        [{"metric": "m", "numerator": None, "denominator": 100, "reported_on": "2026-01-01", "settles_on": None}],
        "m", "2026-01-05", "<=", 10.0
    )
    assert s_null["value"] is None and s_null["status"] == "pending"

    # Zero denominator must be unavailable, not 0
    s_zero = agent._secondary_agg(
        [{"metric": "m", "numerator": 0, "denominator": 0, "reported_on": "2026-01-01", "settles_on": None}],
        "m", "2026-01-05", "<=", 10.0
    )
    assert s_zero["value"] is None and s_zero["status"] == "unavailable"

    # Unsettled row (settles_on > as_of) must be pending
    s_unset = agent._secondary_agg(
        [{"metric": "m", "numerator": 5, "denominator": 100, "reported_on": "2026-01-01", "settles_on": "2026-01-10"}],
        "m", "2026-01-05", "<=", 10.0
    )
    assert s_unset["value"] is None and s_unset["status"] == "pending"

def test_net_value_negative_and_missing():
    cand = {"cap": 100.0, "spend_hist": 100.0, "qual_settled": 10, "cpo": 10.0,
            "ad_id": "ad_01", "secondary": {"status": "confirmed", "meets": True}}
    req_neg = {"objective": "net_value", "secondary_metric": "m", "secondary_limit_pct": 10.0, "incentive_cost_usd": 2.0}
    d_neg = agent._candidate_decision(req_neg, cand, {"ad_01": 5.0})  # net_per_unit=3 < cpo=10 -> negative
    assert not d_neg["fund"]

    d_miss = agent._candidate_decision(req_neg, cand, None)
    assert not d_miss["fund"]

    d_pos = agent._candidate_decision(req_neg, cand, {"ad_01": 25.0})  # net_per_unit=23 > cpo=10 -> positive
    assert d_pos["fund"] and d_pos["weight"] > 0

def test_small_sample_blocked():
    cand = {"cap": 100.0, "spend_hist": 100.0, "qual_settled": 7, "cpo": 14.29,
            "ad_id": "ad_01", "secondary": {"status": "confirmed", "meets": True}}
    req = {"objective": "cost_per_outcome", "secondary_metric": "m", "secondary_limit_pct": 10.0}
    d = agent._candidate_decision(req, cand, None)
    assert not d["fund"]

# 5. Output & Evaluator edge cases
def test_evaluator_catches_bad_header_and_duplicates():
    idx = evaluate.load_inputs()
    tmp = tempfile.mkdtemp()
    bad_csv = os.path.join(tmp, "bad.csv")
    with open(bad_csv, "w", encoding="utf-8", newline="\n") as f:
        f.write("wrong_col,allocations_json,unallocated_budget_usd,decision_metrics_json,creative_recommendations_json,comparisons_json,evidence_refs_json,rationale\n")
        f.write("case_01,[],100,[],[],[],[],test\n")
    res = evaluate.evaluate(bad_csv, idx)
    g = {x["check"]: x["status"] for x in res["global_checks"]}
    assert g["output_header"] == "fail"
    assert g["case_coverage"] == "fail"

# 6. Creative inspector segment cache bug
def test_creative_cache_segment_isolation():
    creative_inspector._CACHE.clear()
    # Pick any real video from dataset
    mp = "media/starbucks/payment-and-rewards-1154833236943632.mp4"
    r1 = creative_inspector.inspect_media(mp, segments=[{"segment_report_id": "seg_1", "segment_start_ms": 0, "segment_end_ms": 3000, "cta_clicks": 5}])
    r2 = creative_inspector.inspect_media(mp, segments=[{"segment_report_id": "seg_2", "segment_start_ms": 5000, "segment_end_ms": 10000, "cta_clicks": 10}])
    assert len(r2["segment_evidence"]) == 1 and r2["segment_evidence"][0]["segment_report_id"] == "seg_2", \
        f"Cache collision! r2 returned segment_evidence from r1: {r2['segment_evidence']}"

# 7. Determinism
def test_determinism_single_case():
    reqs = agent.parse_marketing_requests()
    r1 = agent.process_request(reqs[0])
    r2 = agent.process_request(reqs[0])
    assert r1 == r2

for name, fn in [
    ("empty_request", test_empty_request),
    ("missing_fields_invalid_budget", test_missing_fields_and_invalid_budget),
    ("negative_budget", test_negative_budget),
    ("unknown_campaign_id", test_unknown_campaign_id),
    ("future_delivery_cutoff", test_future_delivery_cutoff),
    ("future_ad_limits_leakage", test_future_ad_limits_leakage),
    ("zero_budget", test_zero_budget),
    ("water_fill_caps", test_water_fill_caps),
    ("fulfillment_capacity_zero", test_fulfillment_capacity_zero),
    ("fulfillment_capacity_units", test_fulfillment_capacity_units_not_dollars),
    ("secondary_null_and_zero_den", test_secondary_null_and_zero_den),
    ("net_value_negative_and_missing", test_net_value_negative_and_missing),
    ("small_sample_blocked", test_small_sample_blocked),
    ("evaluator_bad_header_and_coverage", test_evaluator_catches_bad_header_and_duplicates),
    ("creative_cache_segment_isolation", test_creative_cache_segment_isolation),
    ("determinism_single_case", test_determinism_single_case),
]:
    run_test(name, fn)

passed = sum(1 for _, s, _ in results if s == "PASS")
print(f"\nSummary: {passed}/{len(results)} passed")
