"""Constants for the spotforecast.eu integration."""

from datetime import timedelta
from typing import Final

DOMAIN: Final = "spotforecast"
API_BASE: Final = "https://api.spotforecast.eu"
ATTRIBUTION: Final = "Forecast by spotforecast.eu, market data from ENTSO-E Transparency Platform"

CONF_ZONE: Final = "zone"
CONF_CURRENCY: Final = "currency"
CONF_EXCHANGE_RATE: Final = "exchange_rate"
CONF_SURCHARGE: Final = "surcharge"
CONF_VAT: Final = "vat"
CONF_WINDOW_HOURS: Final = "window_hours"
CONF_LOOKAHEAD_DAYS: Final = "lookahead_days"

DEFAULT_CURRENCY: Final = "EUR"
DEFAULT_WINDOW_HOURS: Final = 3
DEFAULT_LOOKAHEAD_DAYS: Final = 3

# The free plan allows 100 requests a day and the forecast changes once a day. Hourly
# leaves room for several zones on one key.
UPDATE_INTERVAL: Final = timedelta(hours=1)
