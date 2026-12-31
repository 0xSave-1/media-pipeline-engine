from __future__ import annotations

from media_pipeline.cli import main as cli_main
from media_pipeline.encoding import (
    build_ambient_blur_filter,
    build_telegram_encode_cmd,
    calculate_video_bitrate_kbps,
    evaluate_qc_metrics,
)
from media_pipeline.resilience import (
    HeartbeatState,
    ProxyCandidate,
    select_first_healthy,
    should_reconnect,
)
from media_pipeline.urls import extract_instagram_url, is_share_link, normalize_instagram_url


def test_extract_standard_and_username_reel_urls() -> None:
    assert (
        extract_instagram_url("Check https://www.instagram.com/reel/ABC123/?igsh=xyz!")
        == "https://www.instagram.com/reel/ABC123/"
    )
    assert (
        extract_instagram_url("https://www.instagram.com/some.user/reel/XYZ789/?utm_source=ig")
        == "https://www.instagram.com/reel/XYZ789/"
    )
    assert (
        extract_instagram_url("https://www.instagram.com/reels/SHORT42/")
        == "https://www.instagram.com/reel/SHORT42/"
    )


def test_preserves_share_redirect_tokens() -> None:
    bare = extract_instagram_url("https://www.instagram.com/share/EP3-7iLhZ")
    assert bare == "https://www.instagram.com/share/EP3-7iLhZ/"
    assert is_share_link(bare or "")

    typed = normalize_instagram_url("https://www.instagram.com/share/reel/TOK99/?igsh=1")
    assert typed == "https://www.instagram.com/share/reel/TOK99/"
    assert is_share_link(typed)


def test_ignores_non_instagram_text() -> None:
    assert extract_instagram_url("https://example.com/reel/123/") is None


def test_bitrate_budget_respects_bounds() -> None:
    short_clip = calculate_video_bitrate_kbps(duration_seconds=15, target_size_mb=32)
    long_clip = calculate_video_bitrate_kbps(duration_seconds=180, target_size_mb=32)
    huge_clip = calculate_video_bitrate_kbps(duration_seconds=3600, target_size_mb=20)
    assert short_clip == 2800
    assert 1000 < long_clip < 2000
    assert huge_clip == 350


def test_encode_cmd_and_ambient_blur_filter() -> None:
    cmd = build_telegram_encode_cmd("ffmpeg", "in.mp4", "out.mp4", duration_seconds=90)
    assert "-c:v" in cmd and "libx264" in cmd
    assert "+faststart" in cmd
    assert any("loudnorm=I=-14.0" in part for part in cmd)

    filt = build_ambient_blur_filter(1080, 1920, 612)
    assert "gblur=sigma=" in filt and "overlay=(W-w)/2:(H-h)/2" in filt


def test_qc_gate_passes_and_catches_defects() -> None:
    ok = evaluate_qc_metrics(avg_luma=112.0, avg_saturation=0.298, bitrate_kbps=1800, size_mb=18.5)
    assert ok.passed and ok.issues == ()

    bad = evaluate_qc_metrics(avg_luma=32.0, avg_saturation=0.05, bitrate_kbps=220, size_mb=52.0)
    assert not bad.passed
    assert any(i.startswith("too_dark:") for i in bad.issues)
    assert any(i.startswith("washed_out:") for i in bad.issues)
    assert any(i.startswith("low_bitrate:") for i in bad.issues)
    assert any(i.startswith("oversized:") for i in bad.issues)


def test_proxy_failover_and_heartbeat_state() -> None:
    candidates = [
        ProxyCandidate("primary", "socks5h://dead:1080"),
        ProxyCandidate("fallback", "socks5h://alive:1080"),
        ProxyCandidate("direct", None),
    ]
    picked = select_first_healthy(candidates, lambda url: url == "socks5h://alive:1080")
    assert picked is not None and picked.label == "fallback"

    st = HeartbeatState(max_failures=2)
    st = should_reconnect(st, ok=False, error="WinError 121")
    assert st.consecutive_failures == 1
    st = should_reconnect(st, ok=False, error="timeout")
    assert st.consecutive_failures >= st.max_failures
    st = should_reconnect(st, ok=True)
    assert st.consecutive_failures == 0


def test_cli_qc_exit_codes() -> None:
    assert cli_main(["normalize-url", "https://www.instagram.com/share/EP3-7iLhZ"]) == 0
    assert (
        cli_main(
            [
                "qc-check", "--luma", "112", "--sat", "0.3",
                "--bitrate", "1800", "--size-mb", "12",
            ]
        )
        == 0
    )
    assert (
        cli_main(
            [
                "qc-check", "--luma", "20", "--sat", "0.02",
                "--bitrate", "150", "--size-mb", "60",
            ]
        )
        == 1
    )
