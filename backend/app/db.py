"""팀 공용 PostgreSQL(jeju_db) 연결.

접속 정보는 레포 루트의 .env 에서 읽습니다 (.env.example 참고).
"""
from collections.abc import Iterator
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from fastapi import HTTPException
from psycopg.rows import dict_row

from app.logging_setup import DB_UNAVAILABLE, logger

# backend/app/db.py → 레포 루트의 .env
load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def connect() -> psycopg.Connection:
    # PGHOST, PGPORT, PGDATABASE, PGUSER, PGPASSWORD 환경 변수를 psycopg가 그대로 사용
    return psycopg.connect(row_factory=dict_row, connect_timeout=3)   # DB PC가 꺼졌을 때 안내가 빨리 나오게 5초 → 3초 (2026-12-22 강사 피드백 3-4)


def get_conn() -> Iterator[psycopg.Connection]:
    """FastAPI 의존성: 요청마다 연결을 열고 끝나면 닫습니다."""
    try:
        conn = connect()
    except psycopg.OperationalError as e:
        # DB 서버(choi PC)가 꺼져 있거나 .env 가 비어 있을 때
        # 2026-12-22 강사 피드백 4-2: 오류 원문(DB 주소·포트)은 로그에만, 응답에는 짧은 문구만
        logger.error("DB 연결 실패: %s", e)
        raise HTTPException(status_code=503, detail=DB_UNAVAILABLE) from e
    try:
        yield conn
    finally:
        conn.close()
