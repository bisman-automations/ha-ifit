"""Belt running and connection binary sensors."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory

from .entity import IFitEntity

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .data import IFitConfigEntry

PARALLEL_UPDATES = 0

RUNNING = BinarySensorEntityDescription(
    key="running",
    translation_key="running",
    device_class=BinarySensorDeviceClass.RUNNING,
)
CONNECTED = BinarySensorEntityDescription(
    key="connected",
    device_class=BinarySensorDeviceClass.CONNECTIVITY,
    entity_category=EntityCategory.DIAGNOSTIC,
)


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001 Unused function argument: `hass`
    entry: IFitConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the binary sensors."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        [
            IFitRunningSensor(coordinator, RUNNING),
            IFitConnectedSensor(coordinator, CONNECTED),
        ]
    )


class IFitRunningSensor(IFitEntity, BinarySensorEntity):
    """On while the belt is moving."""

    @property
    def is_on(self) -> bool | None:
        """Return whether the belt is moving."""
        state = self.coordinator.state
        return None if state is None else state.speed_kph > 0


class IFitConnectedSensor(IFitEntity, BinarySensorEntity):
    """
    On while Home Assistant holds a connection to the treadmill.

    Always available, so it doubles as a "treadmill is switched on" signal.
    """

    @property
    def available(self) -> bool:
        """Stay available while the treadmill is off."""
        return True

    @property
    def is_on(self) -> bool:
        """Return whether Home Assistant is connected."""
        return self.coordinator.connected
