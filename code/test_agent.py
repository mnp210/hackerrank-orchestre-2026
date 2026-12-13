#!/usr/bin/env python
"""Tests for the allocation agent (no pytest required).

    python code/test_agent.py            # fast tests
    python code/test_agent.py --full     # also run the full 500-request workload

Every assertion is about behaviour the challenge checks: safe parsing, budget
reconciliation, schema/JSON validity, honest refusal when evidence is missing,
and determinism.
"""

from __future__ import annotations

import csv
import io
import json
import os
import sys
import tempfile

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(BASE_DIR)
sys.path.insert(0, BASE_DIR)

import agent  # noqa: E402

DATA = os.path.join(REPO_ROOT, "dataset", "marketing_requests.csv")


def _row(**over):
    row = {
        "case_id": "case_01",
        "campaign_id": "campaign_03",
        "question": "test question",
        "as_of": "2026-06-05",
        "decision_deadline": "2026-06-07",
        "budget_usd": "180.0",
        "objective": "cost_per_outcome",
        "success_event": "first_fulfilled_attributed_app_order",
        "outcome_value_usd": "",
        "incentive_cost_usd": "",
        "secondary_metric": "seven_day_uninstall_rate",
        "secondary_operator": "<=",
        "secondary_limit_pct": "10.0",
    }
    row.update(over)
    return row


def test_parse_defaults():
    """Missing and empty fields fall back safely."""
    r = agent.parse_request_row({})
    assert r["case_id"] == "case_XX"
    assert r["budget_usd"] == 0.0
    assert r["secondary_limit_pct"] == 10.0

    r = agent.parse_request_row(_row(outcome_value_usd="", incentive_cost_usd=""))
    assert r["case_id"] == "case_01"
    assert r["budget_usd"] == 180.0
    assert r["outcome_value_usd"] is None
    assert r["incentive_cost_usd"] is None


def _check_record(rec, budget, objective, secondary):
    assert list(rec.keys()) == agent.OUTPUT_COLUMNS
    for field in ("allocations_json", "decision_metrics_json",
                  "creative_recommendations_json", "comparisons_json",
                  "evidence_refs_json"):
        val = json.loads(rec[field])
        assert isinstance(val, list), f"{field} is not a list"
    allocated = sum(a["allocation_usd"] for a in json.loads(rec["allocations_json"]))
    unallocated = float(rec["unallocated_budget_usd"])
    assert allocated >= 0 and unallocated >= -1e-9
    assert abs(allocated + unallocated - budget) <= 0.011, \
        f"budget not reconciled: {allocated} + {unallocated} != {budget}"
    assert rec["rationale"].strip()
    assert len(rec["rationale"]) <= 900
    for a in json.loads(rec["allocations_json"]):
        assert a["allocation_usd"] > 0
        assert a["ad_variant_id"].startswith("ad_")
        assert a["scope"]["scope_id"].startswith("scope_")
    for m in json.loads(rec["decision_metrics_json"]):
        assert m["primary"]["name"] == objective
        assert m["secondary"]["name"] == secondary


def test_real_request():
    """A real dataset row produces a reconciled, contract-shaped record."""
    with open(DATA, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    row = rows[0]
    req = agent.parse_request_row(row)
    rec = agent.process_request(row)
    _check_record(rec, req["budget_usd"], req["objective"], req["secondary_metric"])
    # a funded plan must cite real evidence
    if json.loads(rec["allocations_json"]):
        assert json.loads(rec["evidence_refs_json"]), "funded plan without evidence refs"


def test_missing_evidence_is_honest():
    """An impossible request spends nothing and says so."""
    budget = 50.0
    row = _row(case_id="case_999", campaign_id="campaign_01", budget_usd=str(budget),
               success_event="seven_day_uninstall_rate", as_of="2026-01-01")
    rec = agent.process_request(row)
    allocs = json.loads(rec["allocations_json"])
    assert allocs == [], f"expected no spend, got {allocs}"
    assert abs(float(rec["unallocated_budget_usd"]) - budget) <= 0.011
    assert "unallocated" in rec["rationale"].lower()


def test_deterministic():
    """The same request produces byte-identical output (no hidden randomness)."""
    with open(DATA, encoding="utf-8", newline="") as f:
        row = next(csv.DictReader(f))
    a = agent.process_request(row)
    b = agent.process_request(row)
    assert a == b


def test_full_run():
    """Full workload: 500 rows, contract header, evaluator-friendly JSON."""
    out = os.path.join(tempfile.mkdtemp(), "output.csv")
    try:
        agent.run_agent(DATA, out)
        with open(out, encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            assert reader.fieldnames == agent.OUTPUT_COLUMNS
            n = 0
            for rec in reader:
                n += 1
                assert rec["rationale"].strip()
                for field in ("allocations_json", "decision_metrics_json",
                              "creative_recommendations_json", "comparisons_json",
                              "evidence_refs_json"):
                    assert isinstance(json.loads(rec[field]), list)
        assert n == 500, f"expected 500 rows, got {n}"
    finally:
        if os.path.exists(out):
            os.unlink(out)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    tests = [test_parse_defaults, test_real_request, test_missing_evidence_is_honest,
             test_deterministic]
    if "--full" in argv:
        tests.append(test_full_run)
    print(f"=== Agent tests ({len(tests)}) ===")
    for t in tests:
        t()
        print(f"  [pass] {t.__name__}")
    print("=== all agent tests passed ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())
