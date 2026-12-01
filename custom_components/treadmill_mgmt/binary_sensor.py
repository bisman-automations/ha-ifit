"""Belt, receiving and lubrication-due binary sensors."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory

from .entity import TreadmillEntity

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .data import TreadmillConfigEntry

PARALLEL_UPDATES = 0

RUNNING = BinarySensorEntityDescription(
    key="running",
    translation_key="running",
    device_class=BinarySensorDeviceClass.RUNNING,
)
LUBRICATION_DUE = BinarySensorEntityDescription(
    key="lubrication_due",
    translation_key="lubrication_due",
    device_class=BinarySensorDeviceClass.PROBLEM,
)
RECEIVING = BinarySensorEntityDescription(
    key="connected",
    device_class=BinarySensorDeviceClass.CONNECTIVITY,
    entity_category=EntityCategory.DIAGNOSTIC,
)


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001 Unused function argument: `hass`
    entry: TreadmillConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the binary sensors."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        [
            TreadmillRunningSensor(coordinator, RUNNING),
            TreadmillReceivingSensor(coordinator, RECEIVING),
            TreadmillLubricationDueSensor(coordinator, LUBRICATION_DUE),
        ]
    )


class TreadmillRunningSensor(TreadmillEntity, BinarySensorEntity):
    """On while the belt is moving."""

    @property
    def is_on(self) -> bool | None:
        """Return whether the belt is moving."""
        speed = self.coordinator.state.speed_kph
        return None if speed is None else speed > 0


class TreadmillReceivingSensor(TreadmillEntity, BinarySensorEntity):
    """
    On while the console is broadcasting.

    Always available, so it doubles as a "treadmill is switched on" signal.
    """

    @property
    def available(self) -> bool:
        """Stay available while the treadmill is off."""
        return True

    @property
    def is_on(self) -> bool:
        """Return whether data is arriving."""
        return self.coordinator.receiving


class TreadmillLubricationDueSensor(TreadmillEntity, BinarySensorEntity):
    """On once the belt has run its lubrication interval (see the options)."""

    @property
    def available(self) -> bool:
        """Stay available while the treadmill is off."""
        return True

    @property
    def is_on(self) -> bool:
        """Return whether the belt is due for lubrication."""
        return self.coordinator.lubrication_due
