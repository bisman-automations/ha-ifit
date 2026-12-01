"""Running totals for one treadmill, kept across restarts."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import TYPE_CHECKING, Any

from homeassistant.util import dt as dt_util

if TYPE_CHECKING:
    from datetime import datetime


@dataclass
class Meter:
    """
    Odometer, belt time and the last lubrication, plus the console's last contact.

    ``lube_odometer_km`` and ``lube_belt_s`` are the odometer and belt time
    when the belt was last marked lubricated; the distance and time since
    are worked out from them.
    """

    odometer_km: float = 0.0
    belt_s: float = 0.0
    lube_odometer_km: float = 0.0
    lube_belt_s: float = 0.0
    lubricated_at: str | None = None
    last_seen: str | None = None
    app_version: str | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> Meter:
        """Read stored totals, ignoring anything unexpected."""
        meter = cls()
        if not isinstance(data, dict):
            return meter
        for name in ("odometer_km", "belt_s", "lube_odometer_km", "lube_belt_s"):
            value = data.get(name)
            if isinstance(value, int | float) and not isinstance(value, bool):
                setattr(meter, name, max(0.0, float(value)))
        for name in ("lubricated_at", "last_seen", "app_version"):
            value = data.get(name)
            if isinstance(value, str):
                setattr(meter, name, value)
        return meter

    def as_dict(self) -> dict[str, Any]:
        """The totals as stored."""
        return asdict(self)

    @property
    def km_since_lube(self) -> float:
        """Distance since the belt was last lubricated."""
        return max(0.0, self.odometer_km - self.lube_odometer_km)

    @property
    def hours_since_lube(self) -> float:
        """Belt hours since the belt was last lubricated."""
        return max(0.0, self.belt_s - self.lube_belt_s) / 3600

    @property
    def last_seen_at(self) -> datetime | None:
        """When the console last sent anything."""
        return dt_util.parse_datetime(self.last_seen) if self.last_seen else None

    @property
    def lubricated_at_dt(self) -> datetime | None:
        """When the belt was last marked lubricated."""
        return (
            dt_util.parse_datetime(self.lubricated_at) if self.lubricated_at else None
        )

    def mark_lubricated(self, now: datetime) -> None:
        """Start counting towards the next lubrication from here."""
        self.lube_odometer_km = self.odometer_km
        self.lube_belt_s = self.belt_s
        self.lubricated_at = now.isoformat()

    def lubrication_due(self, every_km: float, every_hours: float) -> bool:
        """Whether either interval has been reached (0 turns that one off)."""
        return (every_km > 0 and self.km_since_lube >= every_km) or (
            every_hours > 0 and self.hours_since_lube >= every_hours
        )
