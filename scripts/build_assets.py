#!/usr/bin/env python3
"""Build web-ready paper figures and interactive sequence assets."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from PIL import Image


FIGURES = {
    "teaser": {
        "source": "teaser_clean_v2 (1).pdf",
        "pdf": "teaser.pdf",
        "webp": "teaser.webp",
    },
    "method": {
        "source": "method (1).pdf",
        "pdf": "method.pdf",
        "webp": "method.webp",
    },
    "mnist-distribution": {
        "source": "mnist_figure (1).pdf",
        "pdf": "mnist-distribution.pdf",
        "webp": "mnist-distribution.webp",
    },
    "mnist-distances": {
        "source": "mnist_distances (1).pdf",
        "pdf": "mnist-distances.pdf",
        "webp": "mnist-distances.webp",
    },
}

TRACKS = (
    ("hairstyle", "Hairstyle", "20_hairstyle", 1),
    ("musical-instrument", "Musical Instrument", "09_musical-instrument", 7),
    ("cup", "Cup", "05_cup", 3),
    ("bag", "Bag", "02_bag", 0),
    ("hat", "Hat", "08_hat", 6),
    ("caterpillar", "Caterpillar", "29_caterpillar", 8767197917133890625),
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def render_pdf(source: Path, destination: Path) -> None:
    with tempfile.TemporaryDirectory(prefix="project-page-figure-") as temporary_dir:
        prefix = Path(temporary_dir) / "render"
        subprocess.run(
            [
                "pdftoppm",
                "-png",
                "-singlefile",
                "-r",
                "144",
                str(source),
                str(prefix),
            ],
            check=True,
        )
        with Image.open(prefix.with_suffix(".png")) as image:
            destination.parent.mkdir(parents=True, exist_ok=True)
            image.convert("RGB").save(
                destination,
                format="WEBP",
                quality=90,
                method=6,
            )


def build_figures(paper_assets: Path, output_root: Path) -> None:
    figure_root = output_root / "assets/figures"
    source_root = figure_root / "source"
    source_root.mkdir(parents=True, exist_ok=True)
    for figure in FIGURES.values():
        source = paper_assets / figure["source"]
        if not source.is_file():
            raise FileNotFoundError(f"missing paper figure: {source}")
        copied_pdf = source_root / figure["pdf"]
        shutil.copy2(source, copied_pdf)
        render_pdf(source, figure_root / figure["webp"])


def build_sliders(selection_manifests: list[Path], output_root: Path) -> None:
    records_by_track: dict[
        tuple[str, int], list[tuple[dict[str, object], Path]]
    ] = {}
    for selection_manifest in selection_manifests:
        source_root = selection_manifest.parent
        manifest = json.loads(selection_manifest.read_text(encoding="utf-8"))
        if manifest.get("counts", {}).get("frames_per_trajectory") != 17:
            raise ValueError(
                f"source selection must contain exactly 17 frames per trajectory: {selection_manifest}"
            )
        for record in manifest["records"]:
            key = (str(record["category_dir"]), int(record["seed"]))
            records_by_track.setdefault(key, []).append((record, source_root))

    public_tracks = []
    for track_id, label, category_dir, source_seed in TRACKS:
        source_records = records_by_track.get((category_dir, source_seed), [])
        source_records.sort(key=lambda item: int(item[0]["slider_index_zero_based"]))
        if len(source_records) != 17:
            raise ValueError(f"expected 17 frames for {track_id}, found {len(source_records)}")
        expected_indices = list(range(17))
        indices = [int(record["slider_index_zero_based"]) for record, _ in source_records]
        if indices != expected_indices:
            raise ValueError(f"non-contiguous slider indices for {track_id}: {indices}")

        destination_dir = output_root / "assets/sliders" / track_id
        destination_dir.mkdir(parents=True, exist_ok=True)
        frame_paths = []
        for index, (record, source_root) in enumerate(source_records, start=1):
            source = source_root / str(record["image"])
            if not source.is_file():
                raise FileNotFoundError(f"missing selected frame: {source}")
            destination = destination_dir / f"{index:02d}.webp"
            with Image.open(source) as image:
                if image.size != (512, 512):
                    raise ValueError(f"unexpected selected-frame dimensions: {source} {image.size}")
                image.convert("RGB").save(
                    destination,
                    format="WEBP",
                    quality=86,
                    method=6,
                )
            frame_paths.append(str(destination.relative_to(output_root)))

        public_tracks.append(
            {
                "id": track_id,
                "label": label,
                "frames": frame_paths,
            }
        )

    public_manifest = {
        "version": 1,
        "steps": 17,
        "tracks": public_tracks,
    }
    data_path = output_root / "assets/data/sliders.json"
    data_path.parent.mkdir(parents=True, exist_ok=True)
    data_path.write_text(
        json.dumps(public_manifest, indent=2) + "\n",
        encoding="utf-8",
    )


def build_gallery(selection_manifest: Path, output_root: Path) -> list[dict[str, object]]:
    manifest = json.loads(selection_manifest.read_text(encoding="utf-8"))
    if manifest.get("version") != 1:
        raise ValueError(f"unexpected gallery manifest version: {selection_manifest}")

    public_categories = []
    seen_ids: set[str] = set()
    for category in manifest.get("categories", []):
        category_id = str(category["id"])
        label = str(category["label"])
        records = category.get("records", [])
        if category_id in seen_ids:
            raise ValueError(f"duplicate gallery category: {category_id}")
        seen_ids.add(category_id)
        if len(records) != int(category["count"]):
            raise ValueError(f"gallery count mismatch for {category_id}")

        destination_dir = output_root / "assets/gallery" / category_id
        destination_dir.mkdir(parents=True, exist_ok=True)
        image_paths = []
        expected_destinations: set[Path] = set()
        for position, record in enumerate(records, start=1):
            if int(record["gallery_position_one_based"]) != position:
                raise ValueError(f"non-contiguous gallery order for {category_id}")
            source = Path(str(record["image"]))
            if not source.is_file():
                raise FileNotFoundError(f"missing gallery source: {source}")
            if sha256(source) != str(record["image_sha256"]):
                raise ValueError(f"gallery source changed: {source}")

            destination = destination_dir / f"{position:02d}.webp"
            expected_destinations.add(destination)
            with Image.open(source) as image:
                if image.size != (512, 512):
                    raise ValueError(f"unexpected gallery dimensions: {source} {image.size}")
                image.convert("RGB").save(
                    destination,
                    format="WEBP",
                    quality=82,
                    method=6,
                )
            image_paths.append(str(destination.relative_to(output_root)))

        for existing in destination_dir.glob("*.webp"):
            if existing not in expected_destinations:
                existing.unlink()

        public_categories.append(
            {
                "id": category_id,
                "label": label,
                "images": image_paths,
            }
        )

    public_manifest = {
        "version": 1,
        "categories": public_categories,
    }
    data_path = output_root / "assets/data/gallery.json"
    data_path.parent.mkdir(parents=True, exist_ok=True)
    data_path.write_text(
        json.dumps(public_manifest, indent=2) + "\n",
        encoding="utf-8",
    )
    return public_categories


def sync_gallery_markup(
    categories: list[dict[str, object]],
    index_path: Path,
) -> None:
    start_marker = "          <!-- gallery-items:start -->"
    end_marker = "          <!-- gallery-items:end -->"
    page = index_path.read_text(encoding="utf-8")
    if page.count(start_marker) != 1 or page.count(end_marker) != 1:
        raise ValueError("index.html must contain one pair of gallery item markers")

    lines = [start_marker, '          <div class="concept-galleries">']
    for category in categories:
        category_id = html.escape(str(category["id"]), quote=True)
        label = html.escape(str(category["label"]), quote=True)
        images = [str(path) for path in category["images"]]
        lines.extend(
            [
                f'            <article class="concept-gallery" data-gallery data-gallery-id="{category_id}">',
                '              <header class="concept-gallery__header">',
                "                <div>",
                f"                  <h3>{label}</h3>",
                f"                  <p>{len(images)} selected generations</p>",
                "                </div>",
                f'                <div class="concept-gallery__controls" aria-label="{label} gallery controls">',
                f'                  <button class="gallery-button" type="button" data-gallery-previous aria-controls="gallery-{category_id}" aria-label="Show previous {label.lower()} examples">',
                '                    <span aria-hidden="true">←</span>',
                "                  </button>",
                f'                  <button class="gallery-button" type="button" data-gallery-next aria-controls="gallery-{category_id}" aria-label="Show next {label.lower()} examples">',
                '                    <span aria-hidden="true">→</span>',
                "                  </button>",
                "                </div>",
                "              </header>",
                f'              <div class="concept-gallery__viewport" id="gallery-{category_id}" tabindex="0" aria-label="Scrollable {label.lower()} examples">',
                '                <ul class="concept-gallery__track">',
            ]
        )
        for position, path in enumerate(images, start=1):
            escaped_path = html.escape(path, quote=True)
            lines.append(
                f'                  <li><img src="{escaped_path}" width="512" height="512" alt="Creative {label.lower()} example {position}." loading="lazy" decoding="async"></li>'
            )
        lines.extend(
            [
                "                </ul>",
                "              </div>",
                "            </article>",
                "",
            ]
        )
    if lines[-1] == "":
        lines.pop()
    lines.extend(["          </div>", end_marker])
    rendered = "\n".join(lines)

    start = page.index(start_marker)
    end = page.index(end_marker) + len(end_marker)
    updated = page[:start] + rendered + page[end:]
    index_path.write_text(updated, encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--paper-assets", required=True, type=Path)
    parser.add_argument(
        "--slider-manifest",
        required=True,
        action="append",
        type=Path,
        help="17-frame selection manifest; repeat for tracks stored in another selection",
    )
    parser.add_argument(
        "--gallery-manifest",
        required=True,
        type=Path,
        help="diversity-ordered manifest for the concept galleries",
    )
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    output_root = args.output_root.resolve()
    build_figures(args.paper_assets.resolve(), output_root)
    build_sliders([path.resolve() for path in args.slider_manifest], output_root)
    public_categories = build_gallery(args.gallery_manifest.resolve(), output_root)
    sync_gallery_markup(public_categories, output_root / "index.html")
    print(f"Built paper, gallery, and slider assets under {output_root / 'assets'}")


if __name__ == "__main__":
    main()
