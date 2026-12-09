#!/usr/bin/env python3
"""Generate the light/dark neofetch-style profile cards from the GitHub avatar."""

from __future__ import annotations

import io
import os
import sys
import xml.sax.saxutils as xml
from pathlib import Path

import requests
from PIL import Image, ImageEnhance, ImageOps

ROOT = Path(__file__).resolve().parents[1]
AVATAR_URL = "https://avatars.githubusercontent.com/u/304112376?v=4"

WIDTH = 985
HEIGHT = 550
ASCII_X = 15
ASCII_Y = 100
ASCII_WIDTH = 360
ASCII_COLS = 75
ASCII_ROWS = 36
ASCII_ROW_HEIGHT = 10

# Ordered from bright/sparse to dark/dense, as in traditional photo-to-ASCII art.
RAMP = " .,:;irsXA253hMHGS#9B&@"


def fetch_avatar() -> Image.Image:
    response = requests.get(
        AVATAR_URL,
        headers={"User-Agent": "mobinkabir-profile-card"},
        timeout=30,
    )
    response.raise_for_status()
    image = Image.open(io.BytesIO(response.content)).convert("RGB")
    if image.width < 64 or image.height < 64:
        raise ValueError(f"Avatar is unexpectedly small: {image.size}")
    return image


def make_ascii(image: Image.Image) -> list[str]:
    # The source avatar is square (1:1). Keep the full square image.
    # SVG text cells are ~0.48 as wide as they are tall, so 75 columns x 36
    # rows produce a visually square 360 x 360 ASCII image in the card.
    target_ratio = 1.0
    width, height = image.size
    source_ratio = width / height

    if source_ratio > target_ratio:
        crop_width = int(height * target_ratio)
        left = (width - crop_width) // 2
        image = image.crop((left, 0, left + crop_width, height))
    else:
        crop_height = int(width / target_ratio)
        top = max(0, (height - crop_height) // 2)
        image = image.crop((0, top, width, top + crop_height))

    side = min(image.size)
    left = (image.width - side) // 2
    top = (image.height - side) // 2
    image = image.crop((left, top, left + side, top + side))
    # Non-uniform pixel-grid dimensions compensate for the narrow monospace
    # glyph cells; the rendered result remains square, not stretched.
    image = image.resize((ASCII_COLS, ASCII_ROWS), Image.Resampling.LANCZOS)
    gray = ImageOps.grayscale(image)
    gray = ImageOps.autocontrast(gray, cutoff=1)
    gray = ImageEnhance.Contrast(gray).enhance(1.25)

    pixels = list(gray.getdata())
    result: list[str] = []
    for row in range(ASCII_ROWS):
        chars = []
        for col in range(ASCII_COLS):
            value = pixels[row * ASCII_COLS + col]
            # Dark pixels need denser characters; bright pixels use whitespace.
            index = round((255 - value) / 255 * (len(RAMP) - 1))
            chars.append(RAMP[index])
        result.append("".join(chars))
    return result


def line_row(y: int, label: str, value: str, key_class: str = "key") -> str:
    available = 60
    dots = max(3, available - len(label) - len(value) - 4)
    return (
        f'<tspan x="390" y="{y}" class="cc">. </tspan>'
        f'<tspan class="{key_class}">{xml.escape(label)}</tspan>:'
        f'<tspan class="cc"> {"." * dots} </tspan>'
        f'<tspan class="value">{xml.escape(value)}</tspan>'
    )


def build_svg(ascii_rows: list[str], theme: str) -> str:
    dark = theme == "dark"
    bg = "#161b22" if dark else "#f6f8fa"
    fg = "#c9d1d9" if dark else "#24292f"
    key = "#ffa657" if dark else "#953800"
    value = "#a5d6ff" if dark else "#0a3069"
    muted = "#616e7f" if dark else "#c2cfde"
    green = "#3fb950" if dark else "#1a7f37"
    red = "#f85149" if dark else "#cf222e"

    art = "\n".join(
        f'<tspan x="{ASCII_X}" y="{ASCII_Y + index * ASCII_ROW_HEIGHT}" '
        f'textLength="{ASCII_WIDTH}" lengthAdjust="spacingAndGlyphs">'
        f'{xml.escape(row)}</tspan>'
        for index, row in enumerate(ascii_rows)
    )

    rows = [
        line_row(50, "OS", "Linux, Windows"),
        line_row(70, "Role", "Web Developer & IT Specialist"),
        line_row(90, "Host", "Mobin Kabir (mobinkabir.ir)"),
        line_row(110, "Tools", "WordPress, VS Code, Photoshop, Illustrator"),
        '<tspan x="390" y="130" class="cc">. </tspan>',
        line_row(150, "Languages.Programming", "PHP, Python, C++"),
        line_row(170, "Languages.Web", "HTML, CSS, JavaScript"),
        line_row(190, "Languages.Real", "Persian, English"),
        '<tspan x="390" y="210" class="cc">. </tspan>',
        line_row(230, "Focus.Web", "Web Development, WordPress, PWA"),
        line_row(250, "Focus.IT", "Networking, System Administration"),
        line_row(270, "Focus.Design", "UI/UX, Photoshop, Illustrator"),
        '<tspan x="390" y="290">- Contact</tspan> -——————————————————————————————————————————————-—-',
        line_row(310, "Website", "mobinkabir.ir"),
        line_row(330, "LinkedIn", "linkedin.com/in/mobinkabir"),
        line_row(350, "GitHub", "github.com/mobinkabir"),
        line_row(370, "Project.Featured", "digital-business-card"),
        '<tspan x="390" y="410">- GitHub Stats</tspan> -—————————————————————————————————————————-—-',
        '<tspan x="390" y="430" class="cc">. </tspan>'
        '<tspan class="key">Repos</tspan>:<tspan class="cc"> ..................... </tspan>'
        '<tspan class="value">3</tspan> | <tspan class="key">Stars</tspan>:'
        '<tspan class="cc"> .............. </tspan><tspan class="value">1</tspan>',
        '<tspan x="390" y="450" class="cc">. </tspan>'
        '<tspan class="key">Open Issues</tspan>:<tspan class="cc"> .............. </tspan>'
        '<tspan class="value">0</tspan>',
        '<tspan x="390" y="490" class="cc">. </tspan>'
        '<tspan class="key">Profile</tspan>:<tspan class="cc"> ...................................... </tspan>'
        '<tspan class="addColor">Public</tspan>',
    ]

    body = "\n".join(rows)
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}px" height="{HEIGHT}px"
     viewBox="0 0 {WIDTH} {HEIGHT}"
     font-family="Consolas, Menlo, Monaco, monospace" font-size="16px">
<style>
.key {{ fill: {key}; }}
.value {{ fill: {value}; }}
.addColor {{ fill: {green}; }}
.delColor {{ fill: {red}; }}
.cc {{ fill: {muted}; }}
text, tspan {{ white-space: pre; }}
</style>
<rect width="{WIDTH}" height="{HEIGHT}" fill="{bg}" rx="15"/>
<text x="{ASCII_X}" y="20" fill="{fg}" class="ascii" font-size="8px">
{art}
</text>
<text x="390" y="30" fill="{fg}">
<tspan x="390" y="30">mobinkabir@github</tspan> -——————————————————————————————————-—-
{body}
</text>
</svg>
'''


def main() -> None:
    image = fetch_avatar()
    art = make_ascii(image)
    (ROOT / "terminal-profile-dark.svg").write_text(
        build_svg(art, "dark"), encoding="utf-8"
    )
    (ROOT / "terminal-profile-light.svg").write_text(
        build_svg(art, "light"), encoding="utf-8"
    )
    print(f"Generated both profile cards from avatar: {image.size}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Profile card generation failed: {exc}", file=sys.stderr)
        raise
