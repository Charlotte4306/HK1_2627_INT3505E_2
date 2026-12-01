from flask import Flask, jsonify
from prometheus_flask_exporter import PrometheusMetrics

app = Flask(__name__)
metrics = PrometheusMetrics(
    app,
    group_by="endpoint",
    excluded_paths=[r"^/metrics$", r"^/health$"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)


@app.post("/orders")
def create_order():
    return jsonify({"id": 42}), 201


@app.get("/health")
def health():
    return "ok", 200
