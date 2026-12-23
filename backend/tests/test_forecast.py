"""다음 3개월 입도객 예측 테스트 (홍미경) — 층마다 따로 시험합니다.

  1. 계산(services/forecast_methods)      : DB 없이 가짜 숫자로
  2. 서비스(services/forecast_service)    : DB 없이 가짜 ORM 객체로
  3. 리포지토리(repositories/...)         : 팀 DB를 ORM으로 읽기만
  4. API(routers/forecast)                : 팀 DB, 실제 요청
  + 날씨(services/forecast_weather · kma_client, 2026-12-22): DB·인터넷 없이 가짜 날씨로

실행 (backend/ 폴더에서): python -m pytest tests/test_forecast.py -q
"""
from datetime import date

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


@pytest.mark.parametrize("method", ["hw", "growth3", "growth1", "hw_g1", "median3"])
def test_forecast_follows_seasonal_pattern(method):
    # 계절 모양이 매년 같고 10%씩 크는 자료 → 2026-01~03은 각각 2025년 같은 달의 약 1.1배
    months, vals = _series(grow=1.1)
    out = forecast(months, vals, method, hw_start=0)
    assert [r["year_month"] for r in out] == ["2026-01", "2026-02", "2026-03"]
    for k, r in enumerate(out):
        expect = vals[-12 + k] * 1.1
        assert r["months_ahead"] == k + 1
        assert abs(r["predicted"] - expect) / expect < 0.05
        assert r["low"] <= r["predicted"] <= r["high"]
        assert len(r["backtest"]) == 12 and r["backtest"][-1]["year_month"] == "2025-12"
        assert r["backtest_mape_pct"] < 5 and r["accuracy_pct"] == round(100 - r["backtest_mape_pct"], 1)


# ── 2. 서비스 (DB 없이: ORM 객체를 직접 만들어 넘김) ──
def _rows(**kw):
    months, vals = _series(**kw)
    return [VisitorIslandMonthly(year_month=m, total_visitors=round(v), domestic_visitors=round(v * .85),
                                 foreign_visitors=round(v * .15)) for m, v in zip(months, vals)]


DEC15 = date(2026, 12, 15)   # 테스트 기준 '오늘' (가짜 자료 마지막 달 2026-12 와 같은 달)


def test_service_builds_three_items():
    rows = _rows(years=4, grow=1.05, start=2023)
    d = forecast_service.visitors_forecast(rows, today=DEC15)
    assert d["base_month"] == "2026-12" and d["target_months"] == ["2027-01", "2027-02", "2027-03"]
    assert d["pending_months"] == [] and d["today"] == "2026-12-15"   # 자료가 이번 달까지 있으면 통계 발표 전 달 없음
    assert [i["visitor_type"] for i in d["items"]] == ["전체", "내국인", "외국인"]
    jan = d["items"][0]["months"][0]
    jan26 = next(r for r in rows if r.year_month == "2026-01")  # 작년 같은 달
    assert jan["season"] == "겨울" and jan["last_year_actual"] == jan26.total_visitors
    assert jan["yoy_pct"] == round((jan["predicted"] / jan26.total_visitors - 1) * 100, 1)
    assert d["items"][0]["months"][2]["season"] == "봄"
    assert len(forecast_service.visitors_forecast(rows, ahead=1, today=DEC15)["target_months"]) == 1


def test_service_today_based_with_pending_months():
    # 자료는 2026-12 까지, 오늘은 2027-02 → 1·2월은 통계 발표 전(pending), 카드는 3·4·5월 (자료에서 3~5개월 뒤)
    d = forecast_service.visitors_forecast(_rows(years=4, grow=1.05, start=2023), today=date(2027, 2, 10))
    assert d["pending_months"] == ["2027-01", "2027-02"] and d["target_months"] == ["2027-03", "2027-04", "2027-05"]
    ms = d["items"][0]["months"]
    assert [m["months_ahead"] for m in ms] == [1, 2, 3, 4, 5]
    assert [m["months_from_now"] for m in ms] == [-1, 0, 1, 2, 3]
    assert [m["pending"] for m in ms] == [True, True, False, False, False]
    assert ms[2]["accuracy_pct"] >= ms[4]["accuracy_pct"] - 1   # 멀리 볼수록 정확도가 (대체로) 낮아짐
    with pytest.raises(forecast_service.NotEnoughData):   # 자료가 너무 오래됨 (마지막 자료에서 6개월 넘게)
        forecast_service.visitors_forecast(_rows(years=4, start=2023), today=date(2027, 5, 1))


