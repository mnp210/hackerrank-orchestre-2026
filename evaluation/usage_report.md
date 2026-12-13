# Usage report

Run timestamp (UTC): `2026-12-13T09:22:10+00:00`  
Command that regenerates this run: `python code/main.py`  
Output: `output.csv` (1,598,926 bytes, 500 rows)  
Wall clock: **32.1s** for all 500 requests on the development machine (CPython 3.14.7).

## Model calls, tokens and cost

| field | value |
| --- | ---: |
| provider | none configured |
| model | n/a |
| LLM calls | 0 |
| input tokens | 0 |
| output tokens | 0 |
| total tokens | 0 |
| estimated cost (USD) | 0.0000 |
| LLM errors | 0 |

No LLM credentials were configured for the recorded run, so the run made **zero LLM calls**. The counters above come from `llm.py`'s own accounting, not from an estimate. The numeric decisions are produced by the deterministic evidence engine regardless of whether a model is configured; an enabled model may only re-word an already-computed rationale and can never change an amount.

### Deterministic engine work

- 500 requests read from `dataset/marketing_requests.csv`.
- Evidence joined per request from `delivery_report`, `outcome_reports`, `secondary_reports`, `case_scopes`, `ad_limits`, `ab_tests`, `ads` and `video_segment_metrics`, always filtered to `reported_on <= as_of` and `settles_on <= as_of` (or unsettled rows excluded).
- Allocation by capacity- and scope-capped proportional water-filling; no randomness, so reruns are byte-identical.

## Creative assets inspected

- Unique media paths opened during the scored run (assets behind funded placements): **56**.
- Video frames analysed during the run: **72**.

| run status | assets |
| --- | ---: |
| inspected_pixels | 32 |
| inspected_frames | 24 |

For coverage, every media path referenced by any ad was also opened: **80/80** decode successfully (213 ad rows reference a file), **84** video frames analysed across that sweep.

| coverage status | assets |
| --- | ---: |
| inspected_pixels | 52 |
| inspected_frames | 28 |

Inspection means the file was opened: images are decoded with Pillow and measured (size, brightness, contrast, sharpness, dominant colours); videos are decoded with ffmpeg frames at real segment timestamps and compared frame to frame for scene changes. `missing` means no file was supplied, and the creative recommendation then stays on copy/CTA text and explicitly says no visual asset was inspected.

Examples:
- `ad_28` [inspected_pixels]: image 338x600 brightness=125.5 contrast=38.0 dominant=[0, 158, 219]
- `ad_52` [inspected_frames]: video 15.02s, 3 frames, largest scene change at 00:12
- `ad_121` [inspected_frames]: video 43.07s, 3 frames, largest scene change at 00:34
- `ad_116` [inspected_frames]: video 15.02s, 3 frames, largest scene change at 00:06
- `ad_25` [inspected_pixels]: image 600x600 brightness=222.3 contrast=53.4 dominant=[255, 255, 255]

## Independent evaluation of this run

- **500 pass / 0 fail / 0 incomplete** across 500 cases (`evaluation/evaluation.md`).
- Hard numeric constraint failures: 0.
- `incomplete` is reserved for cases where the supplied evidence cannot settle a claim (missing signed net-value terms, or a secondary rate still pending at the cutoff). Those cases are not counted as passes.

## Cost summary

- Model spend for this run: **$0.0000**.
- Compute is local CPU time only; there is no paid API dependency in the recorded run.
