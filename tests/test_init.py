"""Setup, entities, reconnects and unload."""

from __future__ import annotations

from ifit_ble import IFitError, TreadmillState
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ifit.const import DOMAIN
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from .conftest import ADDRESS, FakeTreadmill, service_info

SPEED = "sensor.proform_carbon_tls_speed"
INCLINE = "sensor.proform_carbon_tls_incline"
DISTANCE = "sensor.proform_carbon_tls_session_distance"
BELT = "binary_sensor.proform_carbon_tls_belt"
CONNECTED = "binary_sensor.proform_carbon_tls_connectivity"


async def advertise(hass: HomeAssistant, advertisements: list) -> None:
    for callback in list(advertisements):
        callback(service_info(), None)
    await hass.async_block_till_done()


async def test_setup_without_treadmill_present(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, advertisements: list
) -> None:
    """Setup succeeds while the treadmill is off; entities are unavailable."""
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.LOADED
    assert hass.states.get(SPEED).state == STATE_UNAVAILABLE
    assert hass.states.get(BELT).state == STATE_UNAVAILABLE
    assert hass.states.get(CONNECTED).state == STATE_OFF

    (device,) = dr.async_entries_for_config_entry(
        dr.async_get(hass), mock_config_entry.entry_id
    )
    assert (DOMAIN, ADDRESS) in device.identifiers
    assert device.manufacturer == "iFIT"
    assert device.model == "Proform Carbon TLS"


async def test_connects_on_advertisement_and_streams(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, advertisements: list
) -> None:
    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await advertise(hass, advertisements)

    assert hass.states.get(CONNECTED).state == STATE_ON
    assert float(hass.states.get(SPEED).state) == 8.0
    assert float(hass.states.get(INCLINE).state) == 2.5
    assert float(hass.states.get(DISTANCE).state) == 0.5
    assert hass.states.get(BELT).state == STATE_ON

    treadmill = FakeTreadmill.instances[0]
    treadmill.push(TreadmillState(speed_kph=0.0, incline_percent=0.0), 0.5)
    await hass.async_block_till_done()
    assert hass.states.get(BELT).state == STATE_OFF

    treadmill.drop()
    await hass.async_block_till_done()
    assert hass.states.get(SPEED).state == STATE_UNAVAILABLE
    assert hass.states.get(CONNECTED).state == STATE_OFF


async def test_reconnect_is_rate_limited(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, advertisements: list
) -> None:
    FakeTreadmill.connect_error = IFitError("out of range")
    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await advertise(hass, advertisements)
    await advertise(hass, advertisements)
    # One treadmill object, one failed attempt; the second advert is inside the backoff.
    assert len(FakeTreadmill.instances) == 1
    assert hass.states.get(CONNECTED).state == STATE_OFF


async def test_unload_disconnects(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, advertisements: list
) -> None:
    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await advertise(hass, advertisements)
    assert FakeTreadmill.instances[0].is_connected

    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert mock_config_entry.state is ConfigEntryState.NOT_LOADED
    assert not FakeTreadmill.instances[0].is_connected
    assert not advertisements
