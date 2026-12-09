"""Wrapper HTTP cho API pricing/usage, retry có giới hạn với 429 và 5xx."""

import time
from typing import Any
from urllib.parse import quote

import requests


class APIError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(f"{status} {code}: {message}")
        self.code = code
        self.message = message
        self.status = status


class UetShopClient:
    def __init__(
        self,
        api_key: str,
        base: str = "http://localhost:5000",
        retries: int = 3,
        timeout: float = 10,
    ):
        if not isinstance(api_key, str) or not api_key.startswith(
            ("sk_live_", "sk_test_")
        ):
            raise ValueError("key phải bắt đầu bằng sk_test_ hoặc sk_live_")
        if isinstance(retries, bool) or not isinstance(retries, int) or retries < 1:
            raise ValueError("retries phải là số nguyên >= 1 (tổng số lần thử)")
        if timeout <= 0:
            raise ValueError("timeout phải > 0")
        self.session = requests.Session()
        self.session.headers["Authorization"] = f"Bearer {api_key}"
        self.base = base.rstrip("/")
        self.retries = retries
        self.timeout = timeout

    def pricing(self) -> dict[str, Any]:
        return self._request("GET", "/api/v1/pricing")

    def usage(self, cid: str, tier: str = "free") -> dict[str, Any]:
        return self._request(
            "GET", f"/api/v1/usage/{quote(cid, safe='')}", params={"tier": tier}
        )

    def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        for attempt in range(self.retries):
            try:
                response = self.session.request(
                    method, f"{self.base}{path}", timeout=self.timeout, **kwargs
                )
            except requests.RequestException as exc:
                raise APIError("connection_error", str(exc), status=0) from exc

            if response.status_code == 429 or 500 <= response.status_code < 600:
                status = response.status_code
                response.close()
                if attempt + 1 == self.retries:
                    raise APIError("max_retries", "exhausted", status)
                time.sleep(2 ** attempt)
                continue

            try:
                payload = response.json()
            except ValueError:
                payload = None

            if 200 <= response.status_code < 300:
                if not isinstance(payload, dict):
                    raise APIError(
                        "invalid_response", "Expected a JSON object", response.status_code
                    )
                return payload

            error = payload.get("error") if isinstance(payload, dict) else None
            if isinstance(error, dict):
                code = str(error.get("code", "http_error"))
                message = str(error.get("message", response.text))
            else:
                code = "http_error"
                message = error if isinstance(error, str) else response.text
            raise APIError(code, message, response.status_code)

        raise AssertionError("Unreachable: retries must be positive")

    def close(self) -> None:
        self.session.close()

    def __enter__(self) -> "UetShopClient":
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()
