"""Electricity price forecast from spotforecast.eu."""

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .coordinator import SpotforecastConfigEntry, SpotforecastCoordinator

PLATFORMS = [Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: SpotforecastConfigEntry) -> bool:
    """Set up one zone."""
    coordinator = SpotforecastCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: SpotforecastConfigEntry) -> bool:
    """Unload one zone."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
