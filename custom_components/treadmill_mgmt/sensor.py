"""Speed, incline, heart rate, distance and maintenance sensors."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, UnitOfLength, UnitOfSpeed, UnitOfTime
from homeassistant.util import dt as dt_util

from .entity import TreadmillEntity
from .stats import local_start

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .coordinator import TreadmillCoordinator
    from .data import TreadmillConfigEntry

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class TreadmillSensorEntityDescription(SensorEntityDescription):
    """Describes a treadmill sensor."""

    value_fn: Callable[[TreadmillCoordinator], Any]
    # Totals kept across restarts stay available while the treadmill is off.
    always_available: bool = False
    # For daily and weekly totals: the start of the current period.
    period: str | None = None


SENSORS: tuple[TreadmillSensorEntityDescription, ...] = (
    TreadmillSensorEntityDescription(
        key="speed",
        translation_key="speed",
        device_class=SensorDeviceClass.SPEED,
        native_unit_of_measurement=UnitOfSpeed.KILOMETERS_PER_HOUR,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda c: c.state.speed_kph,
    ),
    TreadmillSensorEntityDescription(
        key="incline",
        translation_key="incline",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda c: c.state.incline_percent,
    ),
    TreadmillSensorEntityDescription(
        key="heart_rate",
        translation_key="heart_rate",
        native_unit_of_measurement="bpm",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda c: c.state.heart_rate_bpm,
    ),
    TreadmillSensorEntityDescription(
        key="session_distance",
        translation_key="session_distance",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.KILOMETERS,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=2,
        value_fn=lambda c: c.distance_km,
    ),
    TreadmillSensorEntityDescription(
        key="distance_today",
        translation_key="distance_today",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.KILOMETERS,
        state_class=SensorStateClass.TOTAL,
        suggested_display_precision=2,
        value_fn=lambda c: c.distance_today_km,
        always_available=True,
        period="day",
    ),
    TreadmillSensorEntityDescription(
        key="distance_this_week",
        translation_key="distance_this_week",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.KILOMETERS,
        state_class=SensorStateClass.TOTAL,
        suggested_display_precision=2,
        value_fn=lambda c: c.distance_this_week_km,
        always_available=True,
        period="week",
    ),
    TreadmillSensorEntityDescription(
        key="odometer",
        translation_key="odometer",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.KILOMETERS,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=1,
        value_fn=lambda c: round(c.meter.odometer_km, 3),
        always_available=True,
    ),
    TreadmillSensorEntityDescription(
        key="belt_hours",
        translation_key="belt_hours",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.HOURS,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=1,
        value_fn=lambda c: round(c.meter.belt_s / 3600, 3),
        always_available=True,
    ),
    TreadmillSensorEntityDescription(
        key="distance_since_lubrication",
        translation_key="distance_since_lubrication",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.KILOMETERS,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=1,
        value_fn=lambda c: round(c.meter.km_since_lube, 3),
        always_available=True,
    ),
    TreadmillSensorEntityDescription(
        key="belt_hours_since_lubrication",
        translation_key="belt_hours_since_lubrication",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.HOURS,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=1,
        value_fn=lambda c: round(c.meter.hours_since_lube, 3),
        always_available=True,
    ),
    TreadmillSensorEntityDescription(
        key="last_lubricated",
        translation_key="last_lubricated",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda c: c.meter.lubricated_at_dt,
        always_available=True,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001 Unused function argument: `hass`
    entry: TreadmillConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        TreadmillSensor(coordinator, description) for description in SENSORS
    )


class TreadmillSensor(TreadmillEntity, SensorEntity):
    """A treadmill telemetry sensor."""

    entity_description: TreadmillSensorEntityDescription

    @property
    def available(self) -> bool:
        """Totals stay available; live readings only while receiving."""
        return self.entity_description.always_available or super().available

    @property
    def native_value(self) -> Any:
        """Return the current value."""
        return self.entity_description.value_fn(self.coordinator)

    @property
    def last_reset(self) -> datetime | None:
        """Start of the current day or week, for the period totals."""
        if (period := self.entity_description.period) is None:
            return None
        return local_start(dt_util.now(), period)
