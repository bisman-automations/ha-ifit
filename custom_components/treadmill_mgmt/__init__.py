"""
The Treadmill Mgmt integration.

Reads live speed, incline, heart rate and distance from touchscreen
treadmill consoles running the TreadLink Console app, which posts them to a
Home Assistant webhook.
https://github.com/bisman-automations/ha-treadmill-mgmt
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.const import Platform
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.storage import Store

from . import websocket
from .const import DOMAIN
from .coordinator import STORAGE_VERSION, TreadmillCoordinator, meter_store_key
from .data import TreadmillData
from .panel import async_register_panel
from .services import async_setup_services

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.typing import ConfigType

    from .data import TreadmillConfigEntry

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.SENSOR,
    Platform.UPDATE,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:  # noqa: ARG001 Unused function argument: `config`
    """Register the integration's actions, websocket commands and panel."""
    async_setup_services(hass)
    websocket.async_register(hass)
    await async_register_panel(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: TreadmillConfigEntry) -> bool:
    """Set up a treadmill from a config entry."""
    coordinator = TreadmillCoordinator(hass, entry)
    await coordinator.async_start()
    entry.runtime_data = TreadmillData(coordinator=coordinator)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    return True


async def _async_options_updated(
    hass: HomeAssistant, entry: TreadmillConfigEntry
) -> None:  # noqa: ARG001 Unused function argument: `hass`
    """Apply new options without reloading."""
    entry.runtime_data.coordinator.async_options_updated()


async def async_unload_entry(hass: HomeAssistant, entry: TreadmillConfigEntry) -> bool:
    """Unload a config entry."""
    if unloaded := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        await entry.runtime_data.coordinator.async_shutdown()
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: TreadmillConfigEntry) -> None:
    """Delete the stored workouts and running totals."""
    await Store(
        hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}.sessions"
    ).async_remove()
    await Store(hass, STORAGE_VERSION, meter_store_key(entry.entry_id)).async_remove()
