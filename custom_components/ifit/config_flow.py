"""Config flow for the iFIT Treadmill integration."""

from __future__ import annotations

import asyncio
import contextlib
from typing import Any

from ifit_ble import PROFILES, IFitError, IFitTreadmill, is_ifit_treadmill
import voluptuous as vol

from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_ADDRESS
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .const import CONF_MODEL, DOMAIN, LOGGER, TELEMETRY_TIMEOUT

MODEL_SELECTOR = SelectSelector(
    SelectSelectorConfig(
        options=[
            SelectOptionDict(value=key, label=profile.name)
            for key, profile in sorted(
                PROFILES.items(),
                key=lambda kv: (kv[0] != "default", kv[1].name.lower()),
            )
        ],
        mode=SelectSelectorMode.DROPDOWN,
    )
)


class NoTelemetryError(Exception):
    """Connected, but the treadmill sent no telemetry with this model."""


class IFitConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up an iFIT treadmill."""

    VERSION = 1

    def __init__(self) -> None:
        """Start with nothing discovered."""
        self._discovery: bluetooth.BluetoothServiceInfoBleak | None = None
        self._discovered: dict[str, bluetooth.BluetoothServiceInfoBleak] = {}

    async def async_step_bluetooth(
        self, discovery_info: bluetooth.BluetoothServiceInfoBleak
    ) -> ConfigFlowResult:
        """Treadmill found by Bluetooth discovery."""
        await self.async_set_unique_id(discovery_info.address)
        self._abort_if_unique_id_configured()
        if not discovery_info.connectable:
            return self.async_abort(reason="not_connectable")
        self._discovery = discovery_info
        self.context["title_placeholders"] = {"name": discovery_info.name}
        return await self.async_step_model()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick a treadmill seen by Home Assistant's Bluetooth adapters."""
        if user_input is not None:
            address = user_input[CONF_ADDRESS]
            await self.async_set_unique_id(address, raise_on_progress=False)
            self._abort_if_unique_id_configured()
            self._discovery = self._discovered[address]
            return await self.async_step_model()

        configured = self._async_current_ids(include_ignore=False)
        for info in bluetooth.async_discovered_service_info(
            self.hass, connectable=True
        ):
            if info.address not in configured and is_ifit_treadmill(info.name):
                self._discovered[info.address] = info
        if not self._discovered:
            return self.async_abort(reason="no_devices_found")

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_ADDRESS): SelectSelector(
                        SelectSelectorConfig(
                            options=[
                                SelectOptionDict(
                                    value=address, label=f"{info.name} ({address})"
                                )
                                for address, info in self._discovered.items()
                            ]
                        )
                    )
                }
            ),
        )

    async def async_step_model(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the treadmill model, then check it streams telemetry."""
        if self._discovery is None:  # pragma: no cover - flow always sets it
            return self.async_abort(reason="no_devices_found")
        errors: dict[str, str] = {}
        if user_input is not None:
            model = user_input[CONF_MODEL]
            errors = await self._async_test(self._discovery.address, model)
            if not errors:
                return self.async_create_entry(
                    title=PROFILES[model].name, data={CONF_MODEL: model}
                )

        return self.async_show_form(
            step_id="model",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema({vol.Required(CONF_MODEL): MODEL_SELECTOR}), user_input
            ),
            description_placeholders={"name": self._discovery.name},
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the treadmill model."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            model = user_input[CONF_MODEL]
            # The running entry holds the only BLE connection; release it first.
            await self.hass.config_entries.async_unload(entry.entry_id)
            errors = await self._async_test(entry.unique_id or "", model)
            if not errors:
                return self.async_update_reload_and_abort(
                    entry, title=PROFILES[model].name, data={CONF_MODEL: model}
                )
            await self.hass.config_entries.async_setup(entry.entry_id)

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema({vol.Required(CONF_MODEL): MODEL_SELECTOR}),
                user_input or dict(entry.data),
            ),
            errors=errors,
        )

    async def _async_test(self, address: str, model: str) -> dict[str, str]:
        """Connect with ``model``'s handshake and wait for one telemetry frame."""
        device = bluetooth.async_ble_device_from_address(
            self.hass, address, connectable=True
        )
        if device is None:
            return {"base": "cannot_connect"}
        treadmill = IFitTreadmill(device, PROFILES[model])
        got_frame = asyncio.Event()
        treadmill.register_callback(
            lambda: got_frame.set() if treadmill.state else None
        )
        try:
            await treadmill.connect()
            async with asyncio.timeout(TELEMETRY_TIMEOUT):
                await got_frame.wait()
        except IFitError:
            return {"base": "cannot_connect"}
        except TimeoutError:
            return {"base": "no_telemetry"}
        except Exception:  # noqa: BLE001 Log and show anything unexpected
            LOGGER.exception("Unexpected error testing %s", address)
            return {"base": "unknown"}
        finally:
            with contextlib.suppress(Exception):
                await treadmill.disconnect()
        return {}
