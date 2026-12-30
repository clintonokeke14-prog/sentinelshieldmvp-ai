# SentinelShield MVP

SentinelShield evaluates behavioral telemetry before a transaction and can require a server-side liveness step-up.

## Run locally

PowerShell:

```powershell
Push-Location server
.\venv\Scripts\python.exe -m pip install -r ..\requirements.txt
.\venv\Scripts\python.exe main.py
```

Open `http://127.0.0.1:2500/` for the mobile flow or `http://127.0.0.1:2500/dashboard` for the operator view.

The demo user is `owner_clinton`. Demo startup resets that profile to zero samples and zero telemetry so enrollment begins visibly from `0/3`. Unknown users require explicit trusted enrollment and are not automatically enrolled by a transaction request.

## Security configuration

Local loopback requests are allowed for the demo. Set these before accepting non-local traffic:

```powershell
$env:SENTINEL_API_KEY = "replace-with-a-long-random-secret"
$env:SENTINEL_ALLOWED_ORIGINS = "https://your-dashboard.example"
```

A compatible MediaPipe Tasks face landmarker model can be supplied with:

```powershell
$env:SENTINEL_FACE_LANDMARKER_MODEL = "C:\path\to\face_landmarker.task"
```

Without a configured detector asset, liveness remains `UNAVAILABLE` and step-up authorization correctly fails closed.

## Tests

```powershell
Push-Location server
..\server\venv\Scripts\python.exe -m unittest test_security_smoke test_api_smoke -v
```

The standalone simulators require the server to be running:

```powershell
.\venv\Scripts\python.exe simulate_ato.py
.\venv\Scripts\python.exe simulate_bot.py
```
