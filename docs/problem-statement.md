# Problem Statement

## Overview

The **HackerRank Orchestrate (December 2026)** challenge models a budget allocation problem at a digital marketing agency managing **30 client campaigns** across **500 scored requests**.

Each marketing request specifies:
- A client campaign (`campaign_id`) and decision review ID (`case_id`).
- An evidence cutoff timestamp (`as_of`) and decision deadline (`decision_deadline`).
- A remaining campaign budget in USD (`budget_usd`).
- A primary optimization objective (`objective`: `cost_per_outcome`, `max_confirmed_outcomes`, or `net_value`) paired with a qualifying outcome event (`success_event`).
- A guardrail secondary metric (`secondary_metric`, `secondary_operator`, `secondary_limit_pct`), such as return rate `<= 8%` or uninstall rate `<= 10%`.
- Specific business constraints inside the `question` field (such as per-unit contribution terms, indivisible block bookings, custom minimum settled outcome floors, crop approvals, or follow-up A/B test pricing and deadlines).

## Core Challenge Requirements

For every request, the solution must produce a valid structured plan (`output.csv`) that:
1. Retrieves the campaign brief, eligible placement scopes (`case_scopes`), historical deliveries, qualifying outcomes, secondary metric reports, ad spend/capacity limits (`ad_limits`), A/B experiments (`ab_tests`), and video segment engagement (`video_segment_metrics`).
2. Strictly enforces the temporal cutoff `as_of` across every table so future records (`delivery_date > as_of`, `reported_on > as_of`, `effective_on > as_of`) or unsettled outcomes (`settles_on > as_of` or null counts) never contaminate confirmed decisions.
3. Funds only eligible, capacity-available, visually compliant, and safety-confirmed `(ad, scope)` pairs without exceeding per-ad limits, aggregate scope caps, or the request budget.
4. Reconciles allocated USD and unallocated budget to the exact cent (`sum(allocation_usd) + unallocated_budget_usd == budget_usd`), intentionally leaving funds unallocated when evidence is insufficient, net value is non-positive, or constraints conflict.
5. Inspects real image/video assets rather than emitting placeholder creative text, analyzes completed A/B tests (or proposes budget- and deadline-checked future experiments), attaches verifiable `source_id` citations, and summarizes the plan in a grounded `rationale`.
6. Pairs the agent with an **independent evaluator** that recomputes metrics from raw SQLite tables without sharing agent code, plus a truthful token/cost report.
