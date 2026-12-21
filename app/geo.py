"""Observer-relative spatial math. Pure functions, no I/O."""
import math

EARTH_RADIUS_M = 6_371_000.0
CARDINALS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
             "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]


def bounding_box(lat: float, lon: float, radius_km: float):
    """(lamin, lomin, lamax, lomax) covering radius_km around the point."""
    dlat = math.degrees(radius_km * 1000 / EARTH_RADIUS_M)
    coslat = max(math.cos(math.radians(lat)), 0.01)
    dlon = dlat / coslat
    return (max(lat - dlat, -90.0), max(lon - dlon, -180.0),
            min(lat + dlat, 90.0), min(lon + dlon, 180.0))


def haversine_m(lat1, lon1, lat2, lon2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


def bearing_deg(lat1, lon1, lat2, lon2) -> float:
    """Initial compass bearing from point 1 to point 2, 0-360."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def cardinal(bearing: float) -> str:
    return CARDINALS[int((bearing % 360) / 22.5 + 0.5) % 16]


def elevation_deg(height_above_observer_m: float, ground_distance_m: float) -> float:
    """Angle above the horizon (negative = below). Flat-earth approximation."""
    return math.degrees(math.atan2(height_above_observer_m, ground_distance_m))


def trend(vertical_rate_mps: float | None, deadband: float = 0.5) -> str:
    if vertical_rate_mps is None:
        return "unknown"
    if vertical_rate_mps > deadband:
        return "climbing"
    if vertical_rate_mps < -deadband:
        return "descending"
    return "level"
