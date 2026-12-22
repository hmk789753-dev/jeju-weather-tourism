"""DB 오류 응답 테스트 — DB 없이 돕니다 (2026-12-22 강사 피드백 4-2).

DB가 꺼져 있어도 응답에 DB 주소·포트가 나가지 않고, 503 과 짧은 문구만 나가는지 봅니다.
"""
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError, ProgrammingError

from app.database import get_db
from app.logging_setup import DB_ERROR, DB_UNAVAILABLE
from app.main import app
from app.repositories import visitor_repository

SECRET = 'connection to server at "10.20.30.40", port 5432 failed'


def call_with(monkeypatch, exc):
    def boom(db):
        raise exc
    monkeypatch.setattr(visitor_repository, "list_monthly", boom)
    app.dependency_overrides[get_db] = lambda: None
    try:
        return TestClient(app).get("/api/forecast/visitors")
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_orm_connection_error_hides_server_address(monkeypatch):
    r = call_with(monkeypatch, OperationalError("SELECT 1", {}, Exception(SECRET)))
    assert r.status_code == 503
    assert r.json() == {"detail": DB_UNAVAILABLE}
    assert "10.20.30.40" not in r.text and "5432" not in r.text


def test_orm_query_error_hides_sql(monkeypatch):
    r = call_with(monkeypatch, ProgrammingError("SELECT secret_column FROM t", {}, Exception("no column")))
    assert r.status_code == 500
    assert r.json() == {"detail": DB_ERROR}
    assert "secret_column" not in r.text
