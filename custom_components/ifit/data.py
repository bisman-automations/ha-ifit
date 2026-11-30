"""Runtime data for the iFIT Treadmill integration."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

    from .coordinator import IFitCoordinator


type IFitConfigEntry = ConfigEntry[IFitData]


@dataclass
class IFitData:
    """Objects kept for the lifetime of a config entry."""

    coordinator: IFitCoordinator
