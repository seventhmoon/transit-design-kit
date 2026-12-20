"""Zero-dependency SVG canvas, security sanitizers, PNG/PDF exporter, and interactive HTML wrapper for rail-fare-table."""

from __future__ import annotations
import html
import math
import re
import shutil
import subprocess
import tempfile
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional

HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
FONT_UNSAFE_RE = re.compile(r"[<>{};\\@]|url\s*\(|/\*|\*/", re.IGNORECASE)
CHROME_CANDIDATES = [
    "google-chrome",
    "chromium",
    "chromium-browser",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
]


def sanitize_color(val: Any, fallback: str = "#1E293B") -> str:
    if isinstance(val, str) and HEX_COLOR_RE.match(val.strip()):
        return val.strip()
    return fallback


def sanitize_font_family(val: Any, fallback: str = "Inter, -apple-system, 'Hiragino Sans', 'Noto Sans JP', sans-serif") -> str:
    if not isinstance(val, str) or not val.strip():
        return fallback
    s = val.strip()
    if FONT_UNSAFE_RE.search(s) or "\n" in s or "\r" in s:
        return fallback
    return s


def esc(text: Any) -> str:
    return html.escape(str(text if text is not None else ""), quote=True)


def fmt(val: float) -> str:
    f = float(val)
    if not math.isfinite(f):
        return "0"
    s = f"{f:.2f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return "0" if s == "-0" else s


def estimate_text_width(text: str, font_size: float, bold: bool = False) -> float:
    if not text:
        return 0.0
    total = 0.0
    for ch in text:
        if ch == " ":
            total += 0.28 * font_size
        elif unicodedata.east_asian_width(ch) in ("W", "F"):
            total += 0.98 * font_size
        elif ch in "ilIj1.,:;!|'\"":
            total += 0.30 * font_size
        elif ch in "mMwW@%#&":
            total += 0.78 * font_size
        elif ch.isdigit():
            total += 0.56 * font_size
        elif ch.isupper():
            total += 0.64 * font_size
        else:
            total += 0.53 * font_size
    return total * (1.07 if bold else 1.0)


def luminance(hex_color: str) -> float:
    c = hex_color.lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    if len(c) != 6:
        return 0.0
    vals = []
    for i in (0, 2, 4):
        v = int(c[i : i + 2], 16) / 255.0
        vals.append(v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4)
    return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]


def contrast_ratio(c1: str, c2: str) -> float:
    l1, l2 = luminance(c1), luminance(c2)
    return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)


def contrast_text(bg_hex: str) -> str:
    return "#111827" if luminance(bg_hex) > 0.48 else "#FFFFFF"


class SvgCanvas:
    def __init__(self, width: float, height: float, bg: str = "#FFFFFF", title: str = "Fare Table", font_family: str = "") -> None:
        self.width = max(240.0, float(width))
        self.height = max(180.0, float(height))
        self.bg = sanitize_color(bg, "#FFFFFF")
        self.title = title
        self.font_family = sanitize_font_family(font_family)
        self.items: List[str] = []

    def add(self, markup: str) -> None:
        self.items.append(markup)

    def render(self) -> str:
        w_s, h_s = fmt(self.width), fmt(self.height)
        out = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w_s}" height="{h_s}" '
            f'viewBox="0 0 {w_s} {h_s}" role="img" aria-label="{esc(self.title)}">',
            f"  <title>{esc(self.title)}</title>",
            "  <defs>",
            "    <style>",
            f"      svg {{ font-family: {self.font_family}; text-rendering: geometricPrecision; shape-rendering: geometricPrecision; }}",
            "    </style>",
            "  </defs>",
            f'  <rect id="canvas-bg" x="0" y="0" width="{w_s}" height="{h_s}" fill="{esc(self.bg)}"/>',
        ]
        for item in self.items:
            out.append(f"  {item}")
        out.append("</svg>")
        return "\n".join(out)


def _find_chrome() -> Optional[str]:
    for cand in CHROME_CANDIDATES:
        if cand.startswith("/"):
            if Path(cand).exists():
                return cand
        else:
            found = shutil.which(cand)
            if found:
                return found
    return None


def _svg_dims(svg_path: Path) -> tuple[int, int]:
    text = svg_path.read_text(encoding="utf-8")
    m = re.search(r'<svg[^>]*\bwidth="([0-9.]+)"[^>]*\bheight="([0-9.]+)"', text)
    if m:
        return max(100, int(math.ceil(float(m.group(1))))), max(100, int(math.ceil(float(m.group(2)))))
    return (1200, 800)


