#!/usr/bin/env python3
"""Self-contained synthetic offline unit & integration tests (no competition dataset required)."""
from __future__ import annotations

import json
import os
import sqlite3
import sys
import tempfile

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CODE_DIR = os.path.join(REPO_ROOT, "code")
if CODE_DIR not in sys.path:
    sys.path.insert(0, CODE_DIR)

import agent  # noqa: E402
import creative_inspector  # noqa: E402
import da_evidence  # noqa: E402
import evaluate  # noqa: E402


def _make_db(path: str, schema: str, rows: list[tuple], cols: list[str]) -> None:
    con = sqlite3.connect(path)
    con.execute(schema)
    q = ",".join("?" for _ in cols)
    con.executemany(f"INSERT INTO {schema.split()[2].split('(')[0]} ({','.join(cols)}) VALUES ({q})", rows)
    con.commit()
    con.close()


def _build_synthetic_dataset(ds_dir: str) -> str:
    os.makedirs(os.path.join(ds_dir, "campaign_briefs"), exist_ok=True)
    os.makedirs(os.path.join(ds_dir, "media"), exist_ok=True)
    with open(os.path.join(ds_dir, "campaign_briefs", "demo.md"), "w", encoding="utf-8") as f:
        f.write("# Demo Campaign\n- **Campaign ID**: `camp_synth`\n")

    # Create a tiny deterministic synthetic image
    from PIL import Image
    img_rel = "media/demo_light.png"
    im = Image.new("RGB", (64, 64), (210, 210, 210))
    im.save(os.path.join(ds_dir, img_rel))

    _make_db(
        os.path.join(ds_dir, "ads.sqlite"),
        "CREATE TABLE ads (ad_id TEXT, campaign_id TEXT, ad_copy TEXT, cta TEXT, media_path TEXT, ad_source TEXT, brand TEXT)",
        [
            ("ad_s1", "camp_synth", "Confirmed fast delivery.", "Shop Now", img_rel, "campaign", "Demo"),
            ("ad_s2", "camp_synth", "Alternative creative.", "Learn More", img_rel, "campaign", "Demo"),
        ],
        ["ad_id", "campaign_id", "ad_copy", "cta", "media_path", "ad_source", "brand"],
    )
    _make_db(
        os.path.join(ds_dir, "case_scopes.sqlite"),
        "CREATE TABLE case_scopes (scope_id TEXT, case_id TEXT, country TEXT, region TEXT, audience TEXT, platform TEXT, channel TEXT, device TEXT, os TEXT, language TEXT, age_band TEXT, eligible INTEGER, max_spend_usd REAL)",
        [
            ("sc_1", "case_synth_1", "US", "West", "Buyers", "Meta", "feed", "mobile", "iOS", "en", "25-34", 1, 100.0),
            ("sc_inelig", "case_synth_1", "US", "East", "Buyers", "Meta", "feed", "mobile", "iOS", "en", "25-34", 0, 100.0),
        ],
        ["scope_id", "case_id", "country", "region", "audience", "platform", "channel", "device", "os", "language", "age_band", "eligible", "max_spend_usd"],
    )
    _make_db(
        os.path.join(ds_dir, "delivery_report.sqlite"),
        "CREATE TABLE delivery_report (delivery_id TEXT, scope_id TEXT, ad_id TEXT, delivery_date TEXT, spend_usd REAL, impressions INTEGER, clicks INTEGER, interactions INTEGER, video_starts INTEGER)",
        [
            ("del_1", "sc_1", "ad_s1", "2026-08-10", 40.0, 1000, 50, 60, 0),
            ("del_future", "sc_1", "ad_s2", "2026-08-25", 20.0, 500, 30, 35, 0),  # after as_of
        ],
        ["delivery_id", "scope_id", "ad_id", "delivery_date", "spend_usd", "impressions", "clicks", "interactions", "video_starts"],
    )
    _make_db(
        os.path.join(ds_dir, "outcome_reports.sqlite"),
        "CREATE TABLE outcome_reports (report_id TEXT, delivery_id TEXT, event TEXT, stage TEXT, count INTEGER, reported_on TEXT, settles_on TEXT, measurement_definition TEXT)",
        [
            ("out_snap1", "del_1", "confirmed_order", "outcome", 12, "2026-08-11", "2026-08-12", "Preliminary snapshot"),
            ("out_snap2", "del_1", "confirmed_order", "outcome", 10, "2026-08-13", "2026-08-14", "Signed review replacing the cumulative snapshot."),
            ("out_fut", "del_1", "confirmed_order", "outcome", 99, "2026-08-20", "2026-08-21", "Future report"),
        ],
        ["report_id", "delivery_id", "event", "stage", "count", "reported_on", "settles_on", "measurement_definition"],
    )
    _make_db(
        os.path.join(ds_dir, "secondary_reports.sqlite"),
        "CREATE TABLE secondary_reports (report_id TEXT, delivery_id TEXT, metric TEXT, numerator REAL, denominator REAL, window_days INTEGER, reported_on TEXT, settles_on TEXT)",
        [
            ("sec_old", "del_1", "return_rate", 1.0, 100.0, 7, "2026-08-11", "2026-08-12"),
            ("sec_rev", "del_1", "return_rate", 4.0, 100.0, 7, "2026-08-13", "2026-08-14"),
        ],
        ["report_id", "delivery_id", "metric", "numerator", "denominator", "window_days", "reported_on", "settles_on"],
    )
    _make_db(
        os.path.join(ds_dir, "ad_limits.sqlite"),
        "CREATE TABLE ad_limits (limit_id TEXT, scope_id TEXT, ad_id TEXT, max_spend_usd REAL, remaining_capacity REAL, effective_on TEXT, reported_on TEXT, reason TEXT)",
        [
            ("lim_ok", "sc_1", "ad_s1", 80.0, 5, "2026-08-12", "2026-08-12", "Signed ceiling"),
            ("lim_fut", "sc_1", "ad_s1", 500.0, 50, "2026-08-20", "2026-08-20", "Future relaxation"),
        ],
        ["limit_id", "scope_id", "ad_id", "max_spend_usd", "remaining_capacity", "effective_on", "reported_on", "reason"],
    )
    _make_db(
        os.path.join(ds_dir, "ab_tests.sqlite"),
        "CREATE TABLE ab_tests (comparison_id TEXT, arm_id TEXT, delivery_id TEXT, assignment_method TEXT, changed_element TEXT, held_fixed TEXT, reported_on TEXT)",
        [],
        ["comparison_id", "arm_id", "delivery_id", "assignment_method", "changed_element", "held_fixed", "reported_on"],
    )
    _make_db(
        os.path.join(ds_dir, "video_segment_metrics.sqlite"),
        "CREATE TABLE video_segment_metrics (segment_report_id TEXT, delivery_id TEXT, segment_start_ms INTEGER, segment_end_ms INTEGER, playbacks_at_start INTEGER, playbacks_at_end INTEGER, cta_clicks INTEGER, reported_on TEXT)",
        [],
        ["segment_report_id", "delivery_id", "segment_start_ms", "segment_end_ms", "playbacks_at_start", "playbacks_at_end", "cta_clicks", "reported_on"],
    )
    req_csv = os.path.join(ds_dir, "marketing_requests.csv")
    with open(req_csv, "w", encoding="utf-8", newline="\n") as f:
        f.write(
            "case_id,campaign_id,question,as_of,decision_deadline,budget_usd,objective,success_event,outcome_value_usd,incentive_cost_usd,secondary_metric,secondary_operator,secondary_limit_pct\n"
            'case_synth_1,camp_synth,"Test allocation.",2026-08-15,2026-08-20,100.0,cost_per_outcome,confirmed_order,,,return_rate,<=,8.0\n'
        )
    return req_csv


