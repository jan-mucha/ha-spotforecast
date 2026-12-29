from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.spotforecast.const import DOMAIN

from .conftest import FORECAST_URL, VALUES, ZONES, ZONES_URL, payload

INPUT = {"api_key": " good-key ", "zone": "CZ"}


async def _start(hass):
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )


async def test_creates_entry(hass, aioclient_mock: AiohttpClientMocker):
    aioclient_mock.get(ZONES_URL, json=ZONES)
    aioclient_mock.get(FORECAST_URL, json=payload(VALUES))
    result = await _start(hass)
    assert result["type"] is FlowResultType.FORM
    options = result["data_schema"].schema["zone"].config["options"]
    assert [o["value"] for o in options] == ["CZ", "DE"]  # CH has no forecast

    result = await hass.config_entries.flow.async_configure(result["flow_id"], INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {"api_key": "good-key", "zone": "CZ"}
    forecast_calls = [c for c in aioclient_mock.mock_calls if "home-assistant" in str(c[1])]
    assert forecast_calls[0][3]["X-API-Key"] == "good-key"


async def test_wrong_key_then_recovers(hass, aioclient_mock: AiohttpClientMocker):
    aioclient_mock.get(ZONES_URL, json=ZONES)
    aioclient_mock.get(FORECAST_URL, status=401)
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], INPUT)
    assert result["errors"] == {"base": "invalid_auth"}

    aioclient_mock.clear_requests()
    aioclient_mock.get(FORECAST_URL, json=payload(VALUES))
    result = await hass.config_entries.flow.async_configure(result["flow_id"], INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_rate_limit_and_outage_are_told_apart(hass, aioclient_mock: AiohttpClientMocker):
    aioclient_mock.get(ZONES_URL, json=ZONES)
    result = await _start(hass)
    for status, error in ((429, "rate_limited"), (500, "cannot_connect")):
        aioclient_mock.clear_requests()
        aioclient_mock.get(FORECAST_URL, status=status)
        result = await hass.config_entries.flow.async_configure(result["flow_id"], INPUT)
        assert result["errors"] == {"base": error}


async def test_zones_unreachable(hass, aioclient_mock: AiohttpClientMocker):
    aioclient_mock.get(ZONES_URL, status=503)
    result = await _start(hass)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "cannot_connect"


async def test_same_zone_twice(hass, entry, aioclient_mock: AiohttpClientMocker):
    aioclient_mock.get(ZONES_URL, json=ZONES)
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], INPUT)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_reauth_replaces_key(hass, entry, aioclient_mock: AiohttpClientMocker):
    aioclient_mock.get(FORECAST_URL, json=payload(VALUES))
    result = await entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"api_key": "new-key"}
    )
    await hass.async_block_till_done()
    assert result["reason"] == "reauth_successful"
    assert entry.data["api_key"] == "new-key"


async def test_options(hass, entry, aioclient_mock: AiohttpClientMocker):
    aioclient_mock.get(FORECAST_URL, json=payload(VALUES))
    await hass.config_entries.async_setup(entry.entry_id)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "currency": "CZK",
            "exchange_rate": 24.5,
            "surcharge": 0,
            "vat": 0,
            "window_hours": 2,
            "lookahead_days": 3,
        },
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["window_hours"] == 2
