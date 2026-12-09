from decimal import Decimal
from pathlib import Path
import sqlite3

from flask import Flask, current_app, jsonify, request

VERSION = "2026-08-31"
# Quota và đơn giá USD cho mỗi 1.000 lượt vượt quota.
TIERS = {
    "free": (10_000, Decimal("0.50")),
    "pro": (1_000_000, Decimal("0.30")),
    "ent": (None, Decimal("0.10")),
}


def _call_count(cid):
    with sqlite3.connect(current_app.config["USAGE_DB"]) as connection:
        row = connection.execute(
            "SELECT calls FROM usage WHERE cid = ?", (cid,)
        ).fetchone()
    return row[0] if row else 0


def create_app(database=None):
    app = Flask(__name__)
    path = Path(database) if database else Path(app.instance_path) / "usage.db"
    path.parent.mkdir(parents=True, exist_ok=True)
    app.config["USAGE_DB"] = str(path)
    with sqlite3.connect(path) as connection:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS usage "
            "(cid TEXT PRIMARY KEY, calls INTEGER NOT NULL CHECK(calls >= 0))"
        )
        connection.executemany(
            "INSERT OR IGNORE INTO usage VALUES (?, ?)",
            [("c1", 5000), ("c2", 12000), ("c3", 1005000)],
        )

    @app.after_request
    def pricing_headers(response):
        response.headers["X-Pricing-Version"] = VERSION
        if request.endpoint == "get_usage":
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/api/v1/pricing")
    def get_pricing():
        response = jsonify({
            "v": VERSION,
            "tiers": {
                name: [quota, float(rate)]
                for name, (quota, rate) in TIERS.items()
            },
        })
        response.headers["Cache-Control"] = "public, max-age=60"
        return response

    @app.get("/api/v1/usage/<cid>")
    def get_usage(cid):
        info = TIERS.get(request.args.get("tier", "free"))
        if info is None:
            return {"error": "invalid tier"}, 400
        quota, rate = info
        calls = _call_count(cid)
        billable = 0 if quota is None else max(0, calls - quota)
        cost = (Decimal(billable) / 1000 * rate).quantize(Decimal("0.0001"))
        return jsonify(cid=cid, calls=calls, cost_usd=float(cost), v=VERSION)

    return app
