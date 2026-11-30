"""Switch that lets the iOS app take over the treadmill connection."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import EntityCategory

from .entity import IFitEntity

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .data import IFitConfigEntry

PARALLEL_UPDATES = 1

HOLD_CONNECTION = SwitchEntityDescription(
    key="hold_connection",
    translation_key="hold_connection",
    entity_category=EntityCategory.CONFIG,
)


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001 Unused function argument: `hass`
    entry: IFitConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the switch."""
    async_add_entities(
        [IFitHoldConnectionSwitch(entry.runtime_data.coordinator, HOLD_CONNECTION)]
    )


class IFitHoldConnectionSwitch(IFitEntity, SwitchEntity):
    """
    On: Home Assistant connects whenever the treadmill is on.

    Off: Home Assistant leaves the treadmill alone, so another app (the Treadmill Healthlink
    app, the iFIT app) can connect to it.
    """

    @property
    def available(self) -> bool:
        """Always available: it is a setting, not a reading."""
        return True

    @property
    def is_on(self) -> bool:
        """Whether Home Assistant holds the connection."""
        return self.coordinator.hold_connection

    async def async_turn_on(self, **kwargs: Any) -> None:  # noqa: ARG002
        """Hold the connection."""
        await self.coordinator.async_set_hold_connection(True)  # noqa: FBT003

    async def async_turn_off(self, **kwargs: Any) -> None:  # noqa: ARG002
        """Release the connection."""
        await self.coordinator.async_set_hold_connection(False)  # noqa: FBT003
