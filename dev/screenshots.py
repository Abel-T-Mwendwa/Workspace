#!/usr/bin/env python3
"""Capture full-page CSS fixture screenshots and compare them pixel by pixel."""

from __future__ import annotations

import argparse
import importlib.util
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCREEN_ROOT = ROOT / "dev" / "screens"
WIDTHS = (360, 480, 768, 1100, 1280, 1440, 1920)
PAGES = {
    "fixtures": ROOT / "dev" / "fixtures.html",
    "styleguide": ROOT / "dev" / "styleguide.html",
}
CAPTURE_HEIGHT = 16384
FREEZE_STYLES = """
<style>
*, *::before, *::after {
  animation: none !important;
  transition: none !important;
  scroll-behavior: auto !important;
  caret-color: transparent !important;
}
</style>
"""


def edge_executable() -> Path | None:
    found = shutil.which("msedge")
    if found:
        return Path(found)
    candidates = (
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    )
    return next((candidate for candidate in candidates if candidate.is_file()), None)


def capture_with_playwright(url: str, output: Path, width: int, edge: Path | None) -> None:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        options = {"headless": True}
        if edge:
            options["executable_path"] = str(edge)
        browser = playwright.chromium.launch(**options)
        page = browser.new_page(viewport={"width": width, "height": 900}, device_scale_factor=1)
        page.goto(url, wait_until="load")
        page.wait_for_timeout(300)
        page.screenshot(path=str(output), full_page=True, animations="disabled")
        browser.close()


def capture_with_edge(edge: Path, url: str, output: Path, width: int) -> None:
    command = [
        str(edge),
        "--headless=new",
        "--disable-gpu",
        "--hide-scrollbars",
        "--no-first-run",
        "--no-default-browser-check",
        "--allow-file-access-from-files",
        f"--window-size={width},{CAPTURE_HEIGHT}",
        f"--screenshot={output}",
        url,
    ]
    result = subprocess.run(command, capture_output=True, text=True, timeout=90)
    if result.returncode or not output.is_file():
        raise RuntimeError(
            f"Edge screenshot failed for {url} at {width}px.\n"
            f"{result.stderr.strip() or result.stdout.strip()}"
        )


def frozen_page(source: Path) -> Path:
    markup = source.read_text(encoding="utf-8")
    head_end = markup.lower().find("</head>")
    if head_end < 0:
        raise ValueError(f"{source} has no closing head tag")
    markup = markup[:head_end] + FREEZE_STYLES + markup[head_end:]
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", suffix=".html", prefix=".screenshot-", dir=source.parent, delete=False
    ) as temporary:
        temporary.write(markup)
    return Path(temporary.name)


def decode_png(path: Path) -> tuple[int, int, int, list[bytes]]:
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path} is not a PNG")
    position = 8
    compressed = bytearray()
    width = height = bit_depth = color_type = interlace = 0
    while position < len(data):
        length = struct.unpack_from(">I", data, position)[0]
        kind = data[position + 4 : position + 8]
        chunk = data[position + 8 : position + 8 + length]
        position += length + 12
        if kind == b"IHDR":
            width, height, bit_depth, color_type, _, _, interlace = struct.unpack(">IIBBBBB", chunk)
        elif kind == b"IDAT":
            compressed.extend(chunk)
        elif kind == b"IEND":
            break
    channels_by_type = {2: 3, 6: 4}
    channels = channels_by_type.get(color_type)
    if bit_depth != 8 or channels is None or interlace:
        raise ValueError(f"Unsupported PNG format in {path}")

    raw = zlib.decompress(compressed)
    stride = width * channels
    rows: list[bytes] = []
    previous = bytearray(stride)
    offset = 0
    for _ in range(height):
        filter_type = raw[offset]
        offset += 1
        row = bytearray(raw[offset : offset + stride])
        offset += stride
        for index in range(stride):
            left = row[index - channels] if index >= channels else 0
            above = previous[index]
            upper_left = previous[index - channels] if index >= channels else 0
            if filter_type == 1:
                predictor = left
            elif filter_type == 2:
                predictor = above
            elif filter_type == 3:
                predictor = (left + above) // 2
            elif filter_type == 4:
                estimate = left + above - upper_left
                distances = (abs(estimate - left), abs(estimate - above), abs(estimate - upper_left))
                predictor = (left, above, upper_left)[distances.index(min(distances))]
            elif filter_type == 0:
                predictor = 0
            else:
                raise ValueError(f"Unknown PNG filter {filter_type} in {path}")
            row[index] = (row[index] + predictor) & 255
        rows.append(bytes(row))
        previous = row
    return width, height, channels, rows


