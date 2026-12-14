#!/usr/bin/env python3
"""Extract every decoded frame from References/video*.mp4 for native-FPS analysis."""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import av
from lib.paths import REFERENCES_DIR

ALL_FRAMES_DIR = REFERENCES_DIR / "all_frames"


def _video_number(path: Path) -> int:
    return int(path.stem.removeprefix("video"))


def extract_frames(video_path: Path, *, overwrite: bool = False) -> int:
    slug = video_path.stem
    output_dir = ALL_FRAMES_DIR / slug
    staging_dir = ALL_FRAMES_DIR / f".{slug}.extracting"

    if output_dir.exists() and not overwrite:
        existing = len(list(output_dir.glob("frame_*.jpg")))
        if existing:
            print(f"[{slug}] keeping {existing} existing frames")
            return existing

    if staging_dir.exists():
        shutil.rmtree(staging_dir)
    staging_dir.mkdir(parents=True, exist_ok=True)

    count = 0
    try:
        with av.open(str(video_path)) as container:
            if not container.streams.video:
                raise ValueError(f"No video stream found in {video_path}")
            stream = container.streams.video[0]
            stream.thread_type = "AUTO"
            for count, frame in enumerate(container.decode(stream), start=1):
                frame.to_image().save(
                    staging_dir / f"frame_{count:06d}.jpg",
                    format="JPEG",
                    quality=90,
                    optimize=False,
                )
                if count % 1000 == 0:
                    print(f"[{slug}] extracted {count} frames", flush=True)

        if count == 0:
            raise ValueError(f"No frames decoded from {video_path}")
        if output_dir.exists():
            shutil.rmtree(output_dir)
        staging_dir.rename(output_dir)
        print(f"[{slug}] extracted {count} frames", flush=True)
        return count
    except Exception:
        if staging_dir.exists():
            shutil.rmtree(staging_dir, ignore_errors=True)
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--slugs", help="Comma-separated video slugs; default is all References/video*.mp4")
    parser.add_argument("--overwrite", action="store_true", help="Replace existing extracted frame folders")
    args = parser.parse_args()

    if args.slugs:
        slugs = [value.strip() for value in args.slugs.split(",") if value.strip()]
        videos = [REFERENCES_DIR / f"{slug}.mp4" for slug in slugs]
        missing = [path for path in videos if not path.is_file()]
        if missing:
            raise FileNotFoundError("Missing references: " + ", ".join(str(path) for path in missing))
    else:
        videos = sorted(
            (path for path in REFERENCES_DIR.glob("video*.mp4") if path.stem.removeprefix("video").isdigit()),
            key=_video_number,
        )
    if not videos:
        raise FileNotFoundError(f"No References/video*.mp4 files found in {REFERENCES_DIR}")

    ALL_FRAMES_DIR.mkdir(parents=True, exist_ok=True)
    for video in videos:
        extract_frames(video, overwrite=args.overwrite)


if __name__ == "__main__":
    main()
