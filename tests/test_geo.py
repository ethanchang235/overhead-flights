import math

import pytest

from app import geo
from app.opensky import parse_state
from app.sky import build_overhead
from app.opensky import AircraftState


def test_haversine_known_distance():
    # SFO -> LAX is ~543 km
    d = geo.haversine_m(37.6189, -122.3750, 33.9416, -118.4085)
    assert 538_000 < d < 548_000


def test_haversine_zero():
    assert geo.haversine_m(10, 10, 10, 10) == 0


@pytest.mark.parametrize("target,expected", [
    ((1, 0), 0), ((0, 1), 90), ((-1, 0), 180), ((0, -1), 270)])
def test_bearing_cardinal_directions(target, expected):
    assert geo.bearing_deg(0, 0, *target) == pytest.approx(expected, abs=0.01)


def test_cardinal_labels():
    assert geo.cardinal(0) == "N"
    assert geo.cardinal(359) == "N"
    assert geo.cardinal(45) == "NE"
    assert geo.cardinal(180) == "S"
    assert geo.cardinal(270) == "W"


def test_elevation_angle():
    assert geo.elevation_deg(1000, 1000) == pytest.approx(45)
    assert geo.elevation_deg(1000, 0) == pytest.approx(90)
    assert geo.elevation_deg(-500, 1000) < 0


def test_trend_deadband():
    assert geo.trend(None) == "unknown"
    assert geo.trend(0.3) == "level"
    assert geo.trend(-0.3) == "level"
    assert geo.trend(2) == "climbing"
    assert geo.trend(-2) == "descending"


def test_bounding_box_contains_radius_and_widens_with_latitude():
    lamin, lomin, lamax, lomax = geo.bounding_box(0, 0, 50)
    assert lamax - lamin == pytest.approx(2 * 50 / 111.19, rel=0.01)
    _, lomin60, _, lomax60 = geo.bounding_box(60, 0, 50)
    assert (lomax60 - lomin60) > (lomax - lomin) * 1.9  # ~1/cos(60) = 2x


def test_bounding_box_clamped():
    lamin, lomin, lamax, lomax = geo.bounding_box(89.9, 179.9, 100)
    assert lamax <= 90 and lomax <= 180


def _vec(overrides=None):
    kw = overrides or {}
    s = [None] * 17
    s[0], s[1], s[4], s[5], s[6] = "abc123", "UAL1  ", 1, -122.0, 37.0
    s[7], s[8], s[9], s[10], s[11], s[13] = 3000, False, 200, 90, 5, None
    for k, v in kw.items():
        s[k] = v
    return s


def test_parse_state_normalizes():
    a = parse_state(_vec())
    assert a.callsign == "UAL1" and a.altitude_m == 3000 and a.icao24 == "abc123"


def test_parse_state_prefers_geometric_altitude():
    assert parse_state(_vec()).altitude_m == 3000
    s = _vec(); s[13] = 3100
    assert parse_state(s).altitude_m == 3100


def test_parse_state_drops_missing_position():
    assert parse_state(_vec({5: None})) is None


def test_build_overhead_filters_and_sorts():
    def ac(icao, lat, lon, alt, ground=False):
        return AircraftState(icao, icao, lat, lon, alt, ground, 200, 90, 0, 1)
    states = [
        ac("far", 37.0, -121.0, 5000),         # ~89 km, outside 40 km radius
        ac("near", 37.01, -122.0, 5000),       # ~1.1 km
        ac("mid", 37.1, -122.0, 5000),         # ~11 km
        ac("gnd", 37.0, -122.0, 0, ground=True),
    ]
    res = build_overhead(states, 37.0, -122.0, 40)
    assert [r["icao24"] for r in res] == ["near", "mid"]
    assert res[0]["visibility"] == "likely_visible" and res[0]["cardinal"] == "N"
