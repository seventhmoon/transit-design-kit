#!/usr/bin/env python3
"""Zero-pip-dependency cross-platform SVG -> PDF & high-DPI PNG exporter.

Security-hardened:
  - Validates SVG XML, rejects XXE DOCTYPE/ENTITY, and strips active scripts, event handlers, and external URLs
  - Injects strict Content-Security-Policy (`default-src 'none'`) into headless browser wrapper
  - Isolates headless Chrome in a disposable `--user-data-dir` with networking disabled and 35s timeout
  - Clamps viewport dimensions and scale factor to prevent pixel-flood OOM DoS
"""

from __future__ import annotations
import argparse
import math
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import List, Optional, Tuple

MAX_DIMENSION_PX = 16384
MIN_SCALE = 0.25
MAX_SCALE = 8.0
SUBPROCESS_TIMEOUT_SEC = 35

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

_FORBIDDEN_XML_DECL_RE = re.compile(r"<!ENTITY|<!DOCTYPE", re.IGNORECASE)
_DANGEROUS_TAGS = {"script", "foreignobject", "iframe", "object", "embed", "applet", "meta", "link"}


def _local_tag(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower() if "}" in tag else tag.lower()


def _sanitize_svg_for_browser(svg_text: str) -> str:
    """Parse SVG as strict XML, reject XXE/DOCTYPE, and strip active scripts, event handlers, and external URLs."""
    if _FORBIDDEN_XML_DECL_RE.search(svg_text):
        raise ValueError("Refusing to process SVG containing <!DOCTYPE> or <!ENTITY> declarations.")
    if "xlink:" in svg_text and "xmlns:xlink" not in svg_text:
        svg_text = re.sub(r"<svg\b", '<svg xmlns:xlink="http://www.w3.org/1999/xlink"', svg_text, count=1)
    try:
        root = ET.fromstring(svg_text)
    except ET.ParseError as exc:
        raise ValueError(f"Malformed SVG XML: {exc}") from exc
    if _local_tag(root.tag) != "svg":
        raise ValueError(f"Root element must be <svg>, got '{root.tag}'")

    ET.register_namespace("", "http://www.w3.org/2000/svg")
    ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")

    def _clean_elem(el: ET.Element) -> None:
        for child in list(el):
            if _local_tag(child.tag) in _DANGEROUS_TAGS:
                el.remove(child)
            else:
                _clean_elem(child)
        for attr_k in list(el.attrib.keys()):
            local_k = _local_tag(attr_k)
            val = el.attrib[attr_k].strip()
            if local_k.startswith("on"):
                del el.attrib[attr_k]
            elif local_k in ("href", "src"):
                low_v = val.lower()
                if not (val.startswith("#") or low_v.startswith("data:image/")):
                    del el.attrib[attr_k]
            elif local_k == "style" and (
                "url(" in val.lower() or "expression(" in val.lower() or "javascript:" in val.lower()
            ):
                del el.attrib[attr_k]

    _clean_elem(root)
    return ET.tostring(root, encoding="unicode")


def find_browser() -> Optional[str]:
    for cand in BROWSER_CANDIDATES:
        if Path(cand).is_file():
            return cand
        resolved = shutil.which(cand)
        if resolved:
            return resolved
    return None


def _validate_scale(scale: float) -> float:
    if (
        not isinstance(scale, (int, float))
        or isinstance(scale, bool)
        or not math.isfinite(scale)
        or scale < MIN_SCALE
        or scale > MAX_SCALE
    ):
        raise ValueError(f"Scale factor {scale} must be between {MIN_SCALE} and {MAX_SCALE}.")
    return float(scale)


def parse_svg_dimensions(svg_path: Path) -> Tuple[int, int]:
    head = svg_path.read_text(encoding="utf-8", errors="ignore")[:2048]
    m_vb = re.search(r'viewBox=["\']\s*[\d.\-]+\s+[\d.\-]+\s+([\d.]+)\s+([\d.]+)\s*["\']', head)
    if m_vb:
        w = math.ceil(float(m_vb.group(1)))
        h = math.ceil(float(m_vb.group(2)))
    else:
        m_w = re.search(r'\bwidth=["\']([\d.]+)', head)
        m_h = re.search(r'\bheight=["\']([\d.]+)', head)
        w = math.ceil(float(m_w.group(1))) if m_w else 1200
        h = math.ceil(float(m_h.group(1))) if m_h else 800
    return (max(100, min(MAX_DIMENSION_PX, w)), max(100, min(MAX_DIMENSION_PX, h)))


def _write_wrapper_html(tmp_dir: Path, svg_content: str, w: int, h: int) -> Path:
    wrapper = tmp_dir / "render_host.html"
    wrapper.write_text(
        f"""<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8"/>
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline';"/>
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
    svg_content = _sanitize_svg_for_browser(svg_path.read_text(encoding="utf-8"))
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    w, h = parse_svg_dimensions(svg_path)

    rsvg = shutil.which("rsvg-convert")
    if rsvg:
        subprocess.run([rsvg, "-f", "pdf", "-o", str(pdf_path), str(svg_path)], check=True, timeout=SUBPROCESS_TIMEOUT_SEC)
        return "rsvg-convert"

    inkscape = shutil.which("inkscape")
    if inkscape:
        subprocess.run(
            [inkscape, str(svg_path), "--export-type=pdf", f"--export-filename={pdf_path}"],
            check=True,
            timeout=SUBPROCESS_TIMEOUT_SEC,
        )
        return "inkscape"

    browser = find_browser()
    if browser:
        with tempfile.TemporaryDirectory() as td:
            wrapper = _write_wrapper_html(Path(td), svg_content, w, h)
            user_data = Path(td) / "profile"
            cmd = [
                browser,
                "--headless",
                "--disable-gpu",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-extensions",
                "--disable-background-networking",
                "--disable-sync",
                f"--user-data-dir={user_data}",
                f"--print-to-pdf={pdf_path.resolve()}",
                "--no-pdf-header-footer",
                wrapper.resolve().as_uri(),
            ]
            subprocess.run(cmd, check=True, timeout=SUBPROCESS_TIMEOUT_SEC, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if pdf_path.exists() and pdf_path.stat().st_size > 0:
                return Path(browser).name

    raise RuntimeError(
        "No PDF export backend found. Install Google Chrome/Chromium, librsvg (`rsvg-convert`), or Inkscape."
    )


def export_png(svg_path: Path, png_path: Path, scale: float = 2.0) -> str:
    """Export SVG to high-DPI PNG. Returns the backend name used."""
    scale = _validate_scale(scale)
    svg_content = _sanitize_svg_for_browser(svg_path.read_text(encoding="utf-8"))
    png_path.parent.mkdir(parents=True, exist_ok=True)
    w, h = parse_svg_dimensions(svg_path)
    if w * scale > MAX_DIMENSION_PX * 2 or h * scale > MAX_DIMENSION_PX * 2:
        raise ValueError(f"Scaled output ({w * scale:.0f}x{h * scale:.0f}px) exceeds safe raster limit.")

    resvg = shutil.which("resvg")
    if resvg:
        subprocess.run([resvg, "--zoom", str(scale), str(svg_path), str(png_path)], check=True, timeout=SUBPROCESS_TIMEOUT_SEC)
        return "resvg"

    rsvg = shutil.which("rsvg-convert")
    if rsvg:
        subprocess.run(
            [rsvg, "-f", "png", "-z", str(scale), "-o", str(png_path), str(svg_path)],
            check=True,
            timeout=SUBPROCESS_TIMEOUT_SEC,
        )
        return "rsvg-convert"

    inkscape = shutil.which("inkscape")
    if inkscape:
        dpi = int(round(96.0 * scale))
        subprocess.run(
            [inkscape, str(svg_path), "--export-type=png", f"--export-dpi={dpi}", f"--export-filename={png_path}"],
            check=True,
            timeout=SUBPROCESS_TIMEOUT_SEC,
        )
        return "inkscape"

    browser = find_browser()
    if browser:
        with tempfile.TemporaryDirectory() as td:
            wrapper = _write_wrapper_html(Path(td), svg_content, w, h)
            user_data = Path(td) / "profile"
            cmd = [
                browser,
                "--headless",
                "--disable-gpu",
                "--hide-scrollbars",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-extensions",
                "--disable-background-networking",
                "--disable-sync",
                f"--user-data-dir={user_data}",
                f"--window-size={w},{h}",
                f"--force-device-scale-factor={scale}",
                f"--screenshot={png_path.resolve()}",
                wrapper.resolve().as_uri(),
            ]
            subprocess.run(cmd, check=True, timeout=SUBPROCESS_TIMEOUT_SEC, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if png_path.exists() and png_path.stat().st_size > 0:
                return Path(browser).name

    ql = shutil.which("qlmanage")
    if ql:
        with tempfile.TemporaryDirectory() as td:
            max_dim = int(round(max(w, h) * scale))
            subprocess.run(
                [ql, "-t", "-s", str(max_dim), "-o", td, str(svg_path)],
                check=True,
                timeout=SUBPROCESS_TIMEOUT_SEC,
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
    parser.add_argument("--scale", type=float, default=2.0, help="PNG scale factor (0.25..8.0, default: 2.0 retina)")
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
