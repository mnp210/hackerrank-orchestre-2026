#!/usr/bin/env python
"""Independent evaluator for the Orchestrate budget-allocation output.

Design rules
------------
* It never imports the agent or ``process_request``.  Every number it checks is
  recomputed from the supplied SQLite inputs at the request's ``as_of`` cutoff.
* Each check returns one of three states: ``pass``, ``fail`` or ``incomplete``
  (evidence is genuinely missing / cannot be verified from the supplied data).
  A case verdict is ``fail`` if any check fails, else ``incomplete`` if any check
  is incomplete, else ``pass``.
* No check is loosened to make the submitted CSV look better.  Honest refusal to
  spend (empty allocations with a stated limitation) passes; spending on
  unconfirmed or limit-violating evidence fails.

Run:
    python evaluate.py                       # evaluates ../output.csv
    python evaluate.py --output path.csv --report ../evaluation/evaluation.md
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import sqlite3
import sys
from collections import defaultdict
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Tuple

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(BASE_DIR)
DATASET_DIR = os.path.join(REPO_ROOT, "dataset")

OUTPUT_COLUMNS = [
    "case_id", "allocations_json", "unallocated_budget_usd",
    "decision_metrics_json", "creative_recommendations_json",
    "comparisons_json", "evidence_refs_json", "rationale",
]

MIN_SAMPLE = 8          # same evidence bar the allocator is documented to use
MONEY_TOL = 0.02        # cents / rounding tolerance
RATE_TOL = 0.05         # percentage-point tolerance for recomputed rates

PASS, FAIL, INCOMPLETE = "pass", "fail", "incomplete"
SEVERITY = {PASS: 0, INCOMPLETE: 1, FAIL: 2}

CHECK_NAMES = [
    "schema_and_json",
    "budget_reconciliation",
    "allocation_references",
    "scope_eligibility",
    "ad_limit_capacity",
    "primary_metric_consistency",
    "secondary_metric_consistency",
    "secondary_respected_in_plan",
    "evidence_references_resolve",
    "creative_claims_supported",
    "comparison_validity",
    "rationale_supported",
    "objective_and_sample_support",
    "no_unsupported_spending",
]


# --------------------------------------------------------------------------- IO
def _load_db(name: str) -> List[Dict[str, Any]]:
    path = os.path.join(DATASET_DIR, name + ".sqlite")
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [r[0] for r in cur.fetchall()]
    rows: List[Dict[str, Any]] = []
    for t in tables:
        cur.execute(f"SELECT * FROM {t}")
        rows.extend(dict(r) for r in cur.fetchall())
    conn.close()
    return rows


def load_inputs() -> Dict[str, Any]:
    requests = list(csv.DictReader(open(os.path.join(DATASET_DIR, "marketing_requests.csv"),
                                        encoding="utf-8")))
    req_by_case = {r["case_id"]: r for r in requests}
    scopes = _load_db("case_scopes")
    deliveries = _load_db("delivery_report")
    outcomes = _load_db("outcome_reports")
    secondaries = _load_db("secondary_reports")
    limits = _load_db("ad_limits")
    ads = _load_db("ads")
    ab = _load_db("ab_tests")
    segments = _load_db("video_segment_metrics")

    by_scope: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for d in deliveries:
        by_scope[d["scope_id"]].append(d)
    out_by_del: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for o in outcomes:
        out_by_del[o["delivery_id"]].append(o)
    sec_by_del: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for s in secondaries:
        sec_by_del[s["delivery_id"]].append(s)
    lim_by_pair: Dict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)
    for l in limits:
        lim_by_pair[(l["scope_id"], l["ad_id"])].append(l)
    seg_by_del: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for s in segments:
        seg_by_del[s["delivery_id"]].append(s)

    scopes_by_case: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for s in scopes:
        scopes_by_case[s["case_id"]].append(s)

    valid_ids = set()
    valid_ids.update(req_by_case)
    valid_ids.update(r["campaign_id"] for r in requests)
    valid_ids.update(s["scope_id"] for s in scopes)
    valid_ids.update(d["delivery_id"] for d in deliveries)
    valid_ids.update(o["report_id"] for o in outcomes)
    valid_ids.update(s["report_id"] for s in secondaries)
    valid_ids.update(a["ad_id"] for a in ads)
    valid_ids.update(l["limit_id"] for l in limits)
    valid_ids.update(a["comparison_id"] for a in ab)
    valid_ids.update(s["segment_report_id"] for s in segments)

    return dict(
        requests=requests, req_by_case=req_by_case, scopes_by_case=scopes_by_case,
        scope_by_id={s["scope_id"]: s for s in scopes},
        by_scope=by_scope, del_by_id={d["delivery_id"]: d for d in deliveries},
        out_by_del=out_by_del, sec_by_del=sec_by_del,
        lim_by_pair=lim_by_pair, seg_by_del=seg_by_del,
        ads={a["ad_id"]: a for a in ads},
        ab=ab,
        ab_by_cmp=_group(ab, "comparison_id"),
        valid_ids=valid_ids,
    )


def _group(rows: List[Dict[str, Any]], key: str) -> Dict[Any, List[Dict[str, Any]]]:
    out: Dict[Any, List[Dict[str, Any]]] = defaultdict(list)
    for r in rows:
        out[r.get(key)].append(r)
    return out


# ------------------------------------------------------------------ utilities
def _num(x: Any) -> Optional[float]:
    if x is None:
        return None
    try:
        return float(str(x).strip())
    except (TypeError, ValueError):
        return None


def _parse_json(cell: Any) -> Tuple[Optional[Any], Optional[str]]:
    try:
        return json.loads(cell), None
    except Exception as exc:  # noqa: BLE001
        return None, f"{type(exc).__name__}: {exc}"


def _result(check: str, status: str, reason: str, detail: Optional[dict] = None) -> Dict[str, Any]:
    return {"check": check, "status": status, "reason": reason, "detail": detail or {}}


# --------------------------------------------------------- evidence recompute
_PER_AD_VALUE = re.compile(r"\$\s*([0-9]+(?:\.[0-9]+)?)[^$]{0,40}?for\s+(ad_[0-9]+)", re.I)
_PAIRED_VALUE = re.compile(r"\$([0-9]+(?:\.[0-9]+)?)\s*(?:for\s+)?(ad_[0-9]+)", re.I)
_UNIFORM_VALUE = re.compile(
    r"\$\s*([0-9]+(?:\.[0-9]+)?)\s+per\s+(?:qualifying|retained|paid|fulfilled|confirmed)", re.I)
_LIMIT_CONTRIB = re.compile(r"Contribution\s+is\s+\$\s*([0-9]+(?:\.[0-9]+)?)\s+per\s+qualifying\s+order", re.I)


def resolve_unit_values(
    req: Dict[str, Any],
    ad_ids: List[str],
    ctx: Optional[Dict[str, Any]] = None,
    idx: Optional[Dict[str, Any]] = None,
) -> Tuple[Optional[Dict[str, float]], str]:
    q = req.get("question") or ""
    per_ad: Dict[str, float] = {}
    for amount, ad in _PER_AD_VALUE.findall(q):
        per_ad[ad] = float(amount)
    if per_ad:
        for amount, ad in _PAIRED_VALUE.findall(q):
            per_ad.setdefault(ad, float(amount))
        return per_ad, "per-ad terms in question"
    m = _UNIFORM_VALUE.search(q)
    if m:
        return {a: float(m.group(1)) for a in ad_ids}, "uniform term in question"
    if ctx is not None and idx is not None:
        as_of = ctx["as_of"]
        lim_per_ad: Dict[str, float] = {}
        for sid in ctx["eligible_ids"]:
            for aid in ad_ids:
                valid = [
                    l for l in idx["lim_by_pair"].get((sid, aid), [])
                    if (not l.get("reported_on") or l["reported_on"] <= as_of)
                    and (not l.get("effective_on") or l["effective_on"] <= as_of)
                ]
                if not valid:
                    continue
                latest = max(
                    valid,
                    key=lambda l: (l.get("effective_on") or "", l.get("reported_on") or "", l.get("limit_id") or ""),
                )
                m_lim = _LIMIT_CONTRIB.search(latest.get("reason") or "")
                if m_lim:
                    lim_per_ad[aid] = float(m_lim.group(1))
        if lim_per_ad:
            return lim_per_ad, "signed ad_limits finance terms"
    ov = _num(req.get("outcome_value_usd"))
    if ov is not None:
        return {a: ov for a in ad_ids}, "outcome_value_usd column"
    return None, "signed contribution not present"


def _ev_filter_delivery_outcomes(
    rows: List[Dict[str, Any]],
    success_event: str,
    as_of: str,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    matched = []
    for o in rows:
        if success_event and o.get("event") != success_event:
            continue
        if not success_event and o.get("stage") != "outcome":
            continue
        if o.get("reported_on") and o["reported_on"] > as_of:
            continue
        matched.append(o)
    settled, pending = [], []
    for o in matched:
        cnt = o.get("count")
        if cnt is not None and (o.get("settles_on") is None or o["settles_on"] <= as_of):
            settled.append(o)
        else:
            pending.append(o)
    if settled:
        if any("signed" in (o.get("measurement_definition") or "").lower() for o in settled):
            non_dash = [
                o for o in settled
                if "operational dashboard export" not in (o.get("measurement_definition") or "").lower()
            ]
            if non_dash:
                settled = non_dash
        replacing = [
            o for o in settled
            if (
                "replacing the cumulative snapshot" in (o.get("measurement_definition") or "").lower()
                or "originally credited orders were returned and removed" in (o.get("measurement_definition") or "").lower()
            )
        ]
        if replacing:
            settled = [max(replacing, key=lambda o: (o.get("reported_on") or "", o.get("report_id") or ""))]
    return settled, pending


def _ev_dedup_secondary(rows: List[Dict[str, Any]], metric: Optional[str], as_of: str) -> Tuple[float, float, bool, bool]:
    pending = False
    cand = []
    for s in rows:
        if s.get("metric") != metric:
            continue
        if s.get("reported_on") and s["reported_on"] > as_of:
            continue
        if s.get("numerator") is None or (s.get("settles_on") and s["settles_on"] > as_of):
            pending = True
            continue
        dnm = _num(s.get("denominator"))
        if dnm and dnm > 0:
            cand.append((s, dnm))
    deduped: Dict[Any, Tuple[Dict[str, Any], float]] = {}
    for k_idx, (s, dnm) in enumerate(cand):
        did = s.get("delivery_id")
        k = (did, float(dnm)) if did else ("_nodel", k_idx)
        prev = deduped.get(k)
        if prev is None:
            deduped[k] = (s, dnm)
        else:
            cur_k = (s.get("reported_on") or "", s.get("report_id") or "")
            prv_k = (prev[0].get("reported_on") or "", prev[0].get("report_id") or "")
            if cur_k >= prv_k:
                deduped[k] = (s, dnm)
    num = sum(_num(s.get("numerator")) or 0.0 for s, _ in deduped.values())
    den = sum(dnm for _, dnm in deduped.values())
    return num, den, pending, bool(deduped)


def _compare(value: Optional[float], operator: str, limit: float) -> Optional[bool]:
    if value is None:
        return None
    if operator == "<=":
        return value <= limit + 1e-9
    if operator == ">=":
        return value >= limit - 1e-9
    return None


def _ctx(req: Dict[str, Any], idx: Dict[str, Any]) -> Dict[str, Any]:
    case = req["case_id"]
    as_of = req["as_of"]
    eligible = [s for s in idx["scopes_by_case"].get(case, []) if s.get("eligible") == 1]
    eligible_ids = {s["scope_id"] for s in eligible}
    scopes_by_id = {s["scope_id"]: s for s in idx["scopes_by_case"].get(case, [])}
    deliveries = []
    for sid in eligible_ids:
        deliveries.extend(d for d in idx["by_scope"].get(sid, []) if d["delivery_date"] <= as_of)
    del_ids = {d["delivery_id"] for d in deliveries}
    return dict(
        req=req, as_of=as_of, eligible=eligible, eligible_ids=eligible_ids,
        scopes_by_id=scopes_by_id, deliveries=deliveries, del_ids=del_ids,
    )


def recompute(ctx: Dict[str, Any], idx: Dict[str, Any], ad_id: str, scope_id: str) -> Dict[str, Any]:
    req = ctx["req"]
    as_of = ctx["as_of"]
    delivs = [d for d in ctx["deliveries"]
              if d["ad_id"] == ad_id and d["scope_id"] == scope_id]
    spend = sum(_num(d.get("spend_usd")) or 0.0 for d in delivs)
    success_event = (req.get("success_event") or "").strip()
    qual = 0
    pending = 0
    has_pending_out = False
    for d in delivs:
        s_rows, p_rows = _ev_filter_delivery_outcomes(idx["out_by_del"].get(d["delivery_id"], []), success_event, as_of)
        for o in s_rows:
            qual += int(o["count"])
        for o in p_rows:
            has_pending_out = True
            pending += int(o.get("count") or 0)

    metric = req.get("secondary_metric")
    operator = req.get("secondary_operator") or "<="
    limit = _num(req.get("secondary_limit_pct")) or 0.0
    sec_rows_all = [s for d in delivs for s in idx["sec_by_del"].get(d["delivery_id"], [])]
    num, den, sec_pending, sec_any = _ev_dedup_secondary(sec_rows_all, metric, as_of)
    sec_value = round(100.0 * num / den, 2) if den > 0 else None
    sec_meets = _compare(sec_value, operator, limit) if sec_value is not None else None

    # dollar cap: ad max_spend and scope max_spend; remaining_capacity is units
    # Enforce as_of cutoff on ad_limits and take latest clearance by (effective_on, reported_on, limit_id)
    caps: List[float] = []
    valid_limits = [
        l for l in idx["lim_by_pair"].get((scope_id, ad_id), [])
        if (not l.get("reported_on") or l["reported_on"] <= as_of)
        and (not l.get("effective_on") or l["effective_on"] <= as_of)
    ]
    if valid_limits:
        latest_lim = max(
            valid_limits,
            key=lambda l: (l.get("effective_on") or "", l.get("reported_on") or "", l.get("limit_id") or ""),
        )
        if latest_lim.get("max_spend_usd") is not None:
            caps.append(float(latest_lim["max_spend_usd"]))
        if latest_lim.get("remaining_capacity") is not None and float(latest_lim["remaining_capacity"]) <= 0:
            caps.append(0.0)
    scope_max = ctx["scopes_by_id"].get(scope_id, {}).get("max_spend_usd")
    if scope_max is not None:
        caps.append(float(scope_max))
    cap = min(caps) if caps else None

    return dict(
        deliveries=delivs, spend=round(spend, 2), qual=qual, qual_pending=pending,
        has_pending_out=has_pending_out,
        cpo=round(spend / qual, 2) if qual else None,
        sec_value=sec_value, sec_meets=sec_meets, sec_pending=sec_pending,
        sec_any=sec_any, cap=cap, has_delivery=bool(delivs),
    )


def _expected_primary(req: Dict[str, Any], rc: Dict[str, Any],
                      unit_values: Optional[Dict[str, float]], ad_id: str
                      ) -> Tuple[Optional[float], str, str, bool]:
    """Return (expected_value, expected_status, unit, unverifiable)."""
    obj = req["objective"]
    qual = rc["qual"]
    is_pend = bool(rc["qual_pending"] or rc.get("has_pending_out"))
    if obj == "cost_per_outcome":
        unit = "USD"
        val = rc["cpo"] if qual else None
    elif obj == "max_confirmed_outcomes":
        unit = "count"
        val = qual if qual else None
    elif obj == "net_value":
        unit = "USD"
        if unit_values is None or ad_id not in unit_values:
            return None, ("pending" if is_pend else "unavailable"), unit, True
        incentive = _num(req.get("incentive_cost_usd")) or 0.0
        val = round((unit_values[ad_id] - incentive) * qual - rc["spend"], 2) if qual else None
    else:
        return None, "unavailable", "USD", True
    if qual:
        status = "confirmed"
    elif is_pend:
        status = "pending"
    else:
        status = "unavailable"
    return val, status, unit, False


# ------------------------------------------------------------------- checks
def check_schema_and_json(row: Dict[str, Any]) -> Dict[str, Any]:
    problems = []
    for c in OUTPUT_COLUMNS:
        if c not in row:
            problems.append(f"missing column {c}")
    if problems:
        return _result("schema_and_json", FAIL, "; ".join(problems))
    for field, kind in (("allocations_json", list), ("decision_metrics_json", list),
                        ("creative_recommendations_json", list),
                        ("comparisons_json", list), ("evidence_refs_json", list)):
        obj, err = _parse_json(row[field])
        if err or not isinstance(obj, kind):
            problems.append(f"{field}: {err or 'not a list'}")
    if not str(row.get("rationale") or "").strip():
        problems.append("empty rationale")
    if problems:
        return _result("schema_and_json", FAIL, "; ".join(problems))
    return _result("schema_and_json", PASS, "8 columns present; all JSON cells are arrays")


def check_budget(row: Dict[str, Any], req: Dict[str, Any]) -> Dict[str, Any]:
    budget = _num(req.get("budget_usd")) or 0.0
    allocs, _ = _parse_json(row.get("allocations_json"))
    unalloc = _num(row.get("unallocated_budget_usd"))
    if not isinstance(allocs, list) or unalloc is None:
        return _result("budget_reconciliation", FAIL, "allocations or unallocated budget unreadable")
    total = 0.0
    for a in allocs:
        amt = _num(a.get("allocation_usd")) if isinstance(a, dict) else None
        if amt is None or amt <= 0:
            return _result("budget_reconciliation", FAIL,
                           f"non-positive/invalid allocation {a!r}")
        total += amt
    total = round(total, 2)
    if unalloc < -MONEY_TOL:
        return _result("budget_reconciliation", FAIL, f"negative unallocated ${unalloc:.2f}")
    if abs(total + unalloc - budget) > 0.011:
        return _result("budget_reconciliation", FAIL,
                       f"${total:.2f} allocated + ${unalloc:.2f} unallocated != ${budget:.2f}")
    return _result("budget_reconciliation", PASS,
                   f"${total:.2f} allocated + ${unalloc:.2f} unallocated = ${budget:.2f}")


def check_allocation_refs(row: Dict[str, Any], ctx: Dict[str, Any], idx: Dict[str, Any]) -> Dict[str, Any]:
    allocs, _ = _parse_json(row.get("allocations_json"))
    if not isinstance(allocs, list):
        return _result("allocation_references", FAIL, "allocations unreadable")
    seen = set()
    for a in allocs:
        ad = a.get("ad_variant_id") if isinstance(a, dict) else None
        scope_obj = a.get("scope") if isinstance(a, dict) else None
        scope = scope_obj.get("scope_id") if isinstance(scope_obj, dict) else None
        if not ad or not scope:
            return _result("allocation_references", FAIL, f"allocation missing ad/scope: {a!r}")
        if ad not in idx["ads"]:
            return _result("allocation_references", FAIL, f"unknown ad {ad}")
        if idx["ads"][ad].get("campaign_id") != ctx["req"].get("campaign_id"):
            return _result("allocation_references", FAIL,
                           f"{ad} belongs to {idx['ads'][ad].get('campaign_id')}, not {ctx['req'].get('campaign_id')}")
        if scope not in ctx["eligible_ids"]:
            return _result("allocation_references", FAIL, f"scope {scope} is not eligible for this case")
        if (ad, scope) in seen:
            return _result("allocation_references", FAIL, f"duplicate allocation {ad}@{scope}")
        seen.add((ad, scope))
        rc = recompute(ctx, idx, ad, scope)
        if not rc["has_delivery"]:
            return _result("allocation_references", FAIL, f"{ad}@{scope} has no delivery by the cutoff")
    return _result("allocation_references", PASS,
                   f"{len(allocs)} allocation(s) reference real, eligible ad/scope pairs")


def check_scope_eligibility(row: Dict[str, Any], ctx: Dict[str, Any]) -> Dict[str, Any]:
    allocs, _ = _parse_json(row.get("allocations_json"))
    for a in allocs if isinstance(allocs, list) else []:
        scope = (a.get("scope") or {}).get("scope_id") if isinstance(a, dict) else None
        if scope not in ctx["eligible_ids"]:
            return _result("scope_eligibility", FAIL, f"scope {scope} not eligible")
        if not any(d["scope_id"] == scope for d in ctx["deliveries"]):
            return _result("scope_eligibility", FAIL, f"scope {scope} has no delivery by cutoff")
    return _result("scope_eligibility", PASS,
                   f"all allocations use eligible scopes with deliveries by {ctx['as_of']}")


def check_capacity(row: Dict[str, Any], ctx: Dict[str, Any], idx: Dict[str, Any]) -> Dict[str, Any]:
    allocs, _ = _parse_json(row.get("allocations_json"))
    per_scope: Dict[str, float] = defaultdict(float)
    for a in allocs if isinstance(allocs, list) else []:
        ad = a.get("ad_variant_id"); scope = (a.get("scope") or {}).get("scope_id")
        amt = _num(a.get("allocation_usd")) or 0.0
        rc = recompute(ctx, idx, ad, scope)
        if rc["cap"] is not None and amt > rc["cap"] + 0.011:
            return _result("ad_limit_capacity", FAIL,
                           f"{ad}@{scope} ${amt:.2f} exceeds cap ${rc['cap']:.2f}")
        per_scope[scope] += amt
    for scope, total in per_scope.items():
        smax = ctx["scopes_by_id"].get(scope, {}).get("max_spend_usd")
        if smax is not None and total > float(smax) + 0.011:
            return _result("ad_limit_capacity", FAIL,
                           f"scope {scope} ${total:.2f} exceeds scope cap ${float(smax):.2f}")
    return _result("ad_limit_capacity", PASS, "all allocations respect ad and scope dollar caps")


def check_primary(row: Dict[str, Any], ctx: Dict[str, Any], idx: Dict[str, Any]) -> Dict[str, Any]:
    req = ctx["req"]
    metrics, _ = _parse_json(row.get("decision_metrics_json"))
    if not isinstance(metrics, list) or not metrics:
        return _result("primary_metric_consistency", FAIL, "no decision metrics reported")
    obj = req["objective"]
    ad_ids = [m.get("ad_variant_id") for m in metrics if isinstance(m, dict)]
    uv, uv_note = resolve_unit_values(req, ad_ids, ctx=ctx, idx=idx) if obj == "net_value" else (None, "")
    worst = PASS
    notes: List[str] = []
    for m in metrics:
        if not isinstance(m, dict):
            return _result("primary_metric_consistency", FAIL, "malformed decision metric")
        ad = m.get("ad_variant_id"); scope = (m.get("scope") or {}).get("scope_id")
        prim = m.get("primary") or {}
        if ad not in idx["ads"] or scope not in ctx["eligible_ids"]:
            return _result("primary_metric_consistency", FAIL, f"metric for unknown ad/scope {ad}@{scope}")
        rc = recompute(ctx, idx, ad, scope)
        exp_val, exp_status, exp_unit, unverifiable = _expected_primary(req, rc, uv, ad)
        if prim.get("name") != obj:
            return _result("primary_metric_consistency", FAIL,
                           f"{ad}@{scope} primary name {prim.get('name')!r} != objective {obj!r}")
        if prim.get("unit") != exp_unit:
            return _result("primary_metric_consistency", FAIL,
                           f"{ad}@{scope} unit {prim.get('unit')!r} != {exp_unit!r}")
        got = _num(prim.get("value"))
        if unverifiable:
            if got is None and prim.get("status") in ("pending", "unavailable"):
                worst = max(worst, INCOMPLETE, key=lambda s: SEVERITY[s])
                notes.append(f"{ad}@{scope}: net value unverifiable ({uv_note})")
            else:
                return _result("primary_metric_consistency", FAIL,
                               f"{ad}@{scope} claims net value {got} without signed contribution terms")
            continue
        if exp_val is not None:
            if got is None:
                return _result("primary_metric_consistency", FAIL,
                               f"{ad}@{scope} hides settled primary (expected {exp_val})")
            if abs(got - exp_val) > max(0.05, abs(exp_val) * 0.005):
                return _result("primary_metric_consistency", FAIL,
                               f"{ad}@{scope} primary {got} != recomputed {exp_val}")
            if prim.get("status") != "confirmed":
                return _result("primary_metric_consistency", FAIL,
                               f"{ad}@{scope} status {prim.get('status')!r} but {rc['qual']} outcomes settled")
        else:
            if got is not None:
                return _result("primary_metric_consistency", FAIL,
                               f"{ad}@{scope} reports {got} with no settled outcomes")
            if prim.get("status") != exp_status:
                # pending vs unavailable are both honest, but "confirmed" is not
                if prim.get("status") == "confirmed":
                    return _result("primary_metric_consistency", FAIL,
                                   f"{ad}@{scope} confirmed with no settled outcomes")
                worst = max(worst, INCOMPLETE, key=lambda s: SEVERITY[s])
                notes.append(f"{ad}@{scope}: status {prim.get('status')} vs expected {exp_status}")
    if worst == INCOMPLETE:
        return _result("primary_metric_consistency", INCOMPLETE, "; ".join(notes[:3]))
    return _result("primary_metric_consistency", PASS,
                   f"{len(metrics)} primary metric(s) match cutoff recomputation")


def check_secondary(row: Dict[str, Any], ctx: Dict[str, Any], idx: Dict[str, Any]) -> Dict[str, Any]:
    req = ctx["req"]
    metrics, _ = _parse_json(row.get("decision_metrics_json"))
    worst = PASS
    notes = []
    for m in metrics if isinstance(metrics, list) else []:
        ad = m.get("ad_variant_id"); scope = (m.get("scope") or {}).get("scope_id")
        sec = m.get("secondary") or {}
        rc = recompute(ctx, idx, ad, scope)
        if sec.get("name") != req.get("secondary_metric"):
            return _result("secondary_metric_consistency", FAIL,
                           f"{ad}@{scope} secondary name {sec.get('name')!r} != {req.get('secondary_metric')!r}")
        if sec.get("operator") != (req.get("secondary_operator") or "<="):
            return _result("secondary_metric_consistency", FAIL, f"{ad}@{scope} operator mismatch")
        lim = _num(sec.get("limit"))
        if lim is None or abs(lim - (_num(req.get("secondary_limit_pct")) or 0.0)) > 1e-6:
            return _result("secondary_metric_consistency", FAIL, f"{ad}@{scope} limit mismatch")
        got = _num(sec.get("value"))
        meets = sec.get("meets_limit")
        if rc["sec_value"] is not None:
            if got is None:
                return _result("secondary_metric_consistency", FAIL,
                               f"{ad}@{scope} hides settled secondary (recomputed {rc['sec_value']})")
            if abs(got - rc["sec_value"]) > RATE_TOL:
                return _result("secondary_metric_consistency", FAIL,
                               f"{ad}@{scope} secondary {got}% != recomputed {rc['sec_value']}%")
            if sec.get("status") != "confirmed":
                return _result("secondary_metric_consistency", FAIL,
                               f"{ad}@{scope} secondary status not confirmed despite settled data")
            if meets != rc["sec_meets"]:
                return _result("secondary_metric_consistency", FAIL,
                               f"{ad}@{scope} meets_limit {meets} != recomputed {rc['sec_meets']}")
        else:
            if got is not None:
                return _result("secondary_metric_consistency", FAIL,
                               f"{ad}@{scope} reports secondary {got}% with no settled rows")
            if meets is not None:
                return _result("secondary_metric_consistency", FAIL,
                               f"{ad}@{scope} meets_limit {meets} without a value")
            if rc["sec_pending"]:
                if sec.get("status") not in ("pending", "unavailable"):
                    return _result("secondary_metric_consistency", FAIL,
                                   f"{ad}@{scope} status {sec.get('status')!r} while secondary is pending")
                if sec.get("status") == "unavailable":
                    worst = max(worst, INCOMPLETE, key=lambda s: SEVERITY[s])
                    notes.append(f"{ad}@{scope}: pending rows but reported unavailable")
            else:
                worst = max(worst, INCOMPLETE, key=lambda s: SEVERITY[s])
                notes.append(f"{ad}@{scope}: no settled secondary rows to verify")
    if worst == INCOMPLETE:
        return _result("secondary_metric_consistency", INCOMPLETE, "; ".join(notes[:3]))
    return _result("secondary_metric_consistency", PASS,
                   "secondary values and meets_limit match the raw numerator/denominator at cutoff")


_EV_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}
_EV_MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
}


def _ev_int(tok: str) -> Optional[int]:
    t = (tok or "").strip().lower()
    return int(t) if t.isdigit() else _EV_WORDS.get(t)


def _ev_date(tok: str, ref_year: int) -> Optional[date]:
    t = (tok or "").strip().rstrip(".,;:")
    m_iso = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", t)
    if m_iso:
        return date(int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3)))
    m_md = re.match(r"^([A-Za-z]+)\s+(\d{1,2})$", t)
    if m_md and m_md.group(1).lower() in _EV_MONTHS:
        return date(ref_year, _EV_MONTHS[m_md.group(1).lower()], int(m_md.group(2)))
    return None


def _expected_test_feasibility(ctx: Dict[str, Any], idx: Dict[str, Any], unalloc: float) -> Optional[Dict[str, Any]]:
    req = ctx["req"]
    q = req.get("question") or ""
    as_of = ctx["as_of"]
    ref_year = int(as_of[:4])
    m_dl = re.search(
        r"(?:report|settle|result)\s+by\s+([A-Za-z]+\s+\d{1,2}|\d{4}-\d{2}-\d{2})"
        r"|review\s+is\s+on\s+([A-Za-z]+\s+\d{1,2}|\d{4}-\d{2}-\d{2})"
        r"|by\s+the\s+([A-Za-z]+\s+\d{1,2})\s+readout"
        r"|([A-Za-z]+\s+\d{1,2})\s+result\s+deadline",
        q, re.I,
    )
    deadline_dt = _ev_date(next((g for g in m_dl.groups() if g), ""), ref_year) if m_dl else None

    # Latest valid ad_limits per (scope_id, ad_id) across eligible scopes
    valid_lims = []
    for s in ctx["eligible"]:
        sid = s["scope_id"]
        for (l_sid, l_ad), lst in idx["lim_by_pair"].items():
            if l_sid != sid:
                continue
            elig_l = [
                l for l in lst
                if (not l.get("reported_on") or l["reported_on"] <= as_of)
                and (not l.get("effective_on") or l["effective_on"] <= as_of)
            ]
            if elig_l:
                valid_lims.append(max(
                    elig_l,
                    key=lambda l: (l.get("effective_on") or "", l.get("reported_on") or "", l.get("limit_id") or ""),
                ))

    for lim in sorted(valid_lims, key=lambda l: l.get("limit_id") or ""):
        reason = lim.get("reason") or ""
        m_std = re.search(
            r"Standard\s+costs\s+\$([0-9]+(?:\.[0-9]+)?)\s+total,\s+needs\s+(\d+)\s+assigned\s+users\s+per\s+arm,\s+has\s+(\d+)\s+available\s+per\s+arm\s+in\s+total,\s+and\s+delivers\s+(\d+)\s+per\s+arm\s+per\s+day",
            reason, re.I,
        )
        m_acc = re.search(
            r"Accelerated\s+costs\s+\$([0-9]+(?:\.[0-9]+)?)\s+total,\s+needs\s+(\d+)\s+per\s+arm,\s+can\s+deliver\s+(\d+)\s+per\s+arm\s+per\s+day,\s+and\s+has\s+(\d+)\s+approved\s+unique\s+users\s+per\s+arm",
            reason, re.I,
        )
        if m_std and m_acc:
            m_st = re.search(r"Start\s+([A-Za-z]+\s+\d{1,2}|\d{4}-\d{2}-\d{2})", reason, re.I)
            m_rv = re.search(r"allow\s+(\w+)\s+more\s+days\s+after\s+delivery", reason, re.I)
            st_dt = _ev_date(m_st.group(1), ref_year) if m_st else None
            rv_d = _ev_int(m_rv.group(1)) if m_rv else None
            slots = [
                (float(m_std.group(1)), int(m_std.group(2)), int(m_std.group(3)), int(m_std.group(4))),
                (float(m_acc.group(1)), int(m_acc.group(2)), int(m_acc.group(4)), int(m_acc.group(3))),
            ]
            evals = []
            for cost, need, avail_u, daily in slots:
                dd = math.ceil(need / daily)
                res_dt = st_dt + timedelta(days=dd + rv_d) if (st_dt and rv_d is not None) else None
                ok = (avail_u >= need) and (unalloc + 1e-9 >= cost) and bool(res_dt and deadline_dt and res_dt <= deadline_dt)
                evals.append((cost, need, avail_u, ok, unalloc + 1e-9 >= cost))
            feas = [e for e in evals if e[3]]
            if feas:
                best = max(feas, key=lambda e: e[1])
                return {"estimated_cost_usd": round(best[0], 2), "available_for_test_usd": round(unalloc, 2),
                        "fits_budget": True, "fits_deadline": True}
            acc = evals[1]
            return {"estimated_cost_usd": round(acc[0], 2), "available_for_test_usd": round(unalloc, 2),
                    "fits_budget": acc[4], "fits_deadline": False}

        m_arm_l = re.search(r"(?:agreed\s+media\s+floor\s+is|Media\s+is)\s+\$([0-9]+(?:\.[0-9]+)?)\s+(?:for\s+each\s+arm|per\s+arm)", reason, re.I)
        if m_arm_l:
            arm_c = float(m_arm_l.group(1))
            m_set_l = re.search(r"setup\s+is\s+\$([0-9]+(?:\.[0-9]+)?)\s+once", reason, re.I)
            set_c = float(m_set_l.group(1)) if m_set_l else 0.0
            est = round(2.0 * arm_c + set_c, 2)
            out_f: Dict[str, Any] = {
                "estimated_cost_usd": est,
                "available_for_test_usd": round(unalloc, 2),
                "fits_budget": unalloc + 1e-9 >= est,
            }
            m_st = re.search(r"(?:test\s+slot\s+is|clearance\s+for\s+the\s+new\s+overlay\s+begins)\s+([A-Za-z]+\s+\d{1,2}|\d{4}-\d{2}-\d{2})", reason, re.I)
            m_nd = re.search(r"(?:must\s+book|slot\s+takes)\s+(\d+)\s+(?:distinct|unique)\s+eligible", reason, re.I)
            m_av = re.search(r"(\d+)\s+available\s+per\s+arm", reason, re.I)
            m_dl2 = re.search(r"(\d+)\s+(?:assigned\s+per\s+arm\s+per\s+day|per\s+arm\s+each\s+day)", reason, re.I)
            m_rv = re.search(r"Allow\s+(\w+)\s+days\s+after\s+delivery", reason, re.I)
            if m_st and m_nd and m_dl2 and m_rv and deadline_dt:
                st_dt = _ev_date(m_st.group(1), ref_year)
                nd = int(m_nd.group(1))
                av = int(m_av.group(1)) if m_av else nd
                dl2 = int(m_dl2.group(1))
                rv = _ev_int(m_rv.group(1))
                if st_dt and rv is not None:
                    res_dt = st_dt + timedelta(days=math.ceil(nd / dl2) + rv)
                    out_f["fits_deadline"] = (av >= nd) and (res_dt <= deadline_dt)
            return out_f

    m_arm_q = re.search(r"\$([0-9]+(?:\.[0-9]+)?)\s+of\s+media\s+per\s+arm", q, re.I)
    if m_arm_q:
        arm_c = float(m_arm_q.group(1))
        m_set_q = re.search(r"one-time\s+\$([0-9]+(?:\.[0-9]+)?)\s+setup\s+(?:fee|charge)", q, re.I)
        set_c = float(m_set_q.group(1)) if m_set_q else 0.0
        est = round(2.0 * arm_c + set_c, 2)
        return {
            "estimated_cost_usd": est,
            "available_for_test_usd": round(unalloc, 2),
            "fits_budget": unalloc + 1e-9 >= est,
        }
    return None


def _worst_case_fails(req: Dict[str, Any]) -> bool:
    q = req.get("question") or ""
    lim = _num(req.get("secondary_limit_pct")) or 0.0
    m_coh = re.search(r"fixed\s+(\d+)-checkout\s+cohort:\s+(\d+)\s+have\s+been\s+adjudicated\s+and\s+(\w+)\s+are\s+unresolved", q, re.I)
    m_rec = re.search(r"records\s+(\d+)\s+misroutes?\s+among\s+the\s+(\d+)\s+adjudicated", q, re.I)
    if m_coh and m_rec:
        total = int(m_coh.group(1))
        unres = _ev_int(m_coh.group(3))
        bad = int(m_rec.group(1))
        if total > 0 and unres is not None:
            return (100.0 * (bad + unres) / total) > lim + 1e-9
    return False


def check_secondary_in_plan(row: Dict[str, Any], ctx: Dict[str, Any], idx: Dict[str, Any]) -> Dict[str, Any]:
    allocs, _ = _parse_json(row.get("allocations_json"))
    if not allocs:
        return _result("secondary_respected_in_plan", PASS, "no spend, no secondary exposure")
    worst = PASS
    notes = []
    wc_fail = _worst_case_fails(ctx["req"])
    for a in allocs:
        ad = a.get("ad_variant_id"); scope = (a.get("scope") or {}).get("scope_id")
        rc = recompute(ctx, idx, ad, scope)
        if rc["sec_meets"] is False:
            return _result("secondary_respected_in_plan", FAIL,
                           f"funded {ad}@{scope} has settled secondary {rc['sec_value']}% violating the limit")
        if rc["sec_value"] is None:
            if wc_fail:
                return _result("secondary_respected_in_plan", FAIL,
                               f"funded {ad}@{scope} with pending secondary whose worst-case rate exceeds limit")
            worst = max(worst, INCOMPLETE, key=lambda s: SEVERITY[s])
            notes.append(f"{ad}@{scope}: secondary unconfirmed")
    if worst == INCOMPLETE:
        return _result("secondary_respected_in_plan", INCOMPLETE,
                       "funded placements lack a confirmed secondary rate: " + "; ".join(notes[:3]))
    return _result("secondary_respected_in_plan", PASS,
                   "no funded placement violates the settled secondary limit")


def check_evidence_refs(row: Dict[str, Any], ctx: Dict[str, Any], idx: Dict[str, Any]) -> Dict[str, Any]:
    refs, _ = _parse_json(row.get("evidence_refs_json"))
    allocs, _ = _parse_json(row.get("allocations_json"))
    if not isinstance(refs, list):
        return _result("evidence_references_resolve", FAIL, "evidence refs unreadable")
    if not refs:
        return _result("evidence_references_resolve", INCOMPLETE if allocs else PASS,
                       "no evidence references")
    bad = []
    for r in refs:
        sid = r.get("source_id") if isinstance(r, dict) else None
        detail = (r.get("detail") or "") if isinstance(r, dict) else ""
        if not sid:
            bad.append(f"missing source_id: {r!r}")
        elif sid not in idx["valid_ids"]:
            bad.append(f"unknown source_id {sid}")
        if not str(detail).strip():
            bad.append(f"empty detail for {sid}")
    if bad:
        return _result("evidence_references_resolve", FAIL, "; ".join(bad[:4]))
    return _result("evidence_references_resolve", PASS, f"{len(refs)} reference(s) resolve to real records")


def _media_exists(media_path: str) -> bool:
    if not media_path:
        return False
    for piece in str(media_path).replace("\\", "/").split("\n"):
        piece = piece.strip()
        if not piece:
            continue
        full = piece if os.path.isabs(piece) else os.path.join(DATASET_DIR, piece.replace("/", os.sep))
        if os.path.exists(full):
            return True
    return False


def check_creative(row: Dict[str, Any], ctx: Dict[str, Any], idx: Dict[str, Any]) -> Dict[str, Any]:
    recs, _ = _parse_json(row.get("creative_recommendations_json"))
    allocs, _ = _parse_json(row.get("allocations_json"))
    if not isinstance(recs, list):
        return _result("creative_claims_supported", FAIL, "creative recommendations unreadable")
    if not recs:
        return _result("creative_claims_supported", INCOMPLETE if allocs else PASS,
                       "funded plan has no creative recommendation")
    inspection_terms = ("brightness", "contrast", "dominant", "frame", "scene", "image was opened",
                        "video", "pixel", "timestamp")
    for r in recs:
        if not isinstance(r, dict):
            return _result("creative_claims_supported", FAIL, "malformed creative recommendation")
        ad = r.get("ad_variant_id")
        if ad not in idx["ads"]:
            return _result("creative_claims_supported", FAIL, f"creative cites unknown ad {ad!r}")
        if idx["ads"][ad].get("campaign_id") != ctx["req"].get("campaign_id"):
            return _result("creative_claims_supported", FAIL, f"creative cites {ad} from another campaign")
        ref = r.get("reference")
        reason = str(r.get("reason") or "") + " " + str(r.get("proposed_change") or "")
        if ref is None:
            return _result("creative_claims_supported", FAIL, f"{ad} creative has no reference")
        ref_s = str(ref)
        looks_path = bool(re.search(r"\.(jpg|jpeg|png|webp|gif|mp4|mov|webm|avi|mkv)\b", ref_s, re.I))
        if looks_path and not _media_exists(ref_s):
            return _result("creative_claims_supported", FAIL, f"{ad} cites missing asset {ref_s}")
        if any(t in reason.lower() for t in inspection_terms):
            if not _media_exists(idx["ads"][ad].get("media_path") or ""):
                return _result("creative_claims_supported", FAIL,
                               f"{ad} claims asset inspection but media is missing")
        if "strongest on-screen action" in reason.lower():
            return _result("creative_claims_supported", FAIL,
                           f"{ad} claims 'strongest on-screen action' without semantic vision/motion verification")
        sid = r.get("source_id")
        if sid is not None and sid not in idx["valid_ids"] and sid != ad:
            return _result("creative_claims_supported", FAIL, f"{ad} cites unknown creative source {sid}")
    return _result("creative_claims_supported", PASS,
                   f"{len(recs)} creative recommendation(s) cite real ads/assets")


def check_comparisons(row: Dict[str, Any], ctx: Dict[str, Any], idx: Dict[str, Any]) -> Dict[str, Any]:
    comps, _ = _parse_json(row.get("comparisons_json"))
    allocs, _ = _parse_json(row.get("allocations_json"))
    if not isinstance(comps, list):
        return _result("comparison_validity", FAIL, "comparisons unreadable")
    if not comps:
        return _result("comparison_validity", INCOMPLETE if allocs else PASS,
                       "funded plan has neither an analyzed comparison nor a proposed test")
    req = ctx["req"]
    as_of = ctx["as_of"]
    sec_metric = req.get("secondary_metric") or ""
    sec_op = req.get("secondary_operator") or "<="
    sec_lim = _num(req.get("secondary_limit_pct")) or 0.0
    success_event = (req.get("success_event") or "").strip()
    unalloc = _num(row.get("unallocated_budget_usd")) or 0.0

    for c in comps:
        if not isinstance(c, dict):
            return _result("comparison_validity", FAIL, "malformed comparison")
        status = c.get("status")
        arms = c.get("arms") or []
        if not isinstance(arms, list) or len(arms) < 2:
            return _result("comparison_validity", FAIL, "comparison needs at least two arms")
        if len(arms) != len(set(arms)):
            return _result("comparison_validity", FAIL, f"duplicate arm IDs in comparison: {arms}")
        if not c.get("varied") or not c.get("held_fixed"):
            return _result("comparison_validity", FAIL, "comparison must state varied and held-fixed elements")
        cid = c.get("comparison_id")
        if status == "analyzed":
            if not cid or cid not in idx["ab_by_cmp"]:
                return _result("comparison_validity", FAIL, f"analyzed comparison {cid!r} not in ab_tests")
            cmp_rows = [r for r in idx["ab_by_cmp"][cid]
                        if not r.get("reported_on") or r["reported_on"] <= as_of]
            real_arms = {a.get("arm_id") for a in cmp_rows}
            if not set(arms).issubset(real_arms):
                return _result("comparison_validity", FAIL,
                               f"comparison {cid} arms {arms} not all real ({sorted(real_arms)})")
            finding = str(c.get("finding") or "").strip()
            if not finding:
                return _result("comparison_validity", FAIL, f"analyzed comparison {cid} has no finding")
            flow = finding.lower()
            if sec_metric and sec_metric.lower() not in flow and "%" not in finding:
                return _result("comparison_validity", FAIL,
                               f"analyzed comparison {cid} omits secondary metric {sec_metric}")

            # Independently recompute arm metrics across deliveries
            by_arm: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
            for r in cmp_rows:
                by_arm[r["arm_id"]].append(r)
            for arm_id in arms:
                arows = by_arm.get(arm_id, [])
                elig_dels = []
                inelig_dels = []
                for r in arows:
                    did = r.get("delivery_id")
                    d = idx["del_by_id"].get(did)
                    sc = idx["scope_by_id"].get(d["scope_id"]) if d else None
                    if sc is not None and sc.get("eligible") != 1:
                        inelig_dels.append(did)
                    elif did:
                        elig_dels.append(did)
                if elig_dels and inelig_dels and "excluded" not in flow and "ineligible" not in flow:
                    return _result("comparison_validity", FAIL,
                                   f"comparison {cid} {arm_id} silently drops ineligible deliveries {inelig_dels}")
                check_dels = elig_dels if elig_dels else inelig_dels
                qual = 0
                has_pend_out = False
                sec_rows_arm: List[Dict[str, Any]] = []
                for did in set(check_dels):
                    s_rows, p_rows = _ev_filter_delivery_outcomes(idx["out_by_del"].get(did, []), success_event, as_of)
                    qual += sum(int(o["count"]) for o in s_rows)
                    if p_rows:
                        has_pend_out = True
                    sec_rows_arm.extend(idx["sec_by_del"].get(did, []))
                sec_num, sec_den, _sec_pend, _sec_any = _ev_dedup_secondary(sec_rows_arm, sec_metric, as_of)
                if qual == 0 and has_pend_out and "pending" not in flow:
                    return _result("comparison_validity", FAIL,
                                   f"comparison {cid} {arm_id} has pending outcomes not disclosed as pending")
                if sec_den > 0:
                    s_val = round(100.0 * sec_num / sec_den, 2)
                    if _compare(s_val, sec_op, sec_lim) is False:
                        if not any(w in flow for w in ("fail", "exceed", "violat", "miss")):
                            return _result("comparison_validity", FAIL,
                                           f"comparison {cid} {arm_id} violates {sec_metric} ({s_val}%) without flagging failure")
        elif status == "proposed":
            if cid not in (None, ""):
                return _result("comparison_validity", FAIL, "proposed comparison must not cite a completed id")
            if not str(c.get("decision_rule") or "").strip():
                return _result("comparison_validity", FAIL, "proposed comparison needs a decision rule")
            exp_f = _expected_test_feasibility(ctx, idx, unalloc)
            if exp_f is not None:
                for k in ("estimated_cost_usd", "available_for_test_usd", "fits_budget"):
                    if k not in c:
                        return _result("comparison_validity", FAIL, f"proposed comparison missing required {k}")
                if abs(float(c["estimated_cost_usd"]) - exp_f["estimated_cost_usd"]) > MONEY_TOL:
                    return _result("comparison_validity", FAIL,
                                   f"estimated_cost_usd {c['estimated_cost_usd']} != {exp_f['estimated_cost_usd']}")
                if abs(float(c["available_for_test_usd"]) - exp_f["available_for_test_usd"]) > MONEY_TOL:
                    return _result("comparison_validity", FAIL,
                                   f"available_for_test_usd {c['available_for_test_usd']} != {exp_f['available_for_test_usd']}")
                if bool(c["fits_budget"]) != bool(exp_f["fits_budget"]):
                    return _result("comparison_validity", FAIL,
                                   f"fits_budget {c['fits_budget']} != {exp_f['fits_budget']}")
                if "fits_deadline" in exp_f:
                    if "fits_deadline" not in c:
                        return _result("comparison_validity", FAIL, "proposed comparison missing required fits_deadline")
                    if bool(c["fits_deadline"]) != bool(exp_f["fits_deadline"]):
                        return _result("comparison_validity", FAIL,
                                       f"fits_deadline {c['fits_deadline']} != {exp_f['fits_deadline']}")
        else:
            return _result("comparison_validity", FAIL, f"unknown comparison status {status!r}")
    return _result("comparison_validity", PASS, f"{len(comps)} comparison(s) are valid and verified")


def check_rationale(row: Dict[str, Any], ctx: Dict[str, Any], idx: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    req = ctx["req"]
    text = str(row.get("rationale") or "")
    low = text.lower()
    obj = req["objective"]
    obj_tokens = [obj, obj.replace("_", " ")]
    if not any(t.lower() in low for t in obj_tokens):
        return _result("rationale_supported", FAIL, f"rationale does not name the objective {obj!r}")
    if (req.get("secondary_metric") or "").lower() not in low:
        return _result("rationale_supported", FAIL, "rationale does not name the secondary metric")
    allocs, _ = _parse_json(row.get("allocations_json"))
    if allocs:
        missing = [a.get("ad_variant_id") for a in allocs
                   if str(a.get("ad_variant_id")) not in text]
        if missing:
            return _result("rationale_supported", INCOMPLETE,
                           f"rationale omits funded ad(s) {missing[:3]}")
        if idx is not None:
            for a in allocs:
                rc = recompute(ctx, idx, a.get("ad_variant_id"), (a.get("scope") or {}).get("scope_id"))
                if rc["sec_value"] is None and "pending" not in low and "unavailable" not in low and "unconfirmed" not in low:
                    return _result("rationale_supported", FAIL,
                                   f"rationale fails to disclose unconfirmed secondary status for funded {a.get('ad_variant_id')}")
    if allocs and "unallocated" not in low and "allocated" not in low:
        return _result("rationale_supported", INCOMPLETE, "rationale does not explain the split")
    return _result("rationale_supported", PASS, "rationale names the objective, secondary metric and funded plan")


def check_objective_support(row: Dict[str, Any], ctx: Dict[str, Any], idx: Dict[str, Any]) -> Dict[str, Any]:
    req = ctx["req"]
    allocs, _ = _parse_json(row.get("allocations_json"))
    if not allocs:
        return _result("objective_and_sample_support", PASS, "no spend to justify")
    obj = req["objective"]
    q_low = (req.get("question") or "").lower()
    m_min = re.search(r"require\s+at\s+least\s+(\d+)\s+confirmed\s+outcomes", q_low, re.I)
    min_req = max(MIN_SAMPLE, int(m_min.group(1))) if m_min else MIN_SAMPLE
    if obj == "max_confirmed_outcomes" and ("no partial blocks" in q_low or "book at most one complete block" in q_low):
        if len(allocs) > 1:
            return _result("objective_and_sample_support", FAIL,
                           f"indivisible block booking allows at most one block, funded {len(allocs)}")
        ad0 = allocs[0].get("ad_variant_id"); sc0 = (allocs[0].get("scope") or {}).get("scope_id")
        amt0 = _num(allocs[0].get("allocation_usd")) or 0.0
        rc0 = recompute(ctx, idx, ad0, sc0)
        if rc0["cap"] is not None and abs(amt0 - rc0["cap"]) > MONEY_TOL:
            return _result("objective_and_sample_support", FAIL,
                           f"indivisible block {ad0}@{sc0} funded ${amt0:.2f} != exact block price ${rc0['cap']:.2f}")
    ad_ids = [a.get("ad_variant_id") for a in allocs]
    uv, note = resolve_unit_values(req, ad_ids, ctx=ctx, idx=idx) if obj == "net_value" else (None, "")
    for a in allocs:
        ad = a.get("ad_variant_id"); scope = (a.get("scope") or {}).get("scope_id")
        rc = recompute(ctx, idx, ad, scope)
        if obj in ("cost_per_outcome", "max_confirmed_outcomes"):
            if rc["qual"] < min_req:
                return _result("objective_and_sample_support", FAIL,
                               f"funded {ad}@{scope} has only {rc['qual']} settled outcomes (< {min_req})")
        elif obj == "net_value":
            if uv is None or ad not in uv:
                return _result("objective_and_sample_support", FAIL,
                               f"funded net-value plan without signed contribution terms ({note})")
            if rc["qual"] < min_req:
                return _result("objective_and_sample_support", FAIL,
                               f"funded {ad}@{scope} has only {rc['qual']} settled outcomes (< {min_req})")
    return _result("objective_and_sample_support", PASS,
                   "every funded placement has enough settled evidence for its objective")


def check_no_unsupported_spending(row: Dict[str, Any], ctx: Dict[str, Any], idx: Dict[str, Any]) -> Dict[str, Any]:
    req = ctx["req"]
    budget = _num(req.get("budget_usd")) or 0.0
    allocs, _ = _parse_json(row.get("allocations_json"))
    metrics, _ = _parse_json(row.get("decision_metrics_json"))
    if not allocs:
        return _result("no_unsupported_spending", PASS, "budget left unallocated rather than unsupported")
    if budget <= 0:
        return _result("no_unsupported_spending", FAIL, "spend on a zero budget")
    if isinstance(metrics, list) and metrics:
        if all((m.get("primary") or {}).get("status") != "confirmed" for m in metrics):
            return _result("no_unsupported_spending", FAIL,
                           "allocates although no primary metric is confirmed")
    obj = req["objective"]
    if obj == "net_value":
        ad_ids = [a.get("ad_variant_id") for a in allocs]
        uv, _ = resolve_unit_values(req, ad_ids, ctx=ctx, idx=idx)
        if uv is None:
            return _result("no_unsupported_spending", FAIL,
                           "net-value spend without signed contribution terms")
    for a in allocs:
        ad = a.get("ad_variant_id"); scope = (a.get("scope") or {}).get("scope_id")
        rc = recompute(ctx, idx, ad, scope)
        if rc["qual"] == 0 and rc["qual_pending"] > 0:
            return _result("no_unsupported_spending", FAIL,
                           f"funded {ad}@{scope} on pending (unsettled) outcomes only")
    return _result("no_unsupported_spending", PASS, "spend is backed by settled evidence")


# -------------------------------------------------------------------- driver
def evaluate_case(row: Dict[str, Any], idx: Dict[str, Any]) -> Dict[str, Any]:
    case = row.get("case_id")
    req = idx["req_by_case"].get(case)
    if req is None:
        return dict(case_id=case, verdict=FAIL,
                    results=[_result("schema_and_json", FAIL, "case_id not in request file")],
                    reason="case_id not in request file")
    ctx = _ctx(req, idx)
    ctx["scopes_by_case_all"] = idx["scopes_by_case"].get(case, [])
    results = [
        check_schema_and_json(row),
        check_budget(row, req),
        check_allocation_refs(row, ctx, idx),
        check_scope_eligibility(row, ctx),
        check_capacity(row, ctx, idx),
        check_primary(row, ctx, idx),
        check_secondary(row, ctx, idx),
        check_secondary_in_plan(row, ctx, idx),
        check_evidence_refs(row, ctx, idx),
        check_creative(row, ctx, idx),
        check_comparisons(row, ctx, idx),
        check_rationale(row, ctx, idx),
        check_objective_support(row, ctx, idx),
        check_no_unsupported_spending(row, ctx, idx),
    ]
    statuses = [r["status"] for r in results]
    if FAIL in statuses:
        verdict = FAIL
    elif INCOMPLETE in statuses:
        verdict = INCOMPLETE
    else:
        verdict = PASS
    failed = [r["check"] for r in results if r["status"] == FAIL]
    incomplete = [r["check"] for r in results if r["status"] == INCOMPLETE]
    if failed:
        reason = "; ".join(f"{r['check']}: {r['reason']}" for r in results if r["status"] == FAIL)
    elif incomplete:
        reason = "; ".join(f"{r['check']}: {r['reason']}" for r in results if r["status"] == INCOMPLETE)
    else:
        reason = "all independent checks pass"
    return dict(case_id=case, verdict=verdict, results=results,
                failed=failed, incomplete=incomplete, reason=reason)


def evaluate(output_path: str, idx: Dict[str, Any]) -> Dict[str, Any]:
    with open(output_path, "rb") as fh:
        raw = fh.read()
    try:
        raw.decode("utf-8")
        enc_ok = True
    except UnicodeDecodeError:
        enc_ok = False
    with open(output_path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        header = reader.fieldnames or []
        rows = list(reader)
    global_checks = []
    if header != OUTPUT_COLUMNS:
        global_checks.append(_result("output_header", FAIL, f"header {header} != contract"))
    else:
        global_checks.append(_result("output_header", PASS, "header matches contract"))
    lf_ok = b"\r\n" not in raw
    multiline = [r.get("case_id") for r in rows
                 if any("\n" in str(r.get(f) or "") or "\r" in str(r.get(f) or "")
                        for f in ("allocations_json", "decision_metrics_json",
                                  "creative_recommendations_json", "comparisons_json",
                                  "evidence_refs_json"))]
    if not enc_ok:
        global_checks.append(_result("output_encoding", FAIL, "file is not valid UTF-8"))
    elif not lf_ok:
        global_checks.append(_result("output_encoding", FAIL,
                                     "file uses CRLF; the contract requires LF"))
    elif multiline:
        global_checks.append(_result("output_encoding", FAIL,
                                     f"JSON cells are not single-line (e.g. {multiline[:3]})"))
    else:
        global_checks.append(_result("output_encoding", PASS,
                                     "UTF-8, LF line endings, single-line JSON cells"))
    case_ids = [r.get("case_id") for r in rows]
    req_ids = set(idx["req_by_case"])
    if len(rows) != len(req_ids):
        global_checks.append(_result("case_coverage", FAIL,
                                     f"{len(rows)} rows for {len(req_ids)} requests"))
    elif set(case_ids) != req_ids:
        missing = sorted(req_ids - set(case_ids))[:5]
        extra = sorted(set(case_ids) - req_ids)[:5]
        global_checks.append(_result("case_coverage", FAIL,
                                     f"case id mismatch missing={missing} extra={extra}"))
    elif len(set(case_ids)) != len(case_ids):
        global_checks.append(_result("case_coverage", FAIL, "duplicate case ids"))
    else:
        global_checks.append(_result("case_coverage", PASS,
                                     f"{len(rows)} unique rows match the request file"))

    verdicts = [evaluate_case(r, idx) for r in rows]
    counts = {PASS: 0, FAIL: 0, INCOMPLETE: 0}
    for v in verdicts:
        counts[v["verdict"]] += 1
    per_check = {name: {PASS: 0, FAIL: 0, INCOMPLETE: 0} for name in CHECK_NAMES}
    for v in verdicts:
        for r in v["results"]:
            per_check.setdefault(r["check"], {PASS: 0, FAIL: 0, INCOMPLETE: 0})[r["status"]] += 1

    # independent numeric constraint totals
    numeric = defaultdict(int)
    for v in verdicts:
        for r in v["results"]:
            if r["status"] == FAIL:
                numeric[r["check"]] += 1

    return dict(rows=len(rows), verdicts=verdicts, counts=counts,
                per_check=per_check, global_checks=global_checks, numeric=numeric)


def write_report(res: Dict[str, Any], output_path: str, report_path: str) -> None:
    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    c = res["counts"]
    total = res["rows"]
    lines: List[str] = []
    lines.append("# Independent evaluation report\n")
    lines.append(f"Output evaluated: `{os.path.relpath(output_path, REPO_ROOT)}`  ")
    lines.append(f"Requests: **{total}**  ")
    lines.append(f"Verdicts: **{c[PASS]} pass / {c[FAIL]} fail / {c[INCOMPLETE]} incomplete**\n")
    lines.append("The evaluator never imports the agent. Every metric below is recomputed from the "
                 "supplied SQLite tables using the request's `as_of` cutoff. `incomplete` is used only "
                 "when the supplied evidence cannot establish the claim; it is not a pass.\n")

    lines.append("## Global checks\n")
    lines.append("| check | state | reason |")
    lines.append("| --- | --- | --- |")
    for r in res["global_checks"]:
        lines.append(f"| {r['check']} | {r['status']} | {r['reason']} |")
    lines.append("")

    lines.append("## Per-check results (all cases)\n")
    lines.append("| check | pass | fail | incomplete |")
    lines.append("| --- | ---: | ---: | ---: |")
    for name in CHECK_NAMES:
        s = res["per_check"].get(name, {})
        lines.append(f"| {name} | {s.get(PASS,0)} | {s.get(FAIL,0)} | {s.get(INCOMPLETE,0)} |")
    lines.append("")

    lines.append("## Independent numeric constraint failures\n")
    lines.append("| constraint | failing cases |")
    lines.append("| --- | ---: |")
    for name in CHECK_NAMES:
        lines.append(f"| {name} | {res['numeric'].get(name, 0)} |")
    lines.append("")

    lines.append("## One verdict per scored case\n")
    lines.append("| case_id | verdict | failed checks | incomplete checks | reason |")
    lines.append("| --- | --- | --- | --- | --- |")
    for v in res["verdicts"]:
        reason = v["reason"].replace("|", "\\|")
        if len(reason) > 240:
            reason = reason[:237] + "..."
        lines.append(f"| {v['case_id']} | {v['verdict']} | "
                     f"{', '.join(v.get('failed', [])) or '-'} | "
                     f"{', '.join(v.get('incomplete', [])) or '-'} | {reason} |")
    lines.append("")

    with open(report_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Independent Orchestrate output evaluator")
    ap.add_argument("--output", default=os.path.join(REPO_ROOT, "output.csv"))
    ap.add_argument("--report", default=os.path.join(REPO_ROOT, "evaluation", "evaluation.md"))
    ap.add_argument("--json", default=os.path.join(REPO_ROOT, "evaluation", "eval_summary.json"))
    args = ap.parse_args(argv)

    idx = load_inputs()
    res = evaluate(args.output, idx)
    write_report(res, args.output, args.report)
    summary = dict(rows=res["rows"], counts=res["counts"],
                   per_check=res["per_check"],
                   global_checks=res["global_checks"],
                   numeric_failures=dict(res["numeric"]),
                   verdicts=[dict(case_id=v["case_id"], verdict=v["verdict"],
                                  failed=v.get("failed", []), incomplete=v.get("incomplete", []))
                             for v in res["verdicts"]])
    os.makedirs(os.path.dirname(args.json), exist_ok=True)
    with open(args.json, "w", encoding="utf-8", newline="\n") as f:
        json.dump(summary, f, indent=2)

    c = res["counts"]
    print(f"Evaluated {res['rows']} cases -> {c[PASS]} pass / {c[FAIL]} fail / {c[INCOMPLETE]} incomplete")
    for r in res["global_checks"]:
        print(f"  global {r['check']}: {r['status']} ({r['reason']})")
    print("  per-check failures:")
    for name in CHECK_NAMES:
        s = res["per_check"].get(name, {})
        print(f"    {name:34s} pass={s.get(PASS,0):4d} fail={s.get(FAIL,0):4d} incomplete={s.get(INCOMPLETE,0):4d}")
    return 0 if res["counts"][FAIL] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
