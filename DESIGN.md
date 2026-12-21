# Design

Goal: show what aircraft are flying over your location, where each is coming from and going to, and whether you can see it.

## Decisions

### Data sources
| Need | Source | Notes |
|---|---|---|
| Live positions | **OpenSky** `/states/all` | OAuth2 client credentials only (basic auth removed Mar 2026). ~4,000 credits/day on a free account (unverified; check OpenSky REST docs). Bbox <= 25 sq deg costs 1 credit. 429 returns `X-Rate-Limit-Retry-After-Seconds`. |
| Route (origin/dest), airline | **adsbdb** `GET api.adsbdb.com/v0/callsign/{callsign}` | No key. Verified. Static contributed data, so label as "likely route". Unknown callsigns return 404 `"unknown callsign"` (common for GA/ops flights). |
| Airframe (type, registration, operator) | **adsbdb** `GET api.adsbdb.com/v0/aircraft/{icao24}` | No key. Verified. |
| Position fallback (optional, later) | **adsb.lol** `api.adsb.lol/v2/point/{lat}/{lon}/{radius_nm}` or **adsb.fi** `opendata.adsb.fi/api/v2/lat/{lat}/lon/{lon}/dist/{nm}` | No key, but **500 requests/day** (`x-ratelimit-limit: 500;w=86400`). airplanes.live now requires a paid key, so it is out. |

Why two sources: ADS-B does not broadcast origin/destination, so no free position feed includes routes. OpenSky supplies `icao24` + callsign; the backend uses those to query adsbdb and caches results in SQLite (one lookup per plane).

OpenSky's own `/flights/*` endpoints have estimated airports but cover finished flights with ~1 day delay, so they are not used for live planes.

### Fallback inference (when adsbdb has no route)
Static airport list (OurAirports): low + descending + heading toward an airport = arriving there; low + climbing near an airport = departed from there. Airline from the 3-letter callsign prefix. Always labeled as a guess.

### Credentials
- OpenSky client ID/secret are in `credentials.json` (keys `clientId`, `clientSecret`) in the project root. **Gitignored; never commit.**
- Config loader reads env vars `OPENSKY_CLIENT_ID` / `OPENSKY_CLIENT_SECRET` first, then falls back to `credentials.json`.
- Use GitHub's noreply address as the git commit email if the real one should stay private.

## Stack
- Backend: Python + FastAPI, httpx, SQLite (route/airframe cache)
- Frontend: static HTML/JS, no build step, served by FastAPI
- Streaming: SSE only (no WebSockets)

## Architecture
```
Browser <--SSE--> FastAPI <-- single poller --> OpenSky (OAuth2 token cached/refreshed)
                     |
                     +--> adsbdb lookups (rate-limited, cached in SQLite)
```
- Browsers never call OpenSky; one backend poller fans out snapshots.
- Compute a bbox from (lat, lon, radius_km), accounting for cos(lat) on longitude; keep area <= 25 sq deg.
- Poll only while a client is connected. Default interval 30s, can go faster (5-10s) for short viewing sessions within the credit budget. Cache by rounded location cell; read remaining-credit headers.
- On 429/5xx: exponential backoff with jitter, serve last snapshot with `stale: true`.
- Cache adsbdb results (long TTL for airframes; short negative-cache TTL for unknown callsigns).
- Validate/clamp lat, lon, radius; secrets stay server-side.

## Core math (server-side)
- Haversine distance, initial bearing, cardinal direction.
- Elevation angle = atan((alt - observer_elevation) / ground_distance); on-ground or missing altitude = not overhead.
- Trend from vertical rate with a deadband (|vr| < 0.5 m/s = level).
- Visibility: below horizon, else likely visible (METAR ceiling and window cone are later).
- **Closest-approach prediction** from speed + heading ("nearest in ~3 min, from the west, ~8 km").

## Data model
- `AircraftState`: icao24, callsign, lat, lon, altitude, on_ground, velocity, heading, vertical_rate, last_contact.
- `OverheadAircraft`: state + distance, bearing, cardinal, elevation_deg, trend, visibility, route (origin/dest, source: adsbdb | inferred), airline, type, registration.
- `SkySnapshot`: generated_at, stale, aircraft sorted closest/visible first.

## API
- `GET /api/sky?lat=&lon=&radius_km=&units=` current snapshot
- `GET /api/sky/stream?...` SSE snapshots + heartbeat
- `GET /api/aircraft/{icao24}` cached details

## Frontend
Aircraft list (callsign, airline/type, route, distance, bearing, altitude, speed, trend, visibility) plus a polar sky plot. Controls: geolocation or pinned spot, radius, units (aviation/imperial/metric). Empty-sky state, stale banner, pause when tab hidden.

## Build order
1. **Slice 1:** OpenSky client + OAuth, bbox/distance/bearing/elevation math with tests, `GET /api/sky`, minimal list UI.
2. **Slice 2:** adsbdb route/airframe enrichment + SQLite cache, backoff/stale fallback, SSE, units toggle.
3. **Slice 3:** polar sky plot, closest-approach prediction, inferred-route fallback, quiet-sky state.
4. **Slice 4:** sighting history log, optional adsb.lol/adsb.fi fallback, hosting prep (revisit volunteer-feed terms before going public).

## Out of scope for v1
Gate/delay schedules, accounts, AR/sensor fusion, METAR ceiling, anomaly detection, window cone.
