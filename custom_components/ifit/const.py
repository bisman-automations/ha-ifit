"""Constants for the iFIT Treadmill integration."""

from logging import Logger, getLogger

LOGGER: Logger = getLogger(__package__)

DOMAIN = "ifit"

CONF_MODEL = "model"

# Seconds to wait for the first telemetry frame when testing a model in the
# config flow.
TELEMETRY_TIMEOUT = 20

# Minimum seconds between reconnect attempts after a failed connection.
RECONNECT_BACKOFF = 30