def test_service_not_enough_data():
    with pytest.raises(forecast_service.NotEnoughData):
        forecast_service.visitors_forecast(_rows(years=3, start=2023), today=DEC15)  # 2023-01부터 39개월 필요 (36 + 3개월 앞 시험)


# ── 2-1. 날씨 붙이기 (DB·인터넷 없이) ──
from app import kma_client  # noqa: E402
from app.models import WeatherStationMonthly  # noqa: E402
from app.services import forecast_weather  # noqa: E402

RAINY = {"2024-03", "2025-06", "2026-09", "2019-03"}   # 비 온 날이 많았던 달 (입도객도 5% 적게)


def _weather():
    out = []
    for y in range(2016, 2027):
        for m in range(1, 13):
            ym = f"{y}-{m:02d}"
            for stn in (184, 185, 188, 189):
                out.append(WeatherStationMonthly(station_id=stn, year_month=ym, avg_temp_c=5 + m, rain_mm=200 if ym in RAINY else 80,
                                                 rain_days=15 if ym in RAINY else 8, max_gust_ms=20, heatwave_days=0))
    return out


def test_weather_attach_normals_scenarios_and_observed():
    rows = _rows(years=4, grow=1.05, start=2023)
    for r in rows:
        if r.year_month in RAINY:
            r.total_visitors = round(r.total_visitors * 0.95)
    d = forecast_service.visitors_forecast(rows, today=DEC15)
    obs = {"2027-01": {"days": 31, "days_in_month": 31, "complete": True, "until": "2027-01-31", "temp_c": 6.0,
                       "rain_mm": 90.0, "rain_days": 20.0, "max_gust_ms": 20.0, "heatwave_days": 0.0}}
    outlook = {"issued": "2026-12-23", "months": {"2027-02": {"temp": {"낮음": 20, "비슷": 30, "높음": 50}}}}
    d = forecast_weather.attach(d, rows, _weather(), observe=obs.get, outlook=outlook)
    w = d["weather"]
    assert [m["year_month"] for m in w["months"]] == d["target_months"]
    jan, feb, mar = w["months"]
    assert jan["normal"] == {"temp_c": 6.0, "rain_mm": 80, "rain_days": 8.0, "max_gust_ms": 20.0, "heatwave_days": 0.0,
                             "years": "2017–2026"}   # 최근 10년 평균
    # 3월만 비 많은 해가 있었음 (10년 중 2번: 2019 · 2024) → 시나리오는 3월에만, 효과는 마이너스
    assert jan["scenarios"] == [] and feb["scenarios"] == []
    s = mar["scenarios"][0]
    assert s["condition"] == "rainy" and s["chance"] == "10년 중 2번" and s["effect_pct"] < 0
    assert s["predicted"] == round(d["items"][0]["months"][2]["predicted"] * (1 + s["effect_pct"] / 100))
    # 다 끝난 1월은 실제로 비가 많았음 → 1월에 그 시나리오가 없으니 반영값은 예측 그대로
    assert jan["happened"] == ["rainy"] and jan["adjusted"] == d["items"][0]["months"][0]["predicted"]
    assert feb["observed"] is None and feb["outlook"]["temp"] == "높음" and mar["outlook"] is None
    assert w["effect_basis"].startswith("2024-01 ~ 2026-12")
    from app.schemas.forecast import VisitorsForecast
    VisitorsForecast.model_validate(d)


def test_kma_client_skips_without_key_or_future(monkeypatch):
    monkeypatch.setenv("DATA_GO_KR_KEY", "")
    assert kma_client.month_weather("2026-11", today=date(2026, 12, 22)) is None   # 키 없음
    monkeypatch.setenv("DATA_GO_KR_KEY", "x")
    assert kma_client.month_weather("2027-01", today=date(2026, 12, 22)) is None   # 아직 시작 안 한 달
    assert kma_client.month_weather("2026-12", today=date(2026, 12, 1)) is None    # 어제 자료가 이 달에 없음



def test_kma_client_short_timeout_and_remembers_failure(monkeypatch):
    """기상청이 느리거나 실패해도 오래 기다리지 않음 (12-23 리뷰): 3초 제한 + 실패를 10분 기억."""
    assert kma_client.TIMEOUT.connect + kma_client.TIMEOUT.read <= 3
    monkeypatch.setenv("DATA_GO_KR_KEY", "x")
    kma_client._cache.clear()
    calls = []

    def fail(*a, **k):
        calls.append(1)
        raise kma_client.httpx.ConnectTimeout("느림")
    monkeypatch.setattr(kma_client.httpx, "get", fail)
    today = date(2026, 12, 22)
    assert kma_client.month_weather("2026-11", today=today) is None
    first = len(calls)
    assert kma_client.month_weather("2026-11", today=today) is None   # 두 번째는 부르지 않음
    assert len(calls) == first
    kma_client._cache.clear()


