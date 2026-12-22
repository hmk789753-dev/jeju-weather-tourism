"""테스트 공통 준비 (2026-12-22 강사 피드백 4-8).

팀 DB가 필요한 테스트만 인자에 team_db 를 넣습니다. DB에 연결되지 않으면 그 테스트만 건너뜁니다.
DB가 필요 없는 계산 테스트는 DB가 없어도 항상 돕니다.

    def test_reads(team_db): ...
"""
import pytest

from app.db import connect


@pytest.fixture(scope="session")
def team_db():
    try:
        connect().close()
    except Exception as e:
        pytest.skip(f"DB 연결 안 됨: {e}")
