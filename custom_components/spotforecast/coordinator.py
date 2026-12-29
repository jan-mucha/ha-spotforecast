"""Polls the API once an hour."""

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import Forecast, SpotforecastAuthError, SpotforecastClient, SpotforecastError
from .const import CONF_ZONE, DOMAIN, UPDATE_INTERVAL

_LOGGER = logging.getLogger(__name__)

type SpotforecastConfigEntry = ConfigEntry[SpotforecastCoordinator]


class SpotforecastCoordinator(DataUpdateCoordinator[Forecast]):
    """Holds the latest series for one zone."""

    config_entry: SpotforecastConfigEntry

    def __init__(self, hass: HomeAssistant, entry: SpotforecastConfigEntry) -> None:
        """Set up polling for the zone of this entry."""
        self.zone: str = entry.data[CONF_ZONE]
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {self.zone}",
            update_interval=UPDATE_INTERVAL,
        )
        self._client = SpotforecastClient(
            async_get_clientsession(hass), entry.data[CONF_API_KEY]
        )

    async def _async_update_data(self) -> Forecast:
        try:
            return await self._client.forecast(self.zone)
        except SpotforecastAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except SpotforecastError as err:
            raise UpdateFailed(str(err)) from err
