"""Setup from the user interface."""

from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_API_KEY
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import (
    SpotforecastAuthError,
    SpotforecastClient,
    SpotforecastError,
    SpotforecastRateLimitError,
)
from .const import (
    CONF_CURRENCY,
    CONF_EXCHANGE_RATE,
    CONF_LOOKAHEAD_DAYS,
    CONF_SURCHARGE,
    CONF_VAT,
    CONF_WINDOW_HOURS,
    CONF_ZONE,
    DEFAULT_CURRENCY,
    DEFAULT_LOOKAHEAD_DAYS,
    DEFAULT_WINDOW_HOURS,
    DOMAIN,
)
from .coordinator import SpotforecastConfigEntry

SIGNUP = {"signup_url": "https://spotforecast.eu/en/signup"}
KEY_FIELD = TextSelector(
    TextSelectorConfig(type=TextSelectorType.PASSWORD, autocomplete="off")
)
CURRENCIES = ["EUR", "BGN", "CHF", "CZK", "DKK", "HUF", "NOK", "PLN", "RON", "RSD", "SEK"]


def _number(low: float, high: float, step: float | str) -> NumberSelector:
    return NumberSelector(
        NumberSelectorConfig(min=low, max=high, step=step, mode=NumberSelectorMode.BOX)
    )


OPTIONS_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_CURRENCY, default=DEFAULT_CURRENCY): SelectSelector(
            SelectSelectorConfig(
                options=CURRENCIES, custom_value=True, mode=SelectSelectorMode.DROPDOWN
            )
        ),
        vol.Required(CONF_EXCHANGE_RATE, default=1.0): _number(0.0001, 100000, "any"),
        vol.Required(CONF_SURCHARGE, default=0.0): _number(-10000, 10000, "any"),
        vol.Required(CONF_VAT, default=0.0): _number(0, 100, "any"),
        vol.Required(CONF_WINDOW_HOURS, default=DEFAULT_WINDOW_HOURS): _number(1, 24, 1),
        vol.Required(CONF_LOOKAHEAD_DAYS, default=DEFAULT_LOOKAHEAD_DAYS): _number(1, 7, 1),
    }
)


class SpotforecastConfigFlow(ConfigFlow, domain=DOMAIN):
    """Ask for a key and a zone."""

    VERSION = 1

    def __init__(self) -> None:
        """Zones are fetched when the form opens."""
        self._zones: dict[str, str] = {}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: SpotforecastConfigEntry) -> "OptionsFlow":
        """Return the options flow."""
        return OptionsFlow()

    async def _check(self, api_key: str, zone: str) -> dict[str, str]:
        """Try the key and return form errors, if any."""
        client = SpotforecastClient(async_get_clientsession(self.hass), api_key)
        try:
            await client.forecast(zone)
        except SpotforecastAuthError:
            return {"base": "invalid_auth"}
        except SpotforecastRateLimitError:
            return {"base": "rate_limited"}
        except SpotforecastError:
            return {"base": "cannot_connect"}
        return {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the first step."""
        errors: dict[str, str] = {}
        if user_input is not None:
            api_key, zone = user_input[CONF_API_KEY].strip(), user_input[CONF_ZONE]
            await self.async_set_unique_id(zone)
            self._abort_if_unique_id_configured()
            errors = await self._check(api_key, zone)
            if not errors:
                return self.async_create_entry(
                    title=f"{self._zones.get(zone, zone)} ({zone})",
                    data={CONF_API_KEY: api_key, CONF_ZONE: zone},
                )

        if not self._zones:
            try:
                self._zones = await SpotforecastClient(
                    async_get_clientsession(self.hass)
                ).zones()
            except SpotforecastError:
                return self.async_abort(reason="cannot_connect")

        country = self.hass.config.country
        zone_key = (
            vol.Required(CONF_ZONE, default=country)
            if country in self._zones
            else vol.Required(CONF_ZONE)
        )
        schema = vol.Schema(
            {
                vol.Required(CONF_API_KEY): KEY_FIELD,
                zone_key: SelectSelector(
                    SelectSelectorConfig(
                        options=[
                            SelectOptionDict(value=code, label=f"{name} ({code})")
                            for code, name in sorted(
                                self._zones.items(), key=lambda item: item[1]
                            )
                        ],
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
            }
        )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
            description_placeholders=SIGNUP,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """The key stopped working."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for a new key."""
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input is not None:
            api_key = user_input[CONF_API_KEY].strip()
            errors = await self._check(api_key, entry.data[CONF_ZONE])
            if not errors:
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_API_KEY: api_key}
                )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_API_KEY): KEY_FIELD}),
            errors=errors,
            description_placeholders=SIGNUP,
        )


class OptionsFlow(OptionsFlowWithReload):
    """Currency, surcharge, VAT and the cheapest window."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show and save the options."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                OPTIONS_SCHEMA, self.config_entry.options
            ),
        )
