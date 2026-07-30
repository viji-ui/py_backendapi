# Gas Cylinder API — Render Deployment

Same Flask API as your original `app.py`, production-ready for Render:
- `flask-cors` added so your React Native app / any frontend can call it from a different origin
- Reads `PORT` from the environment (Render assigns this — never hardcode a port)
- Runs under **gunicorn**, not Flask's dev server (`debug=True` is fine locally, unsafe and unsupported in production)
- `--workers 1` on purpose: your app's state (`state = {...}`) lives in plain Python memory. Multiple gunicorn workers are separate processes with separate memory — a scan handled by worker A would be invisible to a request that lands on worker B. One worker + threads (`--threads 4`) keeps the shared in-memory dict consistent while still handling concurrent requests, same as `threaded=True` did in your original `app.run(...)`.
- Added `/healthz` — Render can ping this to confirm the service is alive.
- `templates/dashboard.html` was rebuilt from scratch (your original upload never came through — it was 0 bytes both times you sent it). It polls the same `/api/latest`, `/api/history`, `/api/stats` every 1.5s like the README described. Swap it out if you find your real file.

`requirements.txt` drops `opencv-python`, `pyzbar`, and `requests` — those were only needed by `scanner.py` (a separate local script that reads a webcam), not by the deployed API server. Keeping them out makes the Render build faster and lighter.

## Deploy steps

### 1. Push this folder to a GitHub repo
Render deploys from a git repo, not a direct file upload.
```bash
git init
git add .
git commit -m "Gas cylinder API for Render"
git branch -M main
git remote add origin https://github.com/<your-username>/<your-repo>.git
git push -u origin main
```

### 2. Create the service on Render
Go to **https://dashboard.render.com** → **New +** → **Web Service** → connect your GitHub repo.

Render should auto-detect the `render.yaml` in this folder and pre-fill everything. If it asks manually instead, use:
- **Runtime:** Python 3
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `gunicorn app:app --workers 1 --threads 4 --bind 0.0.0.0:$PORT`
- **Plan:** Free (fine for a demo)

### 3. Deploy
Render builds and gives you a URL like:
```
https://gas-cylinder-api.onrender.com
```

Test it:
```
https://gas-cylinder-api.onrender.com/healthz
https://gas-cylinder-api.onrender.com/api/stats
https://gas-cylinder-api.onrender.com/
```

### 4. Point your React Native app at it
In `mobile/src/config.js`, replace your LAN IP with the Render URL:
```js
export const API_BASE_URL = "https://gas-cylinder-api.onrender.com";
```
No more IP/wifi headaches — this works from anywhere, not just your home network, and you won't need to keep your PC's server running.

## Important Render free-tier behavior to know about

- **Spins down after ~15 min of inactivity.** The first request after idle time can take 20-50 seconds while it wakes back up (subsequent requests are fast). Don't be alarmed if a scan seems to hang the first time.
- **In-memory state resets on every restart/spin-down.** Since `state = {...}` lives in RAM, your scan history/stats will reset whenever the free instance sleeps and wakes. Fine for a demo; if you need scans to persist permanently, that means swapping the in-memory `state` dict for a real database (Postgres — Render has a free tier for that too) — say the word if you want that next.