def test_attach_observes_months_at_once():
    """여러 달 실제 날씨를 한꺼번에 부름: 달마다 0.3초 걸려도 전체가 달 수만큼 늘지 않음."""
    import time as _t
    seen = []

    def slow(ym):
        seen.append(ym)
        _t.sleep(0.3)
        return None
    rows = _rows(years=4, grow=1.05, start=2023)
    d = forecast_service.visitors_forecast(rows, today=DEC15)
    t0 = _t.time()
    forecast_weather.attach(d, rows, _weather(), observe=slow, outlook={})
    assert len(seen) == 3                 # 3개월 모두 물어봄
    assert _t.time() - t0 < 0.8           # 차례로면 0.9초 이상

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
    assert rows[0].year_month <= "2020-01"   # 팀 통일 기간(2020-01~) 이전부터 있음
    assert [r.year_month for r in rows] == sorted(r.year_month for r in rows)
    assert all(r.total_visitors == r.domestic_visitors + r.foreign_visitors for r in rows[-12:])


@needs_db
def test_visitors_forecast_api():
    r = client.get("/api/forecast/visitors")
    assert r.status_code == 200, r.text
    d = r.json()
    cur = d["today"][:7]
    m1 = next_month(max(cur, d["base_month"]))
    assert d["target_months"] == [m1, next_month(m1), next_month(next_month(m1))]  # 오늘 기준 다음 달부터 3개월
    gap = len(d["pending_months"])                                                 # 마지막 자료 ~ 이번 달 (통계 발표 전)
    assert all(d["base_month"] < m <= cur for m in d["pending_months"])
    assert [i["visitor_type"] for i in d["items"]] == ["전체", "내국인", "외국인"]
    tot, dom, fo = d["items"]
    for i in d["items"]:
        assert [m["months_ahead"] for m in i["months"]] == list(range(1, gap + 4))
        assert [m["year_month"] for m in i["months"] if not m["pending"]] == d["target_months"]
        for m in i["months"]:
            assert 0 < m["low"] <= m["predicted"] <= m["high"]
            assert 50 < m["accuracy_pct"] < 100
            assert len(m["backtest"]) == 12 and m["backtest"][-1]["year_month"] == d["base_month"]
    # 내국인 + 외국인 예측이 전체 예측과 크게 다르지 않음 (방법이 달라 똑같지는 않음)
    for t, a, b in zip(tot["months"], dom["months"], fo["months"]):
        assert abs(a["predicted"] + b["predicted"] - t["predicted"]) / t["predicted"] < 0.15
    assert tot["method"].startswith("Holt-Winters")
    assert len(client.get("/api/forecast/visitors", params={"ahead": 1}).json()["target_months"]) == 1
    assert client.get("/api/forecast/visitors", params={"ahead": 4}).status_code == 422
    # 날씨: 예측하는 달마다 평년 날씨 (관측은 키·인터넷이 있을 때만)
    w = d["weather"]
    assert [m["year_month"] for m in w["months"]] == d["pending_months"] + d["target_months"]
    for m in w["months"]:
        assert -10 < m["normal"]["temp_c"] < 35 and m["normal"]["rain_days"] > 0
        for s in m["scenarios"]:
            assert abs(s["effect_pct"]) < 10 and 0 < s["chance_pct"] <= 50


def test_not_enough_data_is_422_not_503(monkeypatch):
    """자료 부족은 422 — 503 이면 화면(api.js)이 'DB 꺼짐'으로 보고 다른 메뉴까지 예시값으로 바꿈 (12-23)"""
    from app.database import get_db
    from app.main import app
    from app.repositories import visitor_repository
    def boom(rows, ahead):
        raise forecast_service.NotEnoughData("예측에 필요한 입도객 자료가 부족합니다")
    monkeypatch.setattr(visitor_repository, "list_monthly", lambda db: [])
    monkeypatch.setattr(forecast_service, "visitors_forecast", boom)
    app.dependency_overrides[get_db] = lambda: None
    try:
        r = TestClient(app).get("/api/forecast/visitors")
    finally:
        app.dependency_overrides.pop(get_db, None)
    assert r.status_code == 422 and "부족" in r.json()["detail"]
