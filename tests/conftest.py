"""Shared fixtures. No test talks to the real API."""

from datetime import UTC, datetime, timedelta

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.spotforecast.const import API_BASE, DOMAIN

NOW = datetime(2026, 12, 29, 10, 20, tzinfo=UTC)
TOP = NOW.replace(minute=0)
FORECAST_URL = f"{API_BASE}/v1/integrations/home-assistant?zone=CZ"
ZONES_URL = f"{API_BASE}/v1/zones"
ZONES = {
    "zones": [
        {"code": "CZ", "name": "Czech Republic", "has_forecast": True},
        {"code": "DE", "name": "Germany-Luxembourg", "has_forecast": True},
        {"code": "CH", "name": "Switzerland", "has_forecast": False},
    ]
}


def iso(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def payload(values: list[float], start: datetime = TOP) -> dict:
    """The endpoint's answer: hourly values in ct/kWh, forecast from the fifth hour on."""
    return {
        "zone": "CZ",
        "as_of_utc": "2026-12-28T13:00:00Z",
        "unit": "ct/kWh",
        "current_price": values[0],
        "prices": [
            {
                "start": iso(start + timedelta(hours=i)),
                "end": iso(start + timedelta(hours=i + 1)),
                "value": value,
                "origin": "market" if i < 4 else "forecast",
            }
            for i, value in enumerate(values)
        ],
        "attribution": {"text": "x"},
    }


VALUES = [20.0, 18.0, 16.0, 14.0, 4.0, 2.0, 3.0, 12.0, 15.0, 19.0]


@pytest.fixture(autouse=True)
def _enable(enable_custom_integrations):
    """Let Home Assistant load the integration from this repository."""


@pytest.fixture
def entry(hass) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="CZ",
        unique_id="CZ",
        data={"api_key": "test-key", "zone": "CZ"},
    )
    entry.add_to_hass(hass)
    return entry
