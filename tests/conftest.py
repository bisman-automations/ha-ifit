"""Fixtures for the iFIT Treadmill tests."""

from __future__ import annotations

from collections.abc import Callable, Generator
from unittest.mock import AsyncMock, patch

from ifit_console import Reading, ReadingKind
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ifit.const import DOMAIN

HOST = "192.0.2.10"  # documentation address, not a real console


class FakeListener:
    """Stands in for ifit_console.IFitConsoleListener."""

    instances: list[FakeListener] = []
    start_error: OSError | None = None

    def __init__(
        self, callback: Callable[[str, list[Reading]], None], **_: object
    ) -> None:
        self.callback = callback
        self.listening = False
        FakeListener.instances.append(self)

    async def start(self) -> None:
        if FakeListener.start_error:
            raise FakeListener.start_error
        self.listening = True

    def stop(self) -> None:
        self.listening = False

    def send(
        self,
        speed: float | None = None,
        incline: float | None = None,
        heart: float | None = None,
        host: str = HOST,
    ) -> None:
        """Pretend the console broadcast these values."""
        readings = []
        if speed is not None:
            readings.append(Reading(ReadingKind.SPEED, speed))
        if incline is not None:
            readings.append(Reading(ReadingKind.INCLINE, incline))
        if heart is not None:
            readings.append(Reading(ReadingKind.HEART_RATE, heart))
        self.callback(host, readings)


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Load custom integrations in every test."""


@pytest.fixture(autouse=True)
def fake_listener() -> Generator[type[FakeListener]]:
    """Replace the UDP listener."""
    FakeListener.instances = []
    FakeListener.start_error = None
    with patch("custom_components.ifit.coordinator.IFitConsoleListener", FakeListener):
        yield FakeListener


@pytest.fixture
def mock_discover() -> Generator[AsyncMock]:
    """Replace listening for consoles in the config flow."""
    with patch(
        "custom_components.ifit.config_flow.discover_consoles",
        AsyncMock(return_value={HOST: [Reading(ReadingKind.SPEED, 0.0)]}),
    ) as mock:
        yield mock


@pytest.fixture
def mock_config_entry() -> MockConfigEntry:
    """A configured treadmill."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Treadmill",
        unique_id=HOST,
        version=2,
        data={"host": HOST},
    )
