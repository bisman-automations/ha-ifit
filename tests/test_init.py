"""Setup, entities, going quiet, unload and migration."""

from __future__ import annotations

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.ifit.const import DOMAIN, STALE_AFTER
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from .conftest import FakeListener

SPEED = "sensor.treadmill_speed"
INCLINE = "sensor.treadmill_incline"
HEART = "sensor.treadmill_heart_rate"
DISTANCE = "sensor.treadmill_session_distance"
BELT = "binary_sensor.treadmill_belt"
CONNECTED = "binary_sensor.treadmill_connectivity"


async def setup(hass: HomeAssistant, entry: MockConfigEntry) -> FakeListener:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return FakeListener.instances[0]


async def tick(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, seconds: float = 1
) -> None:
    freezer.tick(timedelta(seconds=seconds))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def test_entities_while_off(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    listener = await setup(hass, mock_config_entry)
    assert mock_config_entry.state is ConfigEntryState.LOADED
    assert listener.listening
    assert hass.states.get(SPEED).state == STATE_UNAVAILABLE
    assert hass.states.get(CONNECTED).state == STATE_OFF
    (device,) = dr.async_entries_for_config_entry(
        dr.async_get(hass), mock_config_entry.entry_id
    )
    assert device.manufacturer == "iFIT"


async def test_broadcasts_drive_entities(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    listener = await setup(hass, mock_config_entry)
    listener.send(speed=12.0, incline=2.0, heart=140)
    await hass.async_block_till_done()
    assert hass.states.get(CONNECTED).state == STATE_ON
    assert float(hass.states.get(SPEED).state) == 12.0
    assert float(hass.states.get(INCLINE).state) == 2.0
    assert float(hass.states.get(HEART).state) == 140
    assert hass.states.get(BELT).state == STATE_ON

    for _ in range(60):  # one minute at 12 km/h = 0.2 km
        listener.send(speed=12.0)
        await tick(hass, freezer)
    assert abs(float(hass.states.get(DISTANCE).state) - 0.2) < 0.01

    # Another console on the network is ignored.
    listener.send(speed=3.0, host="192.0.2.99")
    await hass.async_block_till_done()
    assert float(hass.states.get(SPEED).state) == 12.0


async def test_quiet_console_is_off(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    listener = await setup(hass, mock_config_entry)
    listener.send(speed=0.0)
    await hass.async_block_till_done()
    assert hass.states.get(CONNECTED).state == STATE_ON
    assert hass.states.get(BELT).state == STATE_OFF
    await tick(hass, freezer, STALE_AFTER + 2)
    assert hass.states.get(CONNECTED).state == STATE_OFF
    assert hass.states.get(SPEED).state == STATE_UNAVAILABLE


async def test_port_in_use_retries(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    FakeListener.start_error = OSError("in use")
    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    assert mock_config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_unload_stops_listening(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    listener = await setup(hass, mock_config_entry)
    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    assert mock_config_entry.state is ConfigEntryState.NOT_LOADED
    assert not listener.listening


async def test_bluetooth_entries_are_not_migrated(hass: HomeAssistant) -> None:
    old = MockConfigEntry(
        domain=DOMAIN,
        unique_id="AA:BB:CC:DD:EE:FF",
        version=1,
        data={"model": "default"},
    )
    old.add_to_hass(hass)
    await hass.config_entries.async_setup(old.entry_id)
    assert old.state is ConfigEntryState.MIGRATION_ERROR
