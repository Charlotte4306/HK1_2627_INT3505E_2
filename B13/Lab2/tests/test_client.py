import json
from unittest.mock import Mock

import pytest
import requests

from uetshop_sdk import APIError, UetShopClient


def response(status, body):
    result = requests.Response()
    result.status_code = status
    result._content = json.dumps(body).encode()
    result._content_consumed = True
    result.encoding = "utf-8"
    return result


@pytest.fixture
def client():
    with UetShopClient("sk_test_demo", base="http://example.test/", timeout=2) as sdk:
        yield sdk


def test_wrapper_url_auth_timeout_and_usage_params(client, monkeypatch):
    request = Mock(return_value=response(200, {"v": "2026-08-31"}))
    monkeypatch.setattr(client.session, "request", request)
    assert client.pricing() == {"v": "2026-08-31"}
    request.assert_called_with("GET", "http://example.test/api/v1/pricing", timeout=2)
    assert client.session.headers["Authorization"] == "Bearer sk_test_demo"
    client.usage("c2", tier="free")
    request.assert_called_with(
        "GET", "http://example.test/api/v1/usage/c2", timeout=2, params={"tier": "free"}
    )


@pytest.mark.parametrize("status", [429, 500, 503])
def test_retry_transient_errors_then_success(client, monkeypatch, status):
    request = Mock(side_effect=[response(status, {}), response(status, {}),
                                response(200, {"ok": True})])
    sleep = Mock()
    monkeypatch.setattr(client.session, "request", request)
    monkeypatch.setattr("uetshop_sdk.client.time.sleep", sleep)
    assert client.pricing() == {"ok": True}
    assert request.call_count == 3
    assert [call.args[0] for call in sleep.call_args_list] == [1, 2]


@pytest.mark.parametrize("status", [400, 401, 403, 404])
def test_other_4xx_are_not_retried(client, monkeypatch, status):
    request = Mock(return_value=response(status, {
        "error": {"code": "invalid_request", "message": "Rejected"}
    }))
    sleep = Mock()
    monkeypatch.setattr(client.session, "request", request)
    monkeypatch.setattr("uetshop_sdk.client.time.sleep", sleep)
    with pytest.raises(APIError) as error:
        client.pricing()
    assert (error.value.code, error.value.message, error.value.status) == (
        "invalid_request", "Rejected", status
    )
    assert request.call_count == 1
    sleep.assert_not_called()


def test_lab1_string_error(client, monkeypatch):
    request = Mock(return_value=response(400, {"error": "invalid tier"}))
    monkeypatch.setattr(client.session, "request", request)
    with pytest.raises(APIError) as error:
        client.usage("c1", tier="invalid")
    assert (error.value.code, error.value.message, error.value.status) == (
        "http_error", "invalid tier", 400
    )
    assert request.call_count == 1


def test_retry_exhaustion_preserves_last_status(client, monkeypatch):
    request = Mock(side_effect=[response(503, {}) for _ in range(3)])
    sleep = Mock()
    monkeypatch.setattr(client.session, "request", request)
    monkeypatch.setattr("uetshop_sdk.client.time.sleep", sleep)
    with pytest.raises(APIError) as error:
        client.pricing()
    assert (error.value.code, error.value.status) == ("max_retries", 503)
    assert request.call_count == 3
    assert sleep.call_count == 2


def test_non_json_error(client, monkeypatch):
    result = requests.Response()
    result.status_code = 404
    result._content = b"Not Found"
    monkeypatch.setattr(client.session, "request", Mock(return_value=result))
    with pytest.raises(APIError) as error:
        client.pricing()
    assert error.value.message == "Not Found"
    assert error.value.status == 404


def test_invalid_success_body(client, monkeypatch):
    monkeypatch.setattr(client.session, "request", Mock(return_value=response(200, [])))
    with pytest.raises(APIError, match="invalid_response"):
        client.pricing()


def test_connection_failure(client, monkeypatch):
    request = Mock(side_effect=requests.ConnectionError("API unavailable"))
    monkeypatch.setattr(client.session, "request", request)
    with pytest.raises(APIError) as error:
        client.pricing()
    assert (error.value.code, error.value.status) == ("connection_error", 0)
    assert request.call_count == 1


@pytest.mark.parametrize("key", ["wrong_key", "", None])
def test_invalid_key(key):
    with pytest.raises(ValueError, match="sk_test_"):
        UetShopClient(key)


@pytest.mark.parametrize("retries", [0, -1, 1.5, True])
def test_invalid_attempt_count(retries):
    with pytest.raises(ValueError, match="retries"):
        UetShopClient("sk_test_demo", retries=retries)
