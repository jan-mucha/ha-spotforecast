"""Price arithmetic. Pure functions, no Home Assistant in here."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

HOUR = timedelta(hours=1)


@dataclass(frozen=True, slots=True)
class PricePoint:
    """One hour. Prices are EUR/kWh without tax, as the market quotes them."""

    start: datetime
    end: datetime
    price_eur: float
    origin: str


@dataclass(frozen=True, slots=True)
class PriceSettings:
    """What turns a market price into the one on the bill."""

    exchange_rate: float = 1.0
    surcharge: float = 0.0
    vat: float = 0.0

    def final(self, price_eur: float) -> float:
        """Surcharge is per kWh, in the target currency and before VAT."""
        price = (price_eur * self.exchange_rate + self.surcharge) * (1 + self.vat / 100)
        return round(price, 5)


@dataclass(frozen=True, slots=True)
class Window:
    """A run of consecutive hours."""

    start: datetime
    end: datetime
    average_eur: float
    contains_forecast: bool


def current_point(points: Sequence[PricePoint], now: datetime) -> PricePoint | None:
    """Return the hour in progress."""
    return next((p for p in points if p.start <= now < p.end), None)


def cheapest_window(
    points: Sequence[PricePoint], now: datetime, hours: int, lookahead_days: int
) -> Window | None:
    """Return the cheapest consecutive hours that start from now on and end in time.

    Only starts still ahead count, so an automation triggered by the start always fires.
    """
    limit = now + timedelta(days=lookahead_days)
    best: Window | None = None
    for i in range(len(points) - hours + 1):
        run = points[i : i + hours]
        if run[0].start < now or run[-1].end > limit:
            continue
        if run[-1].end - run[0].start != hours * HOUR:  # an hour is missing inside
            continue
        average = sum(p.price_eur for p in run) / hours
        if best is None or average < best.average_eur:
            best = Window(
                run[0].start, run[-1].end, average, any(p.origin == "forecast" for p in run)
            )
    return best
