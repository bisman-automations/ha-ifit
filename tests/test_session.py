"""Workout session detection."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from custom_components.treadmill_mgmt.session import IDLE_TIMEOUT, SessionTracker

T0 = datetime(2026, 11, 30, 6, 0, tzinfo=UTC)


def run(
    tracker: SessionTracker,
    seconds: int,
    speed: float,
    incline: float,
    start_s: int = 0,
    start_km: float = 0.0,
):
    """Feed one reading per second; return the last result and distance."""
    result, km = None, start_km
    for s in range(start_s, start_s + seconds):
        km += speed / 3600
        result = tracker.update(T0 + timedelta(seconds=s), speed, incline, km) or result
    return result, km


def test_workout_ends_after_idle_timeout() -> None:
    tracker = SessionTracker()
    assert tracker.update(T0, 0, 0, 0) is None
    assert not tracker.active

    _, km = run(tracker, 600, 9.0, 2.0)  # 10 minutes at 9 km/h, 2 % incline
    assert tracker.active
    done, _ = run(tracker, IDLE_TIMEOUT + 5, 0.0, 2.0, start_s=600, start_km=km)

    assert done is not None
    assert not tracker.active
    summary = done.summary()
    assert summary["duration_s"] == 599
    assert abs(summary["distance_km"] - 1.5) < 0.01
    assert abs(summary["avg_speed_kph"] - 9.0) < 0.1
    assert summary["max_speed_kph"] == 9.0
    assert abs(summary["elevation_gain_m"] - 30) < 0.5  # 1.5 km at 2 %
    assert done.samples[0][0] == 0
    assert all(s[0] <= done.duration_s for s in done.samples)
    assert 55 <= len(done.samples) <= 62  # one every 10 s


def test_pause_shorter_than_timeout_keeps_one_workout() -> None:
    tracker = SessionTracker()
    _, km = run(tracker, 300, 8.0, 0.0)
    _, km = run(tracker, 60, 0.0, 0.0, start_s=300, start_km=km)
    assert tracker.active
    _, km = run(tracker, 300, 8.0, 0.0, start_s=360, start_km=km)
    done = tracker.finish()
    assert done is not None
    assert abs(done.distance_km - 1.333) < 0.01


def test_short_session_is_discarded() -> None:
    tracker = SessionTracker()
    run(tracker, 20, 5.0, 0.0)
    assert tracker.finish() is None


def test_finish_without_session() -> None:
    assert SessionTracker().finish() is None
