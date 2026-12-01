"""Base entity for the iFIT Treadmill integration."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity, EntityDescription

from .const import DOMAIN

if TYPE_CHECKING:
    from .coordinator import IFitCoordinator


class IFitEntity(Entity):
    """An entity fed by the console's readings."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(
        self, coordinator: IFitCoordinator, description: EntityDescription
    ) -> None:
        """Attach the entity to the treadmill's device."""
        self.coordinator = coordinator
        self.entity_description = description
        # Entities are keyed on the config entry, which outlives re-pairing.
        entry_id = coordinator.entry.entry_id
        self._attr_unique_id = f"{entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry_id)},
            manufacturer="iFIT",
            model="Treadmill (TreadLink Console)",
            name=coordinator.entry.title,
        )

    @property
    def available(self) -> bool:
        """Available while the console is broadcasting."""
        return self.coordinator.receiving

    async def async_added_to_hass(self) -> None:
        """Subscribe to updates."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self.coordinator.async_add_listener(self.async_write_ha_state)
        )
