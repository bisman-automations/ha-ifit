"""Fixtures for the Treadmill Mgmt tests."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator

from custom_components.treadmill_mgmt.const import CONF_CONSOLE_ID, DOMAIN
from homeassistant.const import CONF_WEBHOOK_ID
from homeassistant.core import HomeAssistant

CONSOLE_ID = "test-console-id"  # placeholder, not a real device
WEBHOOK_ID = "test-webhook-id"

type Send = Callable[..., Awaitable[int]]


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Load custom integrations in every test."""


@pytest.fixture
def mock_config_entry() -> MockConfigEntry:
    """A paired treadmill."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Treadmill",
        unique_id=CONSOLE_ID,
        version=1,
        data={CONF_CONSOLE_ID: CONSOLE_ID, CONF_WEBHOOK_ID: WEBHOOK_ID},
    )


@pytest.fixture
async def send(
    hass: HomeAssistant, hass_client_no_auth: ClientSessionGenerator
) -> Send:
    """Post a reading the way the TreadLink Console app does."""
    clients: list[Any] = []

    async def _send(
        body: Any = None, *, webhook_id: str = WEBHOOK_ID, **values: Any
    ) -> int:
        # Made on first use, once the integration has set up the HTTP server.
        if not clients:
            clients.append(await hass_client_no_auth())
        payload = values if body is None else body
        response = await clients[0].post(f"/api/webhook/{webhook_id}", json=payload)
        await hass.async_block_till_done()
        return response.status

    return _send
