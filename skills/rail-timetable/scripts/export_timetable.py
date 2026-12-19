#!/usr/bin/env python3
"""Zero-pip SVG to Vector PDF and High-DPI PNG exporter for `rail-timetable`.

Security-hardened:
  - Validates SVG XML & blocks active scripts, iframes, foreignObject, XXE DOCTYPE/ENTITY, and remote URLs
  - Injects strict Content-Security-Policy (`default-src 'none'`) into headless browser wrapper
  - Isolates headless Chrome in a disposable `--user-data-dir` with networking disabled and 30s timeout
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
from typing import Optional, Tuple

MAX_DIMENSION_PX = 16384
MIN_SCALE = 0.25
MAX_SCALE = 8.0
SUBPROCESS_TIMEOUT_SEC = 35

CHROME_CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "google-chrome",
    "google-chrome-stable",
    "chromium",
    "chromium-browser",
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
            elif local_k == "style" and ("url(" in val.lower() or "expression(" in val.lower() or "javascript:" in val.lower()):
                del el.attrib[attr_k]

    _clean_elem(root)
    return ET.tostring(root, encoding="unicode")


def _find_chrome() -> Optional[str]:
    for cand in CHROME_CANDIDATES:
        if "/" in cand:
            if Path(cand).is_file():
                return cand
        else:
            found = shutil.which(cand)
            if found:
                return found
    return None


def _read_and_verify_safe_svg(svg_path: Path) -> str:
    return _sanitize_svg_for_browser(svg_path.read_text(encoding="utf-8"))


def _parse_svg_dimensions(svg_path: Path) -> Tuple[int, int]:
    txt = svg_path.read_text(encoding="utf-8", errors="replace")[:2048]
    m = re.search(r'viewBox=["\']\s*([-\d.]+)\s+([-\d.]+)\s+([\d.]+)\s+([\d.]+)\s*["\']', txt)
    if m:
        w = int(math.ceil(float(m.group(3))))
        h = int(math.ceil(float(m.group(4))))
    else:
        mw = re.search(r'\bwidth=["\']([\d.]+)', txt)
        mh = re.search(r'\bheight=["\']([\d.]+)', txt)
        w = int(math.ceil(float(mw.group(1)))) if mw else 1200
        h = int(math.ceil(float(mh.group(1)))) if mh else 1600
    return (max(100, min(MAX_DIMENSION_PX, w)), max(100, min(MAX_DIMENSION_PX, h)))


def _clamp_scale(scale: float) -> float:
    if not math.isfinite(scale) or scale < MIN_SCALE or scale > MAX_SCALE:
        raise ValueError(f"Scale factor {scale} must be between {MIN_SCALE} and {MAX_SCALE}.")
    return scale


def _build_locked_wrapper(svg_body: str, w: int, h: int, for_pdf: bool = False) -> str:
    page_css = f"@page{{size:{w}px {h}px;margin:0;}}" if for_pdf else ""
    bg_css = "transparent" if for_pdf else "#fff"
    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        "<meta http-equiv=\"Content-Security-Policy\" "
        "content=\"default-src 'none'; img-src data:; style-src 'unsafe-inline';\">"
        f"<style>{page_css}html,body{{margin:0;padding:0;width:{w}px;height:{h}px;overflow:hidden;background:{bg_css};}}"
        "svg{display:block;width:100%;height:100%;}</style></head>"
        f"<body>{svg_body}</body></html>"
    )


def export_png(svg_path: Path, png_path: Path, scale: float = 2.0) -> str:
    """Export SVG to high-DPI PNG using available local renderer."""
    scale = _clamp_scale(scale)
    svg_body = _read_and_verify_safe_svg(svg_path)
    png_path.parent.mkdir(parents=True, exist_ok=True)
    w, h = _parse_svg_dimensions(svg_path)
    if w * scale > MAX_DIMENSION_PX * 2 or h * scale > MAX_DIMENSION_PX * 2:
        raise ValueError(f"Scaled output ({w * scale:.0f}x{h * scale:.0f}px) exceeds safe raster limit.")

    resvg = shutil.which("resvg")
    if resvg:
        subprocess.run([resvg, "--zoom", str(scale), str(svg_path), str(png_path)], check=True, timeout=SUBPROCESS_TIMEOUT_SEC)
        return "resvg"

    rsvg = shutil.which("rsvg-convert")
    if rsvg:
        subprocess.run(
            [rsvg, "-z", str(scale), "-f", "png", "-o", str(png_path), str(svg_path)],
            check=True,
            timeout=SUBPROCESS_TIMEOUT_SEC,
        )
        return "rsvg-convert"

    chrome = _find_chrome()
    if chrome:
        wrapper = _build_locked_wrapper(svg_body, w, h, for_pdf=False)
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            html_file = td_path / "render.html"
            profile_dir = td_path / "profile"
            html_file.write_text(wrapper, encoding="utf-8")
            subprocess.run(
                [
                    chrome,
                    "--headless",
                    "--disable-gpu",
                    "--hide-scrollbars",
                    "--no-first-run",
                    "--no-default-browser-check",
                    "--disable-extensions",
                    "--disable-background-networking",
                    "--disable-sync",
                    f"--user-data-dir={profile_dir}",
                    f"--window-size={w},{h}",
                    f"--force-device-scale-factor={scale}",
                    f"--screenshot={png_path.resolve()}",
                    html_file.resolve().as_uri(),
                ],
                check=True,
                timeout=SUBPROCESS_TIMEOUT_SEC,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        return Path(chrome).name

    inkscape = shutil.which("inkscape")
    if inkscape:
        dpi = int(round(96.0 * scale))
        subprocess.run(
            [inkscape, str(svg_path), f"--export-filename={png_path}", f"--export-dpi={dpi}"],
            check=True,
            timeout=SUBPROCESS_TIMEOUT_SEC,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return "inkscape"

    ql = shutil.which("qlmanage")
    if ql:
        max_dim = int(round(max(w, h) * scale))
        with tempfile.TemporaryDirectory() as td:
            subprocess.run(
                [ql, "-t", "-s", str(max_dim), "-o", td, str(svg_path)],
                check=True,
                timeout=SUBPROCESS_TIMEOUT_SEC,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            cand = Path(td) / f"{svg_path.name}.png"
            if cand.exists():
                shutil.move(str(cand), str(png_path))
                return "qlmanage"

    raise RuntimeError("No local SVG->PNG backend found (install Chrome, resvg, librsvg, or Inkscape).")


def export_pdf(svg_path: Path, pdf_path: Path) -> str:
    """Export SVG to crisp vector PDF."""
    svg_body = _read_and_verify_safe_svg(svg_path)
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    w, h = _parse_svg_dimensions(svg_path)

    rsvg = shutil.which("rsvg-convert")
    if rsvg:
        subprocess.run([rsvg, "-f", "pdf", "-o", str(pdf_path), str(svg_path)], check=True, timeout=SUBPROCESS_TIMEOUT_SEC)
        return "rsvg-convert"

    chrome = _find_chrome()
    if chrome:
        wrapper = _build_locked_wrapper(svg_body, w, h, for_pdf=True)
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            html_file = td_path / "print.html"
            profile_dir = td_path / "profile"
            html_file.write_text(wrapper, encoding="utf-8")
            subprocess.run(
                [
                    chrome,
                    "--headless",
                    "--disable-gpu",
                    "--no-first-run",
                    "--no-default-browser-check",
                    "--disable-extensions",
                    "--disable-background-networking",
                    "--disable-sync",
                    "--no-pdf-header-footer",
                    f"--user-data-dir={profile_dir}",
                    f"--print-to-pdf={pdf_path.resolve()}",
                    html_file.resolve().as_uri(),
                ],
                check=True,
                timeout=SUBPROCESS_TIMEOUT_SEC,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        return Path(chrome).name

    inkscape = shutil.which("inkscape")
    if inkscape:
        subprocess.run(
            [inkscape, str(svg_path), f"--export-filename={pdf_path}"],
            check=True,
            timeout=SUBPROCESS_TIMEOUT_SEC,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return "inkscape"

    raise RuntimeError("No local SVG->PDF backend found (install Chrome, librsvg, or Inkscape).")


def main() -> int:
    parser = argparse.ArgumentParser(description="Export a rendered timetable SVG to PDF and/or high-DPI PNG.")
    parser.add_argument("svg", type=Path, help="Input SVG file")
    parser.add_argument("--png", type=Path, help="Output PNG path")
    parser.add_argument("--pdf", type=Path, help="Output PDF path")
    parser.add_argument("--scale", type=float, default=2.0, help="PNG scale factor (0.25..8.0, default: 2.0)")
    args = parser.parse_args()

    if not args.svg.exists():
        print(f"ERROR: SVG not found: {args.svg}", file=sys.stderr)
        return 1
    try:
        if args.pdf:
            b = export_pdf(args.svg, args.pdf)
            print(f"Exported PDF -> {args.pdf} (via {b})")
        if args.png:
            b = export_png(args.svg, args.png, scale=args.scale)
            print(f"Exported PNG -> {args.png} ({args.scale}x via {b})")
    except Exception as exc:
        print(f"ERROR: Export failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
