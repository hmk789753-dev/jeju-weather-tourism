"""팀 공용 PostgreSQL(jeju_db) 연결.

접속 정보는 레포 루트의 .env 에서 읽습니다 (.env.example 참고).
"""
import os
import socket
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from fastapi import HTTPException
from psycopg.rows import dict_row

from app.logging_setup import DB_UNAVAILABLE, logger

# backend/app/db.py → 레포 루트의 .env
load_dotenv(Path(__file__).resolve().parents[2] / ".env")


# DB가 꺼졌을 때 요청마다 따로 기다리지 않게: 먼저 짧게 확인하고, 그 결과를 잠깐 모든 요청이 같이 씀
# (2026-12-23 강사 피드백 3-4. 전에는 요청마다 3~6초씩 기다려 한 화면의 요청이 다 끝나는 데 최대 12초)
PROBE_SEC = 1.5      # DB가 살아 있는지 확인하는 시간 (모두 합쳐서)
PROBE_UP_SEC = 3.0   # 방금까지 켜져 있던 DB는 조금 더 기다림: 망이 잠깐 느린 것을 꺼진 것으로 잘못 보지 않게 (2026-12-23 리뷰)
REMEMBER_SEC = 5.0   # 확인한 결과를 기억하는 시간. DB를 다시 켜면 늦어도 5초 뒤부터 연결됨
_lock = threading.Lock()
_checked = {"until": 0.0, "error": None}


def _probe(wait: float = PROBE_SEC) -> str | None:
    """DB 포트에 닿는지만 wait 초 안에 확인. 닿으면 None, 아니면 이유 (로그용)."""
    host, port = os.getenv("PGHOST") or "localhost", os.getenv("PGPORT") or "5432"
    try:
        found = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError as e:
        return f"DB 주소를 찾지 못함: {e}"
    why = None
    for *_, address in found:   # localhost 는 주소가 둘(IPv6·IPv4)이라 시간을 나눠 씀
        try:
            socket.create_connection(address[:2], timeout=wait / len(found)).close()
            return None
        except OSError as e:
            why = e
    return f"DB에 닿지 않음: {why}"


def ensure_db_up() -> None:
    """DB가 꺼져 있으면 오래 기다리지 않고 바로 OperationalError. app/database.py(ORM)도 같이 씀.

    동시에 온 요청은 한 번의 확인을 함께 기다리므로, 요청이 몇 개여도 기다리는 시간은 한 번뿐.
    """
    with _lock:
        if time.monotonic() >= _checked["until"]:
            was_up = _checked["until"] and not _checked["error"]   # 지난번 확인 때 켜져 있었음
            _checked["error"] = _probe(PROBE_UP_SEC if was_up else PROBE_SEC)
            _checked["until"] = time.monotonic() + REMEMBER_SEC
        error = _checked["error"]
    if error:
        raise psycopg.OperationalError(error)


def connect() -> psycopg.Connection:
    ensure_db_up()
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
