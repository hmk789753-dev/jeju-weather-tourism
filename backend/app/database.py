"""ORM(SQLAlchemy) 연결 — 2026-12-21 홍미경.

층 구조에서 가장 아래 칸: 라우터 → 서비스 → 리포지토리 → **모델 · 세션(여기)** → DB
- 접속 정보는 기존 app/db.py 와 같은 레포 루트 .env 의 PG* 값을 씁니다 (비밀번호를 코드에 쓰지 않음).
- 기존 psycopg 연결(app/db.py)은 그대로 둡니다. ORM으로 옮긴 라우터만 이 파일의 get_db 를 씁니다.
"""
from collections.abc import Iterator
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.db import ensure_db_up

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

# 주소에 접속 정보를 넣지 않으면 psycopg 가 PG* 환경 변수를 그대로 사용 (db/migrations/env.py 와 같은 방식)
engine = create_engine("postgresql+psycopg://", pool_pre_ping=True, connect_args={"connect_timeout": 3})


@event.listens_for(engine, "do_connect")
def _check_first(*_) -> None:
    """새로 연결하기 전에 DB가 켜져 있는지 짧게 확인 (app/db.py 와 같은 확인을 함께 씀 · 2026-12-23)"""
    ensure_db_up()


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    """모든 ORM 모델의 부모. 테이블은 이미 DB에 있으므로 여기서 만들지 않습니다 (구조 변경은 db/ 의 Alembic)."""


def get_db() -> Iterator[Session]:
    """FastAPI 의존성: 요청마다 세션을 열고 끝나면 닫습니다. 조회만 하므로 commit 하지 않습니다."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# DB 연결 실패·조회 오류는 app/logging_setup.py 가 한 곳에서 503/500 으로 바꿉니다 (라우터에서 try / except 하지 않음).
