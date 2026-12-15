
import os
from pathlib import Path
from time import perf_counter

import psycopg2
from flask import Flask, Response, g, jsonify, request
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Histogram,
    generate_latest,
    multiprocess,
)

app = Flask(__name__)

HTTP_REQUESTS = Counter(
    "secure_app_http_requests_total",
    "Total de requisicoes HTTP",
    ["method", "endpoint", "status"],
)

HTTP_DURATION = Histogram(
    "secure_app_http_request_duration_seconds",
    "Duracao das requisicoes HTTP em segundos",
    ["method", "endpoint"],
)


@app.before_request
def start_request_timer():
    if request.path != "/metrics":
        g.request_start = perf_counter()


@app.after_request
def record_http_metrics(response):
    if request.path == "/metrics":
        return response

    endpoint = (
        request.url_rule.rule
        if request.url_rule is not None
        else "unmatched"
    )

    HTTP_REQUESTS.labels(
        method=request.method,
        endpoint=endpoint,
        status=str(response.status_code),
    ).inc()

    if hasattr(g, "request_start"):
        HTTP_DURATION.labels(
            method=request.method,
            endpoint=endpoint,
        ).observe(perf_counter() - g.request_start)

    return response


def get_db_connection():
    password_file = os.getenv(
        "DB_PASSWORD_FILE",
        "/run/secrets/db_password",
    )

    password = Path(password_file).read_text(
        encoding="utf-8"
    ).strip()

    return psycopg2.connect(
        host=os.environ["DB_HOST"],
        port=os.environ["DB_PORT"],
        database=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=password,
    )


@app.route("/health")
def health():
    return jsonify(status="ok")


@app.route("/db-health")
def db_health():
    try:
        conn = get_db_connection()
        conn.close()
        return jsonify(database="connected")

    except psycopg2.OperationalError:
        app.logger.warning(
            "security_event=db_connection_failed "
            "endpoint=/db-health"
        )
        return jsonify(
            database="error",
            message="Database unavailable",
        ), 500


@app.route("/")
def home():
    return jsonify(
        message="Secure App backend is running!"
    )


@app.route("/metrics")
def metrics():
    if os.getenv("PROMETHEUS_MULTIPROC_DIR"):
        registry = CollectorRegistry()
        multiprocess.MultiProcessCollector(registry)
        data = generate_latest(registry)
    else:
        data = generate_latest()

    return Response(
        data,
        content_type=CONTENT_TYPE_LATEST,
    )