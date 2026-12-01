"""Runtime data for the Treadmill Mgmt integration."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

    from .coordinator import TreadmillCoordinator


type TreadmillConfigEntry = ConfigEntry[TreadmillData]


@dataclass
class TreadmillData:
    """Objects kept for the lifetime of a config entry."""

    coordinator: TreadmillCoordinator
