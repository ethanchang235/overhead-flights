"""Turn raw aircraft states into observer-relative results."""
from dataclasses import asdict, dataclass

from . import geo
from .opensky import AircraftState


@dataclass
class OverheadAircraft:
    icao24: str
    callsign: str | None
    lat: float
    lon: float
    altitude_m: float | None
    velocity_mps: float | None
    heading_deg: float | None
    vertical_rate_mps: float | None
    distance_m: float
    bearing_deg: float
    cardinal: str
    elevation_deg: float | None
    trend: str
    visibility: str


def build_overhead(states: list[AircraftState], lat: float, lon: float, radius_km: float,
                   ground_elevation_m: float = 0.0) -> list[dict]:
    out = []
    for s in states:
        if s.on_ground:
            continue
        dist = geo.haversine_m(lat, lon, s.lat, s.lon)
        if dist > radius_km * 1000:
            continue  # the bbox is rectangular; trim to a circle
        brg = geo.bearing_deg(lat, lon, s.lat, s.lon)
        elev = None
        if s.altitude_m is not None:
            elev = geo.elevation_deg(s.altitude_m - ground_elevation_m, dist)
        if elev is None:
            vis = "unknown"
        elif elev <= 0:
            vis = "below_horizon"
        else:
            vis = "likely_visible"
        out.append(OverheadAircraft(
            icao24=s.icao24, callsign=s.callsign, lat=s.lat, lon=s.lon,
            altitude_m=s.altitude_m, velocity_mps=s.velocity_mps,
            heading_deg=s.heading_deg, vertical_rate_mps=s.vertical_rate_mps,
            distance_m=round(dist), bearing_deg=round(brg, 1), cardinal=geo.cardinal(brg),
            elevation_deg=None if elev is None else round(elev, 1),
            trend=geo.trend(s.vertical_rate_mps), visibility=vis,
        ))
    out.sort(key=lambda a: a.distance_m)
    return [asdict(a) for a in out]
