"""Constants for the iFIT Treadmill integration."""

from logging import Logger, getLogger

LOGGER: Logger = getLogger(__package__)

DOMAIN = "ifit"

CONF_CONSOLE_ID = "console_id"

EVENT_WORKOUT_FINISHED = "ifit_workout_finished"

# The fixed, local-only webhook the TreadLink Console app pairs through.
PAIR_WEBHOOK_ID = "ifit_pair"

# Seconds a pairing code stays valid while setup waits for the console.
PAIRING_TIMEOUT = 600

# Wrong pairing codes allowed per minute before the pairing webhook refuses.
MAX_PAIRING_FAILURES = 10

# The console counts as off when nothing has arrived for this many seconds.
STALE_AFTER = 30

# Finished workouts kept per treadmill for the app to import.
MAX_STORED_SESSIONS = 100
