"""Config flow tests: pairing with the TreadLink Console app."""

from __future__ import annotations

import asyncio
from collections.abc import Generator
import json
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator

from custom_components.treadmill_mgmt.const import CONF_CONSOLE_ID, DOMAIN
from homeassistant.config_entries import SOURCE_USER, ConfigFlowResult
from homeassistant.const import CONF_WEBHOOK_ID
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from .conftest import CONSOLE_ID, WEBHOOK_ID


@pytest.fixture(autouse=True)
def no_setup() -> Generator[None]:
    with (
        patch("custom_components.treadmill_mgmt.async_setup_entry", return_value=True),
        patch("custom_components.treadmill_mgmt.async_unload_entry", return_value=True),
    ):
        yield


async def start(hass: HomeAssistant) -> ConfigFlowResult:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.SHOW_PROGRESS
    assert result["step_id"] == "pair"
    return result


def code_of(result: ConfigFlowResult) -> str:
    return result["description_placeholders"]["code"]


async def pair(
    hass: HomeAssistant,
    hass_client_no_auth: ClientSessionGenerator,
    body: dict[str, Any],
) -> tuple[int, dict[str, Any]]:
    client = await hass_client_no_auth()
    response = await client.post("/api/webhook/treadmill_mgmt_pair", json=body)
    await hass.async_block_till_done()
    text = await response.text()
    # Home Assistant answers 200 with no body for a webhook that isn't
    # registered, so nobody can probe which ones exist.
    return response.status, json.loads(text) if text else {}


async def test_pair(
    hass: HomeAssistant, hass_client_no_auth: ClientSessionGenerator
) -> None:
    result = await start(hass)
    code = code_of(result)
    assert len(code) == 7  # "ABC 123"

    status, body = await pair(
        hass, hass_client_no_auth, {"code": "nope", "console_id": CONSOLE_ID}
    )
    assert (status, body) == (404, {"error": "unknown_code"})
    status, _ = await pair(hass, hass_client_no_auth, {"code": code})
    assert status == 400

    status, body = await pair(
        hass,
        hass_client_no_auth,
        {
            "code": code.lower().replace(" ", "-"),
            "console_id": CONSOLE_ID,
            "name": "Gym",
        },
    )
    assert status == 200
    webhook_id = body["webhook_id"]

    result = await hass.config_entries.flow.async_configure(result["flow_id"])
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Gym"
    assert result["data"] == {CONF_CONSOLE_ID: CONSOLE_ID, CONF_WEBHOOK_ID: webhook_id}
    assert result["result"].unique_id == CONSOLE_ID

    # The code can't be used twice, and the pairing webhook is gone.
    _, body = await pair(
        hass, hass_client_no_auth, {"code": code, "console_id": CONSOLE_ID}
    )
    assert "webhook_id" not in body


async def test_too_many_wrong_codes(
    hass: HomeAssistant, hass_client_no_auth: ClientSessionGenerator
) -> None:
    result = await start(hass)
    for _ in range(10):
        await pair(hass, hass_client_no_auth, {"code": "WRONG1", "console_id": "x"})
    status, body = await pair(
        hass, hass_client_no_auth, {"code": code_of(result), "console_id": "x"}
    )
    assert (status, body) == (429, {"error": "too_many_attempts"})
    hass.config_entries.flow.async_abort(result["flow_id"])


async def test_timeout(hass: HomeAssistant) -> None:
    with patch("custom_components.treadmill_mgmt.config_flow.PAIRING_TIMEOUT", 0.01):
        result = await start(hass)
        await asyncio.sleep(0.05)
        await hass.async_block_till_done()
    result = await hass.config_entries.flow.async_configure(result["flow_id"])
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "pairing_timeout"


async def test_closing_setup_forgets_code(
    hass: HomeAssistant, hass_client_no_auth: ClientSessionGenerator
) -> None:
    result = await start(hass)
    hass.config_entries.flow.async_abort(result["flow_id"])
    await hass.async_block_till_done()
    _, body = await pair(
        hass, hass_client_no_auth, {"code": code_of(result), "console_id": "x"}
    )
    assert "webhook_id" not in body


async def test_pairing_again_updates_webhook(
    hass: HomeAssistant,
    hass_client_no_auth: ClientSessionGenerator,
    mock_config_entry: MockConfigEntry,
) -> None:
    mock_config_entry.add_to_hass(hass)
    result = await start(hass)
    _, body = await pair(
        hass, hass_client_no_auth, {"code": code_of(result), "console_id": CONSOLE_ID}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"])
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert mock_config_entry.data[CONF_WEBHOOK_ID] == body["webhook_id"]
    assert body["webhook_id"] != WEBHOOK_ID


async def test_reconfigure(
    hass: HomeAssistant,
    hass_client_no_auth: ClientSessionGenerator,
    mock_config_entry: MockConfigEntry,
) -> None:
    mock_config_entry.add_to_hass(hass)
    result = await mock_config_entry.start_reconfigure_flow(hass)
    assert result["step_id"] == "reconfigure"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    _, body = await pair(
        hass, hass_client_no_auth, {"code": code_of(result), "console_id": CONSOLE_ID}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"])
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert mock_config_entry.data[CONF_WEBHOOK_ID] == body["webhook_id"]


async def test_reconfigure_with_another_console(
    hass: HomeAssistant,
    hass_client_no_auth: ClientSessionGenerator,
    mock_config_entry: MockConfigEntry,
) -> None:
    mock_config_entry.add_to_hass(hass)
    result = await mock_config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    await pair(
        hass, hass_client_no_auth, {"code": code_of(result), "console_id": "other"}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"])
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "wrong_console"
    assert mock_config_entry.data[CONF_WEBHOOK_ID] == WEBHOOK_ID
