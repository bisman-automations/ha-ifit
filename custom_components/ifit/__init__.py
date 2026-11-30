"""
The iFIT Treadmill integration.

Reads live speed, incline, heart rate and distance from iFIT (ProForm,
NordicTrack) treadmill consoles over Wi-Fi, via QZ Companion's broadcasts.
https://github.com/bisman-automations/ha-ifit
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.const import Platform
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.storage import Store

from . import websocket
from .const import DOMAIN, LOGGER
from .coordinator import STORAGE_VERSION, IFitCoordinator
from .data import IFitData
from .panel import async_register_panel
from .services import async_setup_services

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.typing import ConfigType

    from .data import IFitConfigEntry

PLATFORMS: list[Platform] = [Platform.BINARY_SENSOR, Platform.SENSOR]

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
    try:
        await coordinator.async_start()
    except OSError as err:
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="cannot_listen",
            translation_placeholders={"error": str(err)},
        ) from err
    entry.runtime_data = IFitData(coordinator=coordinator)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: IFitConfigEntry) -> bool:
    """Unload a config entry."""
    if unloaded := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        await entry.runtime_data.coordinator.async_shutdown()
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: IFitConfigEntry) -> None:
    """Delete the stored workouts."""
    await Store(
        hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}.sessions"
    ).async_remove()


async def async_migrate_entry(hass: HomeAssistant, entry: IFitConfigEntry) -> bool:  # noqa: ARG001 Unused function argument: `hass`
    """
    Refuse entries from 0.1.x.

    Those connected over Bluetooth, which 0.2.0 no longer supports, and they
    hold nothing (no IP address) that a Wi-Fi entry could reuse.
    """
    if entry.version > 1:
        return True
    LOGGER.error(
        "%s was set up for Bluetooth, which this version no longer supports. "
        "Delete it and add the treadmill again (see the README)",
        entry.title,
    )
    return False
