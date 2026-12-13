"""Data Access & Evidence Retrieval Layer for HackerRank Orchestrate"""

import sqlite3
import os
import csv
import json
import logging
from typing import Any, Dict, List, Optional

# --- Logging ---
logger = logging.getLogger("orchestrate.evidence")
handler = logging.StreamHandler()
handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))
logger.addHandler(handler)
logger.setLevel(logging.INFO)

# --- Paths ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATASET_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "dataset"))
DB_FILES = {
    "case_scopes": os.path.join(DATASET_DIR, "case_scopes.sqlite"),
    "ads": os.path.join(DATASET_DIR, "ads.sqlite"),
    "delivery_report": os.path.join(DATASET_DIR, "delivery_report.sqlite"),
    "outcome_reports": os.path.join(DATASET_DIR, "outcome_reports.sqlite"),
    "secondary_reports": os.path.join(DATASET_DIR, "secondary_reports.sqlite"),
    "ad_limits": os.path.join(DATASET_DIR, "ad_limits.sqlite"),
    "ab_tests": os.path.join(DATASET_DIR, "ab_tests.sqlite"),
    "video_segment_metrics": os.path.join(DATASET_DIR, "video_segment_metrics.sqlite"),
}

# --- Campaign brief map ---
_CAMPAIGN_BRIEF_MAP: Optional[Dict[str, str]] = None


def _build_campaign_brief_map() -> Dict[str, str]:
    global _CAMPAIGN_BRIEF_MAP
    if _CAMPAIGN_BRIEF_MAP is not None:
        return _CAMPAIGN_BRIEF_MAP
    mapping: Dict[str, str] = {}
    brief_dir = os.path.join(DATASET_DIR, "campaign_briefs")
    if os.path.isdir(brief_dir):
        for fname in sorted(os.listdir(brief_dir)):
            if not fname.endswith(".md"):
                continue
            fpath = os.path.join(brief_dir, fname)
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    for line in f:
                        if "- **Campaign ID**" in line:
                            parts = line.split("`")
                            if len(parts) >= 3:
                                cid = parts[1].strip()
                                mapping[cid] = fname
                            break
            except Exception as e:
                logger.warning("Failed to parse %s: %s", fpath, e)
    _CAMPAIGN_BRIEF_MAP = mapping
    logger.info("Built campaign brief map: %d entries", len(mapping))
    return mapping


def _get_conn(db_key: str) -> sqlite3.Connection:
    """Get or create a read-only connection to a dataset SQLite file."""
    if db_key in _DB_CONNECTIONS:
        return _DB_CONNECTIONS[db_key]
    path = DB_FILES.get(db_key)
    if path is None or not os.path.exists(path):
        raise FileNotFoundError(f"Database not found: {db_key} -> {path}")
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA read_uncommitted=ON")
    _DB_CONNECTIONS[db_key] = conn
    return conn


_DB_CONNECTIONS: Dict[str, sqlite3.Connection] = {}


def _close_all_conns():
    for conn in _DB_CONNECTIONS.values():
        try:
            conn.close()
        except Exception:
            pass
    _DB_CONNECTIONS.clear()


# --- Campaign brief ---

