import hashlib
import hmac
import json
import os
from pathlib import Path
import sqlite3
import time

from flask import Flask, request

from security import sign

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024
SECRET = os.environ["WEBHOOK_SECRET"]
DATABASE = Path(os.environ.get("WEBHOOK_DB", "instance/webhooks.db"))
FAIL_FIRST = os.environ.get("DEMO_FAIL_FIRST", "1") == "1"
DATABASE.parent.mkdir(parents=True, exist_ok=True)

with sqlite3.connect(DATABASE) as connection:
    connection.executescript("""
        CREATE TABLE IF NOT EXISTS deliveries (
            event_id TEXT PRIMARY KEY,
            attempts INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS processed_events (
            event_id TEXT PRIMARY KEY,
            payload_hash TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS payments (
            event_id TEXT PRIMARY KEY,
            payment_id TEXT NOT NULL,
            amount INTEGER NOT NULL,
            currency TEXT NOT NULL
        );
    """)


@app.post("/webhooks/payments")
def payment_webhook():
    body = request.get_data()
    timestamp = request.headers.get("X-Webhook-Timestamp", "")
    signature = request.headers.get("X-Webhook-Signature", "")
    try:
        fresh = abs(time.time() - int(timestamp)) <= 300
        expected = sign(SECRET, timestamp, body)
    except (ValueError, UnicodeEncodeError):
        return {"error": "invalid signature or timestamp"}, 401
    if not fresh or not hmac.compare_digest(signature.encode("utf-8"), expected.encode("ascii")):
        return {"error": "invalid signature or timestamp"}, 401

    event = request.get_json(silent=True)
    if not isinstance(event, dict):
        return {"error": "expected JSON object"}, 400
    event_id = event.get("id")
    data = event.get("data")
    if (
        not isinstance(event_id, str) or not 1 <= len(event_id) <= 200
        or event.get("type") != "payment.paid"
        or not isinstance(data, dict)
    ):
        return {"error": "invalid payment.paid event"}, 400
    if (
        not isinstance(data.get("payment_id"), str) or not data["payment_id"]
        or type(data.get("amount")) is not int or data["amount"] <= 0
        or data.get("currency") != "VND" or data.get("status") != "paid"
    ):
        return {"error": "invalid payment data"}, 400

    payload_hash = hashlib.sha256(
        json.dumps(event, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    with sqlite3.connect(DATABASE, timeout=10) as connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute("""
            INSERT INTO deliveries VALUES (?, 1)
            ON CONFLICT(event_id) DO UPDATE SET attempts = attempts + 1
        """, (event_id,))
        attempts = connection.execute(
            "SELECT attempts FROM deliveries WHERE event_id = ?", (event_id,)
        ).fetchone()[0]
        previous = connection.execute(
            "SELECT payload_hash FROM processed_events WHERE event_id = ?", (event_id,)
        ).fetchone()
        if previous:
            if previous[0] != payload_hash:
                return {"error": "event ID reused with different payload"}, 409
            app.logger.warning("duplicate event=%s attempt=%s skipped", event_id, attempts)
            return {"status": "duplicate", "event_id": event_id}, 200
        if FAIL_FIRST and attempts == 1:
            app.logger.warning("simulated failure event=%s attempt=1 HTTP=500", event_id)
            return {"error": "simulated receiver failure", "event_id": event_id}, 500

        connection.execute(
            "INSERT INTO payments VALUES (?, ?, ?, ?)",
            (event_id, data["payment_id"], data["amount"], data["currency"]),
        )
        connection.execute(
            "INSERT INTO processed_events VALUES (?, ?)", (event_id, payload_hash)
        )
    app.logger.warning("processed event=%s attempt=%s business_count=1", event_id, attempts)
    return {"status": "processed", "event_id": event_id}, 200


@app.get("/demo/status")
def demo_status():
    # Local demo evidence: inspect delivery attempts and business effects.
    with sqlite3.connect(DATABASE) as connection:
        events = connection.execute("""
            SELECT d.event_id, d.attempts,
                   (SELECT COUNT(*) FROM payments p WHERE p.event_id = d.event_id)
            FROM deliveries d ORDER BY d.event_id
        """).fetchall()
        total = connection.execute("SELECT COALESCE(SUM(amount), 0) FROM payments").fetchone()[0]
    return {
        "events": [
            {"event_id": event_id, "delivery_attempts": attempts, "business_count": count}
            for event_id, attempts, count in events
        ],
        "revenue_vnd": total,
    }


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5011, debug=False)
