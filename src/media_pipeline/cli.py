"""Command-line entry point for media-pipeline-engine."""

from __future__ import annotations

import argparse
import json
import sys

from .encoding import calculate_video_bitrate_kbps, evaluate_qc_metrics
from .urls import extract_instagram_url, is_share_link


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="media-pipeline",
        description="URL normalization, bitrate budgeting, and QC checks for media automation.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_url = sub.add_parser("normalize-url", help="Extract & normalize an Instagram URL from text")
    p_url.add_argument("text")

    p_br = sub.add_parser("bitrate", help="Compute target H.264 bitrate for a size cap")
    p_br.add_argument("--duration", type=float, required=True, help="Clip duration in seconds")
    p_br.add_argument("--target-mb", type=float, default=32.0, help="Target output size in MB")
    p_br.add_argument("--audio-kbps", type=int, default=96, help="AAC audio bitrate in kbps")

    p_qc = sub.add_parser("qc-check", help="Evaluate rendered clip QC metrics")
    p_qc.add_argument("--luma", type=float, required=True)
    p_qc.add_argument("--sat", type=float, required=True)
    p_qc.add_argument("--bitrate", type=int, required=True)
    p_qc.add_argument("--size-mb", type=float, required=True)

    args = parser.parse_args(argv)
    if args.command == "normalize-url":
        normalized = extract_instagram_url(args.text)
        payload = {
            "url": normalized,
            "is_share_redirect": bool(normalized and is_share_link(normalized)),
        }
        print(json.dumps(payload, ensure_ascii=False))
        return 0 if normalized else 1

    if args.command == "bitrate":
        v_kbps = calculate_video_bitrate_kbps(
            duration_seconds=args.duration,
            target_size_mb=args.target_mb,
            audio_bitrate_kbps=args.audio_kbps,
        )
        print(json.dumps({"video_bitrate_kbps": v_kbps, "audio_bitrate_kbps": args.audio_kbps}))
        return 0

    if args.command == "qc-check":
        report = evaluate_qc_metrics(
            avg_luma=args.luma,
            avg_saturation=args.sat,
            bitrate_kbps=args.bitrate,
            size_mb=args.size_mb,
        )
        print(json.dumps({"passed": report.passed, "issues": list(report.issues)}))
        return 0 if report.passed else 1

    return 2


if __name__ == "__main__":
    sys.exit(main())
