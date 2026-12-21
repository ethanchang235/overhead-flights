import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import geo
from .config import CACHE_TTL_SEC, DEFAULT_RADIUS_KM, MAX_RADIUS_KM
from .opensky import OpenSkyClient, OpenSkyError
from .sky import build_overhead

STATIC = Path(__file__).resolve().parent.parent / "static"
client: OpenSkyClient
# cache key (rounded cell) -> (fetched_at, states)
_cache: dict[tuple, tuple[float, list]] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    global client
    client = OpenSkyClient()
    yield


app = FastAPI(title="overhead-flights", lifespan=lifespan)


@app.get("/api/sky")
async def sky(lat: float = Query(..., ge=-90, le=90),
              lon: float = Query(..., ge=-180, le=180),
              radius_km: float = Query(DEFAULT_RADIUS_KM, gt=0, le=MAX_RADIUS_KM),
              ground_elevation_m: float = Query(0, ge=-500, le=9000)):
    # Round the location so nearby requests share one upstream call.
    key = (round(lat, 2), round(lon, 2), round(radius_km))
    now = time.time()
    cached = _cache.get(key)
    stale = False
    if cached and now - cached[0] < CACHE_TTL_SEC:
        fetched_at, states = cached
    else:
        try:
            box = geo.bounding_box(key[0], key[1], key[2])
            states = await client.fetch_states(*box)
            fetched_at = now
            _cache[key] = (fetched_at, states)
        except OpenSkyError as e:
            if cached:  # serve last snapshot, flagged stale
                fetched_at, states = cached
                stale = True
            else:
                raise HTTPException(502 if e.status != 429 else 429, str(e),
                                    headers={"Retry-After": str(e.retry_after)} if e.retry_after else None)
    return {
        "generated_at": int(fetched_at),
        "stale": stale,
        "credits_remaining": client.credits_remaining,
        "aircraft": build_overhead(states, lat, lon, radius_km, ground_elevation_m),
    }


@app.get("/")
async def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
