"""Client for the spotforecast.eu API."""

from dataclasses import dataclass
from datetime import datetime
from http import HTTPStatus
from typing import Any

from aiohttp import ClientError, ClientSession, ClientTimeout

from .const import API_BASE
from .pricing import PricePoint

TIMEOUT = ClientTimeout(total=30)


class SpotforecastError(Exception):
    """The API could not be reached or answered something unexpected."""


class SpotforecastAuthError(SpotforecastError):
    """The key is missing, wrong or revoked."""


class SpotforecastRateLimitError(SpotforecastError):
    """The daily request limit of the plan is used up."""


@dataclass(frozen=True, slots=True)
class Forecast:
    """Market prices as far as they are known, forecast beyond."""

    issued: datetime
    points: tuple[PricePoint, ...]


def _instant(value: str) -> datetime:
    moment = datetime.fromisoformat(value)
    if moment.tzinfo is None:
        raise ValueError(f"timestamp without time zone: {value}")
    return moment


def parse_forecast(body: Any) -> Forecast:
    """Read the endpoint's answer, refusing anything that is not what we expect."""
    try:
        if body["unit"] != "ct/kWh":
            raise SpotforecastError(f"Unexpected unit {body['unit']}")
        points = tuple(
            PricePoint(
                start=_instant(p["start"]),
                end=_instant(p["end"]),
                price_eur=float(p["value"]) / 100,
                origin=str(p["origin"]),
            )
            for p in body["prices"]
        )
        issued = _instant(body["as_of_utc"])
    except (KeyError, TypeError, ValueError) as err:
        raise SpotforecastError(f"Unexpected answer: {err!r}") from err
    if not points:
        raise SpotforecastError("The answer contains no prices")
    return Forecast(issued, tuple(sorted(points, key=lambda p: p.start)))


class SpotforecastClient:
    """Thin wrapper over two endpoints."""

    def __init__(self, session: ClientSession, api_key: str | None = None) -> None:
        """Without a key only the public list of zones is available."""
        self._session = session
        self._headers = {"X-API-Key": api_key} if api_key else {}

    async def _get(self, path: str, params: dict[str, str] | None = None) -> Any:
        try:
            async with self._session.get(
                f"{API_BASE}{path}", params=params, headers=self._headers, timeout=TIMEOUT
            ) as response:
                if response.status in (HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN):
                    raise SpotforecastAuthError("The API key was refused")
                if response.status == HTTPStatus.TOO_MANY_REQUESTS:
                    raise SpotforecastRateLimitError("Daily request limit reached")
                response.raise_for_status()
                return await response.json()
        except (ClientError, TimeoutError, ValueError) as err:
            raise SpotforecastError(f"Request failed: {err!r}") from err

    async def zones(self) -> dict[str, str]:
        """Return code and name of every zone that has a forecast."""
        body = await self._get("/v1/zones")
        try:
            return {z["code"]: z["name"] for z in body["zones"] if z["has_forecast"]}
        except (KeyError, TypeError) as err:
            raise SpotforecastError(f"Unexpected answer: {err!r}") from err

    async def forecast(self, zone: str) -> Forecast:
        """Return hourly prices for a zone, from the current hour on."""
        return parse_forecast(
            await self._get("/v1/integrations/home-assistant", {"zone": zone})
        )
