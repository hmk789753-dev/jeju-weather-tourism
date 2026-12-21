"""다음 달 입도객 예측 테스트 (홍미경) — 층마다 따로 시험합니다.

  1. 계산(services/forecast_methods)      : DB 없이 가짜 숫자로
  2. 서비스(services/forecast_service)    : DB 없이 가짜 ORM 객체로
  3. 리포지토리(repositories/...)         : 팀 DB를 ORM으로 읽기만
  4. API(routers/forecast)                : 팀 DB, 실제 요청

실행 (backend/ 폴더에서): python -m pytest tests/test_forecast.py -q
"""
import pytest
from fastapi.testclient import TestClient

from app.models import VisitorIslandMonthly
from app.services import forecast_service
from app.services.forecast_methods import days_in, forecast, next_month


def _series(years=5, grow=1.0, start=2021):
    """해마다 grow 배로 커지고 매년 같은 계절 모양을 가진 가짜 월별 자료."""
    shape = [80, 85, 95, 110, 115, 105, 130, 140, 110, 120, 100, 90]
    months, vals = [], []
    for y in range(years):
        for m in range(12):
            months.append(f"{start + y}-{m + 1:02d}")
            vals.append(shape[m] * 1000 * grow ** y * days_in(months[-1]) / 30)
    return months, vals


# ── 1. 계산 ──
def test_month_helpers():
    assert next_month("2026-10") == "2026-11"
    assert next_month("2026-12") == "2027-01"
    assert days_in("2024-02") == 29 and days_in("2025-02") == 28


@pytest.mark.parametrize("method", ["hw", "growth3"])
def test_forecast_follows_seasonal_pattern(method):
    # 계절 모양이 매년 같고 10%씩 크는 자료 → 다음 달(2026-01)은 2025-01의 약 1.1배
    months, vals = _series(grow=1.1)
    r = forecast(months, vals, method, hw_start=0)
    expect = vals[-12] * 1.1
    assert abs(r["predicted"] - expect) / expect < 0.05
    assert r["low"] <= r["predicted"] <= r["high"]
    assert len(r["backtest"]) == 12 and r["backtest"][-1]["year_month"] == "2025-12"
    assert r["backtest_mape_pct"] < 5


# ── 2. 서비스 (DB 없이: ORM 객체를 직접 만들어 넘김) ──
def _rows(**kw):
    months, vals = _series(**kw)
    return [VisitorIslandMonthly(year_month=m, total_visitors=round(v), domestic_visitors=round(v * .85),
                                 foreign_visitors=round(v * .15)) for m, v in zip(months, vals)]


def test_service_builds_three_items():
    rows = _rows(years=4, grow=1.05, start=2023)
    d = forecast_service.visitors_forecast(rows)
    assert (d["base_month"], d["target_month"]) == ("2026-12", "2027-01")
    assert [i["visitor_type"] for i in d["items"]] == ["전체", "내국인", "외국인"]
    jan26 = next(r for r in rows if r.year_month == "2026-01")  # 작년 같은 달
    assert d["items"][0]["last_year_actual"] == jan26.total_visitors


def test_service_not_enough_data():
    with pytest.raises(forecast_service.NotEnoughData):
        forecast_service.visitors_forecast(_rows(years=2, start=2023))  # 2023-01부터 36개월 필요


# ── 3·4. 리포지토리 · API (팀 DB) ──
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.repositories import visitor_repository  # noqa: E402

try:
    with SessionLocal() as _s:
        _s.connection()
    DB = True
except Exception:
    DB = False
client = TestClient(app)
needs_db = pytest.mark.skipif(not DB, reason="DB 연결 안 됨")


@needs_db
def test_repository_reads_with_orm():
    with SessionLocal() as db:
        rows = visitor_repository.list_monthly(db)
    assert rows and isinstance(rows[0], VisitorIslandMonthly)
    assert rows[0].year_month == "2016-01"
    assert [r.year_month for r in rows] == sorted(r.year_month for r in rows)
    assert all(r.total_visitors == r.domestic_visitors + r.foreign_visitors for r in rows[-12:])


@needs_db
def test_visitors_forecast_api():
    r = client.get("/api/forecast/visitors")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["target_month"] == next_month(d["base_month"])  # DB 마지막 달의 다음 달
    assert [i["visitor_type"] for i in d["items"]] == ["전체", "내국인", "외국인"]
    tot, dom, fo = d["items"]
    for i in d["items"]:
        assert 0 < i["low"] <= i["predicted"] <= i["high"]
        assert len(i["backtest"]) == 12 and i["backtest"][-1]["year_month"] == d["base_month"]
    # 내국인 + 외국인 예측이 전체 예측과 크게 다르지 않음 (방법이 달라 똑같지는 않음)
    assert abs(dom["predicted"] + fo["predicted"] - tot["predicted"]) / tot["predicted"] < 0.15
    assert tot["method"].startswith("Holt-Winters")
