"""Base entity for the iFIT Treadmill integration."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.entity import Entity, EntityDescription

from .const import DOMAIN

if TYPE_CHECKING:
    from .coordinator import IFitCoordinator


class IFitEntity(Entity):
    """An entity fed by the treadmill's push updates."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(
        self, coordinator: IFitCoordinator, description: EntityDescription
    ) -> None:
        """Attach the entity to the treadmill's device."""
        self.coordinator = coordinator
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.address}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.address)},
            connections={(CONNECTION_BLUETOOTH, coordinator.address)},
            manufacturer="iFIT",
            model=coordinator.profile.name,
            name=coordinator.entry.title,
        )

    @property
    def available(self) -> bool:
        """Available while connected to the treadmill."""
        return self.coordinator.connected

    async def async_added_to_hass(self) -> None:
        """Subscribe to treadmill updates."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self.coordinator.async_add_listener(self.async_write_ha_state)
        )
