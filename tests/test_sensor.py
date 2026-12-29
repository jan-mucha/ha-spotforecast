from datetime import timedelta

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.spotforecast.const import DOMAIN
from custom_components.spotforecast.diagnostics import async_get_config_entry_diagnostics

from .conftest import FORECAST_URL, NOW, VALUES, iso, payload

TOP = NOW.replace(minute=0)


def state(hass, key):
    entity_id = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, f"CZ_{key}")
    return hass.states.get(entity_id)


async def setup(hass, entry):
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def move(hass, freezer, moment):
    freezer.move_to(moment)
    async_fire_time_changed(hass, moment)
    await hass.async_block_till_done(wait_background_tasks=True)


@pytest.fixture(autouse=True)
def _now(freezer):
    freezer.move_to(NOW)


async def test_price_in_euros_by_default(hass, entry, aioclient_mock):
    aioclient_mock.get(FORECAST_URL, json=payload(VALUES))
    await setup(hass, entry)
    price = state(hass, "current_price")
    assert float(price.state) == pytest.approx(0.2)
    assert price.attributes["unit_of_measurement"] == "EUR/kWh"
    assert price.attributes["origin"] == "market"
    assert len(price.attributes["prices"]) == len(VALUES)
    assert price.attributes["prices"][4] == {
        "start": (TOP + timedelta(hours=4)).isoformat(),
        "end": (TOP + timedelta(hours=5)).isoformat(),
        "price": 0.04,
        "origin": "forecast",
    }


async def test_options_reach_state_and_attributes(hass, entry, aioclient_mock):
    aioclient_mock.get(FORECAST_URL, json=payload(VALUES))
    hass.config_entries.async_update_entry(
        entry, options={"currency": "CZK", "exchange_rate": 24.5, "surcharge": 1.0, "vat": 21}
    )
    await setup(hass, entry)
    price = state(hass, "current_price")
    assert float(price.state) == pytest.approx((0.2 * 24.5 + 1) * 1.21)
    assert price.attributes["unit_of_measurement"] == "CZK/kWh"
    assert price.attributes["prices"][0]["price"] == pytest.approx(7.139)


async def test_price_turns_with_the_hour_even_when_api_is_down(
    hass, entry, aioclient_mock, freezer
):
    aioclient_mock.get(FORECAST_URL, json=payload(VALUES))
    await setup(hass, entry)
    aioclient_mock.clear_requests()
    aioclient_mock.get(FORECAST_URL, status=500)
    await move(hass, freezer, TOP + timedelta(hours=1))
    assert float(state(hass, "current_price").state) == pytest.approx(0.18)
    await move(hass, freezer, TOP + timedelta(hours=2, minutes=1))
    assert float(state(hass, "current_price").state) == pytest.approx(0.16)
    await move(hass, freezer, TOP + timedelta(hours=11))
    assert state(hass, "current_price").state == "unavailable"


async def test_cheapest_window_holds_while_running(hass, entry, aioclient_mock, freezer):
    aioclient_mock.get(FORECAST_URL, json=payload(VALUES))
    await setup(hass, entry)
    start = TOP + timedelta(hours=4)
    window = state(hass, "cheapest_window")
    assert window.state == start.isoformat()
    assert window.attributes["end"] == (start + timedelta(hours=3)).isoformat()
    assert window.attributes["average_price"] == pytest.approx(0.03)

    await move(hass, freezer, start + timedelta(hours=1, seconds=1))
    assert state(hass, "cheapest_window").state == start.isoformat()
    await move(hass, freezer, start + timedelta(hours=3, seconds=1))
    assert state(hass, "cheapest_window").state != start.isoformat()


async def test_forecast_issued(hass, entry, aioclient_mock):
    aioclient_mock.get(FORECAST_URL, json=payload(VALUES))
    await setup(hass, entry)
    assert state(hass, "forecast_issued").state == "2026-12-28T13:00:00+00:00"


async def test_revoked_key_asks_for_a_new_one(hass, entry, aioclient_mock):
    aioclient_mock.get(FORECAST_URL, status=401)
    await setup(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert [f["context"]["source"] for f in flows] == ["reauth"]


@pytest.mark.parametrize("broken", [{"unit": "EUR/MWh"}, {"prices": [{}]}, {"prices": []}])
async def test_unexpected_answer_is_retried_not_shown(hass, entry, aioclient_mock, broken):
    aioclient_mock.get(FORECAST_URL, json=payload(VALUES) | broken)
    await setup(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_polls_hourly(hass, entry, aioclient_mock, freezer):
    """The free plan allows 100 requests a day."""
    aioclient_mock.get(FORECAST_URL, json=payload(VALUES))
    await setup(hass, entry)
    for minutes in range(1, 180):
        await move(hass, freezer, NOW + timedelta(minutes=minutes))
    assert 3 <= aioclient_mock.call_count <= 4


async def test_unload_and_diagnostics(hass, entry, aioclient_mock):
    aioclient_mock.get(FORECAST_URL, json=payload(VALUES))
    await setup(hass, entry)
    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    assert "test-key" not in str(diagnostics)
    assert diagnostics["points"] == len(VALUES)
    assert diagnostics["first"] == iso(TOP)
    assert await hass.config_entries.async_unload(entry.entry_id)
