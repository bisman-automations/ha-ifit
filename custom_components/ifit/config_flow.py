"""Config flow for the iFIT Treadmill integration."""

from __future__ import annotations

from typing import Any

from ifit_console import discover_consoles
import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    TextSelector,
)

from .const import DISCOVERY_TIMEOUT, DOMAIN, LOGGER

DEFAULT_TITLE = "Treadmill"


class IFitConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up a treadmill whose console runs QZ Companion."""

    VERSION = 2

    def __init__(self) -> None:
        """Start with nothing found."""
        self._found: list[str] = []

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Explain what's needed, then listen for consoles."""
        if user_input is None:
            return self.async_show_form(step_id="user")
        return await self.async_step_search()

    async def async_step_search(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Listen for broadcasts and offer what was heard."""
        errors: dict[str, str] = {}
        if user_input is not None:
            return await self._async_create(user_input[CONF_HOST])

        try:
            heard = await discover_consoles(timeout=DISCOVERY_TIMEOUT)
        except OSError:
            LOGGER.exception("Could not listen for consoles")
            return self.async_abort(reason="cannot_listen")
        configured = self._async_current_ids(include_ignore=False)
        self._found = sorted(host for host in heard if host not in configured)
        if not self._found:
            return await self.async_step_manual(errors={"base": "no_consoles_found"})
        if len(self._found) == 1:
            return await self._async_create(self._found[0])

        return self.async_show_form(
            step_id="search",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST): SelectSelector(
                        SelectSelectorConfig(
                            options=[
                                SelectOptionDict(value=host, label=host)
                                for host in self._found
                            ]
                        )
                    )
                }
            ),
            errors=errors,
        )

    async def async_step_manual(
        self,
        user_input: dict[str, Any] | None = None,
        errors: dict[str, str] | None = None,
    ) -> ConfigFlowResult:
        """Enter the console's IP address."""
        errors = errors or {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            errors = await self._async_check(host)
            if not errors:
                return await self._async_create(host)
        return self.async_show_form(
            step_id="manual",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema({vol.Required(CONF_HOST): TextSelector()}), user_input
            ),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the console's IP address."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            # The running entry already has the port open; another socket
            # shares it, so the check works while the entry is loaded.
            if any(
                other.unique_id == host and other.entry_id != entry.entry_id
                for other in self._async_current_entries(include_ignore=False)
            ):
                errors = {"base": "already_configured"}
            else:
                errors = await self._async_check(host)
            if not errors:
                return self.async_update_reload_and_abort(
                    entry, unique_id=host, data_updates={CONF_HOST: host}
                )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema({vol.Required(CONF_HOST): TextSelector()}),
                user_input or dict(entry.data),
            ),
            errors=errors,
        )

    async def _async_check(self, host: str) -> dict[str, str]:
        """Listen until ``host`` broadcasts, or give up."""
        try:
            heard = await discover_consoles(timeout=DISCOVERY_TIMEOUT)
        except OSError:
            LOGGER.exception("Could not listen for consoles")
            return {"base": "cannot_listen"}
        if host not in heard:
            return {"base": "no_data"}
        return {}

    async def _async_create(self, host: str) -> ConfigFlowResult:
        """Create the entry for ``host`` (heard during discovery or checked)."""
        await self.async_set_unique_id(host)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title=DEFAULT_TITLE, data={CONF_HOST: host})
