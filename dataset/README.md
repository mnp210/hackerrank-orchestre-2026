# Official Competition Dataset Instructions

## Why the Challenge Dataset Is Not Redistributed Here

The official input files—including the 8 SQLite databases (`*.sqlite`), `marketing_requests.csv`, sample files, 30 markdown campaign briefs (`campaign_briefs/`), and brand image/video creative assets (`media/`)—originate from the upstream HackerRank challenge repository (`interviewstreet/hackerrank-orchestrate-december26`), which does not include an open-source redistribution license (`licenseInfo: null`), and `media/` contains third-party brand creatives.

To respect copyright, third-party brand media rights, and competition rules, the dataset binaries and brand assets are **deliberately excluded** from this public repository (see `.gitignore`).

## How to Obtain Permitted Inputs for Local Reproduction

Clone the official challenge starter repository and copy its `dataset/` folder into this repository's `dataset/` directory:

**Windows (PowerShell):**
```powershell
git clone https://github.com/interviewstreet/hackerrank-orchestrate-december26.git ..\upstream-orchestrate
Copy-Item -Recurse -Force ..\upstream-orchestrate\dataset\* .\dataset\
```

**macOS / Linux:**
```bash
git clone https://github.com/interviewstreet/hackerrank-orchestrate-december26.git ../upstream-orchestrate
cp -r ../upstream-orchestrate/dataset/* ./dataset/
```

Expected local contents inside `dataset/` once populated:
- `marketing_requests.csv` (500 scored requests)
- `sample_marketing_requests.csv` and `sample_output.csv` (37 worked sample cases)
- `output.csv` (blank header template) and `output_json.md`
- `ads.sqlite`, `case_scopes.sqlite`, `delivery_report.sqlite`, `outcome_reports.sqlite`, `secondary_reports.sqlite`, `ad_limits.sqlite`, `ab_tests.sqlite`, `video_segment_metrics.sqlite`
- `campaign_briefs/` (30 markdown campaign briefs)
- `media/` (image and video assets referenced by `ads.sqlite`)

> Note: You can run offline unit tests in [`tests/test_offline_unit.py`](../tests/test_offline_unit.py) immediately without downloading the competition dataset.
