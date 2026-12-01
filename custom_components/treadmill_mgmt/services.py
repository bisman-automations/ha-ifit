"""Actions for the Treadmill Mgmt integration."""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, Any

import voluptuous as vol

from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .helpers import entity_ids, loaded_entries

if TYPE_CHECKING:
    pass


class TreadmillService(StrEnum):
    """Actions this integration registers."""

    GET_SESSIONS = "get_sessions"


class TreadmillServiceArgument(StrEnum):
    """Fields of the actions."""

    SINCE = "since"
    INCLUDE_SAMPLES = "include_samples"


GET_SESSIONS_SCHEMA = vol.Schema(
    {
        vol.Optional(TreadmillServiceArgument.SINCE.value): cv.datetime,
        vol.Optional(
            TreadmillServiceArgument.INCLUDE_SAMPLES.value, default=True
        ): cv.boolean,
    }
)


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the actions."""

    async def get_sessions(call: ServiceCall) -> ServiceResponse:
        since = call.data.get(TreadmillServiceArgument.SINCE)
        if since is not None:
            since = dt_util.as_utc(since)
        include_samples: bool = call.data[TreadmillServiceArgument.INCLUDE_SAMPLES]
        treadmills: list[dict[str, Any]] = []
        for entry in loaded_entries(hass):
            coordinator = entry.runtime_data.coordinator
            sessions = [
                s if include_samples else {k: v for k, v in s.items() if k != "samples"}
                for s in coordinator.sessions
                if since is None or dt_util.parse_datetime(s["end"]) > since  # type: ignore[operator]
            ]
            treadmills.append(
                {
                    "entry_id": entry.entry_id,
                    "name": entry.title,
                    "receiving": coordinator.receiving,
                    # For live workouts in the app, which follows these entities.
                    "entities": entity_ids(hass, entry),
                    "sessions": sessions,
                }
            )
        return {"treadmills": treadmills}

    hass.services.async_register(
        DOMAIN,
        TreadmillService.GET_SESSIONS.value,
        get_sessions,
        schema=GET_SESSIONS_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
