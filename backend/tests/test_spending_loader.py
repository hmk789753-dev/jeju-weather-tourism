"""spending/load_to_postgres.py: 기본키가 자동 번호(id)뿐인 표에 같은 자료를 다시 넣지 않는지 (DB 없이 가짜 연결로 확인)."""
import sys
from contextlib import nullcontext
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "spending"), str(ROOT / "etl")]
import load_to_postgres as L  # noqa: E402
import upsert as U  # noqa: E402

CARD = ({"name": "card_region_industry_sales", "comment": ""}, ["year_month", "sales_krw"], [("2020-01", 1)])
BC = ({"name": "bccard_industry_spending_monthly", "comment": ""}, ["year_month", "spending_krw"], [("2020-01", 1)])
PK = {"card_region_industry_sales": ["id"], "bccard_industry_spending_monthly": ["year_month"]}


class Rows(list):
    fetchall = lambda self: list(self)
    fetchone = lambda self: self[0]


class FakeConn:
    """조회에만 답하는 연결. 표마다 count 행이 이미 있다고 답함."""

    def __init__(self, count):
        self.count = count

    __enter__ = lambda self: self
    __exit__ = lambda self, *a: None
    transaction = lambda self: nullcontext()

    def execute(self, q, args=()):
        q = q if isinstance(q, str) else q.as_string(None)
        if "pg_index" in q:
            return Rows((c,) for c in PK[args[0].split(".")[-1]])
        if "information_schema.tables" in q:
            return Rows((n,) for n in PK)
        if "information_schema.columns" in q:
            return Rows((c,) for c in ("id", "year_month", "sales_krw", "spending_krw"))
        if "count(*)" in q:
            return Rows([(self.count,)])
        if "min(" in q:
            return Rows([("2020-01", "2026-10")])
        if "obj_description" in q:
            return Rows([("2020-01~2026-10",)])
        raise AssertionError("예상하지 못한 SQL: " + q)


def run(monkeypatch, count, *options):
    """main() 을 돌려 실제로 넣으려 한 표 이름을 돌려줌."""
    written = []
    monkeypatch.setattr(L, "build_all", lambda: [
        ({**t, "columns": [(c, "TEXT", "") for c in cols]}, cols, rows) for t, cols, rows in (BC, CARD)])
    monkeypatch.setattr(L, "connect", lambda: FakeConn(count))
    monkeypatch.setattr(U, "upsert", lambda conn, name, *a: written.append(name) or dict(rows=1, inserted=1, updated=0, unchanged=0))
    monkeypatch.setattr(U, "log", lambda *a: None)
    monkeypatch.setattr(sys, "argv", ["load_to_postgres.py", "--by", "test", *options])
    try:
        L.main()
    except SystemExit as e:
        return written, e.code
    return written, 0


def test_stops_before_writing_when_card_sales_exist(monkeypatch, capsys):
    assert run(monkeypatch, 688901) == ([], 1)          # 앞에 있는 BC카드 표도 쓰지 않음
    out = capsys.readouterr().out
    assert "card_region_industry_sales: 이미 688,901행" in out and "아무것도 쓰지 않았습니다" in out


def test_skip_existing_loads_only_safe_tables(monkeypatch):
    assert run(monkeypatch, 688901, "--skip-existing") == ([BC[0]["name"]], 0)


@pytest.mark.parametrize("options", [(), ("--skip-existing",)])
def test_empty_table_is_loaded(monkeypatch, options):
    assert run(monkeypatch, 0, *options) == ([BC[0]["name"], CARD[0]["name"]], 0)
