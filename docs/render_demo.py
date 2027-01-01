"""Render docs/demo.png from real Refutal command output.

Run from the repository root:

    python docs/render_demo.py

It runs the queue example in a temporary directory, captures the
output of the list, run and replay commands, and draws that text
into a terminal-style PNG. Needs Pillow, which is only used here,
not by Refutal itself.
"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "demo.png"
FONT_PATHS = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
)


def capture(args, cwd):
    result = subprocess.run(
        [sys.executable, "-m", "refutal", *args],
        cwd=cwd, capture_output=True, text=True, check=False,
        env={**os.environ, "PYTHONPATH": str(ROOT)},
    )
    lines = [f"$ python -m refutal {' '.join(args)}"]
    lines.extend((result.stdout + result.stderr).rstrip("\n").splitlines())
    return lines


def main():
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "refutal.toml").write_bytes((ROOT / "refutal.toml").read_bytes())
        for name in ("safe-trace.json", "violation-trace.json"):
            target = work / "examples" / "queue" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / "examples" / "queue" / name).read_bytes())
        lines = []
        lines += capture(["list"], work)
        lines += capture(
            ["run", "--output", "results.json",
             "--witness", "queue-witness.json"], work)
        lines += capture(["replay", "queue-witness.json"], work)

    font = None
    for path in FONT_PATHS:
        if Path(path).exists():
            font = ImageFont.truetype(path, 16)
            break
    if font is None:
        font = ImageFont.load_default()
    pad, line_height = 24, 24
    width = max(int(font.getlength(line)) for line in lines) + pad * 2
    height = line_height * len(lines) + pad * 2 + 12
    image = Image.new("RGB", (width, height), (13, 17, 23))
    draw = ImageDraw.Draw(image)
    for index, name in enumerate(("#f85149", "#d29922", "#3fb950")):
        x = pad + index * 22
        draw.ellipse((x, 14, x + 12, 26), fill=name)
    y = pad + 16
    for line in lines:
        color = (230, 237, 243)
        if line.startswith("$"):
            color = (121, 192, 255)
        elif "COUNTEREXAMPLE" in line or line.startswith("FAIL"):
            color = (255, 123, 114)
        elif "PROVED" in line:
            color = (86, 211, 100)
        draw.text((pad, y), line, font=font, fill=color)
        y += line_height
    image.save(OUTPUT)
    print(f"wrote {OUTPUT} ({width}x{height})")


if __name__ == "__main__":
    main()
