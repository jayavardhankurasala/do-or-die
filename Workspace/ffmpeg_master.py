#!/usr/bin/env python3
"""Unified FFmpeg 4-bus cinema mix, 2-pass BS.1770 mastering (-14.2 LUFS / -1.0 dBTP), and CRF 16-17 faststart muxer."""

import argparse
import json
import sys
from pathlib import Path

WORKSPACE_DIR = Path(__file__).resolve().parent
if str(WORKSPACE_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_DIR))

from lib.audio_utils import (  # noqa: E402
    SR,
    VOCAL_CHAIN,
    assert_broadcast_master,
    load_stereo_48k,
    master_two_pass,
    measure_media,
    mix_four_buses,
    mux_faststart,
    parse_ebur128_output,
    process_vo,
    run_ffmpeg,
)

__all__ = [
    "SR",
    "VOCAL_CHAIN",
    "assert_broadcast_master",
    "load_stereo_48k",
    "master_two_pass",
    "measure_media",
    "mix_four_buses",
    "mux_faststart",
    "parse_ebur128_output",
    "process_vo",
    "run_ffmpeg",
]


def main() -> None:
    ap = argparse.ArgumentParser(description="DoOrDie FFmpeg 4-bus broadcast mix, loudnorm master, and CRF mux utility.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_vo = sub.add_parser("vo", help="Process Bus 1 broadcast VO WAV")
    p_vo.add_argument("input", type=Path)
    p_vo.add_argument("output", type=Path)

    p_m = sub.add_parser("master", help="2-pass BS.1770 master (-14.2 LUFS / -1.0 dBTP MP4 target)")
    p_m.add_argument("input", type=Path)
    p_m.add_argument("output", type=Path)
    p_m.add_argument("--lufs", type=float, default=-14.2)
    p_m.add_argument("--tp", type=float, default=-1.3)

    p_x = sub.add_parser("mux", help="Mux video + mastered audio into CRF 16-17 faststart MP4")
    p_x.add_argument("video", type=Path)
    p_x.add_argument("audio", type=Path)
    p_x.add_argument("output", type=Path)
    p_x.add_argument("--crf", type=int, default=17)
    p_x.add_argument("--copy-video", action="store_true")

    p_v = sub.add_parser("verify", help="Measure LUFS & true peak via ebur128")
    p_v.add_argument("input", type=Path)
    p_v.add_argument(
        "--assert",
        dest="assert_ok",
        action="store_true",
        help="Exit non-zero unless -14.2+/-0.3 LUFS and TP<=-1.0 dBTP",
    )

    args = ap.parse_args()
    if args.cmd == "vo":
        process_vo(args.input, args.output)
        print(json.dumps(measure_media(args.output), indent=2))
    elif args.cmd == "master":
        rep = master_two_pass(args.input, args.output, target_i=args.lufs, target_tp=args.tp)
        rep.update(measure_media(args.output))
        print(json.dumps(rep, indent=2))
    elif args.cmd == "mux":
        print(json.dumps(mux_faststart(args.video, args.audio, args.output, crf=args.crf, stream_copy_video=args.copy_video), indent=2))
    elif args.cmd == "verify":
        metrics = measure_media(args.input)
        print(json.dumps(metrics, indent=2))
        if args.assert_ok:
            ok, reason = assert_broadcast_master(metrics)
            if not ok:
                print(f"[ASSERT FAILED] {reason}", file=sys.stderr)
                sys.exit(1)


if __name__ == "__main__":
    main()
