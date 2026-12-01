"""Turn the treadmill's telemetry into workout sessions."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any
import uuid

if TYPE_CHECKING:
    from datetime import datetime

# A workout ends once the belt has been stopped this long.
IDLE_TIMEOUT = 120
# Seconds between stored samples.
SAMPLE_INTERVAL = 10
# Shorter or smaller sessions are not workouts (someone testing the belt).
MIN_DURATION = 60
MIN_DISTANCE_KM = 0.05


@dataclass
class WorkoutSession:
    """A finished treadmill workout."""

    id: str
    start: datetime
    end: datetime
    distance_km: float
    max_speed_kph: float
    elevation_gain_m: float
    # [seconds since start, speed km/h, incline % or None, distance km]
    samples: list[list[float | None]] = field(default_factory=list)

    @property
    def duration_s(self) -> float:
        """Length of the workout in seconds."""
        return (self.end - self.start).total_seconds()

    def summary(self) -> dict[str, Any]:
        """JSON-safe summary, without samples."""
        duration = self.duration_s
        return {
            "id": self.id,
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "duration_s": round(duration),
            "distance_km": round(self.distance_km, 3),
            "avg_speed_kph": round(self.distance_km / duration * 3600, 2)
            if duration
            else 0.0,
            "max_speed_kph": round(self.max_speed_kph, 2),
            "elevation_gain_m": round(self.elevation_gain_m, 1),
        }

    def as_dict(self) -> dict[str, Any]:
        """JSON-safe summary with samples, for storage and the app."""
        return {**self.summary(), "samples": self.samples}


class SessionTracker:
    """Start a session when the belt moves; end it when it stops for good."""

    def __init__(self) -> None:
        """Start idle."""
        self._session: WorkoutSession | None = None
        self._start_distance = 0.0
        self._last_moving: datetime | None = None
        self._last_sample: datetime | None = None
        self._last_distance = 0.0

    @property
    def active(self) -> bool:
        """Whether a workout is in progress."""
        return self._session is not None

    def current(self) -> dict[str, Any] | None:
        """The workout in progress: start, distance and duration so far."""
        if self._session is None:
            return None
        return {
            "start": self._session.start.isoformat(),
            "distance_km": round(self._session.distance_km, 3),
            "duration_s": round(self._session.duration_s),
        }

    def update(
        self,
        now: datetime,
        speed_kph: float,
        incline_percent: float | None,
        distance_km: float,
    ) -> WorkoutSession | None:
        """Feed one telemetry reading; returns a session when one finishes."""
        if self._session is None:
            if speed_kph <= 0:
                return None
            self._session = WorkoutSession(
                id=uuid.uuid4().hex,
                start=now,
                end=now,
                distance_km=0.0,
                max_speed_kph=0.0,
                elevation_gain_m=0.0,
            )
            self._start_distance = distance_km
            self._last_distance = distance_km
            self._last_sample = None

        session = self._session
        if speed_kph > 0:
            self._last_moving = now
        elif (
            self._last_moving
            and (now - self._last_moving).total_seconds() >= IDLE_TIMEOUT
        ):
            return self.finish(self._last_moving)

        step_km = max(distance_km - self._last_distance, 0.0)
        if incline_percent and incline_percent > 0:
            session.elevation_gain_m += step_km * 1000 * incline_percent / 100
        self._last_distance = distance_km
        session.distance_km = max(distance_km - self._start_distance, 0.0)
        session.max_speed_kph = max(session.max_speed_kph, speed_kph)
        session.end = now

        if (
            self._last_sample is None
            or (now - self._last_sample).total_seconds() >= SAMPLE_INTERVAL
        ):
            self._last_sample = now
            session.samples.append(
                [
                    round((now - session.start).total_seconds(), 1),
                    round(speed_kph, 2),
                    None if incline_percent is None else round(incline_percent, 1),
                    round(session.distance_km, 4),
                ]
            )
        return None

    def finish(self, end: datetime | None = None) -> WorkoutSession | None:
        """End the current session (belt idle or connection lost)."""
        session, self._session = self._session, None
        self._last_moving = None
        if session is None:
            return None
        if end is not None:
            session.end = end
            session.samples = [s for s in session.samples if s[0] <= session.duration_s]
        if session.duration_s < MIN_DURATION or session.distance_km < MIN_DISTANCE_KM:
            return None
        return session