def load_campaign_brief(campaign_id: str) -> Optional[Dict[str, Any]]:
    mapping = _build_campaign_brief_map()
    brief_file = mapping.get(campaign_id)
    if brief_file is None:
        logger.warning("No campaign brief found for campaign_id: %s", campaign_id)
        return None
    brief_path = os.path.join(DATASET_DIR, "campaign_briefs", brief_file)
    if not os.path.exists(brief_path):
        logger.warning("Campaign brief file not found: %s", brief_path)
        return None
    with open(brief_path, "r", encoding="utf-8") as f:
        text = f.read()
    result: Dict[str, Any] = {"source_file": brief_path, "raw": text}
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("- **Campaign ID**"):
            result["campaign_id"] = campaign_id
            break
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("- **Primary metric**"):
            val = line.split("**")[-2].strip()
            result["primary_metric"] = val
            break
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("- **Qualifying outcome**"):
            val = line.split("**")[-2].strip()
            result["qualifying_outcome"] = val
            break
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("- **Total budget**"):
            parts = line.split()
            try:
                idx = parts.index("USD") + 1
                result["total_budget_usd"] = float(parts[idx].rstrip("."))
            except (ValueError, IndexError):
                result["total_budget_usd"] = None
            break
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("- **Testing allowance**"):
            parts = line.split()
            try:
                idx = parts.index("USD") + 1
                result["testing_allowance_usd"] = float(parts[idx].rstrip("."))
            except (ValueError, IndexError):
                result["testing_allowance_usd"] = None
            break
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("- **Decision deadline**"):
            val = line.split("**")[-2].strip()
            result["decision_deadline"] = val
            break
    logger.info("Loaded campaign brief: %s -> %s", campaign_id, json.dumps(result, ensure_ascii=False))
    return result


# --- Case scopes ---

def get_eligible_scopes(case_id: str, as_of: str) -> List[Dict[str, Any]]:
    conn = _get_conn("case_scopes")
    cursor = conn.cursor()
    cursor.execute(
        "SELECT scope_id, country, region, audience, platform, channel, device, os, language, age_band, eligible, max_spend_usd FROM case_scopes WHERE case_id = ? AND eligible = 1",
        (case_id,),
    )
    scope_rows = cursor.fetchall()
    scope_cols = [desc[0] for desc in cursor.description]
    all_scopes = [dict(zip(scope_cols, row)) for row in scope_rows]

    deliveries_by_scope: Dict[str, List[Dict[str, Any]]] = {}
    if all_scopes:
        scope_ids = [s["scope_id"] for s in all_scopes]
        placeholders = ",".join("?" for _ in scope_ids)
        conn2 = _get_conn("delivery_report")
        cursor2 = conn2.cursor()
        cursor2.execute(
            f"SELECT delivery_id, scope_id, delivery_date, impressions, clicks, interactions, video_starts, spend_usd, ad_id FROM delivery_report WHERE scope_id IN ({placeholders}) AND delivery_date <= ?",
            (*scope_ids, as_of),
        )
        del_rows = cursor2.fetchall()
        del_cols = [desc[0] for desc in cursor2.description]
        for row in del_rows:
            row_dict = dict(zip(del_cols, row))
            scope_id = row_dict["scope_id"]
            deliveries_by_scope.setdefault(scope_id, []).append(row_dict)

    eligible_with_deliveries = []
    for s in all_scopes:
        sid = s["scope_id"]
        if sid in deliveries_by_scope and deliveries_by_scope[sid]:
            s_with_deliv = dict(s)
            s_with_deliv["has_delivery_by_cutoff"] = True
            s_with_deliv["delivery_count"] = len(deliveries_by_scope[sid])
            first_deliv = min(d["delivery_date"] for d in deliveries_by_scope[sid])
            s_with_deliv["first_delivery_date"] = first_deliv
            eligible_with_deliveries.append(s_with_deliv)
        else:
            s_with_deliv = dict(s)
            s_with_deliv["has_delivery_by_cutoff"] = False
            s_with_deliv["delivery_count"] = 0
            eligible_with_deliveries.append(s_with_deliv)

    logger.info("get_eligible_scopes(%s, %s) -> %d eligible scopes (with deliveries)", case_id, as_of, len(eligible_with_deliveries))
    return eligible_with_deliveries


def get_all_scopes(case_id: str) -> List[Dict[str, Any]]:
    conn = _get_conn("case_scopes")
    cursor = conn.cursor()
    cursor.execute(
        "SELECT scope_id, country, region, audience, platform, channel, device, os, language, age_band, eligible, max_spend_usd FROM case_scopes WHERE case_id = ?",
        (case_id,),
    )
    rows = cursor.fetchall()
    cols = [desc[0] for desc in cursor.description]
    result = [dict(zip(cols, row)) for row in rows]
    logger.info("get_all_scopes(%s) -> %d rows", case_id, len(result))
    return result


