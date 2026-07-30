"""
Flask API + Dashboard server for the Gas Cylinder Inspection & Tracking demo.
Render-ready version of app.py — same routes and logic, with:
  - CORS enabled (so the React Native app / any frontend can call it cross-origin)
  - PORT read from the environment (Render assigns this dynamically)
  - debug mode off (never run debug=True in production)
  - served via gunicorn, not the Flask dev server (see Procfile)

Pipeline:
    React Native app / scanner.py --> decodes QR JSON --> POSTs to this API
    --> this API stores state --> Dashboard (web or app) polls the API and renders live
"""

import os
import threading
from datetime import datetime

from flask import Flask, request, jsonify, render_template
from flask_cors import CORS

app = Flask(__name__)
CORS(app)  # allow requests from any origin (mobile app, browser, etc.)
lock = threading.Lock()

state = {
    "latest": None,
    "history": [],  # most recent first
    "stats": {"total": 0, "passed": 0, "failed": 0, "due": 0},
}

MAX_HISTORY = 50


def compute_status(cyl: dict) -> str:
    """SAFE / DUE / EXPIRED based on next_inspection date."""
    next_insp = cyl.get("next_inspection")
    if not next_insp:
        return "due"
    try:
        next_date = datetime.strptime(next_insp, "%Y-%m-%d")
    except ValueError:
        return "due"

    days_left = (next_date - datetime.now()).days
    if days_left < 0:
        return "expired"
    if days_left <= 60:
        return "due"
    return "safe"


@app.route("/")
def dashboard():
    return render_template("dashboard.html")


@app.route("/api/scan", methods=["POST"])
def receive_scan():
    """Called by scanner.py / the mobile app every time a new cylinder QR is decoded."""
    data = request.get_json(force=True, silent=True)
    if not data or "cylinder_id" not in data:
        return jsonify({"error": "invalid payload, expected cylinder JSON"}), 400

    status = compute_status(data)
    entry = {
        "time": datetime.now().strftime("%H:%M:%S"),
        "cylinder": data,
        "status": status,
    }

    with lock:
        state["latest"] = entry
        state["history"].insert(0, entry)
        state["history"] = state["history"][:MAX_HISTORY]
        state["stats"]["total"] += 1
        if status == "safe":
            state["stats"]["passed"] += 1
        elif status == "expired":
            state["stats"]["failed"] += 1
        else:
            state["stats"]["due"] += 1

    print(f"[scan] {data.get('cylinder_id')} -> {status}")
    return jsonify({"ok": True, "status": status})


@app.route("/api/latest")
def get_latest():
    with lock:
        return jsonify(state["latest"])


@app.route("/api/history")
def get_history():
    with lock:
        return jsonify(state["history"])


@app.route("/api/stats")
def get_stats():
    with lock:
        return jsonify(state["stats"])


@app.route("/api/reset", methods=["POST"])
def reset():
    with lock:
        state["latest"] = None
        state["history"] = []
        state["stats"] = {"total": 0, "passed": 0, "failed": 0, "due": 0}
    return jsonify({"ok": True})


@app.route("/healthz")
def healthz():
    # Render (and most hosts) can hit this to confirm the service is alive.
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    # Local dev only. On Render, gunicorn imports `app` directly (see Procfile)
    # and this block never runs.
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True, threaded=True)
