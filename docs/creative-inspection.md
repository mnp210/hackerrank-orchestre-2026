# Creative Inspection & Visual Verification

Creative analysis lives in `code/creative_inspector.py` and `code/agent.py` (`build_creative` and `_check_creative_gate`). A core engineering principle of this system is **never fabricating semantic understanding of images or video frames**.

## What `creative_inspector.py` Actually Measures

| Media Type | Method | Concrete Measurements | Segment Cache Isolation |
|---|---|---|---|
| **Images** | **Pillow** (`PIL.Image`, `ImageStat`, `ImageFilter.FIND_EDGES`) | Dimensions, aspect ratio, grayscale brightness, stddev contrast, edge-filter sharpness, adaptive-palette dominant RGB colors, non-white foreground luminance (`foreground_luminance()`). | Keyed in `_CACHE` by path. |
| **Videos** | **Bundled `imageio-ffmpeg` + NumPy** | Decodes frames at real `video_segment_metrics` timestamps (`segment_start_ms` / `segment_end_ms`) or uniform samples; computes mean absolute grayscale frame difference across consecutive frames to locate scene transitions. | Keyed in `_SEG_CACHE` by `(media_path, seg_key)` to avoid stale cache collisions across requests. |
| **Image Text / Labels** | **Windows WinRT OCR** (`Windows.Media.Ocr.OcrEngine` via `powershell.exe` on `os.name == "nt"`) | Extracts visible text from full images or specified top-crop fractions (`top_fraction`); returns `status: "unavailable"` safely on non-Windows OSes. | Keyed in `_OCR_CACHE` by `(media_path, top_fraction)`. |

## Creative Placement Gates & Honest Uncertainty

- **Storefront Address & Crop Gates (`case_638`, `case_639`, `case_452`):** Full-image WinRT OCR detected a non-Panchvati CIDCO Waluj address on the shared Amul Nashik storefront still. On `case_638`, top-76% crop OCR (`top_fraction=0.76`) verified removal of the conflicting address (`visual_verification: "ocr_verified"`). On `case_639` (production locked to full image), both ads failed the gate and `$150.00` stayed unallocated.
- **Edition Cover Labels (`case_241`, `case_579`):** WinRT OCR distinguished `"for Financial Services"` covers from general engineering editions according to each active trafficking handoff.
- **Product SKU Still Contrast (`case_78`, `case_588`):** Cross-platform `foreground_luminance()` separated the dark shoe (`fg_mean_lum = 48.8`) from the light-upper white SKU (`fg_mean_lum = 180.0`) (`visual_verification: "pixel_verified"`).
- **Video UI Dialog Limitation (`case_268`, `case_627`):** `media/github/automate-release-notes-1123269653856922.mp4` (`360x360`) contains ~5px modal UI text (`setup dialog` vs. `Highlights section`) that remains unreadable under WinRT OCR even with 4x Lanczos upscaling, and no vision API credentials are configured. These cases retain **`visual_verification: "unverified"`** and select segments strictly by `cta_clicks` engagement (`"highest observed CTA-click count in the segment metrics"`), never claiming semantic action or UI text verification.
- **Copy/CTA Fallback:** Ads with no `media_path` fall back cleanly to copy/CTA recommendations explicitly stating no visual asset was inspected.
