"""Keep a BLE connection to the treadmill while it is switched on."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

from homeassistant.components import bluetooth
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from ifit_ble import PROFILES, IFitError, IFitTreadmill, TreadmillState

from .const import CONF_MODEL, LOGGER, RECONNECT_BACKOFF

if TYPE_CHECKING:
    from collections.abc import Callable

    from .data import IFitConfigEntry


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
        if self.connected or self._connecting:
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
                # Let the next identical advertisement reach us again.
                bluetooth.async_clear_advertisement_history(self.hass, self.address)
        for update in list(self._listeners):
            update()
