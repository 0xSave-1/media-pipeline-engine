"""FFmpeg bitrate budgeting, 9:16 Ambient Blur framing, and QC gate checks."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class QCRules:
    """Minimum broadcast quality thresholds for vertical 9:16 renders."""

    min_luma: float = 55.0
    max_luma: float = 210.0
    min_saturation: float = 0.14
    min_bitrate_kbps: int = 450
    max_size_mb: float = 45.0


@dataclass(frozen=True)
class QCReport:
    """Result of automated quality-control evaluation."""

    passed: bool
    issues: tuple[str, ...]


def calculate_video_bitrate_kbps(
    duration_seconds: float,
    target_size_mb: float = 32.0,
    audio_bitrate_kbps: int = 96,
    min_video_kbps: int = 350,
    max_video_kbps: int = 2800,
) -> int:
    """Compute a bounded H.264 target video bitrate to stay under a size cap."""
    safe_duration = max(float(duration_seconds), 1.0)
    total_kbps = int((float(target_size_mb) * 8 * 1024) / safe_duration)
    raw_video_kbps = total_kbps - int(audio_bitrate_kbps)
    return max(min_video_kbps, min(max_video_kbps, raw_video_kbps))


def build_ambient_blur_filter(
    width: int = 1080,
    height: int = 1920,
    center_height: int = 612,
    blur_sigma: int = 28,
) -> str:
    """Generate an FFmpeg filter_complex string for 9:16 Ambient Blur Stack."""
    return (
        f"[0:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},gblur=sigma={blur_sigma},eq=brightness=-0.18[bg];"
        f"[0:v]scale={width}:{center_height}:force_original_aspect_ratio=decrease[fg];"
        "[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1[vout]"
    )


def build_telegram_encode_cmd(
    ffmpeg_bin: str,
    input_path: str,
    output_path: str,
    duration_seconds: float,
    target_size_mb: float = 32.0,
    audio_bitrate_kbps: int = 96,
    target_lufs: float = -14.0,
) -> list[str]:
    """Build a deterministic FFmpeg command for H.264/AAC faststart output."""
    v_kbps = calculate_video_bitrate_kbps(
        duration_seconds=duration_seconds,
        target_size_mb=target_size_mb,
        audio_bitrate_kbps=audio_bitrate_kbps,
    )
    return [
        ffmpeg_bin,
        "-y",
        "-i",
        input_path,
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-pix_fmt",
        "yuv420p",
        "-b:v",
        f"{v_kbps}k",
        "-maxrate",
        f"{int(v_kbps * 1.25)}k",
        "-bufsize",
        f"{v_kbps * 2}k",
        "-af",
        f"loudnorm=I={target_lufs:.1f}:TP=-1.5:LRA=11",
        "-c:a",
        "aac",
        "-b:a",
        f"{audio_bitrate_kbps}k",
        "-ar",
        "44100",
        "-movflags",
        "+faststart",
        output_path,
    ]


def evaluate_qc_metrics(
    avg_luma: float,
    avg_saturation: float,
    bitrate_kbps: int,
    size_mb: float,
    rules: QCRules | None = None,
) -> QCReport:
    """Validate rendered clip metrics against quality gates."""
    cfg = rules or QCRules()
    issues: list[str] = []
    if avg_luma < cfg.min_luma:
        issues.append(f"too_dark: luma={avg_luma:.1f} < {cfg.min_luma:.1f}")
    if avg_luma > cfg.max_luma:
        issues.append(f"overexposed: luma={avg_luma:.1f} > {cfg.max_luma:.1f}")
    if avg_saturation < cfg.min_saturation:
        issues.append(f"washed_out: sat={avg_saturation:.3f} < {cfg.min_saturation:.3f}")
    if bitrate_kbps < cfg.min_bitrate_kbps:
        issues.append(f"low_bitrate: {bitrate_kbps}k < {cfg.min_bitrate_kbps}k")
    if size_mb > cfg.max_size_mb:
        issues.append(f"oversized: {size_mb:.2f}MB > {cfg.max_size_mb:.2f}MB")
    return QCReport(passed=not issues, issues=tuple(issues))
