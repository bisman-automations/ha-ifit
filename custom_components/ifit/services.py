"""Actions for the iFIT Treadmill integration."""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.helpers import config_validation as cv, entity_registry as er
from homeassistant.util import dt as dt_util

from .const import DOMAIN

if TYPE_CHECKING:
    from .data import IFitConfigEntry


class IFitService(StrEnum):
    """Actions this integration registers."""

    GET_SESSIONS = "get_sessions"


class IFitServiceArgument(StrEnum):
    """Fields of the actions."""

    SINCE = "since"
    INCLUDE_SAMPLES = "include_samples"


GET_SESSIONS_SCHEMA = vol.Schema(
    {
        vol.Optional(IFitServiceArgument.SINCE.value): cv.datetime,
        vol.Optional(
            IFitServiceArgument.INCLUDE_SAMPLES.value, default=True
        ): cv.boolean,
    }
)


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the actions."""

    async def get_sessions(call: ServiceCall) -> ServiceResponse:
        since = call.data.get(IFitServiceArgument.SINCE)
        if since is not None:
            since = dt_util.as_utc(since)
        include_samples: bool = call.data[IFitServiceArgument.INCLUDE_SAMPLES]
        registry = er.async_get(hass)
        entries: list[IFitConfigEntry] = hass.config_entries.async_entries(DOMAIN)
        treadmills: list[dict[str, Any]] = []
        for entry in entries:
            if entry.state is not ConfigEntryState.LOADED:
                continue
            coordinator = entry.runtime_data.coordinator
            sessions = [
                s if include_samples else {k: v for k, v in s.items() if k != "samples"}
                for s in coordinator.sessions
                if since is None or dt_util.parse_datetime(s["end"]) > since  # type: ignore[operator]
            ]
            entry_id = entry.entry_id

            def entity_id(
                platform: Platform, key: str, entry_id: str = entry_id
            ) -> str | None:
                return registry.async_get_entity_id(
                    platform, DOMAIN, f"{entry_id}_{key}"
                )

            treadmills.append(
                {
                    "entry_id": entry_id,
                    "name": entry.title,
                    "receiving": coordinator.receiving,
                    # For live workouts in the app, which follows these entities.
                    "entities": {
                        "speed": entity_id(Platform.SENSOR, "speed"),
                        "incline": entity_id(Platform.SENSOR, "incline"),
                        "heart_rate": entity_id(Platform.SENSOR, "heart_rate"),
                        "distance": entity_id(Platform.SENSOR, "session_distance"),
                        "receiving": entity_id(Platform.BINARY_SENSOR, "connected"),
                    },
                    "sessions": sessions,
                }
            )
        return {"treadmills": treadmills}

    hass.services.async_register(
        DOMAIN,
        IFitService.GET_SESSIONS.value,
        get_sessions,
        schema=GET_SESSIONS_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
