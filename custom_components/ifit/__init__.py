"""
The iFIT Treadmill integration.

Reads live speed, incline and distance from iFIT (ProForm, NordicTrack)
treadmills over Bluetooth. https://github.com/bisman-automations/ha-ifit
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components import bluetooth
from homeassistant.const import Platform

from .coordinator import IFitCoordinator
from .data import IFitData

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .data import IFitConfigEntry

PLATFORMS: list[Platform] = [Platform.BINARY_SENSOR, Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: IFitConfigEntry) -> bool:
    """Set up a treadmill from a config entry."""
    coordinator = IFitCoordinator(hass, entry)
    entry.runtime_data = IFitData(coordinator=coordinator)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(coordinator.async_start())
    return True


async def async_unload_entry(hass: HomeAssistant, entry: IFitConfigEntry) -> bool:
    """Unload a config entry."""
    if unloaded := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        await entry.runtime_data.coordinator.async_shutdown()
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: IFitConfigEntry) -> None:
    """Let the treadmill be discovered again after its entry is removed."""
    if entry.unique_id:
        bluetooth.async_rediscover_address(hass, entry.unique_id)
