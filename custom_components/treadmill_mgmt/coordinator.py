"""Receive the console's readings and turn them into state and workouts."""

from __future__ import annotations

from datetime import datetime, timedelta
from http import HTTPStatus
from typing import TYPE_CHECKING, Any

from aiohttp import web

from homeassistant.components import webhook
from homeassistant.const import CONF_WEBHOOK_ID
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import (
    async_track_time_change,
    async_track_time_interval,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    CONF_LUBE_HOURS,
    CONF_LUBE_KM,
    CONF_SILENT_DAYS,
    CONSOLE_REPO_URL,
    DEFAULT_LUBE_HOURS,
    DEFAULT_LUBE_KM,
    DEFAULT_SILENT_DAYS,
    DOMAIN,
    EVENT_WORKOUT_FINISHED,
    LOGGER,
    MAX_STORED_SESSIONS,
    STALE_AFTER,
)
from .meter import Meter
from .models import ConsoleState
from .session import SessionTracker
from .stats import local_start

if TYPE_CHECKING:
    from collections.abc import Callable

    from aiohttp.web import Request

    from .data import TreadmillConfigEntry
    from .session import WorkoutSession

STORAGE_VERSION = 1
TICK = timedelta(seconds=1)
SILENCE_CHECK = timedelta(hours=1)
# How often running totals are written to disk at most.
METER_SAVE_DELAY = 60


class TreadmillCoordinator:
    """
    Receive one TreadLink Console's readings on the entry's webhook.

    The console posts its values every second or so while it is on. Every
    second this integrates distance from the belt speed and feeds the
    workout tracker; once nothing has arrived for ``STALE_AFTER`` seconds
    the treadmill counts as off.
    """

    def __init__(self, hass: HomeAssistant, entry: TreadmillConfigEntry) -> None:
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
        self.meter = Meter()
        self._meter_store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, meter_store_key(entry.entry_id)
        )
        self._issue_id = f"console_silent_{entry.entry_id}"

    @property
    def active_session(self) -> dict[str, Any] | None:
        """The workout in progress, if any."""
        return self._tracker.current()

    @property
    def receiving(self) -> bool:
        """Whether the console has broadcast recently (it is on)."""
        return self._receiving

    # Options are read when used, so changing them needs no reload.
    @property
    def silent_days(self) -> float:
        """Days of silence before the repair is raised (0 = never)."""
        return float(self.entry.options.get(CONF_SILENT_DAYS, DEFAULT_SILENT_DAYS))

    @property
    def lube_every_km(self) -> float:
        """Distance between belt lubrications (0 = don't remind)."""
        return float(self.entry.options.get(CONF_LUBE_KM, DEFAULT_LUBE_KM))

    @property
    def lube_every_hours(self) -> float:
        """Belt hours between lubrications (0 = don't remind)."""
        return float(self.entry.options.get(CONF_LUBE_HOURS, DEFAULT_LUBE_HOURS))

    @property
    def lubrication_due(self) -> bool:
        """Whether the belt is due for lubrication."""
        return self.meter.lubrication_due(self.lube_every_km, self.lube_every_hours)

    def distance_since_km(self, start: datetime) -> float:
        """Distance of the workouts that started at or after ``start``, live one included."""
        sessions = list(self.sessions)
        if (active := self.active_session) is not None:
            sessions.append(active)
        return round(
            sum(
                s["distance_km"]
                for s in sessions
                if (begun := dt_util.parse_datetime(s["start"])) is not None
                and begun >= start
            ),
            3,
        )

    @property
    def distance_today_km(self) -> float:
        """Distance walked or run today."""
        return self.distance_since_km(local_start(dt_util.now(), "day"))

    @property
    def distance_this_week_km(self) -> float:
        """Distance walked or run since Monday."""
        return self.distance_since_km(local_start(dt_util.now(), "week"))

    async def async_start(self) -> None:
        """Load stored workouts and totals, and start receiving."""
        self.sessions = await self._store.async_load() or []
        self.meter = Meter.from_dict(await self._meter_store.async_load())
        if self.meter.last_seen is None:
            # Count silence from pairing until the console first sends.
            self.meter.last_seen = dt_util.utcnow().isoformat()
            self._save_meter()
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
        self.entry.async_on_unload(
            async_track_time_interval(
                self.hass, self._async_check_silence, SILENCE_CHECK
            )
        )
        # Today's and this week's distance start again at midnight.
        self.entry.async_on_unload(
            async_track_time_change(
                self.hass, self._async_midnight, hour=0, minute=0, second=0
            )
        )
        self._async_check_silence(dt_util.utcnow())

    async def async_shutdown(self) -> None:
        """Stop receiving; save any workout in progress and the totals."""
        webhook.async_unregister(self.hass, self.webhook_id)
        self._async_finished(self._tracker.finish())
        await self._store.async_save(self.sessions)
        await self._meter_store.async_save(self.meter.as_dict())
        ir.async_delete_issue(self.hass, DOMAIN, self._issue_id)

    @callback
    def async_mark_lubricated(self) -> None:
        """Record that the belt was lubricated now."""
        self.meter.mark_lubricated(dt_util.utcnow())
        self._save_meter(soon=True)
        self._async_notify()

    @callback
    def async_options_updated(self) -> None:
        """Apply changed options (intervals, silence warning)."""
        self._async_check_silence(dt_util.utcnow())
        self._async_notify()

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
        self.meter.last_seen = self._last_seen.isoformat()
        version = payload.get("app_version")
        if isinstance(version, str) and version and version != self.meter.app_version:
            self.meter.app_version = version[:32]
            self._save_meter(soon=True)
        else:
            self._save_meter()
        ir.async_delete_issue(self.hass, DOMAIN, self._issue_id)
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
            seconds = (now - self._last_tick).total_seconds()
            step = speed * seconds / 3600
            self.distance_km += step
            if speed > 0:
                self.meter.odometer_km += step
                self.meter.belt_s += seconds
                self._save_meter()
        self._last_tick = now
        self._async_finished(
            self._tracker.update(
                now, speed, self.state.incline_percent, self.distance_km
            )
        )
        self._async_notify()

    @callback
    def _async_check_silence(self, now: datetime) -> None:
        """Raise a repair when the console has been quiet for too long."""
        days = self.silent_days
        last = self.meter.last_seen_at
        if (
            self._receiving
            or days <= 0
            or last is None
            or now - last < timedelta(days=days)
        ):
            ir.async_delete_issue(self.hass, DOMAIN, self._issue_id)
            return
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            self._issue_id,
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="console_silent",
            translation_placeholders={
                "name": self.entry.title,
                "days": str((now - last).days),
            },
            learn_more_url=f"{CONSOLE_REPO_URL}#install",
        )

    @callback
    def _async_midnight(self, now: datetime) -> None:  # noqa: ARG002
        self._async_notify()

    @callback
    def _save_meter(self, *, soon: bool = False) -> None:
        self._meter_store.async_delay_save(
            self.meter.as_dict, 1 if soon else METER_SAVE_DELAY
        )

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


def meter_store_key(entry_id: str) -> str:
    """Storage key of a treadmill's running totals."""
    return f"{DOMAIN}.{entry_id}.meter"