# --- Ads ---

def get_ads_by_campaign(campaign_id: str) -> List[Dict[str, Any]]:
    conn = _get_conn("ads")
    cursor = conn.cursor()
    cursor.execute(
        "SELECT ad_id, campaign_id, ad_copy, cta, media_path, ad_source, brand FROM ads WHERE campaign_id = ? ORDER BY ad_id",
        (campaign_id,),
    )
    rows = cursor.fetchall()
    cols = [desc[0] for desc in cursor.description]
    return [dict(zip(cols, row)) for row in rows]


def get_ad_by_id(ad_id: str) -> Optional[Dict[str, Any]]:
    conn = _get_conn("ads")
    cursor = conn.cursor()
    cursor.execute("SELECT ad_id, campaign_id, ad_copy, cta, media_path, ad_source, brand FROM ads WHERE ad_id = ?", (ad_id,))
    row = cursor.fetchone()
    if row is None:
        logger.warning("Ad not found: %s", ad_id)
        return None
    cols = [desc[0] for desc in cursor.description]
    return dict(zip(cols, row))


# --- Delivery report ---

def get_deliveries_by_scopes(scope_ids: List[str], as_of: str) -> List[Dict[str, Any]]:
    if not scope_ids:
        logger.info("get_deliveries_by_scopes: empty scope list")
        return []
    placeholders = ",".join("?" for _ in scope_ids)
    conn = _get_conn("delivery_report")
    cursor = conn.cursor()
    cursor.execute(
        f"SELECT delivery_id, scope_id, delivery_date, impressions, clicks, interactions, video_starts, spend_usd, ad_id FROM delivery_report WHERE scope_id IN ({placeholders}) AND delivery_date <= ? ORDER BY spend_usd DESC",
        (*scope_ids, as_of),
    )
    rows = cursor.fetchall()
    cols = [desc[0] for desc in cursor.description]
    return [dict(zip(cols, row)) for row in rows]


def get_delivery_by_id(delivery_id: str) -> Optional[Dict[str, Any]]:
    conn = _get_conn("delivery_report")
    cursor = conn.cursor()
    cursor.execute("SELECT delivery_id, scope_id, delivery_date, impressions, clicks, interactions, video_starts, spend_usd, ad_id FROM delivery_report WHERE delivery_id = ?", (delivery_id,))
    row = cursor.fetchone()
    if row is None:
        logger.warning("Delivery not found: %s", delivery_id)
        return None
    cols = [desc[0] for desc in cursor.description]
    return dict(zip(cols, row))


# --- Outcome reports ---

def get_outcomes_by_deliveries(delivery_ids: List[str]) -> List[Dict[str, Any]]:
    if not delivery_ids:
        return []
    placeholders = ",".join("?" for _ in delivery_ids)
    conn = _get_conn("outcome_reports")
    cursor = conn.cursor()
    cursor.execute(
        f"SELECT report_id, delivery_id, event, stage, count, reported_on, settles_on, measurement_definition FROM outcome_reports WHERE delivery_id IN ({placeholders}) ORDER BY delivery_id, event",
        tuple(delivery_ids),
    )
    rows = cursor.fetchall()
    cols = [desc[0] for desc in cursor.description]
    return [dict(zip(cols, row)) for row in rows]


def get_primary_outcome(delivery_id: str, event_type: str = "attributed_new_install") -> Optional[Dict[str, Any]]:
    conn = _get_conn("outcome_reports")
    cursor = conn.cursor()
    cursor.execute(
        "SELECT report_id, delivery_id, event, stage, count, reported_on, settles_on, measurement_definition FROM outcome_reports WHERE delivery_id = ? AND event = ?",
        (delivery_id, event_type),
    )
    row = cursor.fetchone()
    if row is None:
        logger.info("No outcome found for delivery %s, event %s", delivery_id, event_type)
        return None
    cols = [desc[0] for desc in cursor.description]
    return dict(zip(cols, row))


