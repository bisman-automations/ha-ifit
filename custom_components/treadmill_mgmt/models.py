"""What the TreadLink Console app sends."""

from __future__ import annotations

from dataclasses import dataclass, replace
import math
from typing import Any

# JSON field -> ConsoleState attribute.
FIELDS = {
    "speed_kph": "speed_kph",
    "incline_percent": "incline_percent",
    "heart_rate": "heart_rate_bpm",
    "watts": "watts",
    "cadence_rpm": "cadence_rpm",
    "resistance": "resistance",
}


@dataclass(frozen=True, slots=True)
class ConsoleState:
    """Latest known value of everything the console has reported."""

    speed_kph: float | None = None
    incline_percent: float | None = None
    heart_rate_bpm: float | None = None
    watts: float | None = None
    cadence_rpm: float | None = None
    resistance: float | None = None

    def with_payload(self, payload: dict[str, Any]) -> ConsoleState:
        """A copy updated with the values in ``payload`` (unknown or bad ones ignored)."""
        changes: dict[str, float | None] = {}
        for key, attribute in FIELDS.items():
            if key not in payload:
                continue
            value = payload[key]
            if value is None:
                changes[attribute] = None
            elif (
                isinstance(value, (int, float))
                and not isinstance(value, bool)
                and math.isfinite(value)
            ):
                if key == "speed_kph" and value < 0:
                    continue
                changes[attribute] = float(value)
        return replace(self, **changes)
