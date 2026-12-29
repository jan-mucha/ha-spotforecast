"""Diagnostics, without the API key."""

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant

from .coordinator import SpotforecastConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: SpotforecastConfigEntry
) -> dict[str, Any]:
    """Describe the entry and the data it holds."""
    data = entry.runtime_data.data
    return {
        "data": async_redact_data(entry.data, {CONF_API_KEY}),
        "options": dict(entry.options),
        "last_update_success": entry.runtime_data.last_update_success,
        "issued": data.issued.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "points": len(data.points),
        "first": data.points[0].start.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "last": data.points[-1].end.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
