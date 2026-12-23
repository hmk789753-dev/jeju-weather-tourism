"""DB가 꺼졌을 때 오래 기다리지 않는지 (2026-12-23 강사 피드백 3-4). 실제 DB 없이도 돌아감."""
import socket
import time
from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import app

ORM_API = "/api/season/when"            # ORM(app/database.py)을 쓰는 주소
PSYCOPG_API = "/health"                 # psycopg(app/db.py)를 쓰는 주소


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    """확인 결과를 비우고 시작하고, 끝나면 다른 테스트에 남지 않게 되돌림. ORM이 열어 둔 연결도 닫아 새로 연결하게 함."""
    from app.database import engine
    monkeypatch.setattr(db, "_checked", {"until": 0.0, "error": None})
    engine.dispose()
    yield
    engine.dispose()


def count_probe(monkeypatch, result, wait=0.0):
    calls = []

    def probe(limit):            # limit = 실제 코드가 기다리라고 한 시간. 기록만 하고 진짜로 기다리지는 않음
        calls.append(limit)
        time.sleep(wait)
        return result

    monkeypatch.setattr(db, "_probe", probe)
    return calls


def test_many_requests_share_one_check(monkeypatch):
    calls = count_probe(monkeypatch, "꺼짐", wait=0.2)

    def ask(_):
        with pytest.raises(psycopg.OperationalError):
            db.ensure_db_up()

    with ThreadPoolExecutor(8) as ex:
        list(ex.map(ask, range(8)))
    assert len(calls) == 1


def test_checks_again_after_a_while(monkeypatch):
    calls = count_probe(monkeypatch, "꺼짐")
    with pytest.raises(psycopg.OperationalError):
        db.ensure_db_up()
    db._checked["until"] = 0.0          # 기억하는 시간이 지남
    monkeypatch.setattr(db, "_probe", lambda wait: None)   # 그사이 DB를 켬
    db.ensure_db_up()
    assert len(calls) == 1


def test_waits_longer_only_when_db_was_up(monkeypatch):
    # 켜져 있던 DB는 더 기다려 보고(망이 잠깐 느릴 때), 처음이거나 꺼져 있었으면 짧게만 기다림
    calls = count_probe(monkeypatch, None)
    db.ensure_db_up()                   # 처음 확인
    db._checked["until"] = 1.0          # 기억하는 시간이 지남 (지난번에는 켜져 있었음)
    calls2 = count_probe(monkeypatch, "꺼짐")
    for _ in range(2):                  # 켜져 있다가 꺼짐 → 계속 꺼짐
        with pytest.raises(psycopg.OperationalError):
            db.ensure_db_up()
        db._checked["until"] = 1.0
    assert calls == [db.PROBE_SEC] and calls2 == [db.PROBE_UP_SEC, db.PROBE_SEC]


@pytest.mark.parametrize("path", [ORM_API, PSYCOPG_API])
def test_both_kinds_of_api_answer_503_without_reason(monkeypatch, path):
    count_probe(monkeypatch, "203.0.113.1:5432 비밀 주소")
    r = TestClient(app).get(path)
    assert r.status_code == 503
    assert "203.0.113.1" not in r.text and "5432" not in r.text


def test_probe_open_and_closed_port(monkeypatch):
    with socket.create_server(("127.0.0.1", 0)) as s:
        port = s.getsockname()[1]
        monkeypatch.setenv("PGHOST", "127.0.0.1")
        monkeypatch.setenv("PGPORT", str(port))
        assert db._probe() is None
    started = time.perf_counter()       # 위에서 닫혀 아무도 듣지 않는 포트
    assert db._probe()
    assert time.perf_counter() - started < db.PROBE_SEC + 1
