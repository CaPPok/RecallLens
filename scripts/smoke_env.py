"""T2.01 environment smoke test for RecallLens.

Input : optional --image <path> (one or more packaging photos), --runs N.
Output: prints Python/OS/package versions, OCR init time and per-image OCR
        timings; last line is "SMOKE: PASS" (exit 0) or "SMOKE: FAIL" (exit 1).

Without --image the OCR engine still runs once on a synthetic image drawn
here (text "LOT 0725"), so "OCR chạy" is verified on every run.
Images are never written to disk or logged; only line counts and timings.

Usage (from repo root):
    python scripts/smoke_env.py
    python scripts/smoke_env.py --image path/to/label.jpg --runs 3
"""
from __future__ import annotations

import argparse
import importlib
import platform
import statistics
import struct
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# (import name, display name, required)
PACKAGES = [
    ("django", "Django", True),
    ("onnxruntime", "onnxruntime", True),
    ("rapidocr", "rapidocr", True),
    ("PIL", "Pillow", True),
    ("numpy", "numpy", True),
    ("cv2", "opencv-python-headless", True),
    ("pandas", "pandas", True),
    ("scipy", "scipy", False),
    ("rapidfuzz", "rapidfuzz", False),
    ("matplotlib", "matplotlib", False),
    ("pytest", "pytest", False),
]


def _version(mod) -> str:
    """Return a module's version string, or '?' when it exposes none."""
    v = getattr(mod, "__version__", None) or getattr(mod, "VERSION", None)
    if isinstance(v, tuple):
        v = ".".join(str(x) for x in v)
    if v is None:
        try:
            from importlib.metadata import version

            v = version(mod.__name__)
        except Exception:
            v = "?"
    return str(v)


def check_imports() -> list[str]:
    """Import each package, print its version; return names of failed required ones."""
    failed = []
    for name, label, required in PACKAGES:
        tag = "required" if required else "optional"
        try:
            mod = importlib.import_module(name)
            print(f"  [ok]   {label:<24} {_version(mod):<12} ({tag})")
        except Exception as exc:  # ImportError or a broken native build
            print(f"  [FAIL] {label:<24} {type(exc).__name__}: {exc} ({tag})")
            if required:
                failed.append(label)
    return failed


def synthetic_label():
    """Draw a plain label image with known text; returns a PIL RGB image."""
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", (900, 260), "white")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.load_default(size=64)
    except TypeError:  # Pillow < 10.1 has no sized default font
        font = ImageFont.load_default()
    draw.text((40, 40), "LOT 0725", fill="black", font=font)
    draw.text((40, 140), "HSD 01/12/2027", fill="black", font=font)
    return img


def run_ocr(engine, image, runs: int) -> tuple[list[float], list[dict]]:
    """Run OCR `runs` times on one image; return per-run seconds and last result."""
    from src.modeling.ocr import recognize_image

    times, lines = [], []
    for _ in range(runs):
        t0 = time.perf_counter()
        lines = recognize_image(engine, image, "original")
        times.append(time.perf_counter() - t0)
    return times, lines


def report_times(label: str, times: list[float], lines: list[dict]) -> None:
    """Print first-run time and the median of later runs."""
    first = times[0]
    rest = times[1:]
    msg = f"  {label}: {len(lines)} dòng OCR | lần đầu {first:.2f}s"
    if rest:
        msg += f" | các lần sau median {statistics.median(rest):.2f}s (n={len(rest)}, max {max(rest):.2f}s)"
    print(msg)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="RecallLens environment smoke test (T2.01)")
    ap.add_argument("--image", nargs="*", default=[], help="packaging photo(s) to time OCR on")
    ap.add_argument("--runs", type=int, default=3, help="OCR runs per image (default 3)")
    ap.add_argument("--show-text", action="store_true", help="print up to 5 OCR lines per image")
    args = ap.parse_args(argv)
    runs = max(1, args.runs)
    for stream in (sys.stdout, sys.stderr):  # Windows consoles default to cp1252
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    problems: list[str] = []

    print("== Hệ thống")
    print(f"  Python   {platform.python_version()} ({platform.python_implementation()}, "
          f"{struct.calcsize('P') * 8}-bit)  {sys.executable}")
    print(f"  OS       {platform.platform()}  [{platform.machine()}]")
    print(f"  Repo     {REPO_ROOT}")

    print("== Gói")
    failed = check_imports()
    if failed:
        problems.append("thiếu gói bắt buộc: " + ", ".join(failed))
        print("\n".join(f"SMOKE: FAIL - {p}" for p in problems))
        return 1

    import onnxruntime

    print(f"  onnxruntime providers: {onnxruntime.get_available_providers()}")

    print("== OCR")
    try:
        from src.modeling.ocr import MODEL_NAME, RapidEngine

        t0 = time.perf_counter()
        engine = RapidEngine("cpu")
        init_s = time.perf_counter() - t0
        print(f"  Model    {MODEL_NAME}")
        print(f"  Khởi tạo engine: {init_s:.2f}s (lần đầu có thể gồm tải model)")
    except Exception as exc:
        problems.append(f"khởi tạo OCR lỗi: {type(exc).__name__}: {exc}")
        print("\n".join(f"SMOKE: FAIL - {p}" for p in problems))
        return 1

    try:
        times, lines = run_ocr(engine, synthetic_label(), runs)
        report_times("Ảnh tổng hợp 'LOT 0725'", times, lines)
        joined = " ".join(x["text"] for x in lines)
        if not lines:
            problems.append("OCR không trả dòng nào trên ảnh tổng hợp")
        elif "0725" not in joined:
            print(f"  [warn] không thấy '0725' trong kết quả: {joined!r}")
        else:
            print("  [ok]   đọc được '0725' (giữ số 0 đầu)")
    except Exception as exc:
        problems.append(f"OCR lỗi trên ảnh tổng hợp: {type(exc).__name__}: {exc}")

    if args.image:
        from PIL import Image

        for raw in args.image:
            path = Path(raw)
            try:
                with Image.open(path) as im:
                    im.load()
                    size = im.size
                    image = im.copy()
                times, lines = run_ocr(engine, image, runs)
                report_times(f"{path.name} ({size[0]}x{size[1]})", times, lines)
                if args.show_text:
                    for x in lines[:5]:
                        print(f"      {x['confidence']:.2f}  {x['text']}")
                if not lines:
                    print(f"  [warn] {path.name}: OCR không trả dòng nào")
            except Exception as exc:
                problems.append(f"{path.name}: {type(exc).__name__}: {exc}")

    if problems:
        print("\n".join(f"SMOKE: FAIL - {p}" for p in problems))
        return 1
    print("SMOKE: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
