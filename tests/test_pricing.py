from datetime import timedelta

import pytest

from custom_components.spotforecast.api import parse_forecast
from custom_components.spotforecast.pricing import (
    PriceSettings,
    cheapest_window,
    current_point,
)

from .conftest import NOW, VALUES, payload

POINTS = parse_forecast(payload(VALUES)).points
HOUR = timedelta(hours=1)
TOP = NOW.replace(minute=0)


def test_cents_become_euros():
    assert POINTS[0].price_eur == pytest.approx(0.20)


def test_final_price_applies_rate_then_surcharge_then_vat():
    assert PriceSettings(24.5, 2.0, 21).final(0.10) == pytest.approx((2.45 + 2.0) * 1.21)


def test_negative_prices_survive():
    assert PriceSettings().final(-0.05) == pytest.approx(-0.05)


def test_current_point_is_the_hour_in_progress():
    assert current_point(POINTS, NOW).start == TOP
    assert current_point(POINTS, TOP + HOUR).start == TOP + HOUR


def test_current_point_missing_when_data_ran_out():
    assert current_point(POINTS, NOW + timedelta(days=3)) is None


def test_cheapest_window():
    window = cheapest_window(POINTS, NOW, 3, 3)
    assert (window.start, window.end) == (TOP + 4 * HOUR, TOP + 7 * HOUR)
    assert window.average_eur == pytest.approx(0.03)
    assert window.contains_forecast is True


def test_window_never_starts_in_the_past():
    points = parse_forecast(payload([1.0, 50.0, 40.0, 60.0])).points
    assert cheapest_window(points, NOW, 1, 3).start == TOP + 2 * HOUR


def test_window_must_end_within_lookahead():
    points = parse_forecast(payload([10.0] * 30 + [1.0] * 3)).points
    assert cheapest_window(points, NOW, 3, 1).start == TOP + HOUR
    assert cheapest_window(points, NOW, 3, 2).start == TOP + 30 * HOUR


def test_window_does_not_bridge_a_gap():
    raw = payload([50.0, 1.0, 1.0, 1.0, 9.0, 9.0, 9.0])
    del raw["prices"][2]
    window = cheapest_window(parse_forecast(raw).points, NOW, 3, 3)
    assert window.start == TOP + 3 * HOUR


def test_window_longer_than_data():
    assert cheapest_window(POINTS, NOW, 24, 3) is None
