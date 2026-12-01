"""Small helpers shared by the action and the panel's websocket commands."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import Platform
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .data import TreadmillConfigEntry


def loaded_entries(hass: HomeAssistant) -> list[TreadmillConfigEntry]:
    """Config entries that are set up (have a coordinator)."""
    return [
        entry
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED
    ]


def entity_ids(
    hass: HomeAssistant, entry: TreadmillConfigEntry
) -> dict[str, str | None]:
    """The treadmill's entity IDs, by role."""
    registry = er.async_get(hass)

    def lookup(platform: Platform, key: str) -> str | None:
        return registry.async_get_entity_id(platform, DOMAIN, f"{entry.entry_id}_{key}")

    return {
        "speed": lookup(Platform.SENSOR, "speed"),
        "incline": lookup(Platform.SENSOR, "incline"),
        "heart_rate": lookup(Platform.SENSOR, "heart_rate"),
        "distance": lookup(Platform.SENSOR, "session_distance"),
        "receiving": lookup(Platform.BINARY_SENSOR, "connected"),
    }
