# Database Design

The data access layer (`code/da_evidence.py`) opens **8 read-only SQLite databases** under `dataset/`.

## Entity Relationships

```mermaid
erDiagram
    MARKETING_REQUESTS ||--o{ CASE_SCOPES : has_case_id
    MARKETING_REQUESTS }o--|| CAMPAIGN_BRIEFS : references_campaign
    CAMPAIGN_BRIEFS ||--o{ ADS : defines
    CASE_SCOPES ||--o{ DELIVERY_REPORT : runs_in
    ADS ||--o{ DELIVERY_REPORT : served_as
    DELIVERY_REPORT ||--o{ OUTCOME_REPORTS : records
    DELIVERY_REPORT ||--o{ SECONDARY_REPORTS : measures
    DELIVERY_REPORT ||--o{ VIDEO_SEGMENT_METRICS : tracks
    DELIVERY_REPORT ||--o{ AB_TESTS : assigned_to_arm
    CASE_SCOPES ||--o{ AD_LIMITS : constrains
    ADS ||--o{ AD_LIMITS : constrains
```

## Database Roles

1. **`case_scopes.sqlite` (`case_scopes`)**
   - Defines target markets, audiences, platforms, channels, devices, OS, languages, and age bands for a `case_id`.
   - Enforces placement `eligible` flags (`eligible == 1` required for funding) and aggregate scope dollar caps (`max_spend_usd`).
2. **`ads.sqlite` (`ads`)**
   - Catalog of client and peer ads (`ad_id`, `campaign_id`, `ad_copy`, `cta`, `media_path`, `ad_source`, `brand`).
   - Supplies asset paths for visual/OCR inspection and copy/CTA text for fallback or wording validation.
3. **`delivery_report.sqlite` (`delivery_report`)**
   - Links `(ad_id, scope_id)` pairs to historical ad runs (`delivery_id`, `delivery_date`, `spend_usd`, `impressions`, `clicks`).
   - Only deliveries with `delivery_date <= as_of` are retrieved for candidate scoring.
4. **`outcome_reports.sqlite` (`outcome_reports`)**
   - Records downstream outcome snapshots (`report_id`, `delivery_id`, `event`, `stage`, `count`, `reported_on`, `settles_on`, `measurement_definition`).
   - Settled counts drive `qual_settled` and historical CPO/net value; rows with `settles_on > as_of` or `count IS NULL` stay pending.
5. **`secondary_reports.sqlite` (`secondary_reports`)**
   - Records secondary risk metrics (`report_id`, `delivery_id`, `metric`, `numerator`, `denominator`, `reported_on`, `settles_on`), such as refund/return/uninstall rates.
   - Rates are pooled by summing numerators and denominators (`100 * num / den`), never averaged across deliveries.
6. **`ad_limits.sqlite` (`ad_limits`)**
   - Stores per-`(scope_id, ad_id)` dollar caps (`max_spend_usd`), fulfillment unit ceilings (`remaining_capacity`), clearance dates (`effective_on`, `reported_on`), and signed finance/booking/trafficking notes (`reason`).
7. **`ab_tests.sqlite` (`ab_tests`)**
   - Stores completed experiment designs (`comparison_id`, `arm_id`, `delivery_id`, `changed_element`, `held_fixed`, `reported_on`).
8. **`video_segment_metrics.sqlite` (`video_segment_metrics`)**
   - Tracks per-timestamp segment engagement (`segment_report_id`, `delivery_id`, `segment_start_ms`, `segment_end_ms`, `cta_clicks`, `reported_on`) used to select candidate video segments for testing without fabricating visual semantics.
