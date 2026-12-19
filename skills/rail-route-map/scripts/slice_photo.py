#!/usr/bin/env python3
"""Zero-dependency high-resolution photo/scan strip & grid slicer for timetable digitization.

Splits large phone photos or scanned station timetable posters into overlapping horizontal
strips (or a 2D tile grid) so AI agents can inspect dense 2-digit minutes, superscripts,
express boxes, and legends at full legibility before authoring `.timetable.json`.

Backends (auto-detected, zero `pip install` required):
  1. macOS built-in `sips` (supports JPEG, PNG, HEIC, TIFF)
  2. `ffmpeg` (cross-platform)
  3. ImageMagick `magick` / `convert` (cross-platform)
  4. Python `PIL` / Pillow (if installed)
"""

from __future__ import annotations
import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def _get_dimensions_sips(img_path: Path) -> Optional[Tuple[int, int]]:
    if not shutil.which("sips"):
        return None
    proc = subprocess.run(
        ["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(img_path)],
        capture_output=True,
        text=True,
        timeout=20,
    )
    if proc.returncode != 0:
        return None
    w_m = re.search(r"pixelWidth:\s*(\d+)", proc.stdout)
    h_m = re.search(r"pixelHeight:\s*(\d+)", proc.stdout)
    if w_m and h_m:
        return int(w_m.group(1)), int(h_m.group(1))
    return None


def _get_dimensions_ffprobe(img_path: Path) -> Optional[Tuple[int, int]]:
    if not shutil.which("ffprobe"):
        return None
    proc = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height",
            "-of",
            "csv=p=0:s=x",
            str(img_path),
        ],
        capture_output=True,
        text=True,
        timeout=20,
    )
    if proc.returncode == 0 and "x" in proc.stdout:
        parts = proc.stdout.strip().split("x")
        if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
            return int(parts[0]), int(parts[1])
    return None


def _get_dimensions_pil(img_path: Path) -> Optional[Tuple[int, int]]:
    try:
        from PIL import Image  # type: ignore

        with Image.open(img_path) as im:
            return im.size
    except Exception:
        return None


def get_image_dimensions(img_path: Path) -> Tuple[int, int]:
    for fn in (_get_dimensions_sips, _get_dimensions_ffprobe, _get_dimensions_pil):
        res = fn(img_path)
        if res and res[0] > 0 and res[1] > 0:
            return res
    raise RuntimeError(
        "Unable to read image dimensions. Install `ffmpeg` or `Pillow`, or run on macOS with built-in `sips`."
    )


def compute_crop_boxes(
    width: int,
    height: int,
    rows: int = 4,
    cols: int = 1,
    overlap: float = 0.12,
) -> List[Dict[str, int]]:
    """Compute overlapping (x, y, w, h) crop boxes covering the full image."""
    if not (1 <= rows <= 12) or not (1 <= cols <= 6):
        raise ValueError("rows must be in [1, 12] and cols must be in [1, 6].")
    if not (0.0 <= overlap <= 0.4):
        raise ValueError("overlap must be between 0.0 and 0.4.")

    boxes: List[Dict[str, int]] = []
    step_y = height / rows
    pad_y = int(round(step_y * overlap))
    step_x = width / cols
    pad_x = int(round(step_x * overlap))

    for r in range(rows):
        y0 = max(0, int(math.floor(r * step_y)) - (pad_y if r > 0 else 0))
        y1 = min(height, int(math.ceil((r + 1) * step_y)) + (pad_y if r < rows - 1 else 0))
        for c in range(cols):
            x0 = max(0, int(math.floor(c * step_x)) - (pad_x if c > 0 else 0))
            x1 = min(width, int(math.ceil((c + 1) * step_x)) + (pad_x if c < cols - 1 else 0))
            boxes.append(
                {
                    "row": r + 1,
                    "col": c + 1,
                    "x": x0,
                    "y": y0,
                    "w": max(1, x1 - x0),
                    "h": max(1, y1 - y0),
                }
            )
    return boxes


def _crop_sips(src: Path, dst: Path, x: int, y: int, w: int, h: int, rotate: int = 0) -> None:
    cmd = ["sips", "-s", "format", "png"]
    if rotate in (90, 180, 270):
        cmd.extend(["-r", str(rotate)])
    cmd.extend(["--cropOffset", str(y), str(x), "-c", str(h), str(w), str(src), "--out", str(dst)])
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if proc.returncode != 0:
        raise RuntimeError(f"sips crop failed: {proc.stderr.strip() or proc.stdout.strip()}")