def run_all() -> None:
    tmp_ds = tempfile.mkdtemp(prefix="orch_synth_ds_")
    req_csv = _build_synthetic_dataset(tmp_ds)

    # Point data modules strictly at temporary synthetic directory
    for k in list(da_evidence._DB_CONNECTIONS.keys()):
        try:
            da_evidence._DB_CONNECTIONS[k].close()
        except Exception:
            pass
    da_evidence._DB_CONNECTIONS.clear()
    da_evidence._CAMPAIGN_BRIEF_MAP = None
    da_evidence.DATASET_DIR = tmp_ds
    for name in da_evidence.DB_FILES:
        da_evidence.DB_FILES[name] = os.path.join(tmp_ds, f"{name}.sqlite")
    agent.DATASET_DIR = tmp_ds
    agent._ADS_BY_CAMPAIGN.clear()
    agent._BRIEF_CACHE.clear()
    creative_inspector.DATASET_DIR = tmp_ds
    creative_inspector._CACHE.clear()
    creative_inspector._SEG_CACHE.clear()
    evaluate.DATASET_DIR = tmp_ds

    out_csv = os.path.join(tmp_ds, "out.csv")
    trace_p = os.path.join(tmp_ds, "trace.jsonl")
    agent.run_agent(input_csv=req_csv, output_csv=out_csv, trace_path=trace_p)

    # Evaluate independently on synthetic dataset
    idx = evaluate.load_inputs()
    res = evaluate.evaluate(out_csv, idx)
    assert res["counts"]["pass"] == 1 and res["counts"]["fail"] == 0 and res["counts"]["incomplete"] == 0, res

    import csv
    row = next(csv.DictReader(open(out_csv, encoding="utf-8")))
    allocs = json.loads(row["allocations_json"])
    dm = json.loads(row["decision_metrics_json"])

    # 1. Future ad_limit ($500) ignored -> cap $80 enforced -> $80 funded, $20 unallocated
    assert len(allocs) == 1 and allocs[0]["allocation_usd"] == 80.0, allocs
    assert float(row["unallocated_budget_usd"]) == 20.0
    # 2. Replacing outcome snapshot yields 10 (not 12+10 or +99 future)
    assert len(dm) == 1 and dm[0]["qualifying_outcomes"] == 10, dm
    # 3. Same-denominator secondary cohort revision keeps latest 4.0% (not 1%+4% = 2.5%)
    assert dm[0]["secondary"]["value"] == 4.0, dm
    # 4. Synthetic image inspected via Pillow
    cre = json.loads(row["creative_recommendations_json"])
    assert cre[0]["reference"] == "media/demo_light.png", cre

    # 5. Pure water-fill scope cap check
    f_cands = [
        ({"ad_id": "a1", "scope_id": "s1", "cap": 100.0, "scope": {"max_spend_usd": 90.0}}, 2.0),
        ({"ad_id": "a2", "scope_id": "s1", "cap": 100.0, "scope": {"max_spend_usd": 90.0}}, 1.0),
    ]
    wm = agent._water_fill(200.0, f_cands)
    assert abs(sum(wm.values()) - 90.0) < 1e-6, wm

    print("OFFLINE SYNTHETIC TESTS PASSED: 5/5 core checks verified without competition dataset.")


if __name__ == "__main__":
    run_all()
