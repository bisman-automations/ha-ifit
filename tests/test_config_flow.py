"""Config flow tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from ifit_console import Reading, ReadingKind
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ifit.const import DOMAIN
from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from .conftest import HOST


@pytest.fixture(autouse=True)
def no_setup():
    with patch("custom_components.ifit.async_setup_entry", return_value=True) as mock:
        yield mock


async def start(hass: HomeAssistant):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    return await hass.config_entries.flow.async_configure(result["flow_id"], {})


async def test_one_console_found(hass: HomeAssistant, mock_discover: AsyncMock) -> None:
    result = await start(hass)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Treadmill"
    assert result["data"] == {CONF_HOST: HOST}
    assert result["result"].unique_id == HOST


async def test_several_consoles_found(
    hass: HomeAssistant, mock_discover: AsyncMock
) -> None:
    other = "192.0.2.20"
    mock_discover.return_value = {HOST: [], other: []}
    result = await start(hass)
    assert result["step_id"] == "search"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: other}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_HOST: other}


async def test_nothing_found_then_manual(
    hass: HomeAssistant, mock_discover: AsyncMock
) -> None:
    mock_discover.return_value = {}
    result = await start(hass)
    assert result["step_id"] == "manual"
    assert result["errors"] == {"base": "no_consoles_found"}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: HOST}
    )
    assert result["errors"] == {"base": "no_data"}

    mock_discover.return_value = {HOST: [Reading(ReadingKind.SPEED, 3.0)]}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: f" {HOST} "}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_HOST: HOST}


async def test_port_in_use(hass: HomeAssistant, mock_discover: AsyncMock) -> None:
    mock_discover.side_effect = OSError("in use")
    result = await start(hass)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "cannot_listen"


async def test_already_configured_is_not_offered(
    hass: HomeAssistant, mock_discover: AsyncMock, mock_config_entry: MockConfigEntry
) -> None:
    mock_config_entry.add_to_hass(hass)
    result = await start(hass)
    assert result["step_id"] == "manual"
    assert result["errors"] == {"base": "no_consoles_found"}


async def test_reconfigure(
    hass: HomeAssistant, mock_discover: AsyncMock, mock_config_entry: MockConfigEntry
) -> None:
    mock_config_entry.add_to_hass(hass)
    new = "192.0.2.30"
    result = await mock_config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: new}
    )
    assert result["errors"] == {"base": "no_data"}

    mock_discover.return_value = {new: []}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: new}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert mock_config_entry.data == {CONF_HOST: new}
    assert mock_config_entry.unique_id == new


async def test_reconfigure_to_another_entrys_host(
    hass: HomeAssistant, mock_discover: AsyncMock, mock_config_entry: MockConfigEntry
) -> None:
    mock_config_entry.add_to_hass(hass)
    other = MockConfigEntry(
        domain=DOMAIN, unique_id="192.0.2.40", version=2, data={CONF_HOST: "192.0.2.40"}
    )
    other.add_to_hass(hass)
    result = await mock_config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: "192.0.2.40"}
    )
    assert result["errors"] == {"base": "already_configured"}
