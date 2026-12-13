"""Real creative inspection for ads.media_path.

No claim of inspection is made unless the file was actually opened and analysed.

Images  : opened with Pillow and analysed at the pixel level (size, aspect,
          brightness, contrast, colourfulness, dominant colours, sharpness).
Videos  : decoded with the ffmpeg binary bundled by ``imageio-ffmpeg``; frames are
          extracted at chosen timestamps and analysed, and consecutive-frame
          differences are used to locate scene changes.  When the video has row(s)
          in ``video_segment_metrics`` those timestamp bounds are used as the
          inspection points and linked to segment engagement.

If an optional vision model is configured (``llm.get_client().vision_available()``)
an image caption is requested and attached; otherwise observations stay at the
pixel level and are labelled as such.  Nothing is invented.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
import hashlib
from typing import Dict, List, Optional, Any, Tuple

try:
    from PIL import Image, ImageFilter, ImageStat
except Exception:  # pragma: no cover
    Image = None

import llm as _llm


DATASET_DIR = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dataset"))

# per-process cache: media_path -> latest record, and (media_path, seg_key) -> exact record
_CACHE: Dict[str, Dict[str, Any]] = {}
_SEG_CACHE: Dict[Tuple[str, Tuple[Any, ...]], Dict[str, Any]] = {}
_OCR_CACHE: Dict[Tuple[str, Optional[float]], Dict[str, Any]] = {}
_TMP = tempfile.mkdtemp(prefix="orch_creative_")


def _abs_media(media_path: str) -> Optional[str]:
    if not media_path:
        return None
    # Some rows contain a newline-separated gallery; inspect the first existing file.
    candidates = [p.strip() for p in str(media_path).replace("\\", "/").split("\n") if p.strip()]
    for c in candidates:
        full = c if os.path.isabs(c) else os.path.join(DATASET_DIR, c.replace("/", os.sep))
        if os.path.exists(full):
            return full
    return None


def _ffmpeg_exe() -> Optional[str]:
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        for name in ("ffmpeg", "ffmpeg.exe"):
            from shutil import which
            p = which(name)
            if p:
                return p
    return None


def _frame_stats(img) -> Dict[str, Any]:
    small = img.convert("RGB")
    # downscale for speed
    w, h = small.size
    scale = max(1, int(max(w, h) / 320))
    if scale > 1:
        small = small.resize((max(1, w // scale), max(1, h // scale)))
    gray = small.convert("L")
    stat = ImageStat.Stat(gray)
    brightness = round(stat.mean[0], 1)
    contrast = round(stat.stddev[0], 1)
    edges = gray.filter(ImageFilter.FIND_EDGES)
    sharpness = round(ImageStat.Stat(edges).mean[0], 2)
    # dominant colours via adaptive palette
    pal = small.convert("P", palette=Image.ADAPTIVE, colors=5).convert("RGB")
    counts = pal.getcolors(maxcolors=256 * 256) or []
    counts.sort(reverse=True)
    total = sum(c for c, _ in counts) or 1
    dominants = [{"rgb": list(col), "pct": round(100 * c / total, 1)} for c, col in counts[:3]]
    return {
        "brightness": brightness,
        "contrast": contrast,
        "sharpness": sharpness,
        "dominant_colors": dominants,
    }


def _diff(a_img, b_img) -> float:
    """Mean absolute difference of two grayscale thumbnails (0-255)."""
    try:
        import numpy as np
    except Exception:
        return -1.0
    size = (64, 36)
    a = np.asarray(a_img.convert("L").resize(size), dtype="float32")
    b = np.asarray(b_img.convert("L").resize(size), dtype="float32")
    return round(float(np.abs(a - b).mean()), 2)


def _video_duration(exe: str, path: str) -> Optional[float]:
    import re
    try:
        p = subprocess.run([exe, "-i", path], capture_output=True, text=True, timeout=30)
        m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", p.stderr)
        if m:
            h, mnt, s = m.groups()
            return round(int(h) * 3600 + int(mnt) * 60 + float(s), 2)
    except Exception:
        return None
    return None


def _extract_frame(exe: str, path: str, t: float) -> Optional[Any]:
    out = os.path.join(_TMP, f"f_{hashlib.md5((path+str(t)).encode()).hexdigest()}.png")
    try:
        p = subprocess.run([exe, "-y", "-ss", str(t), "-i", path, "-frames:v", "1", out],
                           capture_output=True, text=True, timeout=40)
        if os.path.exists(out) and os.path.getsize(out) > 0 and Image is not None:
            return Image.open(out).copy()
    except Exception:
        return None
    return None


def _mmss(ms_or_s: float, is_ms: bool = True) -> str:
    s = ms_or_s / 1000.0 if is_ms else float(ms_or_s)
    m = int(s // 60)
    sec = int(round(s - m * 60))
    if sec == 60:
        m += 1
        sec = 0
    return f"{m:02d}:{sec:02d}"


def inspect_media(media_path: str,
                  segments: Optional[List[Dict[str, Any]]] = None,
                  allow_vision: bool = True) -> Dict[str, Any]:
    """Inspect one asset and return a structured, honest record."""
    key = str(media_path)
    seg_key = tuple(
        (s.get("segment_report_id"), s.get("segment_start_ms"), s.get("segment_end_ms"))
        for s in segments
    ) if segments else ()
    full_key = (key, seg_key)
    if full_key in _SEG_CACHE:
        return _SEG_CACHE[full_key]

    rec: Dict[str, Any] = {
        "asset_path": media_path,
        "status": "missing",
        "kind": None,
        "observations": {},
        "timestamps": [],
        "segment_evidence": [],
        "vision_caption": None,
        "limitations": [],
        "inspection_method": None,
    }
    full = _abs_media(media_path)
    if full is None:
        rec["limitations"].append("media file not found on disk")
        _CACHE[key] = rec
        _SEG_CACHE[full_key] = rec
        return rec

    ext = os.path.splitext(full)[1].lower()
    rec["asset_path"] = os.path.relpath(full, DATASET_DIR).replace(os.sep, "/")

    if ext in (".jpg", ".jpeg", ".png", ".webp", ".gif") and Image is not None:
        rec["kind"] = "image"
        try:
            img = Image.open(full)
            img.load()
            stats = _frame_stats(img)
            rec["observations"] = {
                "width": img.size[0], "height": img.size[1],
                "aspect_ratio": round(img.size[0] / img.size[1], 3) if img.size[1] else None,
                **stats,
            }
            rec["status"] = "inspected_pixels"
            rec["inspection_method"] = "Pillow pixel analysis"
            if allow_vision:
                client = _llm.get_client()
                if client.vision_available():
                    import base64
                    buf = os.path.join(_TMP, "cap.png")
                    img.convert("RGB").save(buf)
                    with open(buf, "rb") as fh:
                        b64 = base64.b64encode(fh.read()).decode()
                    cap = client.caption_image(b64, "image/png",
                                               "Describe the subjects, setting, product and any visible text or CTA.")
                    if cap is not None:
                        rec["vision_caption"] = cap.text
                        rec["inspection_method"] = "Pillow pixel analysis + vision model"
                        rec["status"] = "inspected_vision"
                    else:
                        rec["limitations"].append("vision model configured but caption call failed")
                else:
                    rec["limitations"].append("no vision model configured; observations are pixel-level only")
        except Exception as exc:
            rec["status"] = "error"
            rec["limitations"].append(f"image open failed: {exc}")
        _CACHE[key] = rec
        _SEG_CACHE[full_key] = rec
        return rec

    if ext in (".mp4", ".mov", ".webm", ".avi", ".mkv"):
        rec["kind"] = "video"
        exe = _ffmpeg_exe()
        if exe is None:
            rec["status"] = "unavailable"
            rec["limitations"].append("no ffmpeg available for frame extraction")
            _CACHE[key] = rec
            _SEG_CACHE[full_key] = rec
            return rec
        duration = _video_duration(exe, full)
        rec["observations"]["duration_s"] = duration

        # Choose inspection timestamps from real segment metrics when present.
        times: List[float] = []
        if segments:
            for seg in segments:
                a = seg.get("segment_start_ms")
                b = seg.get("segment_end_ms")
                if a is None:
                    continue
                mid = (float(a) + float(b if b is not None else a)) / 2000.0
                times.append(round(mid, 2))
                rec["segment_evidence"].append({
                    "segment_report_id": seg.get("segment_report_id"),
                    "start": _mmss(float(a)), "end": _mmss(float(b if b is not None else a)),
                    "playbacks_at_start": seg.get("playbacks_at_start"),
                    "playbacks_at_end": seg.get("playbacks_at_end"),
                    "cta_clicks": seg.get("cta_clicks"),
                })
        if not times and duration:
            times = [round(duration * f, 2) for f in (0.05, 0.4, 0.8)]
        if not times:
            times = [0.0]

        frames = []
        for t in times:
            img = _extract_frame(exe, full, t)
            if img is None:
                continue
            st = _frame_stats(img)
            frames.append({"t_s": t, "t": _mmss(t, is_ms=False), "stats": st, "_img": img})
        if not frames:
            rec["status"] = "error"
            rec["limitations"].append("frame extraction failed")
            _CACHE[key] = rec
            _SEG_CACHE[full_key] = rec
            return rec

        # scene-change scores between consecutive frames
        for i, fr in enumerate(frames):
            if i == 0:
                fr["scene_change_from_prev"] = 0.0
            else:
                fr["scene_change_from_prev"] = _diff(frames[i - 1]["_img"], fr["_img"])
        # sharpest & largest scene change
        sharpest = max(frames, key=lambda f: f["stats"]["sharpness"])
        if len(frames) > 1:
            biggest = max(frames[1:], key=lambda f: f["scene_change_from_prev"])
        else:
            biggest = frames[0]
        rec["timestamps"] = [
            {"t": fr["t"], "t_s": fr["t_s"], "brightness": fr["stats"]["brightness"],
             "sharpness": fr["stats"]["sharpness"],
             "scene_change_from_prev": fr["scene_change_from_prev"],
             "dominant_color": fr["stats"]["dominant_colors"][0]["rgb"] if fr["stats"]["dominant_colors"] else None}
            for fr in frames
        ]
        rec["observations"].update({
            "frames_analyzed": len(frames),
            "sharpest_t": sharpest["t"],
            "largest_scene_change_t": biggest["t"],
            "largest_scene_change_score": biggest["scene_change_from_prev"],
        })
        rec["status"] = "inspected_frames"
        rec["inspection_method"] = "ffmpeg frame extraction + Pillow/numpy analysis"
        if not segments:
            rec["limitations"].append("no video_segment_metrics rows; frame timestamps sampled, not segment-linked")
        for fr in frames:
            fr.pop("_img", None)
        _CACHE[key] = rec
        _SEG_CACHE[full_key] = rec
        return rec

    rec["kind"] = "unsupported"
    rec["status"] = "unsupported"
    rec["limitations"].append(f"unsupported media extension: {ext}")
    _CACHE[key] = rec
    _SEG_CACHE[full_key] = rec
    return rec


def summarize(rec: Dict[str, Any]) -> str:
    """Short, honest human-readable summary of an inspection record."""
    if rec["status"] in ("missing", "unavailable", "unsupported", "error"):
        return f"{rec['asset_path']}: not inspected ({rec['status']})"
    if rec["kind"] == "image":
        o = rec["observations"]
        return (f"image {o.get('width')}x{o.get('height')} brightness={o.get('brightness')} "
                f"contrast={o.get('contrast')} dominant={o.get('dominant_colors', [{}])[0].get('rgb')}")
    o = rec["observations"]
    return (f"video {o.get('duration_s')}s, {o.get('frames_analyzed')} frames, "
            f"largest scene change at {o.get('largest_scene_change_t')}")


def ocr_image(media_path: str, top_fraction: Optional[float] = None) -> Dict[str, Any]:
    """Run local Windows WinRT OCR on an image (or top crop) if available on Windows."""
    key = (str(media_path), top_fraction)
    if key in _OCR_CACHE:
        return _OCR_CACHE[key]

    res: Dict[str, Any] = {
        "status": "unavailable",
        "method": None,
        "text": None,
        "top_fraction": top_fraction,
    }
    full = _abs_media(media_path)
    if full is None or Image is None or os.name != "nt":
        _OCR_CACHE[key] = res
        return res

    try:
        target = full
        if top_fraction is not None and 0.0 < top_fraction < 1.0:
            im = Image.open(full)
            im.load()
            w, h = im.size
            crop = im.crop((0, 0, w, max(1, int(round(h * top_fraction)))))
            target = os.path.join(_TMP, f"ocr_{hashlib.md5((full + str(top_fraction)).encode()).hexdigest()}.png")
            crop.save(target)
        else:
            # Ensure a clean PNG/JPG path
            target = os.path.abspath(full)

        ps_path = os.path.join(_TMP, "winrt_ocr.ps1")
        if not os.path.exists(ps_path):
            ps_code = (
                "param([string]$ImgPath)\n"
                "Add-Type -AssemblyName System.Runtime.WindowsRuntime\n"
                "$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime]\n"
                "$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType=WindowsRuntime]\n"
                "$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime]\n"
                "function Await($WinRtTask, $ResultType) {\n"
                "  $asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]\n"
                "  $asTask = $asTask.MakeGenericMethod($ResultType)\n"
                "  $netTask = $asTask.Invoke($null, @($WinRtTask))\n"
                "  $netTask.Wait(-1) | Out-Null\n"
                "  $netTask.Result\n"
                "}\n"
                "$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()\n"
                "if ($null -eq $engine) { exit 2 }\n"
                "$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($ImgPath)) ([Windows.Storage.StorageFile])\n"
                "$stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])\n"
                "$decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])\n"
                "$bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])\n"
                "$ocr = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])\n"
                "Write-Output $ocr.Text\n"
            )
            with open(ps_path, "w", encoding="utf-8", newline="\n") as pf:
                pf.write(ps_code)

        p = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps_path, "-ImgPath", target],
            capture_output=True, text=True, timeout=20,
        )
        if p.returncode == 0:
            res["status"] = "ocr_ok"
            res["method"] = "Windows.Media.Ocr.OcrEngine"
            res["text"] = p.stdout.strip()
    except Exception as exc:
        res["status"] = "error"
        res["error"] = str(exc)

    _OCR_CACHE[key] = res
    return res


def foreground_luminance(media_path: str) -> Optional[Dict[str, Any]]:
    """Measure non-white foreground pixel luminance for product-still contrast checks."""
    full = _abs_media(media_path)
    if full is None or Image is None:
        return None
    try:
        im = Image.open(full).convert("RGB")
        im.thumbnail((200, 200))
        pixels = list(im.getdata())
        fg = [0.299 * r + 0.587 * g + 0.114 * b for (r, g, b) in pixels if min(r, g, b) < 245]
        if not fg:
            return {"fg_pixels": 0, "fg_mean_lum": 255.0, "fg_light_pct": 100.0}
        light = sum(1 for v in fg if v >= 140.0)
        return {
            "fg_pixels": len(fg),
            "fg_mean_lum": round(sum(fg) / len(fg), 1),
            "fg_light_pct": round(100.0 * light / len(fg), 1),
        }
    except Exception:
        return None


if __name__ == "__main__":
    import sys, json
    mp = sys.argv[1] if len(sys.argv) > 1 else "media/stripe/payment-link-checkout-1.jpg"
    print(json.dumps(inspect_media(mp), indent=2, default=str))
