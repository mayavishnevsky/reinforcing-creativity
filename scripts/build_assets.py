#!/usr/bin/env python3
"""Build web-ready paper figures and interactive sequence assets."""

from __future__ import annotations

import argparse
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
    print(f"Built paper and slider assets under {output_root / 'assets'}")


if __name__ == "__main__":
    main()
