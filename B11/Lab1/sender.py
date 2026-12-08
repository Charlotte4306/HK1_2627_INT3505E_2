import argparse
from email.utils import parsedate_to_datetime
import json
import os
import random
import time

import requests

from security import sign


def deliver(url, event, secret, max_attempts=4):
    body = json.dumps(event, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    for attempt in range(1, max_attempts + 1):
        timestamp = str(int(time.time()))
        headers = {
            "Content-Type": "application/json",
            "X-Webhook-Timestamp": timestamp,
            "X-Webhook-Signature": sign(secret, timestamp, body),
        }
        retry_after = None
        try:
            response = requests.post(url, data=body, headers=headers, timeout=5)
            print(
                f"event={event['id']} attempt={attempt} HTTP={response.status_code} "
                f"body={response.text.strip()}", flush=True,
            )
            if 200 <= response.status_code < 300:
                return True
            if response.status_code not in (408, 429, 500, 502, 503, 504):
                return False
            retry_after = response.headers.get("Retry-After")
        except requests.RequestException as exc:
            print(f"event={event['id']} attempt={attempt} network_error={type(exc).__name__}", flush=True)
        if attempt < max_attempts:
            delay = 2 ** (attempt - 1) + random.uniform(0, 0.25)
            if retry_after:
                try:
                    delay = max(delay, float(retry_after))
                except ValueError:
                    try:
                        delay = max(delay, parsedate_to_datetime(retry_after).timestamp() - time.time())
                    except (ValueError, TypeError, OverflowError):
                        pass
            if delay > 10:
                print("Retry-After exceeds demo retry budget; stop.", flush=True)
                return False
            print(f"retry in {delay:.2f}s (same event ID)", flush=True)
            time.sleep(delay)
    return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:5011/webhooks/payments")
    parser.add_argument("--event", default="event.json")
    args = parser.parse_args()
    with open(args.event, encoding="utf-8") as source:
        payload = json.load(source)
    raise SystemExit(0 if deliver(args.url, payload, os.environ["WEBHOOK_SECRET"]) else 1)
