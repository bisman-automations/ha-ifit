"""Config flow for the Treadmill Mgmt integration."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_WEBHOOK_ID
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
)

from .const import (
    CONF_CONSOLE_ID,
    CONF_LUBE_HOURS,
    CONF_LUBE_KM,
    CONF_SILENT_DAYS,
    DEFAULT_LUBE_HOURS,
    DEFAULT_LUBE_KM,
    DEFAULT_SILENT_DAYS,
    DOMAIN,
    PAIRING_TIMEOUT,
)
from .pairing import PairedConsole, async_get_pairing

if TYPE_CHECKING:
    from .pairing import Pairing


class TreadmillConfigFlow(ConfigFlow, domain=DOMAIN):
    """Pair a treadmill running the TreadLink Console app."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> TreadmillOptionsFlow:  # noqa: ARG004 Unused static method argument: `config_entry`
        """Maintenance and warning options."""
        return TreadmillOptionsFlow()

    def __init__(self) -> None:
        """Nothing waiting yet."""
        self._code: str | None = None
        self._task: asyncio.Task[PairedConsole] | None = None
        self._paired: PairedConsole | None = None
        self._reconfiguring = False

    @property
    def _pairing(self) -> Pairing:
        return async_get_pairing(self.hass)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Explain what's needed."""
        if user_input is None:
            return self.async_show_form(step_id="user")
        return await self.async_step_pair()

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pair the console again (new app install, or a new webhook)."""
        self._reconfiguring = True
        if user_input is None:
            return self.async_show_form(step_id="reconfigure")
        return await self.async_step_pair()

    async def async_step_pair(
        self,
        user_input: dict[str, Any] | None = None,  # noqa: ARG002
    ) -> ConfigFlowResult:
        """Show the code and wait for the console to use it."""
        if self._task is None:
            self._code, future = self._pairing.start()
            # A background task, so waiting up to PAIRING_TIMEOUT for the
            # console doesn't hold up startup or anything else that waits
            # for Home Assistant's pending tasks.
            self._task = self.hass.async_create_background_task(
                self._async_wait(future), f"{DOMAIN} pairing"
            )
        if not self._task.done():
            return self.async_show_progress(
                step_id="pair",
                progress_action="pair",
                description_placeholders={"code": self._format(self._code)},
                progress_task=self._task,
            )
        try:
            self._paired = self._task.result()
        except TimeoutError, asyncio.CancelledError:
            return self.async_show_progress_done(next_step_id="timed_out")
        return self.async_show_progress_done(next_step_id="finish")

    async def _async_wait(self, future: asyncio.Future[PairedConsole]) -> PairedConsole:
        try:
            async with asyncio.timeout(PAIRING_TIMEOUT):
                return await future
        finally:
            if self._code:
                self._pairing.cancel(self._code)

    async def async_step_timed_out(
        self,
        user_input: dict[str, Any] | None = None,  # noqa: ARG002
    ) -> ConfigFlowResult:
        """Nothing paired in time."""
        return self.async_abort(reason="pairing_timeout")

    async def async_step_finish(
        self,
        user_input: dict[str, Any] | None = None,  # noqa: ARG002
    ) -> ConfigFlowResult:
        """Create the entry, or give an existing one the new webhook."""
        assert self._paired
        paired = self._paired
        data = {
            CONF_CONSOLE_ID: paired.console_id,
            CONF_WEBHOOK_ID: paired.webhook_id,
        }
        await self.async_set_unique_id(paired.console_id)
        if self._reconfiguring:
            entry = self._get_reconfigure_entry()
            if entry.unique_id != paired.console_id:
                return self.async_abort(reason="wrong_console")
            return self.async_update_reload_and_abort(entry, data_updates=data)
        # Pairing a console that's already set up gives it the new webhook.
        self._abort_if_unique_id_configured(updates=data)
        return self.async_create_entry(title=paired.name, data=data)

    def async_remove(self) -> None:
        """Stop waiting if setup is closed."""
        if self._task and not self._task.done():
            self._task.cancel()
        if self._code:
            self._pairing.cancel(self._code)

    @staticmethod
    def _format(code: str | None) -> str:
        """ABC123 -> ABC 123, easier to read off the screen."""
        code = code or ""
        return f"{code[:3]} {code[3:]}"


def _number(maximum: float, unit: str) -> NumberSelector:
    return NumberSelector(
        NumberSelectorConfig(
            min=0,
            max=maximum,
            step=1,
            mode=NumberSelectorMode.BOX,
            unit_of_measurement=unit,
        )
    )


OPTIONS_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_LUBE_KM): _number(10000, "km"),
        vol.Required(CONF_LUBE_HOURS): _number(1000, "h"),
        vol.Required(CONF_SILENT_DAYS): _number(90, "d"),
    }
)


class TreadmillOptionsFlow(OptionsFlow):
    """Belt lubrication intervals and when to warn about a silent console."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the options."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        current = {
            CONF_LUBE_KM: DEFAULT_LUBE_KM,
            CONF_LUBE_HOURS: DEFAULT_LUBE_HOURS,
            CONF_SILENT_DAYS: DEFAULT_SILENT_DAYS,
            **self.config_entry.options,
        }
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(OPTIONS_SCHEMA, current),
        )
