"""
Pairing the TreadLink Console app with Home Assistant.

Setup shows a short code and waits. The app, having found Home Assistant
on the network, posts that code to the fixed local-only ``treadmill_mgmt_pair``
webhook; if it matches a waiting setup, Home Assistant answers with a new,
private webhook ID that the console then sends its readings to.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from http import HTTPStatus
import secrets
import time
from typing import TYPE_CHECKING, Any

from aiohttp import web

from homeassistant.components import webhook
from homeassistant.core import HomeAssistant, callback

from .const import DOMAIN, LOGGER, MAX_PAIRING_FAILURES, PAIR_WEBHOOK_ID

if TYPE_CHECKING:
    from aiohttp.web import Request

# No 0/O or 1/I: the code is read off a screen and typed on another.
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 6
_DATA = f"{DOMAIN}_pairing"


@dataclass(frozen=True, slots=True)
class PairedConsole:
    """A console that answered a pairing code."""

    console_id: str
    name: str
    webhook_id: str


class Pairing:
    """Codes waiting for a console, and the webhook that answers them."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Start with nothing waiting."""
        self.hass = hass
        self._waiting: dict[str, asyncio.Future[PairedConsole]] = {}
        self._failures: list[float] = []
        self._registered = False

    @callback
    def start(self) -> tuple[str, asyncio.Future[PairedConsole]]:
        """Create a code and a future that resolves when a console uses it."""
        self._register()
        code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
        while code in self._waiting:  # pragma: no cover - 1 in a billion
            code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
        future: asyncio.Future[PairedConsole] = self.hass.loop.create_future()
        self._waiting[code] = future
        return code, future

    @callback
    def cancel(self, code: str) -> None:
        """Forget a code (setup closed or timed out)."""
        future = self._waiting.pop(code, None)
        if future and not future.done():
            future.cancel()
        if not self._waiting:
            self._unregister()

    @callback
    def _register(self) -> None:
        if self._registered:
            return
        webhook.async_register(
            self.hass,
            DOMAIN,
            "TreadLink Console pairing",
            PAIR_WEBHOOK_ID,
            self._async_handle,
            local_only=True,
            allowed_methods=["POST"],
        )
        self._registered = True

    @callback
    def _unregister(self) -> None:
        if self._registered:
            webhook.async_unregister(self.hass, PAIR_WEBHOOK_ID)
            self._registered = False

    def _too_many_failures(self) -> bool:
        now = time.monotonic()
        self._failures = [t for t in self._failures if now - t < 60]
        return len(self._failures) >= MAX_PAIRING_FAILURES

    async def _async_handle(
        self, hass: HomeAssistant, webhook_id: str, request: Request
    ) -> web.Response:
        if self._too_many_failures():
            return web.json_response(
                {"error": "too_many_attempts"}, status=HTTPStatus.TOO_MANY_REQUESTS
            )
        try:
            body: Any = await request.json()
        except ValueError:
            body = None
        if not isinstance(body, dict):
            return web.json_response(
                {"error": "bad_request"}, status=HTTPStatus.BAD_REQUEST
            )
        code = (
            str(body.get("code", "")).strip().upper().replace(" ", "").replace("-", "")
        )
        console_id = str(body.get("console_id", "")).strip()
        name = str(body.get("name") or "Treadmill").strip()[:50] or "Treadmill"
        if not console_id or len(console_id) > 100:
            return web.json_response(
                {"error": "bad_request"}, status=HTTPStatus.BAD_REQUEST
            )

        future = self._waiting.pop(code, None)
        if future is None or future.done():
            self._failures.append(time.monotonic())
            LOGGER.debug("Pairing attempt with an unknown code")
            return web.json_response(
                {"error": "unknown_code"}, status=HTTPStatus.NOT_FOUND
            )

        paired = PairedConsole(
            console_id=console_id, name=name, webhook_id=webhook.async_generate_id()
        )
        future.set_result(paired)
        if not self._waiting:
            self._unregister()
        LOGGER.info("TreadLink Console %s paired", name)
        return web.json_response({"webhook_id": paired.webhook_id})


@callback
def async_get_pairing(hass: HomeAssistant) -> Pairing:
    """The one Pairing for this Home Assistant."""
    if _DATA not in hass.data:
        hass.data[_DATA] = Pairing(hass)
    return hass.data[_DATA]
