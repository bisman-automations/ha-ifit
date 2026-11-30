"""Constants for the iFIT Treadmill integration."""

from logging import Logger, getLogger

LOGGER: Logger = getLogger(__package__)

DOMAIN = "ifit"

CONF_MODEL = "model"
# Option: keep a BLE connection to the treadmill while it is on. The iOS app
# turns this off while it runs a live workout over its own connection.
CONF_HOLD_CONNECTION = "hold_connection"

EVENT_WORKOUT_FINISHED = "ifit_workout_finished"

# Finished workouts kept per treadmill for the app to import.
MAX_STORED_SESSIONS = 100

# Seconds to wait for the first telemetry frame when testing a model in the
# config flow.
TELEMETRY_TIMEOUT = 20

# Minimum seconds between reconnect attempts after a failed connection.
RECONNECT_BACKOFF = 30
