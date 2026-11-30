"""Config flow tests."""

from __future__ import annotations

from unittest.mock import patch

from ifit_ble import IFitError
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ifit.const import CONF_MODEL, DOMAIN
from homeassistant.config_entries import SOURCE_BLUETOOTH, SOURCE_USER
from homeassistant.const import CONF_ADDRESS
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from .conftest import ADDRESS, MODEL, FakeTreadmill, service_info

FLOW = "custom_components.ifit.config_flow"


@pytest.fixture(autouse=True)
def ble_device_present():
    with patch(
        f"{FLOW}.bluetooth.async_ble_device_from_address",
        return_value=service_info().device,
    ) as mock:
        yield mock


@pytest.fixture(autouse=True)
def no_setup():
    with patch("custom_components.ifit.async_setup_entry", return_value=True) as mock:
        yield mock


async def test_bluetooth_discovery(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=service_info()
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "model"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_MODEL: MODEL}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Proform Carbon TLS"
    assert result["data"] == {CONF_MODEL: MODEL}
    assert result["result"].unique_id == ADDRESS
    # The test connection was closed again.
    assert not FakeTreadmill.instances[0].is_connected


async def test_user_flow(hass: HomeAssistant) -> None:
    with patch(
        f"{FLOW}.bluetooth.async_discovered_service_info",
        return_value=[
            service_info(),
            service_info(name="Phone", address="11:22:33:44:55:66"),
        ],
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_USER}
        )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    options = result["data_schema"].schema[CONF_ADDRESS].config["options"]
    assert [o["value"] for o in options] == [ADDRESS]

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_ADDRESS: ADDRESS}
    )
    assert result["step_id"] == "model"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_MODEL: MODEL}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_user_flow_nothing_found(hass: HomeAssistant) -> None:
    with patch(f"{FLOW}.bluetooth.async_discovered_service_info", return_value=[]):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_USER}
        )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_devices_found"


@pytest.mark.parametrize(
    ("setup", "error"),
    [
        (
            lambda: setattr(FakeTreadmill, "connect_error", IFitError("boom")),
            "cannot_connect",
        ),
        (lambda: setattr(FakeTreadmill, "sends_telemetry", False), "no_telemetry"),
        (lambda: setattr(FakeTreadmill, "connect_error", RuntimeError("?")), "unknown"),
    ],
)
async def test_model_errors_then_recover(
    hass: HomeAssistant, setup, error: str
) -> None:
    setup()
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=service_info()
    )
    with patch(f"{FLOW}.TELEMETRY_TIMEOUT", 0.01):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_MODEL: MODEL}
        )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}

    FakeTreadmill.connect_error = None
    FakeTreadmill.sends_telemetry = True
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_MODEL: MODEL}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_device_gone(hass: HomeAssistant, ble_device_present) -> None:
    ble_device_present.return_value = None
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=service_info()
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_MODEL: MODEL}
    )
    assert result["errors"] == {"base": "cannot_connect"}


async def test_already_configured(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    mock_config_entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=service_info()
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_not_connectable(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_BLUETOOTH},
        data=service_info(connectable=False),
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "not_connectable"


async def test_reconfigure(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    mock_config_entry.add_to_hass(hass)
    result = await mock_config_entry.start_reconfigure_flow(hass)
    assert result["step_id"] == "reconfigure"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_MODEL: "proform_treadmill_995i"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert mock_config_entry.data == {CONF_MODEL: "proform_treadmill_995i"}
    assert mock_config_entry.title == "Proform 995i"
