"""Constants for the iFIT Treadmill integration."""

from logging import Logger, getLogger

LOGGER: Logger = getLogger(__package__)

DOMAIN = "ifit"

EVENT_WORKOUT_FINISHED = "ifit_workout_finished"

# Seconds to listen for consoles in the config flow.
DISCOVERY_TIMEOUT = 10

# The console counts as off when nothing has arrived for this many seconds.
STALE_AFTER = 30

# Finished workouts kept per treadmill for the app to import.
MAX_STORED_SESSIONS = 100
