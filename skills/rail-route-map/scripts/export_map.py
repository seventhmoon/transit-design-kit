#!/usr/bin/env python3
"""Zero-pip-dependency cross-platform SVG -> PDF & high-DPI PNG exporter.

Auto-detects available system tools in priority order:
- PDF: rsvg-convert -> Inkscape -> Headless Chrome / Chromium / Edge / Brave
- PNG: resvg -> rsvg-convert -> Inkscape -> Headless Chrome / Chromium / Edge / Brave -> macOS qlmanage
"""

from __future__ import annotations
import argparse
import math
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import List, Optional, Tuple


BROWSER_CANDIDATES: List[str] = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "google-chrome",
    "google-chrome-stable",
    "chromium",
    "chromium-browser",
    "microsoft-edge",
    "brave-browser",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
]


def find_browser() -> Optional[str]:
    for cand in BROWSER_CANDIDATES:
        if Path(cand).is_file():
            return cand
        resolved = shutil.which(cand)
        if resolved:
            return resolved
    return None


def parse_svg_dimensions(svg_path: Path) -> Tuple[int, int]:
    head = svg_path.read_text(encoding="utf-8", errors="ignore")[:2048]
    m_vb = re.search(r'viewBox=["\']\s*[\d.\-]+\s+[\d.\-]+\s+([\d.]+)\s+([\d.]+)\s*["\']', head)
    if m_vb:
        return (max(100, math.ceil(float(m_vb.group(1)))), max(100, math.ceil(float(m_vb.group(2)))))
    m_w = re.search(r'\bwidth=["\']([\d.]+)', head)
    m_h = re.search(r'\bheight=["\']([\d.]+)', head)
    w = math.ceil(float(m_w.group(1))) if m_w else 1200
    h = math.ceil(float(m_h.group(1))) if m_h else 800
    return (max(100, w), max(100, h))


def _write_wrapper_html(tmp_dir: Path, svg_path: Path, w: int, h: int) -> Path:
    svg_content = svg_path.read_text(encoding="utf-8")
    if svg_content.lstrip().startswith("<?xml"):
        svg_content = svg_content.split("?>", 1)[1].lstrip()
    wrapper = tmp_dir / "render_host.html"
    wrapper.write_text(
        f"""<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8"/>
<style>
  @page {{ size: {w}px {h}px; margin: 0; }}
  html, body {{
    margin: 0; padding: 0; width: {w}px; height: {h}px;
    overflow: hidden; background: transparent;
  }}
  svg {{ display: block; width: {w}px; height: {h}px; }}
</style>
</head>
<body>{svg_content}</body>
</html>
""",
        encoding="utf-8",
    )
    return wrapper


def export_pdf(svg_path: Path, pdf_path: Path) -> str:
    """Export SVG to vector PDF. Returns the backend name used."""
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    w, h = parse_svg_dimensions(svg_path)

    rsvg = shutil.which("rsvg-convert")
    if rsvg:
        subprocess.run([rsvg, "-f", "pdf", "-o", str(pdf_path), str(svg_path)], check=True)
        return "rsvg-convert"

    inkscape = shutil.which("inkscape")
    if inkscape:
        subprocess.run([inkscape, str(svg_path), "--export-type=pdf", f"--export-filename={pdf_path}"], check=True)
        return "inkscape"

    browser = find_browser()
    if browser:
        with tempfile.TemporaryDirectory() as td:
            wrapper = _write_wrapper_html(Path(td), svg_path, w, h)
            user_data = Path(td) / "profile"
            cmd = [
                browser,
                "--headless",
                "--disable-gpu",
                "--no-first-run",
                "--no-default-browser-check",
                f"--user-data-dir={user_data}",
                f"--print-to-pdf={pdf_path.resolve()}",
                "--no-pdf-header-footer",
                wrapper.resolve().as_uri(),
            ]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if pdf_path.exists() and pdf_path.stat().st_size > 0:
                return Path(browser).name

    raise RuntimeError(
        "No PDF export backend found. Install Google Chrome/Chromium, librsvg (`rsvg-convert`), or Inkscape."
    )


def export_png(svg_path: Path, png_path: Path, scale: float = 2.0) -> str:
    """Export SVG to high-DPI PNG. Returns the backend name used."""
    png_path.parent.mkdir(parents=True, exist_ok=True)
    w, h = parse_svg_dimensions(svg_path)

    resvg = shutil.which("resvg")
    if resvg:
        subprocess.run([resvg, "--zoom", str(scale), str(svg_path), str(png_path)], check=True)
        return "resvg"

    rsvg = shutil.which("rsvg-convert")
    if rsvg:
        subprocess.run([rsvg, "-f", "png", "-z", str(scale), "-o", str(png_path), str(svg_path)], check=True)
        return "rsvg-convert"

    inkscape = shutil.which("inkscape")
    if inkscape:
        dpi = int(round(96.0 * scale))
        subprocess.run(
            [inkscape, str(svg_path), "--export-type=png", f"--export-dpi={dpi}", f"--export-filename={png_path}"],
            check=True,
        )
        return "inkscape"

    browser = find_browser()
    if browser:
        with tempfile.TemporaryDirectory() as td:
            wrapper = _write_wrapper_html(Path(td), svg_path, w, h)
            user_data = Path(td) / "profile"
            cmd = [
                browser,
                "--headless",
                "--disable-gpu",
                "--hide-scrollbars",
                "--no-first-run",
                "--no-default-browser-check",
                f"--user-data-dir={user_data}",
                f"--window-size={w},{h}",
                f"--force-device-scale-factor={scale}",
                f"--screenshot={png_path.resolve()}",
                wrapper.resolve().as_uri(),
            ]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if png_path.exists() and png_path.stat().st_size > 0:
                return Path(browser).name

    ql = shutil.which("qlmanage")
    if ql:
        with tempfile.TemporaryDirectory() as td:
            max_dim = int(round(max(w, h) * scale))
            subprocess.run(
                [ql, "-t", "-s", str(max_dim), "-o", td, str(svg_path)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            generated = Path(td) / f"{svg_path.name}.png"
            if generated.exists():
                shutil.copy2(generated, png_path)
                return "qlmanage"

    raise RuntimeError(
        "No PNG export backend found. Install Google Chrome/Chromium, `resvg`, `rsvg-convert`, or Inkscape."
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Export a transit route map SVG to vector PDF and/or high-DPI PNG.")
    parser.add_argument("svg", type=Path, help="Input SVG file path")
    parser.add_argument("--png", type=Path, help="Output PNG file path")
    parser.add_argument("--pdf", type=Path, help="Output PDF file path")
    parser.add_argument("--scale", type=float, default=2.0, help="PNG scale factor (default: 2.0 retina)")
    args = parser.parse_args()

    if not args.svg.exists():
        print(f"ERROR: SVG file not found: {args.svg}", file=sys.stderr)
        return 1
    if not args.png and not args.pdf:
        print("ERROR: Specify at least one of --png or --pdf.", file=sys.stderr)
        return 1

    try:
        if args.pdf:
            backend_pdf = export_pdf(args.svg, args.pdf)
            print(f"Exported PDF -> {args.pdf} (via {backend_pdf})")
        if args.png:
            backend_png = export_png(args.svg, args.png, scale=args.scale)
            print(f"Exported PNG -> {args.png} (scale={args.scale}x, via {backend_png})")
    except Exception as exc:
        print(f"ERROR: Export failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
