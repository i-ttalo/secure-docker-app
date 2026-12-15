

import logging
from unittest.mock import MagicMock

import psycopg2

from backend import app as app_module

app = app_module.app


def test_health():
    client = app.test_client()
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json == {"status": "ok"}


def test_home():
    client = app.test_client()
    response = client.get("/")

    assert response.status_code == 200
    assert response.json == {
        "message": "Secure App backend is running!"
    }


def test_db_connection_reads_secret(monkeypatch):
    fake_password = "test-password-not-real"

    monkeypatch.setenv("DB_HOST", "database")
    monkeypatch.setenv("DB_PORT", "5432")
    monkeypatch.setenv("DB_NAME", "secureapp")
    monkeypatch.setenv("DB_USER", "appuser")
    monkeypatch.setenv(
        "DB_PASSWORD_FILE",
        "/run/secrets/db_password",
    )

    def fake_read_text(self, encoding=None):
        assert str(self) == "/run/secrets/db_password"
        assert encoding == "utf-8"
        return fake_password + "\n"

    monkeypatch.setattr(
        app_module.Path,
        "read_text",
        fake_read_text,
    )

    fake_connection = MagicMock()

    def fake_connect(**kwargs):
        assert kwargs == {
            "host": "database",
            "port": "5432",
            "database": "secureapp",
            "user": "appuser",
            "password": fake_password,
        }
        return fake_connection

    monkeypatch.setattr(
        app_module.psycopg2,
        "connect",
        fake_connect,
    )

    connection = app_module.get_db_connection()

    assert connection is fake_connection


def test_db_failure_logs_security_event(monkeypatch, caplog):
    def fake_connection():
        raise psycopg2.OperationalError(
            "Simulated database failure"
        )

    monkeypatch.setattr(
        app_module,
        "get_db_connection",
        fake_connection,
    )

    with caplog.at_level(
        logging.WARNING,
        logger=app.logger.name,
    ):
        response = app.test_client().get("/db-health")

    assert response.status_code == 500
    assert response.json == {
        "database": "error",
        "message": "Database unavailable",
    }

    assert "security_event=db_connection_failed" in caplog.text
    assert "Simulated database failure" not in caplog.text


def test_metrics_endpoint(monkeypatch):
    monkeypatch.delenv("PROMETHEUS_MULTIPROC_DIR", raising=False)

    client = app.test_client()

    client.get("/health")
    response = client.get("/metrics")

    assert response.status_code == 200
    assert "text/plain" in response.content_type

    metrics = response.get_data(as_text=True)

    assert "secure_app_http_requests_total" in metrics
    assert "secure_app_http_request_duration_seconds" in metrics

    assert 'endpoint="/health"' in metrics
    assert 'status="200"' in metrics


def test_metrics_endpoint_does_not_count_itself(monkeypatch):
    monkeypatch.delenv("PROMETHEUS_MULTIPROC_DIR", raising=False)

    client = app.test_client()

    first_response = client.get("/metrics")
    second_response = client.get("/metrics")

    assert first_response.status_code == 200
    assert second_response.status_code == 200

    metrics = second_response.get_data(as_text=True)

    assert 'endpoint="/metrics"' not in metrics