def compare_pngs(baseline: Path, current: Path) -> str:
    if baseline.read_bytes() == current.read_bytes():
        return "0 pixels (identical PNG files)"
    old_width, old_height, old_channels, old_rows = decode_png(baseline)
    new_width, new_height, new_channels, new_rows = decode_png(current)
    if old_channels != new_channels:
        raise ValueError("PNG channel formats differ")
    changed = 0
    total_pixels = max(old_width * old_height, new_width * new_height)
    overlap_width = min(old_width, new_width)
    overlap_height = min(old_height, new_height)
    channels = old_channels
    pixel_mask = int.from_bytes(bytes((1,)) + bytes(channels - 1), "little")
    pixel_mask = sum(pixel_mask << (channels * 8 * x) for x in range(overlap_width))
    for y in range(overlap_height):
        old_row, new_row = old_rows[y], new_rows[y]
        if old_row == new_row:
            continue
        difference = int.from_bytes(old_row, "little") ^ int.from_bytes(new_row, "little")
        difference |= difference >> 1
        difference |= difference >> 2
        difference |= difference >> 4
        changed += (difference & pixel_mask).bit_count()
    changed += total_pixels - overlap_width * overlap_height
    percentage = changed * 100 / total_pixels if total_pixels else 0
    dimensions = "" if (old_width, old_height) == (new_width, new_height) else (
        f", dimensions {old_width}x{old_height} -> {new_width}x{new_height}"
    )
    return (
        f"{changed:,}/{total_pixels:,} pixels ({percentage:.4f}%){dimensions}"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label", default="baseline", help="Output folder name under dev/screens/")
    parser.add_argument("--compare", help="Compare captures with this existing folder name")
    args = parser.parse_args()
    if Path(args.label).name != args.label or args.label in (".", ".."):
        parser.error("--label must be a single folder name")
    if args.compare and (Path(args.compare).name != args.compare or args.compare in (".", "..")):
        parser.error("--compare must be a single folder name")

    output_dir = SCREEN_ROOT / args.label
    output_dir.mkdir(parents=True, exist_ok=True)
    edge = edge_executable()
    use_playwright = importlib.util.find_spec("playwright") is not None
    if use_playwright:
        print("Renderer: Python Playwright")
    elif edge:
        print(f"Renderer: Edge headless fallback ({edge}); Python Playwright is not installed")
    else:
        print("No Playwright package or Edge executable is available.", file=sys.stderr)
        return 2

    for label, html in PAGES.items():
        if not html.is_file():
            raise FileNotFoundError(html)
        for width in WIDTHS:
            output = output_dir / f"{label}-{width}.png"
            temporary_page = frozen_page(html)
            try:
                url = temporary_page.as_uri()
                if use_playwright:
                    try:
                        capture_with_playwright(url, output, width, edge)
                    except Exception:
                        if not edge:
                            raise
                        print(
                            f"Playwright capture failed ({label}, {width}px): "
                            "falling back to Edge",
                            flush=True,
                        )
                        capture_with_edge(edge, url, output, width)
                else:
                    capture_with_edge(edge, url, output, width)
            finally:
                temporary_page.unlink(missing_ok=True)
            print(f"Saved {output.relative_to(ROOT)}", flush=True)

    if args.compare:
        baseline_dir = SCREEN_ROOT / args.compare
        for label in PAGES:
            for width in WIDTHS:
                filename = f"{label}-{width}.png"
                before, after = baseline_dir / filename, output_dir / filename
                if not before.is_file():
                    print(f"Missing baseline: {before.relative_to(ROOT)}")
                    continue
                print(f"{filename}: {compare_pngs(before, after)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
