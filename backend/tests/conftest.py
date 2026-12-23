"""테스트 공통 준비 (2026-12-22 강사 피드백 4-8).

팀 DB가 필요한 테스트만 인자에 team_db 를 넣습니다. DB에 연결되지 않으면 그 테스트만 건너뜁니다.
DB가 필요 없는 계산 테스트는 DB가 없어도 항상 돕니다.

    def test_reads(team_db): ...
"""
import pytest

from app import ai_client
from app.db import connect


@pytest.fixture(autouse=True)
def ai_test_setup(monkeypatch):
    # 테스트는 진짜 AI 서버를 부르지 않음: 가짜 주소 + 앞 테스트가 기억한 답 지우기
    monkeypatch.setattr(ai_client, "AI_BASE_URL", "http://ai.test")
    ai_client.ANSWERS.clear()


@pytest.fixture(scope="session")
def team_db():
    try:
        connect().close()
    except Exception as e:
        pytest.skip(f"DB 연결 안 됨: {e}")
