# overhead-flights

See what planes are flying over your location. Status: slice 1 (live positions + list UI). See [DESIGN.md](DESIGN.md).

## Run
```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
# put OpenSky credentials in credentials.json ({"clientId": ..., "clientSecret": ...}) or set OPENSKY_CLIENT_ID / OPENSKY_CLIENT_SECRET
.venv/bin/uvicorn app.main:app --reload
# open http://127.0.0.1:8000
```

## Test
```
.venv/bin/python -m pytest
```
