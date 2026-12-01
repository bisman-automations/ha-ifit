"""Constants for the Treadmill Mgmt integration."""

from logging import Logger, getLogger

LOGGER: Logger = getLogger(__package__)

DOMAIN = "treadmill_mgmt"

CONF_CONSOLE_ID = "console_id"

EVENT_WORKOUT_FINISHED = "treadmill_mgmt_workout_finished"

# The fixed, local-only webhook the TreadLink Console app pairs through.
PAIR_WEBHOOK_ID = "treadmill_mgmt_pair"

# Seconds a pairing code stays valid while setup waits for the console.
PAIRING_TIMEOUT = 600

# Wrong pairing codes allowed per minute before the pairing webhook refuses.
MAX_PAIRING_FAILURES = 10

# The console counts as off when nothing has arrived for this many seconds.
STALE_AFTER = 30

# Finished workouts kept per treadmill for the app to import.
MAX_STORED_SESSIONS = 100

# Options.
CONF_SILENT_DAYS = "silent_days"
CONF_LUBE_KM = "lube_km"
CONF_LUBE_HOURS = "lube_hours"

# Raise a repair once the console has sent nothing for this many days.
DEFAULT_SILENT_DAYS = 7
# Remind to lubricate the belt after this distance or belt time (0 = off).
DEFAULT_LUBE_KM = 250
DEFAULT_LUBE_HOURS = 50

# Where TreadLink Console is released, for the update entity.
CONSOLE_RELEASES_URL = (
    "https://api.github.com/repos/bisman-automations/treadlink-console/releases/latest"
)
CONSOLE_REPO_URL = "https://github.com/bisman-automations/treadlink-console"
