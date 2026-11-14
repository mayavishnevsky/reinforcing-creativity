#!/usr/bin/env python3
"""Validate the static project page and all local media references."""

from __future__ import annotations

from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
PUBLIC_TEXT_FILES = (
    ROOT / "index.html",
    ROOT / "assets/css/site.css",
    ROOT / "assets/js/site.js",
    ROOT / "assets/data/sliders.json",
)
FORBIDDEN_PUBLIC_TERMS = re.compile(r"\b(?:lora|adapter|strength|seed)\b", re.IGNORECASE)
EXPECTED_TRACKS = {
    "hairstyle": "Hairstyle",
    "musical-instrument": "Musical Instrument",
    "cup": "Cup",
    "bag": "Bag",
    "hat": "Hat",
}


class ReferenceParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.references: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        for attribute in ("src", "href"):
            value = values.get(attribute)
            if value:
                self.references.append(value)


def validate_public_copy() -> None:
    for path in PUBLIC_TEXT_FILES:
        if not path.is_file():
            raise FileNotFoundError(path)
        text = path.read_text(encoding="utf-8")
        match = FORBIDDEN_PUBLIC_TERMS.search(text)
        if match:
            raise ValueError(f"forbidden public term {match.group()!r} in {path}")

    html = (ROOT / "index.html").read_text(encoding="utf-8")
    required = (
        "Self-Reinforcing Creativity in",
        "Under review at CVPR 2027",
        "Author One",
        "Author Five",
        "arXiv",
        "Code",
        "Coming soon",
        "Less creative",
        "More creative",
        "The model supplies its own novelty signal",
        "Beyond familiar digit clusters",
        "Abstract",
    )
    for value in required:
        if value not in html:
            raise ValueError(f"required page copy missing: {value}")
    if "Reinforcing_Creativity_ICLR.pdf" in html:
        raise ValueError("the contradictory review PDF must not be published")


def validate_references() -> None:
    parser = ReferenceParser()
    parser.feed((ROOT / "index.html").read_text(encoding="utf-8"))
    missing = []
    for reference in parser.references:
        parsed = urlsplit(reference)
        if parsed.scheme or parsed.netloc or reference.startswith("#"):
            continue
        path = ROOT / parsed.path
        if not path.exists():
            missing.append(reference)
    if missing:
        raise FileNotFoundError(f"missing HTML references: {missing}")


def validate_figures() -> None:
    expected = {
        "teaser.webp": (2336, 840),
        "method.webp": (1489, 480),
        "mnist-distribution.webp": (2113, 661),
        "mnist-distances.webp": (1903, 502),
    }
    for filename, expected_size in expected.items():
        path = ROOT / "assets/figures" / filename
        with Image.open(path) as image:
            if image.format != "WEBP" or image.size != expected_size:
                raise ValueError(
                    f"unexpected figure media: {path} format={image.format} size={image.size}"
                )
    source_pdfs = sorted((ROOT / "assets/figures/source").glob("*.pdf"))
    if len(source_pdfs) != 4:
        raise ValueError(f"expected four preserved figure PDFs, found {len(source_pdfs)}")


def validate_sliders() -> None:
    manifest = json.loads((ROOT / "assets/data/sliders.json").read_text(encoding="utf-8"))
    if manifest.get("version") != 1 or manifest.get("steps") != 17:
        raise ValueError(f"unexpected slider manifest header: {manifest}")
    tracks = manifest.get("tracks", [])
    if len(tracks) != 5:
        raise ValueError(f"expected five tracks, found {len(tracks)}")
    if {track["id"]: track["label"] for track in tracks} != EXPECTED_TRACKS:
        raise ValueError("slider track identities differ from the approved set")

    seen_paths: set[str] = set()
    for track in tracks:
        frames = track.get("frames", [])
        if len(frames) != 17:
            raise ValueError(f"track {track['id']} has {len(frames)} frames")
        for index, relative_path in enumerate(frames, start=1):
            expected_suffix = f"/{index:02d}.webp"
            if not relative_path.endswith(expected_suffix):
                raise ValueError(f"frame is out of order: {relative_path}")
            if relative_path in seen_paths:
                raise ValueError(f"duplicate public frame path: {relative_path}")
            seen_paths.add(relative_path)
            path = ROOT / relative_path
            with Image.open(path) as image:
                if image.format != "WEBP" or image.size != (512, 512):
                    raise ValueError(
                        f"unexpected slider media: {path} format={image.format} size={image.size}"
                    )


def validate_size_budget() -> None:
    deployable = [
        path
        for path in ROOT.rglob("*")
        if path.is_file() and ".git" not in path.parts
    ]
    total_size = sum(path.stat().st_size for path in deployable)
    if total_size > 15 * 1024 * 1024:
        raise ValueError(f"site exceeds 15 MiB asset budget: {total_size / 1024 / 1024:.2f} MiB")
    print(f"Deployable site size: {total_size / 1024 / 1024:.2f} MiB")


def main() -> None:
    validate_public_copy()
    validate_references()
    validate_figures()
    validate_sliders()
    validate_size_budget()
    print("Validated: copy, references, figures, 5×17 slider frames, and size budget")


if __name__ == "__main__":
    main()
