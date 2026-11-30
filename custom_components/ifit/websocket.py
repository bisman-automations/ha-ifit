"""Websocket commands for the Treadmill sidebar panel."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .helpers import entity_ids, loaded_entries
from .stats import daily_distance, period_starts, totals

if TYPE_CHECKING:
    from homeassistant.components.websocket_api import ActiveConnection

RECENT = 20


@callback
def async_register(hass: HomeAssistant) -> None:
    """Register the panel's commands."""
    websocket_api.async_register_command(hass, ws_overview)
    websocket_api.async_register_command(hass, ws_session)


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/overview"})
@callback
def ws_overview(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Every treadmill: live entities, the workout in progress, totals and recent workouts."""
    now = dt_util.now()
    starts = period_starts(now)
    treadmills = []
    for entry in loaded_entries(hass):
        coordinator = entry.runtime_data.coordinator
        sessions = coordinator.sessions
        treadmills.append(
            {
                "entry_id": entry.entry_id,
                "name": entry.title,
                "receiving": coordinator.receiving,
                "entities": entity_ids(hass, entry),
                "active": coordinator.active_session,
                "totals": {
                    name: totals(sessions, start) for name, start in starts.items()
                },
                "daily": daily_distance(sessions, now.date()),
                "recent": [
                    {k: v for k, v in s.items() if k != "samples"}
                    for s in sessions[:RECENT]
                ],
            }
        )
    connection.send_result(msg["id"], {"treadmills": treadmills})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/session",
        vol.Required("entry_id"): str,
        vol.Required("session_id"): str,
    }
)
@callback
def ws_session(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """One recorded workout, with its samples."""
    for entry in loaded_entries(hass):
        if entry.entry_id != msg["entry_id"]:
            continue
        for session in entry.runtime_data.coordinator.sessions:
            if session["id"] == msg["session_id"]:
                connection.send_result(msg["id"], session)
                return
    connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Workout not found")
