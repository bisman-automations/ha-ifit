"""Diagnostics for the iFIT Treadmill integration."""

from __future__ import annotations

from dataclasses import asdict
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .data import IFitConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,  # noqa: ARG001 Unused function argument: `hass`
    entry: IFitConfigEntry,
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    coordinator = entry.runtime_data.coordinator
    return {
        "receiving": coordinator.receiving,
        "state": asdict(coordinator.state),
        "session_distance_km": coordinator.distance_km,
        "stored_workouts": len(coordinator.sessions),
    }
