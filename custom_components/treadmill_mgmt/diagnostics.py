"""Diagnostics for the Treadmill Mgmt integration."""

from __future__ import annotations

from dataclasses import asdict
from typing import TYPE_CHECKING, Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_WEBHOOK_ID

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .data import TreadmillConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,  # noqa: ARG001 Unused function argument: `hass`
    entry: TreadmillConfigEntry,
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    coordinator = entry.runtime_data.coordinator
    return {
        "entry": async_redact_data(dict(entry.data), {CONF_WEBHOOK_ID}),
        "receiving": coordinator.receiving,
        "state": asdict(coordinator.state),
        "session_distance_km": coordinator.distance_km,
        "stored_workouts": len(coordinator.sessions),
        "meter": coordinator.meter.as_dict(),
        "options": dict(entry.options),
    }
