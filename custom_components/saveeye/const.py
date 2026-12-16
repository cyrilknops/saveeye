"""Constants for the SaveEye integration."""

from typing import Final

DOMAIN: Final = "saveeye"
CONF_TOPIC: Final = "topic"
DEFAULT_TOPIC: Final = "saveeye/telemetry"
# No message for this long: the sensors are unavailable
STALE_AFTER: Final = 300  # seconds
