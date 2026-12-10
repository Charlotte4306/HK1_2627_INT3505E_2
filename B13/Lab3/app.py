import os
from pathlib import Path

from flask import Flask, request
from sqlalchemy import URL, create_engine
from sqlalchemy.orm import sessionmaker

from analytics import Base, install_analytics


def create_app(config=None):
    app = Flask(__name__)
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    app.config["DATABASE_URL"] = os.environ.get("ANALYTICS_DATABASE_URL") or URL.create(
        "sqlite", database=str(Path(app.instance_path) / "analytics.db")
    )
    if config:
        app.config.update(config)
    engine = create_engine(app.config["DATABASE_URL"])
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)
    app.extensions["analytics"] = {"engine": engine, "session_factory": db}
    install_analytics(app, db)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/v1/items")
    def list_items():
        return {"items": [{"id": 42, "name": "book"}]}

    @app.post("/api/v1/items")
    def create_item():
        body = request.get_json(silent=True)
        name = body.get("name") if isinstance(body, dict) else None
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 64:
            return {"error": "invalid name"}, 400
        return {"id": 42, "name": name.strip()}, 201

    return app
