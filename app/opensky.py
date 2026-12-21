"""OpenSky client: OAuth2 client-credentials token + /states/all."""
import time
from dataclasses import dataclass

import httpx

from .config import load_opensky_credentials

TOKEN_URL = ("https://auth.opensky-network.org/auth/realms/opensky-network"
             "/protocol/openid-connect/token")
STATES_URL = "https://opensky-network.org/api/states/all"


class OpenSkyError(Exception):
    def __init__(self, msg: str, status: int | None = None, retry_after: int | None = None):
        super().__init__(msg)
        self.status = status
        self.retry_after = retry_after


@dataclass
class AircraftState:
    icao24: str
    callsign: str | None
    lat: float
    lon: float
    altitude_m: float | None  # geometric if available, else barometric
    on_ground: bool
    velocity_mps: float | None
    heading_deg: float | None
    vertical_rate_mps: float | None
    last_contact: int | None


def parse_state(s: list) -> AircraftState | None:
    """Normalize one OpenSky state vector; None if it has no usable position."""
    lon, lat = s[5], s[6]
    if lat is None or lon is None:
        return None
    return AircraftState(
        icao24=s[0],
        callsign=(s[1] or "").strip() or None,
        lat=lat, lon=lon,
        altitude_m=s[13] if s[13] is not None else s[7],
        on_ground=bool(s[8]),
        velocity_mps=s[9], heading_deg=s[10], vertical_rate_mps=s[11],
        last_contact=s[4],
    )


class OpenSkyClient:
    def __init__(self, http: httpx.AsyncClient | None = None):
        self._http = http or httpx.AsyncClient(timeout=15)
        self._creds = load_opensky_credentials()
        self._token: str | None = None
        self._token_expiry = 0.0
        self.credits_remaining: int | None = None

    async def _get_token(self) -> str | None:
        if self._creds is None:
            return None  # anonymous (very limited)
        if self._token and time.time() < self._token_expiry - 30:
            return self._token
        r = await self._http.post(TOKEN_URL, data={
            "grant_type": "client_credentials",
            "client_id": self._creds[0],
            "client_secret": self._creds[1],
        })
        if r.status_code != 200:
            raise OpenSkyError(f"token request failed ({r.status_code})", r.status_code)
        body = r.json()
        self._token = body["access_token"]
        self._token_expiry = time.time() + float(body.get("expires_in", 300))
        return self._token

    async def fetch_states(self, lamin, lomin, lamax, lomax) -> list[AircraftState]:
        headers = {}
        token = await self._get_token()
        if token:
            headers["Authorization"] = f"Bearer {token}"
        params = {"lamin": lamin, "lomin": lomin, "lamax": lamax, "lomax": lomax}
        r = await self._http.get(STATES_URL, params=params, headers=headers)
        rem = r.headers.get("X-Rate-Limit-Remaining")
        if rem is not None and rem.isdigit():
            self.credits_remaining = int(rem)
        if r.status_code == 401:
            self._token = None  # force refresh next time
        if r.status_code != 200:
            ra = r.headers.get("X-Rate-Limit-Retry-After-Seconds")
            raise OpenSkyError(f"states request failed ({r.status_code})", r.status_code,
                               int(ra) if ra and ra.isdigit() else None)
        states = (r.json().get("states")) or []
        return [a for a in (parse_state(s) for s in states) if a is not None]