def _crop_ffmpeg(src: Path, dst: Path, x: int, y: int, w: int, h: int, rotate: int = 0) -> None:
    vf = f"crop={w}:{h}:{x}:{y}"
    if rotate == 90:
        vf += ",transpose=1"
    elif rotate == 180:
        vf += ",hflip,vflip"
    elif rotate == 270:
        vf += ",transpose=2"
    proc = subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(src), "-vf", vf, str(dst)],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg crop failed: {proc.stderr.strip()}")


def _crop_pil(src: Path, dst: Path, x: int, y: int, w: int, h: int, rotate: int = 0) -> None:
    from PIL import Image  # type: ignore

    with Image.open(src) as im:
        cropped = im.crop((x, y, x + w, y + h))
        if rotate in (90, 180, 270):
            cropped = cropped.rotate(-rotate, expand=True)
        cropped.save(dst, format="PNG")


def slice_photo(
    img_path: Path,
    out_dir: Path,
    rows: int = 4,
    cols: int = 1,
    overlap: float = 0.12,
    rotate: int = 0,
) -> Dict[str, Any]:
    """Slice `img_path` into overlapping high-res PNG strips/tiles inside `out_dir`."""
    if not img_path.exists() or not img_path.is_file():
        raise FileNotFoundError(f"Image not found: {img_path}")
    if rotate not in (0, 90, 180, 270):
        raise ValueError("rotate must be one of 0, 90, 180, 270.")

    out_dir.mkdir(parents=True, exist_ok=True)
    work_src = img_path

    # Choose backend
    if shutil.which("sips"):
        backend = "sips"
        # If rotating, pre-rotate into a temp PNG so crop coordinates match visual orientation
        if rotate in (90, 180, 270):
            rot_path = out_dir / "_rotated_source.png"
            proc = subprocess.run(
                ["sips", "-s", "format", "png", "-r", str(rotate), str(img_path), "--out", str(rot_path)],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if proc.returncode != 0:
                raise RuntimeError(f"sips rotate failed: {proc.stderr.strip()}")
            work_src = rot_path
            rotate_eff = 0
        else:
            rotate_eff = 0
        crop_fn = _crop_sips
    elif shutil.which("ffmpeg"):
        backend = "ffmpeg"
        rotate_eff = rotate
        crop_fn = _crop_ffmpeg
    else:
        try:
            import PIL  # noqa: F401

            backend = "Pillow"
            rotate_eff = rotate
            crop_fn = _crop_pil
        except ImportError as exc:
            raise RuntimeError("No image slicing backend found (need macOS `sips`, `ffmpeg`, or `Pillow`).") from exc

    width, height = get_image_dimensions(work_src)
    boxes = compute_crop_boxes(width, height, rows=rows, cols=cols, overlap=overlap)

    tiles: List[Dict[str, Any]] = []
    for idx, b in enumerate(boxes, 1):
        fname = f"strip_{idx:02d}_r{b['row']}c{b['col']}.png"
        dst = out_dir / fname
        crop_fn(work_src, dst, b["x"], b["y"], b["w"], b["h"], rotate_eff)
        tiles.append({"path": str(dst), **b})

    return {
        "source": str(img_path),
        "backend": backend,
        "width": width,
        "height": height,
        "rows": rows,
        "cols": cols,
        "overlap": overlap,
        "tiles": tiles,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Slice a large timetable photo or scan into overlapping high-res PNG strips for accurate OCR."
    )
    parser.add_argument("image", type=Path, help="Input photo/scan (.jpg, .png, .heic, .webp)")
    parser.add_argument("-o", "--out-dir", type=Path, help="Output directory for strips (default: <stem>_strips/)")
    parser.add_argument("--strips", "--rows", dest="rows", type=int, default=4, help="Horizontal strips (default: 4)")
    parser.add_argument("--cols", type=int, default=1, help="Vertical columns (use 2 for wide dual posters)")
    parser.add_argument("--overlap", type=float, default=0.12, help="Overlap fraction between adjacent tiles (default: 0.12)")
    parser.add_argument("--rotate", type=int, choices=[0, 90, 180, 270], default=0, help="Clockwise rotation in degrees")
    parser.add_argument("--json", action="store_true", help="Print JSON manifest to stdout")
    args = parser.parse_args()

    out_dir = args.out_dir or (args.image.parent / f"{args.image.stem}_strips")
    try:
        manifest = slice_photo(
            args.image,
            out_dir,
            rows=args.rows,
            cols=args.cols,
            overlap=args.overlap,
            rotate=args.rotate,
        )
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(manifest, indent=2))
    else:
        print(
            f"Sliced {args.image.name} ({manifest['width']}x{manifest['height']}) "
            f"into {len(manifest['tiles'])} tile(s) via {manifest['backend']} -> {out_dir}"
        )
        for t in manifest["tiles"]:
            print(f"  - {t['path']} ({t['w']}x{t['h']} @ x={t['x']}, y={t['y']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
