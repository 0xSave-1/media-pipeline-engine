"""Ordered proxy failover and silent-hang heartbeat helpers for long-running workers."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class ProxyCandidate:
    """Named outbound route candidate (proxy URL or None for direct)."""

    label: str
    url: str | None


@dataclass(frozen=True)
class HeartbeatState:
    """Tracks consecutive heartbeat failures for reconnect decisions."""

    consecutive_failures: int = 0
    max_failures: int = 2
    last_error: str | None = None


def select_first_healthy(
    candidates: Iterable[ProxyCandidate],
    health_check: Callable[[str | None], bool],
) -> ProxyCandidate | None:
    """Return the first candidate whose health check succeeds."""
    for candidate in candidates:
        try:
            if health_check(candidate.url):
                return candidate
        except Exception:
            continue
    return None


def should_reconnect(state: HeartbeatState, ok: bool, error: str | None = None) -> HeartbeatState:
    """Update heartbeat state and reflect whether failure threshold was reached."""
    if ok:
        return HeartbeatState(consecutive_failures=0, max_failures=state.max_failures)
    return HeartbeatState(
        consecutive_failures=state.consecutive_failures + 1,
        max_failures=state.max_failures,
        last_error=error or "heartbeat_timeout",
    )
