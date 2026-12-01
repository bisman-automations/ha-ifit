"""Setup, entities, going quiet, unload and migration."""

from __future__ import annotations

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.ifit.const import DOMAIN, STALE_AFTER
from custom_components.ifit.models import ConsoleState
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from .conftest import Send

SPEED = "sensor.treadmill_speed"
INCLINE = "sensor.treadmill_incline"
HEART = "sensor.treadmill_heart_rate"
DISTANCE = "sensor.treadmill_session_distance"
BELT = "binary_sensor.treadmill_belt"
CONNECTED = "binary_sensor.treadmill_connectivity"


async def setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def tick(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, seconds: float = 1
) -> None:
    freezer.tick(timedelta(seconds=seconds))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


def test_state_from_payload() -> None:
    state = ConsoleState().with_payload(
        {"speed_kph": 8, "incline_percent": "x", "heart_rate": 120, "other": 1}
    )
    assert state.speed_kph == 8.0
    assert state.incline_percent is None
    assert state.heart_rate_bpm == 120
    assert state.with_payload({"speed_kph": -1}).speed_kph == 8.0
    assert state.with_payload({"heart_rate": None}).heart_rate_bpm is None
    assert state.with_payload({"speed_kph": True}).speed_kph == 8.0


async def test_entities_while_off(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    await setup(hass, mock_config_entry)
    assert mock_config_entry.state is ConfigEntryState.LOADED
    assert hass.states.get(SPEED).state == STATE_UNAVAILABLE
    assert hass.states.get(CONNECTED).state == STATE_OFF
    (device,) = dr.async_entries_for_config_entry(
        dr.async_get(hass), mock_config_entry.entry_id
    )
    assert device.manufacturer == "iFIT"


async def test_readings_drive_entities(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    send: Send,
) -> None:
    await setup(hass, mock_config_entry)
    assert await send(speed_kph=12.0, incline_percent=2.0, heart_rate=140) == 200
    assert hass.states.get(CONNECTED).state == STATE_ON
    assert float(hass.states.get(SPEED).state) == 12.0
    assert float(hass.states.get(INCLINE).state) == 2.0
    assert float(hass.states.get(HEART).state) == 140
    assert hass.states.get(BELT).state == STATE_ON

    for _ in range(60):  # one minute at 12 km/h = 0.2 km
        await tick(hass, freezer)
        await send(speed_kph=12.0)
    assert abs(float(hass.states.get(DISTANCE).state) - 0.2) < 0.01

    # A heartbeat with no values keeps the console connected.
    await tick(hass, freezer, STALE_AFTER - 5)
    await send({})
    await tick(hass, freezer, 10)
    assert hass.states.get(CONNECTED).state == STATE_ON


@pytest.mark.parametrize("body", [[1, 2], "speed", 5])
async def test_bad_body(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, send: Send, body: object
) -> None:
    await setup(hass, mock_config_entry)
    assert await send(body) == 400
    assert hass.states.get(CONNECTED).state == STATE_OFF


async def test_quiet_console_is_off(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    send: Send,
) -> None:
    await setup(hass, mock_config_entry)
    await send(speed_kph=0.0)
    assert hass.states.get(CONNECTED).state == STATE_ON
    assert hass.states.get(BELT).state == STATE_OFF
    await tick(hass, freezer, STALE_AFTER + 2)
    assert hass.states.get(CONNECTED).state == STATE_OFF
    assert hass.states.get(SPEED).state == STATE_UNAVAILABLE


async def test_unload_removes_webhook(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, send: Send
) -> None:
    await setup(hass, mock_config_entry)
    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    assert mock_config_entry.state is ConfigEntryState.NOT_LOADED
    await send(speed_kph=5.0)
    assert hass.states.get(SPEED).state == STATE_UNAVAILABLE


@pytest.mark.parametrize("version", [1, 2])
async def test_old_entries_are_not_migrated(hass: HomeAssistant, version: int) -> None:
    old = MockConfigEntry(
        domain=DOMAIN, unique_id="old", version=version, data={"host": "192.0.2.10"}
    )
    old.add_to_hass(hass)
    await hass.config_entries.async_setup(old.entry_id)
    assert old.state is ConfigEntryState.MIGRATION_ERROR
