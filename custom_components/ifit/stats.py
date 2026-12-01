"""Totals and daily distance from recorded workouts, for the panel."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from homeassistant.util import dt as dt_util


def _local(value: str) -> datetime:
    parsed = dt_util.parse_datetime(value)
    assert parsed is not None
    return dt_util.as_local(parsed)


def totals(sessions: list[dict[str, Any]], since: datetime | None) -> dict[str, float]:
    """Workouts, distance, time and climb for sessions that started at or after ``since``."""
    chosen = [s for s in sessions if since is None or _local(s["start"]) >= since]
    return {
        "workouts": len(chosen),
        "distance_km": round(sum(s["distance_km"] for s in chosen), 3),
        "duration_s": sum(s["duration_s"] for s in chosen),
        "elevation_gain_m": round(sum(s["elevation_gain_m"] for s in chosen), 1),
    }


def local_start(now: datetime, period: str) -> datetime:
    """Local midnight today (``day``) or on Monday (``week``)."""
    day = dt_util.as_local(now).date()
    if period == "week":
        day -= timedelta(days=day.weekday())
    return dt_util.start_of_local_day(day)


def period_starts(now: datetime) -> dict[str, datetime | None]:
    """Local start of this week (Monday), month and year; None for all time."""
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return {
        "week": today - timedelta(days=today.weekday()),
        "month": today.replace(day=1),
        "year": today.replace(month=1, day=1),
        "all": None,
    }


def daily_distance(
    sessions: list[dict[str, Any]], today: date, days: int = 28
) -> list[dict[str, Any]]:
    """Distance per local day for the last ``days`` days, oldest first."""
    by_day: dict[date, float] = {}
    for session in sessions:
        day = _local(session["start"]).date()
        by_day[day] = by_day.get(day, 0.0) + session["distance_km"]
    return [
        {
            "date": (day := today - timedelta(days=offset)).isoformat(),
            "distance_km": round(by_day.get(day, 0.0), 3),
        }
        for offset in range(days - 1, -1, -1)
    ]