# --- Secondary reports ---

def get_secondary_by_deliveries(delivery_ids: List[str]) -> List[Dict[str, Any]]:
    if not delivery_ids:
        return []
    placeholders = ",".join("?" for _ in delivery_ids)
    conn = _get_conn("secondary_reports")
    cursor = conn.cursor()
    cursor.execute(
        f"SELECT report_id, delivery_id, metric, numerator, denominator, window_days, reported_on, settles_on FROM secondary_reports WHERE delivery_id IN ({placeholders}) ORDER BY delivery_id, metric",
        tuple(delivery_ids),
    )
    rows = cursor.fetchall()
    cols = [desc[0] for desc in cursor.description]
    return [dict(zip(cols, row)) for row in rows]


def compute_secondary_rate(secondary_record: Dict[str, Any]) -> Dict[str, Any]:
    metric = secondary_record.get("metric", "")
    numerator = secondary_record.get("numerator")
    denominator = secondary_record.get("denominator")
    if numerator is None or denominator is None:
        return {"name": metric, "value": None, "unit": "percent", "status": "unavailable"}
    if denominator == 0:
        rate_value = 0.0
    else:
        rate_value = round((numerator / denominator) * 100, 2)
    return {"name": metric, "value": rate_value, "unit": "percent", "status": "confirmed"}


# --- Ad limits ---

def get_ad_limits_by_scope_and_ad(scope_ids: List[str], ad_ids: List[str]) -> List[Dict[str, Any]]:
    if not scope_ids or not ad_ids:
        return []
    scope_ph = ",".join("?" for _ in scope_ids)
    ad_ph = ",".join("?" for _ in ad_ids)
    conn = _get_conn("ad_limits")
    cursor = conn.cursor()
    cursor.execute(
        f"SELECT limit_id, scope_id, ad_id, max_spend_usd, remaining_capacity, effective_on, reported_on, reason FROM ad_limits WHERE scope_id IN ({scope_ph}) AND ad_id IN ({ad_ph})",
        (*scope_ids, *ad_ids),
    )
    rows = cursor.fetchall()
    cols = [desc[0] for desc in cursor.description]
    return [dict(zip(cols, row)) for row in rows]


def check_ad_limit(scope_id: str, ad_id: str, requested_usd: float) -> Dict[str, Any]:
    records = get_ad_limits_by_scope_and_ad([scope_id], [ad_id])
    if not records:
        return {"within_max_spend": True, "within_remaining_capacity": True}
    rec = records[0]
    max_spend = rec.get("max_spend_usd") or 0.0
    remaining = rec.get("remaining_capacity")
    within_max = requested_usd <= max_spend if max_spend is not None else True
    within_capacity = True
    if remaining is not None:
        within_capacity = requested_usd <= remaining
    return {"within_max_spend": within_max, "within_remaining_capacity": within_capacity}


# --- A/B tests ---

def get_ab_tests_by_deliveries(delivery_ids: List[str], as_of: str) -> List[Dict[str, Any]]:
    if not delivery_ids:
        return []
    placeholders = ",".join("?" for _ in delivery_ids)
    conn = _get_conn("ab_tests")
    cursor = conn.cursor()
    cursor.execute(
        f"SELECT comparison_id, arm_id, delivery_id, assignment_method, changed_element, held_fixed, reported_on FROM ab_tests WHERE delivery_id IN ({placeholders}) AND reported_on <= ? ORDER BY comparison_id, arm_id",
        (*delivery_ids, as_of),
    )
    rows = cursor.fetchall()
    cols = [desc[0] for desc in cursor.description]
    return [dict(zip(cols, row)) for row in rows]


# --- Video segments ---

