"""Button to record that the belt was lubricated."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.const import EntityCategory

from .entity import TreadmillEntity

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .data import TreadmillConfigEntry

PARALLEL_UPDATES = 0

LUBRICATED = ButtonEntityDescription(
    key="lubricated",
    translation_key="lubricated",
    entity_category=EntityCategory.CONFIG,
)


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001 Unused function argument: `hass`
    entry: TreadmillConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the button."""
    async_add_entities(
        [TreadmillLubricatedButton(entry.runtime_data.coordinator, LUBRICATED)]
    )


class TreadmillLubricatedButton(TreadmillEntity, ButtonEntity):
    """
    Start counting towards the next belt lubrication.

    Only records the date in Home Assistant; nothing is sent to the treadmill.
    """

    @property
    def available(self) -> bool:
        """Usable while the treadmill is off."""
        return True

    async def async_press(self) -> None:
        """Record the lubrication."""
        self.coordinator.async_mark_lubricated()
