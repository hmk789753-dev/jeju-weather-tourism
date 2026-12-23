"""오류 안내에 서버 주소가 나가지 않는지, AI를 부르기 전에 DB 연결을 돌려주는지 (2026-12-22 최글라라, 강사 피드백).

실제 AI 서버는 부르지 않습니다 (가짜 답). ORM 쪽 DB 오류 시험은 tests/test_errors.py.
"""
import psycopg
import pytest
from fastapi.testclient import TestClient

from app import ai_client, db
from app.logging_setup import DB_UNAVAILABLE
from app.main import app

SECRET = 'connection to server at "203.0.113.40", port 5432 failed'


def test_health_hides_server_address(monkeypatch):
    # psycopg 연결(app/db.py get_conn)을 쓰는 /health 도 같은 문구만
    def down():
        raise psycopg.OperationalError(SECRET)
    monkeypatch.setattr(db, "connect", down)
    r = TestClient(app).get("/health")
    assert r.status_code == 503 and r.json() == {"detail": DB_UNAVAILABLE}


def test_ai_health_hides_server_address(monkeypatch):
    monkeypatch.setattr(ai_client, "health", lambda: False)
    r = TestClient(app).get("/api/insights/ai-health")
    assert set(r.json()) == {"reachable", "token_set"}


@pytest.mark.parametrize("path, tab", [("/api/season/insight", "when"), ("/api/season/insight", "where"), ("/api/season/insight/part", "when"),
                                       ("/api/insights/season", "who"), ("/api/insights/season", "what")])
def test_ai_insight_returns_db_before_asking_ai(monkeypatch, team_db, path, tab):
    # 메뉴 4개 모두: AI를 부르는 순간 ORM 연결이 모두 돌아와 있어야 함
    from app.database import engine
    seen = []

    def fake_ai(prompt, *rule):
        seen.append(engine.pool.checkedout())
        return '{"summary": "요약 987.6% 늘었어요", "actions": []}'
    monkeypatch.setattr(ai_client, "generate", fake_ai)
    r = TestClient(app).get(path, params={"tab": tab, "season": "겨울", "part": "spots"})
    assert r.status_code == 200 and seen == [0]
    assert r.json()["result"]["unverified"] == ["987.6%"]


@pytest.mark.parametrize("path, params", [("weather-visitors", {}), ("month", {"year_month": "2025-08"}), ("region", {"region_name": "애월읍"})])
def test_basic_insight_returns_db_before_asking_ai(monkeypatch, team_db, path, params):
    # 날씨 × 관광 해설 3개도 AI를 부르기 전에 연결을 돌려줌 (2026-12-23 ORM 전환)
    from app.database import engine
    seen = []

    def fake_ai(prompt, *rule):
        seen.append(engine.pool.checkedout())
        return '{"summary": "요약", "actions": []}'
    monkeypatch.setattr(ai_client, "generate", fake_ai)
    r = TestClient(app).get(f"/api/insights/{path}", params=params)
    assert r.status_code == 200 and seen == [0]


def test_no_file_or_address_in_error_messages():
    # 응답 문구(detail)에 파일 이름·실행 명령·API 주소·.env 를 쓰지 않기 (app 코드 전체를 글자로 확인)
    import re
    from pathlib import Path
    bad = []
    for f in (Path(__file__).resolve().parents[1] / "app").rglob("*.py"):
        for m in re.finditer(r"HTTPException\((?:[^()]|\([^()]*\))*\)", f.read_text(encoding="utf-8")):
            if re.search(r"python |\.py|\.env|/api/|https?://|TOKEN|BASE_URL", m.group(0)):
                bad.append(f"{f.name}: {m.group(0)[:80]}")
    assert not bad, bad


def test_request_log_has_no_address_or_question(caplog):
    # 요청 기록에는 API 경로만: 서버 주소도, 물음표 뒤 값(담당자 질문)도 적지 않음
    from app.logging_setup import logger
    caplog.set_level("INFO", logger=logger.name)
    TestClient(app).get("/api/insights/ai-health", params={"question": "비밀질문"})
    assert "/api/insights/ai-health" in caplog.text and "비밀질문" not in caplog.text and "testserver" not in caplog.text
