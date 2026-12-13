# Known Limitations & Honest Scoping

Although all **500** cases pass the independent evaluator (`500 pass / 0 fail / 0 incomplete`), the final submission audit issued a **CONDITIONAL GO** verdict rather than unconditional perfection because of the following explicit limitations:

1. **Two Semantic Video UI Modal Checks Remain Unverified (`case_268`, `case_627`):**
   - Both requests depend on distinguishing tiny ~5px UI modal screens (`setup dialog` vs. `Highlights section`) inside `media/github/automate-release-notes-1123269653856922.mp4` (`360x360`).
   - Direct testing confirmed that neither raw frames nor 4x Lanczos-upscaled frames produce readable modal UI text under `Windows.Media.Ocr.OcrEngine`, and no vision LLM API key was configured.
   - Consequently, both cases keep `visual_verification: "unverified"` in `creative_recommendations_json` and state the UI text limitation explicitly in `rationale` rather than fabricating visual claims.

2. **Windows-Specific Local OCR Dependency:**
   - `creative_inspector.ocr_image()` invokes Windows WinRT OCR (`Windows.Media.Ocr.OcrEngine` via `powershell.exe`).
   - On Linux or macOS containers without Windows WinRT, `ocr_image()` returns `status: "unavailable"` safely without crashing, meaning image OCR placement gates (`case_638`, `case_639`, `case_241`, `case_579`) are skipped/treated as unverified unless run on Windows. Cross-platform pixel luminance checks (`case_78`, `case_588`) and copy checks (`case_452`) work on all operating systems via Pillow/Python.

3. **Clean-Room OS Test Coverage:**
   - Full 500-case clean-room reproduction was executed and verified on **Windows (`CPython 3.14.7`)**. Linux and macOS environments are supported by the Python code and offline unit test suite, but full 500-case clean-room runs on non-Windows OSes were not executed here.

4. **Static Challenge Evidence Scope:**
   - All optimization relies strictly on the supplied SQLite snapshots, briefs, and media at each `as_of` cutoff; historical efficiency is an empirical indicator at cutoff, not a forward guarantee.
