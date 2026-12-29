"""Sensors for one bidding zone."""

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import (
    ATTRIBUTION,
    CONF_CURRENCY,
    CONF_EXCHANGE_RATE,
    CONF_LOOKAHEAD_DAYS,
    CONF_SURCHARGE,
    CONF_VAT,
    CONF_WINDOW_HOURS,
    DEFAULT_CURRENCY,
    DEFAULT_LOOKAHEAD_DAYS,
    DEFAULT_WINDOW_HOURS,
    DOMAIN,
)
from .coordinator import SpotforecastConfigEntry, SpotforecastCoordinator
from .pricing import PricePoint, PriceSettings, Window, cheapest_window, current_point

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SpotforecastConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the sensors of one zone."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            CurrentPriceSensor(coordinator),
            CheapestWindowSensor(coordinator),
            ForecastIssuedSensor(coordinator),
        ]
    )


class SpotforecastSensor(CoordinatorEntity[SpotforecastCoordinator], SensorEntity):
    """Shared behaviour: one device per zone, refreshed as every hour begins."""

    _attr_attribution = ATTRIBUTION
    _attr_has_entity_name = True

    def __init__(self, coordinator: SpotforecastCoordinator, key: str) -> None:
        """Read the price settings; changing them reloads the entry."""
        super().__init__(coordinator)
        options = coordinator.config_entry.options
        self._settings = PriceSettings(
            options.get(CONF_EXCHANGE_RATE, 1.0),
            options.get(CONF_SURCHARGE, 0.0),
            options.get(CONF_VAT, 0.0),
        )
        self._price_unit = f"{options.get(CONF_CURRENCY, DEFAULT_CURRENCY)}/kWh"
        self._attr_translation_key = key
        self._attr_unique_id = f"{coordinator.zone}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.zone)},
            name=f"Spot price {coordinator.zone}",
            manufacturer="spotforecast.eu",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url="https://spotforecast.eu",
        )
        self._compute()

    async def async_added_to_hass(self) -> None:
        """Prices change on the hour, whenever the last request happened to be."""
        await super().async_added_to_hass()
        self.async_on_remove(
            async_track_time_change(self.hass, self._handle_hour, minute=0, second=0)
        )

    @callback
    def _handle_hour(self, _now: datetime) -> None:
        self._compute()
        self.async_write_ha_state()

    @callback
    def _handle_coordinator_update(self) -> None:
        self._compute()
        super()._handle_coordinator_update()

    def _compute(self) -> None:
        """Derive the state from the series held by the coordinator."""


class CurrentPriceSensor(SpotforecastSensor):
    """Price of the hour in progress, with the whole series as an attribute."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 3
    # A week of hours is more than the recorder accepts in one state.
    _unrecorded_attributes = frozenset({"prices"})

    def __init__(self, coordinator: SpotforecastCoordinator) -> None:
        """Set the unit chosen in the options."""
        self._point: PricePoint | None = None
        super().__init__(coordinator, "current_price")
        self._attr_native_unit_of_measurement = self._price_unit

    def _compute(self) -> None:
        self._point = current_point(self.coordinator.data.points, dt_util.utcnow())
        if self._point is None:
            return
        self._attr_native_value = self._settings.final(self._point.price_eur)
        self._attr_extra_state_attributes = {
            "origin": self._point.origin,
            "prices": [
                {
                    "start": p.start.isoformat(),
                    "end": p.end.isoformat(),
                    "price": self._settings.final(p.price_eur),
                    "origin": p.origin,
                }
                for p in self.coordinator.data.points
                if p.end > self._point.start
            ],
        }

    @property
    def available(self) -> bool:
        """An API outage does not matter while the series still covers this hour."""
        return self._point is not None


class CheapestWindowSensor(SpotforecastSensor):
    """Start of the cheapest consecutive hours ahead."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator: SpotforecastCoordinator) -> None:
        """Start without a window."""
        self._window: Window | None = None
        super().__init__(coordinator, "cheapest_window")

    def _compute(self) -> None:
        now = dt_util.utcnow()
        # A window that has begun stays until it ends. Otherwise the sensor would jump
        # to another one an hour into the charging it has just started.
        if self._window is None or not self._window.start <= now < self._window.end:
            options = self.coordinator.config_entry.options
            self._window = cheapest_window(
                self.coordinator.data.points,
                now,
                int(options.get(CONF_WINDOW_HOURS, DEFAULT_WINDOW_HOURS)),
                int(options.get(CONF_LOOKAHEAD_DAYS, DEFAULT_LOOKAHEAD_DAYS)),
            )

    @property
    def available(self) -> bool:
        """Available as long as there is a window to offer."""
        return self._window is not None

    @property
    def native_value(self) -> datetime | None:
        """Return when the window starts."""
        return self._window.start if self._window else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return the end, the average price and whether it relies on the forecast."""
        if self._window is None:
            return None
        return {
            "end": self._window.end.isoformat(),
            "average_price": self._settings.final(self._window.average_eur),
            "price_unit": self._price_unit,
            "contains_forecast": self._window.contains_forecast,
        }


class ForecastIssuedSensor(SpotforecastSensor):
    """When the forecast in use was made."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: SpotforecastCoordinator) -> None:
        """Set the key."""
        super().__init__(coordinator, "forecast_issued")

    def _compute(self) -> None:
        self._attr_native_value = self.coordinator.data.issued