def export_png(svg_path: Path, png_path: Path, scale: float = 2.0) -> str:
    if not math.isfinite(scale) or scale < 0.25 or scale > 6.0:
        raise ValueError("scale must be between 0.25 and 6.0.")
    png_path.parent.mkdir(parents=True, exist_ok=True)
    w, h = _svg_dims(svg_path)
    out_w, out_h = max(1, int(round(w * scale))), max(1, int(round(h * scale)))

    if shutil.which("resvg"):
        subprocess.run(["resvg", "-w", str(out_w), str(svg_path), str(png_path)], check=True)
        return "resvg"
    if shutil.which("rsvg-convert"):
        subprocess.run(["rsvg-convert", "-w", str(out_w), "-o", str(png_path), str(svg_path)], check=True)
        return "rsvg-convert"
    chrome = _find_chrome()
    if chrome:
        svg_raw = re.sub(r"<script\b[^>]*>.*?</script>", "", svg_path.read_text(encoding="utf-8"), flags=re.I | re.S)
        if svg_raw.lstrip().startswith("<?xml"):
            svg_raw = svg_raw.split("?>", 1)[1].lstrip()
        with tempfile.TemporaryDirectory(prefix="fare_export_") as td:
            html_p = Path(td) / "render.html"
            html_p.write_text(
                f'<!DOCTYPE html><html><head><meta charset="utf-8"/>'
                f'<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\';"/>'
                f'<style>html,body{{margin:0;padding:0;background:transparent;overflow:hidden;}}svg{{display:block;}}</style>'
                f'</head><body>{svg_raw}</body></html>',
                encoding="utf-8",
            )
            subprocess.run(
                [
                    chrome,
                    "--headless=new",
                    "--disable-gpu",
                    "--hide-scrollbars",
                    f"--force-device-scale-factor={scale}",
                    f"--window-size={w},{h}",
                    f"--screenshot={png_path}",
                    html_p.as_uri(),
                ],
                check=True,
                capture_output=True,
            )
        return Path(chrome).name
    raise RuntimeError("No SVG-to-PNG backend found (install resvg, rsvg-convert, or Chrome/Chromium).")


def export_pdf(svg_path: Path, pdf_path: Path) -> str:
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    if shutil.which("rsvg-convert"):
        subprocess.run(["rsvg-convert", "-f", "pdf", "-o", str(pdf_path), str(svg_path)], check=True)
        return "rsvg-convert"
    chrome = _find_chrome()
    if chrome:
        svg_raw = re.sub(r"<script\b[^>]*>.*?</script>", "", svg_path.read_text(encoding="utf-8"), flags=re.I | re.S)
        if svg_raw.lstrip().startswith("<?xml"):
            svg_raw = svg_raw.split("?>", 1)[1].lstrip()
        with tempfile.TemporaryDirectory(prefix="fare_pdf_") as td:
            html_p = Path(td) / "render.html"
            html_p.write_text(
                f'<!DOCTYPE html><html><head><meta charset="utf-8"/>'
                f'<style>@page{{margin:0;}}html,body{{margin:0;padding:0;}}svg{{display:block;}}</style>'
                f'</head><body>{svg_raw}</body></html>',
                encoding="utf-8",
            )
            subprocess.run(
                [chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={pdf_path}", html_p.as_uri()],
                check=True,
                capture_output=True,
            )
        return Path(chrome).name
    raise RuntimeError("No SVG-to-PDF backend found (install rsvg-convert or Chrome/Chromium).")


def build_interactive_html(svg_text: str, title: str = "Transit Fare Table") -> str:
    inline = svg_text.split("?>", 1)[1].lstrip() if svg_text.lstrip().startswith("<?xml") else svg_text
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1.0"/>
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data: blob:; font-src data: local; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none';"/>
<title>{html.escape(title)}</title>
<style>
  body {{ margin:0; min-height:100vh; display:flex; flex-direction:column; background:#e2e8f0; font-family:Inter,-apple-system,sans-serif; }}
  header {{ background:#0f172a; color:#f8fafc; padding:10px 16px; display:flex; align-items:center; justify-content:space-between; }}
  header h1 {{ margin:0; font-size:15px; font-weight:800; }}
  .btn {{ background:#1e293b; color:#fff; border:1px solid #334155; border-radius:6px; padding:5px 10px; font-size:12px; cursor:pointer; }}
  main {{ flex:1; display:flex; justify-content:center; align-items:flex-start; padding:20px; overflow:auto; }}
  main svg {{ max-width:100%; height:auto; box-shadow:0 12px 36px rgba(15,23,42,0.16); border-radius:8px; background:#fff; }}
</style>
</head>
<body>
<header><h1>{html.escape(title)}</h1><button class="btn" id="dl">Download SVG</button></header>
<main>{inline}</main>
<script>
document.getElementById('dl').onclick = () => {{
  const svg = document.querySelector('main svg');
  const blob = new Blob(['<?xml version="1.0" encoding="UTF-8"?>\\n' + svg.outerHTML], {{type:'image/svg+xml'}});
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a'); a.href = url; a.download = 'fare-table.svg'; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}};
</script>
</body>
</html>
"""
