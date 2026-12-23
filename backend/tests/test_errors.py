"""DB 오류 응답 테스트 — DB 없이 돕니다 (2026-12-22 강사 피드백 4-2).

DB가 꺼져 있어도 응답에 DB 주소·포트가 나가지 않고, 503 과 짧은 문구만 나가는지 봅니다.
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError, ProgrammingError

from app.database import get_db
from app.logging_setup import DB_ERROR, DB_UNAVAILABLE
from app.main import app
from app.repositories import visitor_repository

SECRET = 'connection to server at "203.0.113.40", port 5432 failed'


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
    assert "203.0.113.40" not in r.text and "5432" not in r.text


def test_orm_query_error_hides_sql(monkeypatch):
    r = call_with(monkeypatch, ProgrammingError("SELECT secret_column FROM t", {}, Exception("no column")))
    assert r.status_code == 500
    assert r.json() == {"detail": DB_ERROR}
    assert "secret_column" not in r.text


class DeadSession:
    """어떤 조회든 연결 실패를 내는 가짜 세션."""

    def __getattr__(self, name):
        raise OperationalError("SELECT 1", {}, Exception(SECRET))


@pytest.mark.parametrize("path", ["", "/consumer", "/country", "/age", "/per-visitor", "/trend", "/decompose"])
def test_spending_season_connection_error(path):
    """소비 계절 API(season.py) 7개도 라우터 try / except 없이 503 과 짧은 문구만."""
    app.dependency_overrides[get_db] = DeadSession
    try:
        r = TestClient(app).get(f"/api/spending/season{path}")
    finally:
        app.dependency_overrides.pop(get_db, None)
    assert r.status_code == 503
    assert r.json() == {"detail": DB_UNAVAILABLE}
