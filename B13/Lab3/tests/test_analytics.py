from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

import analytics
from analytics import ApiEvent, Base
from app import create_app


@pytest.fixture
def app(tmp_path):
    application = create_app({
        "TESTING": True,
        "DATABASE_URL": f"sqlite:///{tmp_path / 'analytics.db'}",
    })
    yield application
    application.extensions["analytics"]["engine"].dispose()


def test_records_calls_status_and_customer(app):
    client = app.test_client()
    client.get("/api/v1/items", headers={"X-Customer-Id": "c1"})
    client.post("/api/v1/items", json={"name": "book"}, headers={"X-Customer-Id": "c2"})
    client.post("/api/v1/items", json={}, headers={"X-Customer-Id": "c1"})
    client.get("/missing")
    with app.extensions["analytics"]["session_factory"]() as session:
        events = session.scalars(select(ApiEvent).order_by(ApiEvent.id)).all()
        assert [e.status for e in events] == [200, 201, 400, 404]
        assert [e.customer_id for e in events] == ["c1", "c2", "c1", "anon"]
        assert [e.endpoint for e in events] == ["list_items", "create_item", "create_item", "?"]
        assert all(e.latency_ms >= 0 and e.created_at is not None for e in events)
    result = client.get("/api/v1/admin/metrics").get_json()
    assert result["today_calls"] == 4
    assert result["api_mau_30d"] == 2


def test_health_and_both_metrics_urls_are_excluded(app):
    client = app.test_client()
    assert client.get("/health").status_code == 200
    for url in ("/admin/metrics", "/api/v1/admin/metrics"):
        assert client.get(url).get_json() == {
            "today_calls": 0, "api_mau_30d": 0, "avg_latency_ms_today": 0,
        }


def test_latency_is_measured_in_milliseconds(app, monkeypatch):
    ticks = iter([100.0, 100.0125])
    monkeypatch.setattr(analytics.time, "perf_counter", lambda: next(ticks))
    app.test_client().get("/api/v1/items")
    with app.extensions["analytics"]["session_factory"]() as session:
        event = session.scalar(select(ApiEvent))
        assert event.latency_ms == pytest.approx(12.5)


def test_metrics_filter_utc_today_and_rolling_30_days(app, monkeypatch):
    now = datetime(2026, 12, 9, 12)
    monkeypatch.setattr(analytics, "utc_now", lambda: now)
    entries = [
        ("expired", now - timedelta(days=31), 100),
        ("boundary", now - timedelta(days=30), 100),
        ("recent", now - timedelta(days=2), 100),
        ("c1", now.replace(hour=0), 10),
        ("c1", now - timedelta(hours=1), 20),
        ("c2", now, 30),
        ("anon", now, 40),
        ("future", now + timedelta(days=1), 100),
    ]
    with app.extensions["analytics"]["session_factory"].begin() as session:
        session.add_all([
            ApiEvent(customer_id=cid, endpoint="demo", status=200,
                     created_at=created, latency_ms=latency)
            for cid, created, latency in entries
        ])
    client = app.test_client()
    expected = {"today_calls": 4, "api_mau_30d": 4, "avg_latency_ms_today": 25.0}
    assert client.get("/api/v1/admin/metrics").get_json() == expected
    assert client.get("/api/v1/admin/metrics").get_json() == expected


def test_events_survive_app_restart(app):
    app.test_client().get("/api/v1/items", headers={"X-Customer-Id": "c1"})
    restarted = create_app({"TESTING": True, "DATABASE_URL": app.config["DATABASE_URL"]})
    try:
        result = restarted.test_client().get("/api/v1/admin/metrics").get_json()
        assert result["today_calls"] == 1
        assert result["api_mau_30d"] == 1
    finally:
        restarted.extensions["analytics"]["engine"].dispose()


def test_analytics_write_failure_does_not_break_business_response(app, caplog):
    engine = app.extensions["analytics"]["engine"]
    Base.metadata.drop_all(engine)
    client = app.test_client()
    assert client.get("/api/v1/items").status_code == 200
    assert "Không thể ghi API event" in caplog.text
    Base.metadata.create_all(engine)
    assert client.get("/api/v1/items").status_code == 200
    assert client.get("/api/v1/admin/metrics").get_json()["today_calls"] == 1
