"""Keep a BLE connection to the treadmill while it is switched on."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

from ifit_ble import PROFILES, IFitError, IFitTreadmill, TreadmillState

from homeassistant.components import bluetooth
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    CONF_HOLD_CONNECTION,
    CONF_MODEL,
    DOMAIN,
    EVENT_WORKOUT_FINISHED,
    LOGGER,
    MAX_STORED_SESSIONS,
    RECONNECT_BACKOFF,
)
from .session import SessionTracker

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any

    from .data import IFitConfigEntry
    from .session import WorkoutSession

STORAGE_VERSION = 1


class IFitCoordinator:
    """
    Connect when the treadmill advertises, and push its telemetry to entities.

    The treadmill is usually switched off, so setup never waits for it:
    entities stay unavailable until it shows up, and come back each time it
    is switched on.
    """

    def __init__(self, hass: HomeAssistant, entry: IFitConfigEntry) -> None:
        """Prepare to watch for the treadmill of ``entry``."""
        self.hass = hass
        self.entry = entry
        self.address: str = entry.unique_id  # type: ignore[assignment]
        self.profile = PROFILES[entry.data[CONF_MODEL]]
        self._treadmill: IFitTreadmill | None = None
        self._listeners: list[CALLBACK_TYPE] = []
        self._connecting = False
        self._last_attempt = 0.0
        self._was_connected = False
        self._tracker = SessionTracker()
        self._store: Store[list[dict[str, Any]]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}.sessions"
        )
        self.sessions: list[dict[str, Any]] = []

    async def async_load(self) -> None:
        """Load the stored workout history."""
        self.sessions = await self._store.async_load() or []

    @property
    def hold_connection(self) -> bool:
        """Whether Home Assistant should connect while the treadmill is on."""
        return self.entry.options.get(CONF_HOLD_CONNECTION, True)

    async def async_set_hold_connection(self, hold: bool) -> None:  # noqa: FBT001
        """Hold, or release, the BLE connection to the treadmill."""
        self.hass.config_entries.async_update_entry(
            self.entry, options={**self.entry.options, CONF_HOLD_CONNECTION: hold}
        )
        if hold:
            self._last_attempt = 0.0
            if info := bluetooth.async_last_service_info(
                self.hass, self.address, connectable=True
            ):
                self._async_on_advertisement(
                    info, bluetooth.BluetoothChange.ADVERTISEMENT
                )
        elif self._treadmill is not None:
            await self._treadmill.disconnect()
        self._async_notify()

    @property
    def connected(self) -> bool:
        """Whether Home Assistant holds a connection to the treadmill."""
        return self._treadmill is not None and self._treadmill.is_connected

    @property
    def state(self) -> TreadmillState | None:
        """Latest telemetry, or None while disconnected."""
        return self._treadmill.state if self.connected and self._treadmill else None

    @property
    def distance_km(self) -> float | None:
        """Distance covered since the treadmill connected."""
        return self._treadmill.distance_km if self._treadmill else None

    @callback
    def async_start(self) -> CALLBACK_TYPE:
        """Watch for the treadmill; returns the function that stops watching."""
        return bluetooth.async_register_callback(
            self.hass,
            self._async_on_advertisement,
            {"address": self.address, "connectable": True},
            bluetooth.BluetoothScanningMode.ACTIVE,
        )

    async def async_shutdown(self) -> None:
        """Release the BLE connection so other apps can connect."""
        if self._treadmill is not None:
            await self._treadmill.disconnect()
        self._async_finished(self._tracker.finish())
        await self._store.async_save(self.sessions)

    @callback
    def async_add_listener(self, update: CALLBACK_TYPE) -> Callable[[], None]:
        """Call ``update`` on every change; returns the unsubscribe function."""
        self._listeners.append(update)
        return lambda: self._listeners.remove(update)

    @callback
    def _async_on_advertisement(
        self,
        service_info: bluetooth.BluetoothServiceInfoBleak,
        _change: bluetooth.BluetoothChange,
    ) -> None:
        if self._treadmill is None:
            self._treadmill = IFitTreadmill(service_info.device, self.profile)
            self._treadmill.register_callback(self._async_on_treadmill_update)
        else:
            self._treadmill.set_ble_device(service_info.device)
        if not self.hold_connection or self.connected or self._connecting:
            return
        if time.monotonic() - self._last_attempt < RECONNECT_BACKOFF:
            return
        self._connecting = True
        self._last_attempt = time.monotonic()
        self.entry.async_create_background_task(
            self.hass, self._async_connect(), "ifit connect"
        )

    async def _async_connect(self) -> None:
        if self._treadmill is None:
            return
        try:
            await self._treadmill.connect()
        except IFitError:
            LOGGER.debug("Could not connect to %s", self.address, exc_info=True)
        finally:
            self._connecting = False

    @callback
    def _async_on_treadmill_update(self) -> None:
        connected = self.connected
        if connected != self._was_connected:
            self._was_connected = connected
            if connected:
                LOGGER.info("Connected to %s (%s)", self.entry.title, self.address)
            else:
                LOGGER.info("Lost connection to %s", self.entry.title)
                # Distance restarts with each connection, so a workout cannot
                # carry over a disconnect.
                self._async_finished(self._tracker.finish())
                # Let the next identical advertisement reach us again.
                bluetooth.async_clear_advertisement_history(self.hass, self.address)
        if connected and (state := self.state) is not None:
            self._async_finished(
                self._tracker.update(
                    dt_util.utcnow(),
                    state.speed_kph,
                    state.incline_percent,
                    self.distance_km or 0.0,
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
                "model": self.profile.key,
                **session.summary(),
            },
        )
