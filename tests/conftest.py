"""Fixtures for the iFIT Treadmill tests."""

from __future__ import annotations

from collections.abc import Callable, Generator
from typing import Any
from unittest.mock import patch

import pytest
from bleak.backends.device import BLEDevice
from habluetooth import BluetoothServiceInfoBleak
from ifit_ble import TreadmillProfile, TreadmillState
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ifit.const import CONF_MODEL, DOMAIN

ADDRESS = "AA:BB:CC:DD:EE:FF"
MODEL = "proform_treadmill_carbon_tls"


def service_info(
    name: str = "I_TL", address: str = ADDRESS, connectable: bool = True
) -> BluetoothServiceInfoBleak:
    """Build a Bluetooth advertisement for a treadmill."""
    return BluetoothServiceInfoBleak(
        name=name,
        address=address,
        rssi=-60,
        manufacturer_data={},
        service_data={},
        service_uuids=[],
        source="local",
        device=BLEDevice(address, name, {}),
        advertisement=None,
        connectable=connectable,
        time=0,
        tx_power=None,
    )


class FakeTreadmill:
    """Stands in for ifit_ble.IFitTreadmill."""

    instances: list[FakeTreadmill] = []
    connect_error: Exception | None = None
    sends_telemetry = True

    def __init__(self, device: BLEDevice, profile: TreadmillProfile) -> None:
        self.address = device.address
        self.profile = profile
        self.is_connected = False
        self.state: TreadmillState | None = None
        self.distance_km = 0.0
        self._callbacks: list[Callable[[], None]] = []
        FakeTreadmill.instances.append(self)

    def register_callback(self, callback: Callable[[], None]) -> Callable[[], None]:
        self._callbacks.append(callback)
        return lambda: self._callbacks.remove(callback)

    def set_ble_device(self, device: BLEDevice) -> None:
        """Nothing to do."""

    async def connect(self) -> None:
        if FakeTreadmill.connect_error:
            raise FakeTreadmill.connect_error
        self.is_connected = True
        if FakeTreadmill.sends_telemetry:
            self.push(TreadmillState(speed_kph=8.0, incline_percent=2.5), 0.5)
        else:
            self._fire()

    async def disconnect(self) -> None:
        self.is_connected = False
        self._fire()

    def push(self, state: TreadmillState | None, distance: float) -> None:
        self.state = state
        self.distance_km = distance
        self._fire()

    def drop(self) -> None:
        self.is_connected = False
        self._fire()

    def _fire(self) -> None:
        for callback in list(self._callbacks):
            callback()


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Load custom integrations in every test."""


@pytest.fixture(autouse=True)
def fake_treadmill(mock_bluetooth: None) -> Generator[type[FakeTreadmill]]:
    """Replace the BLE client everywhere it is used."""
    FakeTreadmill.instances = []
    FakeTreadmill.connect_error = None
    FakeTreadmill.sends_telemetry = True
    with (
        patch("custom_components.ifit.config_flow.IFitTreadmill", FakeTreadmill),
        patch("custom_components.ifit.coordinator.IFitTreadmill", FakeTreadmill),
    ):
        yield FakeTreadmill


@pytest.fixture
def mock_config_entry() -> MockConfigEntry:
    """A configured Carbon TLS."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Proform Carbon TLS",
        unique_id=ADDRESS,
        data={CONF_MODEL: MODEL},
    )


@pytest.fixture
def advertisements() -> Generator[list[Any]]:
    """Capture the integration's Bluetooth callback so tests can advertise."""
    callbacks: list[Any] = []

    def register(
        hass: Any, callback: Any, matcher: Any, mode: Any
    ) -> Callable[[], None]:
        callbacks.append(callback)
        return lambda: callbacks.remove(callback)

    with patch(
        "custom_components.ifit.coordinator.bluetooth.async_register_callback",
        side_effect=register,
    ):
        yield callbacks
