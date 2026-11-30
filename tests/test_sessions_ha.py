"""Workouts, the get_sessions action and the event."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.ifit.const import DOMAIN, EVENT_WORKOUT_FINISHED, STALE_AFTER
from homeassistant.core import Event, HomeAssistant

from .conftest import FakeListener

if TYPE_CHECKING:
    from pytest_homeassistant_custom_component.common import MockConfigEntry


async def walk(
    hass: HomeAssistant,
    listener: FakeListener,
    freezer: FrozenDateTimeFactory,
    minutes: int,
) -> None:
    for _ in range(minutes * 60):
        listener.send(speed=6.0, incline=1.0)
        freezer.tick(timedelta(seconds=1))
        async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def test_workout_recorded_when_console_goes_quiet(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    events: list[Event] = []
    hass.bus.async_listen(EVENT_WORKOUT_FINISHED, events.append)
    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    listener = FakeListener.instances[0]

    await walk(hass, listener, freezer, 5)
    freezer.tick(timedelta(seconds=STALE_AFTER + 2))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    assert len(events) == 1
    data = events[0].data
    assert data["entry_id"] == mock_config_entry.entry_id
    assert abs(data["distance_km"] - 0.5) < 0.02
    assert "samples" not in data

    response = await hass.services.async_call(
        DOMAIN, "get_sessions", {}, blocking=True, return_response=True
    )
    (treadmill,) = response["treadmills"]
    assert treadmill["entities"] == {
        "speed": "sensor.treadmill_speed",
        "incline": "sensor.treadmill_incline",
        "heart_rate": "sensor.treadmill_heart_rate",
        "distance": "sensor.treadmill_session_distance",
        "receiving": "binary_sensor.treadmill_connectivity",
    }
    assert treadmill["receiving"] is False
    (session,) = treadmill["sessions"]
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
    freezer: FrozenDateTimeFactory,
) -> None:
    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await walk(hass, FakeListener.instances[0], freezer, 3)
    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    response = await hass.services.async_call(
        DOMAIN, "get_sessions", {}, blocking=True, return_response=True
    )
    assert len(response["treadmills"][0]["sessions"]) == 1
