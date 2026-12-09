import sqlite3

from app import VERSION


def test_pricing_200(client):
    response = client.get("/api/v1/pricing")
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "public, max-age=60"
    assert response.get_json()["tiers"] == {
        "free": [10000, 0.5],
        "pro": [1000000, 0.3],
        "ent": [None, 0.1],
    }


def test_version_match(client):
    for url in ("/api/v1/pricing", "/api/v1/usage/c1"):
        response = client.get(url)
        assert response.headers["X-Pricing-Version"] == VERSION == "2026-08-31"
        assert response.get_json()["v"] == VERSION


def test_free_zero(client):
    response = client.get("/api/v1/usage/c1?tier=free")
    assert response.status_code == 200
    assert response.get_json()["cost_usd"] == 0.0
    assert response.headers["Cache-Control"] == "no-store"
    # Đọc lại số lượt mới từ DB, không dùng response đã cache.
    with sqlite3.connect(client.application.config["USAGE_DB"]) as connection:
        connection.execute("UPDATE usage SET calls = 12000 WHERE cid = 'c1'")
    assert client.get("/api/v1/usage/c1").get_json()["cost_usd"] == 1.0
    assert client.get("/api/v1/usage/c3?tier=pro").get_json()["cost_usd"] == 1.5
    assert client.get("/api/v1/usage/c3?tier=ent").get_json()["cost_usd"] == 0.0
    invalid = client.get("/api/v1/usage/c1?tier=invalid")
    assert invalid.status_code == 400
    assert invalid.headers["Cache-Control"] == "no-store"
