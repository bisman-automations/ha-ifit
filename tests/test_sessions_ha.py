"""Workouts, the get_sessions action, the event and the hold-connection switch."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import patch

from freezegun.api import FrozenDateTimeFactory
from ifit_ble import TreadmillState

from custom_components.ifit.const import DOMAIN, EVENT_WORKOUT_FINISHED
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    STATE_OFF,
    STATE_ON,
)
from homeassistant.core import Event, HomeAssistant

from .conftest import FakeTreadmill, service_info

if TYPE_CHECKING:
    from pytest_homeassistant_custom_component.common import MockConfigEntry

HOLD = "switch.proform_carbon_tls_hold_connection"
CONNECTED = "binary_sensor.proform_carbon_tls_connectivity"


async def connect(
    hass: HomeAssistant, entry: MockConfigEntry, advertisements: list
) -> FakeTreadmill:
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    for callback in list(advertisements):
        callback(service_info(), None)
    await hass.async_block_till_done()
    return FakeTreadmill.instances[0]


async def walk(
    hass: HomeAssistant,
    treadmill: FakeTreadmill,
    freezer: FrozenDateTimeFactory,
    minutes: int,
) -> None:
    km = treadmill.distance_km
    for _ in range(minutes * 6):
        freezer.tick(timedelta(seconds=10))
        km += 6.0 / 360
        treadmill.push(TreadmillState(speed_kph=6.0, incline_percent=1.0), km)
    await hass.async_block_till_done()


async def test_workout_recorded_on_disconnect(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    advertisements: list,
    freezer: FrozenDateTimeFactory,
) -> None:
    events: list[Event] = []
    hass.bus.async_listen(EVENT_WORKOUT_FINISHED, events.append)
    treadmill = await connect(hass, mock_config_entry, advertisements)

    await walk(hass, treadmill, freezer, 5)
    treadmill.drop()
    await hass.async_block_till_done()

    assert len(events) == 1
    data = events[0].data
    assert data["entry_id"] == mock_config_entry.entry_id
    assert data["model"] == "proform_treadmill_carbon_tls"
    assert abs(data["distance_km"] - 0.5) < 0.02
    assert "samples" not in data

    response = await hass.services.async_call(
        DOMAIN, "get_sessions", {}, blocking=True, return_response=True
    )
    (treadmill_info,) = response["treadmills"]
    assert treadmill_info["hold_connection_entity_id"] == HOLD
    (session,) = treadmill_info["sessions"]
    assert session["id"] == data["id"]
    assert session["samples"]

    response = await hass.services.async_call(
        DOMAIN,
        "get_sessions",
        {"since": session["end"], "include_samples": False},
        blocking=True,
        return_response=True,
    )
    assert response["treadmills"][0]["sessions"] == []


async def test_workouts_survive_restart(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    advertisements: list,
    freezer: FrozenDateTimeFactory,
) -> None:
    treadmill = await connect(hass, mock_config_entry, advertisements)
    await walk(hass, treadmill, freezer, 3)
    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    response = await hass.services.async_call(
        DOMAIN, "get_sessions", {}, blocking=True, return_response=True
    )
    assert len(response["treadmills"][0]["sessions"]) == 1


async def test_hold_connection_switch(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, advertisements: list
) -> None:
    treadmill = await connect(hass, mock_config_entry, advertisements)
    assert hass.states.get(HOLD).state == STATE_ON
    assert treadmill.is_connected

    await hass.services.async_call(
        "switch", SERVICE_TURN_OFF, {ATTR_ENTITY_ID: HOLD}, blocking=True
    )
    assert hass.states.get(HOLD).state == STATE_OFF
    assert not treadmill.is_connected
    assert mock_config_entry.options == {"hold_connection": False}

    # Released: advertisements no longer make Home Assistant connect.
    for callback in list(advertisements):
        callback(service_info(), None)
    await hass.async_block_till_done()
    assert not treadmill.is_connected

    with patch(
        "custom_components.ifit.coordinator.bluetooth.async_last_service_info",
        return_value=service_info(),
    ):
        await hass.services.async_call(
            "switch", SERVICE_TURN_ON, {ATTR_ENTITY_ID: HOLD}, blocking=True
        )
    await hass.async_block_till_done()
    assert treadmill.is_connected
    assert hass.states.get(CONNECTED).state == STATE_ON
