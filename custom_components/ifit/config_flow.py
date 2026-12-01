"""Config flow for the iFIT Treadmill integration."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_WEBHOOK_ID

from .const import CONF_CONSOLE_ID, DOMAIN, PAIRING_TIMEOUT
from .pairing import PairedConsole, async_get_pairing

if TYPE_CHECKING:
    from .pairing import Pairing


class IFitConfigFlow(ConfigFlow, domain=DOMAIN):
    """Pair a treadmill running the TreadLink Console app."""

    VERSION = 3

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
