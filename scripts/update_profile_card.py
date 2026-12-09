#!/usr/bin/env python3
"""Build an ASCII portrait and refresh public GitHub metrics in profile SVGs."""
from __future__ import annotations

import io
import json
import os
import re
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image, ImageEnhance, ImageOps

ROOT = Path(__file__).resolve().parents[1]
USERNAME = "mobinkabir"
HEADERS = {
    "Accept": "application/vnd.github+json",
    "User-Agent": "mobinkabir-profile-card-updater",
    "X-GitHub-Api-Version": "2022-11-28",
}
TOKEN = os.environ.get("GITHUB_TOKEN")
if TOKEN:
    HEADERS["Authorization"] = f"Bearer {TOKEN}"


def fetch_json(url: str):
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def fetch_bytes(url: str) -> bytes:
    request = urllib.request.Request(
        url, headers={"User-Agent": "mobinkabir-profile-card-updater"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def make_ascii_portrait(image_bytes: bytes, mode: str) -> str:
    columns, rows = 70, 55
    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    image = ImageOps.fit(
        image, (columns, rows), method=Image.Resampling.LANCZOS,
        centering=(0.5, 0.43),
    )
    gray = ImageOps.autocontrast(image.convert("L"))
    gray = ImageEnhance.Contrast(gray).enhance(1.35)
    pixels = list(gray.getdata())
    ramp = " .:-=+*#%@" if mode == "dark" else "@%#*+=-:. "
    spans = []
    for row in range(rows):
        chunk = pixels[row * columns:(row + 1) * columns]
        line = "".join(
            ramp[min(len(ramp) - 1, (value * (len(ramp) - 1)) // 255)]
            for value in chunk
        )
        y = 105 + row * 7.45
        spans.append(
            f'<tspan x="38" y="{y:.2f}" textLength="310" '
            f'lengthAdjust="spacingAndGlyphs">{escape(line)}</tspan>'
        )
    fill = "#e6edf3" if mode == "dark" else "#1f2328"
    return (
        '<g id="ascii_portrait" opacity="0.94">'
        f'<text x="38" y="105" fill="{fill}" font-size="6.7" '
        'font-family="Consolas, Menlo, monospace" xml:space="preserve">'
        + "".join(spans)
        + "</text></g>"
    )


def update_svg(path: Path, portrait: str, stats: dict[str, int]) -> None:
    svg = path.read_text(encoding="utf-8")
    marker = re.compile(
        r"(<!-- AVATAR_ASCII_START -->).*?(<!-- AVATAR_ASCII_END -->)",
        re.DOTALL,
    )
    svg, replacements = marker.subn(
        lambda match: match.group(1) + "\n" + portrait + "\n" + match.group(2),
        svg, count=1,
    )
    if replacements != 1:
        raise RuntimeError(f"ASCII portrait markers not found in {path.name}")

    for key, value in stats.items():
        pattern = re.compile(
            rf'(<text[^>]*id="stat_{key}"[^>]*>)[^<]*(</text>)'
        )
        svg, replacements = pattern.subn(
            lambda match: match.group(1) + str(value).zfill(2) + match.group(2),
            svg, count=1,
        )
        if replacements != 1:
            raise RuntimeError(f"stat_{key} marker not found in {path.name}")
    path.write_text(svg, encoding="utf-8")


def main() -> None:
    user = fetch_json(f"https://api.github.com/users/{USERNAME}")
    repos = fetch_json(
        f"https://api.github.com/users/{USERNAME}/repos?type=owner&per_page=100&sort=pushed"
    )
    public_repos = [repo for repo in repos if not repo.get("private", False)]
    stats = {
        "repos": int(user.get("public_repos", len(public_repos))),
        "stars": sum(int(repo.get("stargazers_count", 0)) for repo in public_repos),
        "followers": int(user.get("followers", 0)),
    }
    avatar_url = user.get("avatar_url")
    if not avatar_url:
        raise RuntimeError("GitHub did not return a public avatar URL")
    avatar_bytes = fetch_bytes(avatar_url)

    for mode in ("dark", "light"):
        path = ROOT / f"{mode}_mode.svg"
        portrait = make_ascii_portrait(avatar_bytes, mode)
        update_svg(path, portrait, stats)
    print(f"Updated {USERNAME}: {stats}; ASCII portrait generated for both themes.")


if __name__ == "__main__":
    main()
