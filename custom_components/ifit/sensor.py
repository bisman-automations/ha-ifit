"""Speed, incline and distance sensors."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, UnitOfLength, UnitOfSpeed

from .entity import IFitEntity

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .coordinator import IFitCoordinator
    from .data import IFitConfigEntry

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class IFitSensorEntityDescription(SensorEntityDescription):
    """Describes an iFIT sensor."""

    value_fn: Callable[[IFitCoordinator], float | None]


def _speed(coordinator: IFitCoordinator) -> float | None:
    return coordinator.state.speed_kph if coordinator.state else None


def _incline(coordinator: IFitCoordinator) -> float | None:
    return coordinator.state.incline_percent if coordinator.state else None


SENSORS: tuple[IFitSensorEntityDescription, ...] = (
    IFitSensorEntityDescription(
        key="speed",
        translation_key="speed",
        device_class=SensorDeviceClass.SPEED,
        native_unit_of_measurement=UnitOfSpeed.KILOMETERS_PER_HOUR,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=_speed,
    ),
    IFitSensorEntityDescription(
        key="incline",
        translation_key="incline",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=_incline,
    ),
    IFitSensorEntityDescription(
        key="session_distance",
        translation_key="session_distance",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.KILOMETERS,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=2,
        value_fn=lambda coordinator: coordinator.distance_km,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001 Unused function argument: `hass`
    entry: IFitConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(IFitSensor(coordinator, description) for description in SENSORS)


class IFitSensor(IFitEntity, SensorEntity):
    """A treadmill telemetry sensor."""

    entity_description: IFitSensorEntityDescription

    @property
    def native_value(self) -> float | None:
        """Return the current value."""
        return self.entity_description.value_fn(self.coordinator)
