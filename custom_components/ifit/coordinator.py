"""Receive the console's readings and turn them into state and workouts."""

from __future__ import annotations

from datetime import datetime, timedelta
from http import HTTPStatus
from typing import TYPE_CHECKING, Any

from aiohttp import web

from homeassistant.components import webhook
from homeassistant.const import CONF_WEBHOOK_ID
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    DOMAIN,
    EVENT_WORKOUT_FINISHED,
    LOGGER,
    MAX_STORED_SESSIONS,
    STALE_AFTER,
)
from .models import ConsoleState
from .session import SessionTracker

if TYPE_CHECKING:
    from collections.abc import Callable

    from aiohttp.web import Request

    from .data import IFitConfigEntry
    from .session import WorkoutSession

STORAGE_VERSION = 1
TICK = timedelta(seconds=1)


class IFitCoordinator:
    """
    Receive one TreadLink Console's readings on the entry's webhook.

    The console posts its values every second or so while it is on. Every
    second this integrates distance from the belt speed and feeds the
    workout tracker; once nothing has arrived for ``STALE_AFTER`` seconds
    the treadmill counts as off.
    """

    def __init__(self, hass: HomeAssistant, entry: IFitConfigEntry) -> None:
        """Prepare to receive the console's readings."""
        self.hass = hass
        self.entry = entry
        self.webhook_id: str = entry.data[CONF_WEBHOOK_ID]
        self.state = ConsoleState()
        self.distance_km = 0.0
        self.sessions: list[dict[str, Any]] = []
        self._last_seen: datetime | None = None
        self._last_tick: datetime | None = None
        self._receiving = False
        self._tracker = SessionTracker()
        self._listeners: list[CALLBACK_TYPE] = []
        self._store: Store[list[dict[str, Any]]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}.sessions"
        )

    @property
    def active_session(self) -> dict[str, Any] | None:
        """The workout in progress, if any."""
        return self._tracker.current()

    @property
    def receiving(self) -> bool:
        """Whether the console has broadcast recently (it is on)."""
        return self._receiving

    async def async_start(self) -> None:
        """Load stored workouts and start receiving."""
        self.sessions = await self._store.async_load() or []
        webhook.async_register(
            self.hass,
            DOMAIN,
            self.entry.title,
            self.webhook_id,
            self._async_handle_webhook,
            local_only=True,
            allowed_methods=["POST"],
        )
        self.entry.async_on_unload(
            async_track_time_interval(self.hass, self._async_tick, TICK)
        )

    async def async_shutdown(self) -> None:
        """Stop receiving; save any workout in progress."""
        webhook.async_unregister(self.hass, self.webhook_id)
        self._async_finished(self._tracker.finish())
        await self._store.async_save(self.sessions)

    @callback
    def async_add_listener(self, update: CALLBACK_TYPE) -> Callable[[], None]:
        """Call ``update`` on every change; returns the unsubscribe function."""
        self._listeners.append(update)
        return lambda: self._listeners.remove(update)

    async def _async_handle_webhook(
        self, hass: HomeAssistant, webhook_id: str, request: Request
    ) -> web.Response:
        try:
            payload: Any = await request.json()
        except ValueError:
            payload = None
        if not isinstance(payload, dict):
            return web.json_response(
                {"error": "bad_request"}, status=HTTPStatus.BAD_REQUEST
            )
        self._async_on_payload(payload)
        return web.json_response({"ok": True})

    @callback
    def _async_on_payload(self, payload: dict[str, Any]) -> None:
        self.state = self.state.with_payload(payload)
        self._last_seen = dt_util.utcnow()
        if not self._receiving:
            LOGGER.info("Receiving data from %s", self.entry.title)
            self._receiving = True
            self._last_tick = self._last_seen
        self._async_notify()

    @callback
    def _async_tick(self, now: datetime) -> None:
        if not self._receiving:
            return
        if self._last_seen and (now - self._last_seen).total_seconds() > STALE_AFTER:
            LOGGER.info("No data from %s; treadmill is off", self.entry.title)
            self._receiving = False
            self._async_finished(self._tracker.finish())
            self.state = ConsoleState()
            self.distance_km = 0.0
            self._async_notify()
            return
        speed = self.state.speed_kph or 0.0
        if self._last_tick is not None:
            self.distance_km += speed * (now - self._last_tick).total_seconds() / 3600
        self._last_tick = now
        self._async_finished(
            self._tracker.update(
                now, speed, self.state.incline_percent, self.distance_km
            )
        )
        self._async_notify()

    @callback
    def _async_notify(self) -> None:
        for update in list(self._listeners):
            update()

    @callback
    def _async_finished(self, session: WorkoutSession | None) -> None:
        if session is None:
            return
        self.sessions = [session.as_dict(), *self.sessions][:MAX_STORED_SESSIONS]
        self._store.async_delay_save(lambda: self.sessions, 5)
        self.hass.bus.async_fire(
            EVENT_WORKOUT_FINISHED,
            {
                "entry_id": self.entry.entry_id,
                "name": self.entry.title,
                **session.summary(),
            },
        )
