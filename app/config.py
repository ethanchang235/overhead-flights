"""Settings: env vars first, then credentials.json in the project root."""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_opensky_credentials() -> tuple[str, str] | None:
    cid = os.environ.get("OPENSKY_CLIENT_ID")
    secret = os.environ.get("OPENSKY_CLIENT_SECRET")
    if cid and secret:
        return cid, secret
    path = ROOT / "credentials.json"
    if path.exists():
        data = json.loads(path.read_text())
        if data.get("clientId") and data.get("clientSecret"):
            return data["clientId"], data["clientSecret"]
    return None


DEFAULT_RADIUS_KM = float(os.environ.get("DEFAULT_RADIUS_KM", "40"))
MAX_RADIUS_KM = 150.0
# Minimum seconds between OpenSky calls for the same location cell.
CACHE_TTL_SEC = float(os.environ.get("POLL_INTERVAL_SEC", "30"))