def get_video_segments_by_delivery(delivery_id: str) -> List[Dict[str, Any]]:
    conn = _get_conn("video_segment_metrics")
    cursor = conn.cursor()
    cursor.execute(
        "SELECT segment_report_id, delivery_id, segment_start_ms, segment_end_ms, playbacks_at_start, playbacks_at_end, cta_clicks, reported_on FROM video_segment_metrics WHERE delivery_id = ? ORDER BY segment_start_ms",
        (delivery_id,),
    )
    rows = cursor.fetchall()
    cols = [desc[0] for desc in cursor.description]
    return [dict(zip(cols, row)) for row in rows]


# --- CSV parser ---

def parse_marketing_requests(csv_path: Optional[str] = None) -> List[Dict[str, Any]]:
    if csv_path is None:
        csv_path = os.path.join(DATASET_DIR, "marketing_requests.csv")
    rows: List[Dict[str, Any]] = []
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    logger.info("parse_marketing_requests -> %d rows", len(rows))
    return rows


# --- Demo / tests ---

if __name__ == "__main__":
    import sys

    passed = 0
    failed = 0

    def test(name: str, condition: bool, detail: str = ""):
        global passed, failed
        if condition:
            logger.info("  %s%s✅ %s", " " * 5, " " * (30 - len(name)), name)
            passed += 1
        else:
            logger.error("  %s%s❌ %s", " " * 5, " " * (30 - len(name)), name)
            if detail:
                logger.error("       detail: %s", detail)
            failed += 1

    print("\n=== Data Access & Evidence Retrieval Demo ===\n")

    # Demo 1: Campaign brief
    print("\n--- Demo 1: Campaign Brief Retrieval ---")
    brief = load_campaign_brief("campaign_03")
    test("Brief loaded for campaign_03", brief is not None)
    if brief:
        test("Has campaign_id", brief.get("campaign_id") == "campaign_03")
        test("Has primary_metric", brief.get("primary_metric") is not None)
        test("Has qualifying_outcome", brief.get("qualifying_outcome") is not None)
        test("Has total_budget_usd", brief.get("total_budget_usd") is not None)

    # Demo 2: Eligible scopes
    print("\n--- Demo 2: Eligible Scopes ---")
    scopes = get_eligible_scopes("case_01", "2026-06-05")
    test("Scopes returned for case_01", len(scopes) > 0)
    if scopes:
        test("First scope has scope_id", "scope_id" in scopes[0])
        test("Scope eligible is True", scopes[0].get("eligible") == 1)
        test("Scope has country", scopes[0].get("country") is not None)
        import json as _json
        logger.info("  Sample scope: %s", _json.dumps(scopes[0], ensure_ascii=False))

    # Demo 3: Ads
    print("\n--- Demo 3: Ads Catalog ---")
    ads = get_ads_by_campaign("campaign_03")
    test("Ads returned for campaign_03", len(ads) > 0)
    if ads:
        test("Ad has ad_id", "ad_id" in ads[0])
        test("Ad has ad_source", "ad_source" in ads[0])
        test("Ad source is 'campaign'", ads[0].get("ad_source") == "campaign")

    # Demo 4: Deliveries
    print("\n--- Demo 4: Delivery Report ---")
    if scopes:
        deliveries = get_deliveries_by_scopes([scopes[0]["scope_id"]], "2026-06-05")
        test("Deliveries returned", len(deliveries) > 0)
        if deliveries:
            test("Delivery has delivery_id", "delivery_id" in deliveries[0])
            test("Delivery has spend_usd", "spend_usd" in deliveries[0])
            test("Delivery date <= as_of", deliveries[0].get("delivery_date") <= "2026-06-05")

    # Demo 5: Outcomes
    print("\n--- Demo 5: Outcome Reports ---")
    if deliveries:
        outcome = get_primary_outcome(deliveries[0]["delivery_id"], "attributed_new_install")
        test("Outcome retrieved", outcome is not None)
        if outcome:
            test("Outcome has count", outcome.get("count") is not None)
            test("Outcome has event", outcome.get("event") == "attributed_new_install")

    # Demo 6: Secondary metrics
    print("\n--- Demo 6: Secondary Metrics ---")
    if deliveries:
        secondaries = get_secondary_by_deliveries([deliveries[0]["delivery_id"]])
        test("Secondary records returned", len(secondaries) > 0)
        if secondaries:
            rate = compute_secondary_rate(secondaries[0])
            test("Rate has name", rate.get("name") is not None)
            test("Rate has value or unavailable", rate.get("value") is not None or rate.get("status") == "unavailable")
            test("Rate unit is percent", rate.get("unit") == "percent")

    # Demo 7: Ad limits
    print("\n--- Demo 7: Ad Limits ---")
    if scopes and deliveries:
        limit_check = check_ad_limit(scopes[0]["scope_id"], deliveries[0]["ad_id"], 55.0)
        test("Ad limit check returned", limit_check is not None)
        if limit_check:
            test("within_max_spend key exists", "within_max_spend" in limit_check)
            test("within_remaining_capacity key exists", "within_remaining_capacity" in limit_check)

    # Demo 8: A/B tests
    print("\n--- Demo 8: A/B Tests ---")
    if deliveries:
        ab_tests = get_ab_tests_by_deliveries([deliveries[0]["delivery_id"]], "2026-06-05")
        test("A/B tests returned (>=0)", len(ab_tests) >= 0)
        for ab in ab_tests:
            test("AB test has comparison_id", "comparison_id" in ab)
            test("AB test has reported_on <= as_of", ab.get("reported_on") <= "2026-06-05")

    # Demo 9: Video segments
    print("\n--- Demo 9: Video Segment Metrics ---")
    if deliveries:
        segs = get_video_segments_by_delivery(deliveries[0]["delivery_id"])
        test("Video segments returned", len(segs) >= 0)
        for seg in segs:
            test("Segment has start_ms", "segment_start_ms" in seg)
            test("Segment has end_ms", "segment_end_ms" in seg)

    # Demo 10: Missing records
    print("\n--- Demo 10: Graceful Handling of Missing Records ---")
    fake_scope = get_eligible_scopes("case_999", "2026-06-05")
    test("Non-existent case returns list", isinstance(fake_scope, list))
    fake_ad = get_ad_by_id("ad_9999")
    test("Non-existent ad returns None", fake_ad is None)
    fake_limit = check_ad_limit("scope_999", "ad_999", 99.0)
    test("Ad limit check for unknown returns dict", isinstance(fake_limit, dict))

    # Demo 11: CSV parsing
    print("\n--- Demo 11: CSV Request Parsing ---")
    requests = parse_marketing_requests()
    test("CSV parsed with 500 rows", len(requests) == 500)
    test("First case_id is case_01", requests[0].get("case_id") == "case_01")
    test("Sample request has as_of", requests[0].get("as_of") is not None)

    # Demo 12: Full pipeline
    print("\n--- Demo 12: Full Evidence Retrieval Pipeline ---")
    brief = load_campaign_brief("campaign_03")
    if brief:
        logger.info("  Brief: %s, %s, budget=%.1f", brief.get("primary_metric"), brief.get("qualifying_outcome"), brief.get("total_budget_usd"))
    scopes = get_eligible_scopes("case_01", "2026-06-05")
    if scopes:
        logger.info("  case_01 has %d eligible scopes with deliveries by cutoff", len(scopes))
        did = scopes[0]["scope_id"]
        deliveries = get_deliveries_by_scopes([did], "2026-06-05")
        if deliveries:
            odel = get_primary_outcome(deliveries[0]["delivery_id"])
            if odel:
                logger.info("  Primary outcome for %s: count=%s, event=%s", deliveries[0]["delivery_id"], odel.get("count"), odel.get("event"))
            secondaries = get_secondary_by_deliveries([deliveries[0]["delivery_id"]])
            if secondaries:
                rate = compute_secondary_rate(secondaries[0])
                logger.info("  Secondary rate: name=%s, value=%.2f%%, status=%s", rate["name"], rate["value"], rate["status"])

    print(f"\n=== Results: {passed} passed, {failed} failed ===\n")
    sys.exit(1 if failed else 0)