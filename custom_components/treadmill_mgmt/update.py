"""Whether a newer TreadLink Console is available for the treadmill."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any

from aiohttp import ClientError, ClientTimeout

from homeassistant.components.update import (
    UpdateDeviceClass,
    UpdateEntity,
    UpdateEntityDescription,
    UpdateEntityFeature,
)
from homeassistant.const import EntityCategory
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import CONSOLE_RELEASES_URL, CONSOLE_REPO_URL, LOGGER
from .entity import TreadmillEntity

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .data import TreadmillConfigEntry

PARALLEL_UPDATES = 1
SCAN_INTERVAL = timedelta(hours=6)

CONSOLE_APP = UpdateEntityDescription(
    key="console_app",
    translation_key="console_app",
    device_class=UpdateDeviceClass.FIRMWARE,
    entity_category=EntityCategory.CONFIG,
)


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001 Unused function argument: `hass`
    entry: TreadmillConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the update entity."""
    async_add_entities(
        [TreadmillConsoleUpdate(entry.runtime_data.coordinator, CONSOLE_APP)]
    )


class TreadmillConsoleUpdate(TreadmillEntity, UpdateEntity):
    """
    The TreadLink Console version on the treadmill against its latest release.

    The console reports its version with its readings; the latest release
    is checked on GitHub every few hours. Updating means installing the new
    APK over ADB (see the app's README), so there is no Install button.
    """

    _attr_should_poll = True
    _attr_supported_features = UpdateEntityFeature.RELEASE_NOTES
    _attr_title = "TreadLink Console"

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Nothing known about releases yet."""
        super().__init__(*args, **kwargs)
        self._latest: str | None = None
        self._notes: str | None = None
        self._release_url: str | None = None

    @property
    def available(self) -> bool:
        """Available while the treadmill is off, once its version is known."""
        return self.coordinator.meter.app_version is not None

    @property
    def installed_version(self) -> str | None:
        """The version the console last reported."""
        return self.coordinator.meter.app_version

    @property
    def latest_version(self) -> str | None:
        """The latest release, or the installed one until it is known."""
        return self._latest or self.installed_version

    @property
    def release_url(self) -> str:
        """The latest release's page."""
        return self._release_url or f"{CONSOLE_REPO_URL}/releases/latest"

    async def async_release_notes(self) -> str | None:
        """The latest release's notes."""
        return self._notes

    async def async_added_to_hass(self) -> None:
        """Check for a release straight away rather than in six hours."""
        await super().async_added_to_hass()
        self.async_schedule_update_ha_state(force_refresh=True)

    async def async_update(self) -> None:
        """Ask GitHub for the latest TreadLink Console release."""
        session = async_get_clientsession(self.hass)
        try:
            async with session.get(
                CONSOLE_RELEASES_URL,
                headers={"Accept": "application/vnd.github+json"},
                timeout=ClientTimeout(total=20),
            ) as response:
                if response.status != 200:  # noqa: PLR2004
                    LOGGER.debug("GitHub answered %s for releases", response.status)
                    return
                release = await response.json()
        except (ClientError, TimeoutError, ValueError) as err:
            LOGGER.debug("Couldn't check for a TreadLink Console release: %s", err)
            return
        if not isinstance(release, dict):
            return
        tag = release.get("tag_name")
        if isinstance(tag, str) and tag:
            self._latest = tag.removeprefix("v")
        body = release.get("body")
        self._notes = body if isinstance(body, str) else None
        url = release.get("html_url")
        self._release_url = url if isinstance(url, str) else None
