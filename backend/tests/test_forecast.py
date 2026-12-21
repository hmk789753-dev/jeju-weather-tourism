"""다음 달 입도객 예측 API 테스트 (홍미경). 계산 부분은 DB 없이, API 부분은 팀 DB를 읽기만 함.

실행 (backend/ 폴더에서): python -m pytest tests/test_forecast.py -q
"""
import pytest
from fastapi.testclient import TestClient

from app.routers.forecast import days_in, forecast, next_month


# ── 계산 (DB 없이) ──
def test_month_helpers():
    assert next_month("2026-10") == "2026-11"
    assert next_month("2026-12") == "2027-01"
    assert days_in("2024-02") == 29 and days_in("2025-02") == 28


def _series(years=5, grow=1.0):
    """해마다 grow 배로 커지고 매년 같은 계절 모양을 가진 가짜 월별 자료 (2021-01부터)."""
    shape = [80, 85, 95, 110, 115, 105, 130, 140, 110, 120, 100, 90]
    months, vals = [], []
    for y in range(years):
        for m in range(12):
            months.append(f"{2021 + y}-{m + 1:02d}")
            vals.append(shape[m] * 1000 * grow ** y * days_in(months[-1]) / 30)
    return months, vals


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


# ── API (팀 DB) ──
from app.db import connect  # noqa: E402
from app.main import app  # noqa: E402

try:
    connect().close()
    DB = True
except Exception:
    DB = False
client = TestClient(app)


@pytest.mark.skipif(not DB, reason="DB 연결 안 됨")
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
