"""
The iFIT Treadmill integration.

Reads live speed, incline, heart rate and distance from iFIT (ProForm,
NordicTrack) treadmill consoles running the TreadLink Console app, which
posts them to a Home Assistant webhook.
https://github.com/bisman-automations/ha-ifit
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.const import Platform
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.storage import Store

from . import websocket
from .const import DOMAIN, LOGGER
from .coordinator import STORAGE_VERSION, IFitCoordinator, meter_store_key
from .data import IFitData
from .panel import async_register_panel
from .services import async_setup_services

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.typing import ConfigType

    from .data import IFitConfigEntry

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


async def async_setup_entry(hass: HomeAssistant, entry: IFitConfigEntry) -> bool:
    """Set up a treadmill from a config entry."""
    coordinator = IFitCoordinator(hass, entry)
    await coordinator.async_start()
    entry.runtime_data = IFitData(coordinator=coordinator)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    return True


async def _async_options_updated(hass: HomeAssistant, entry: IFitConfigEntry) -> None:  # noqa: ARG001 Unused function argument: `hass`
    """Apply new options without reloading."""
    entry.runtime_data.coordinator.async_options_updated()


async def async_unload_entry(hass: HomeAssistant, entry: IFitConfigEntry) -> bool:
    """Unload a config entry."""
    if unloaded := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        await entry.runtime_data.coordinator.async_shutdown()
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: IFitConfigEntry) -> None:
    """Delete the stored workouts and running totals."""
    await Store(
        hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}.sessions"
    ).async_remove()
    await Store(hass, STORAGE_VERSION, meter_store_key(entry.entry_id)).async_remove()


async def async_migrate_entry(hass: HomeAssistant, entry: IFitConfigEntry) -> bool:  # noqa: ARG001 Unused function argument: `hass`
    """
    Refuse entries from before 2.0.

    Those received data over Bluetooth (0.x) or from QZ Companion (1.x),
    which this version no longer supports; nothing in them carries over to a
    TreadLink Console pairing.
    """
    if entry.version >= 3:  # noqa: PLR2004
        return True
    LOGGER.error(
        "%s was set up for %s, which this version no longer supports. "
        "Delete it and pair the treadmill again with the TreadLink Console app "
        "(see the README)",
        entry.title,
        "Bluetooth" if entry.version == 1 else "QZ Companion",
    )
    return False
