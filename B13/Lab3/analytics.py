"""Middleware đo lượt gọi, độ trễ và khách hàng hoạt động trong 30 ngày."""

from datetime import datetime, timedelta, timezone
import time

from flask import g, request
from sqlalchemy import Column, DateTime, Float, Integer, String, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import declarative_base

Base = declarative_base()


def utc_now():
    # SQLite lưu datetime không có timezone; mọi timestamp trong bảng đều là UTC.
    return datetime.now(timezone.utc).replace(tzinfo=None)


class ApiEvent(Base):
    __tablename__ = "api_events"

    id = Column(Integer, primary_key=True)
    customer_id = Column(String(64), nullable=False, index=True)
    endpoint = Column(String(128), nullable=False, index=True)
    status = Column(Integer, nullable=False, index=True)
    latency_ms = Column(Float, nullable=False)
    created_at = Column(DateTime, nullable=False, default=utc_now, index=True)


def install_analytics(app, db):
    """db là sessionmaker: mỗi lần đọc/ghi dùng một session riêng."""

    @app.before_request
    def start_timer():
        g.analytics_start = time.perf_counter()

    @app.after_request
    def record_event(response):
        excluded = ("/admin", "/api/v1/admin", "/health", "/healthz")
        if any(request.path == p or request.path.startswith(p + "/") for p in excluded):
            return response

        event = ApiEvent(
            customer_id=request.headers.get("X-Customer-Id", "").strip() or "anon",
            endpoint=request.endpoint or "?",
            status=response.status_code,
            latency_ms=(time.perf_counter() - g.analytics_start) * 1000,
        )
        try:
            with db.begin() as session:
                session.add(event)
        except SQLAlchemyError:
            # Lỗi ghi analytics không làm thay đổi response của API nghiệp vụ.
            app.logger.exception("Không thể ghi API event")
        return response

    @app.get("/admin/metrics")
    @app.get("/api/v1/admin/metrics")
    def analytics_metrics():
        now = utc_now()
        today = now.replace(hour=0, minute=0, second=0, microsecond=0)
        with db() as session:
            calls, average = session.execute(
                select(func.count(ApiEvent.id), func.avg(ApiEvent.latency_ms)).where(
                    ApiEvent.created_at >= today,
                    ApiEvent.created_at <= now,
                )
            ).one()
            mau = session.scalar(
                select(func.count(func.distinct(ApiEvent.customer_id))).where(
                    ApiEvent.created_at >= now - timedelta(days=30),
                    ApiEvent.created_at <= now,
                    ApiEvent.customer_id != "anon",
                )
            )
        return {
            "today_calls": calls,
            "api_mau_30d": mau,
            "avg_latency_ms_today": round(average or 0, 3),
        }
