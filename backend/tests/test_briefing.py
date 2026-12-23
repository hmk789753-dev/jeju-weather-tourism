"""기관 브리핑 테스트 (2026-12-23 홍미경) — 계산은 DB 없이 가짜 자료로, API 는 팀 DB로.

실행 (backend/ 폴더에서): python -m pytest tests/test_briefing.py -q
"""
from fastapi.testclient import TestClient

from app.models import VisitorIslandMonthly, WeatherStationMonthly
from app.schemas.briefing import Briefing
from app.services import briefing_service as bs
from app.services import forecast_service
from tests.test_forecast import DEC15, _rows, _weather


def _brief():
    rows = _rows(years=4, grow=1.0, start=2023)          # 2023-01 ~ 2026-12, 해마다 같은 계절 모양
    return bs.build(rows, _weather(), forecast_service.visitors_forecast(rows, today=DEC15))


def test_build_shape_and_next_three_months():
    d = _brief()
    Briefing.model_validate(d)
    assert [m["year_month"] for m in d["months"]] == ["2027-01", "2027-02", "2027-03"]
    assert d["usual_years"] == "2024–2026"                # 12달이 다 있는 최근 3년
    assert len(d["festival_calendar"]) == 12


def test_crowd_is_per_day():
    """2월처럼 날수가 적은 달도 하루 평균으로 비교 — 가짜 자료는 하루 평균 모양이 shape 그대로."""
    cal = _brief()["festival_calendar"]
    # shape: 1월 80 · 8월 140 → 1월은 연평균보다 적고, 8월은 가장 많음
    assert cal[0]["crowd_pct"] < 0 and max(cal, key=lambda p: p["crowd_pct"])["month"] == 8


def test_festival_kind_rules():
    base = {"rain_days": 9.0, "temp_c": 15.0, "heatwave_days": 0.0}
    assert bs.festival_kind({**base, "crowd_pct": 4.0})["kind"] == "busy"            # 이미 붐빔
    assert bs.festival_kind({**base, "crowd_pct": -6.0})["kind"] == "outdoor"        # 한산 + 날씨 좋음
    assert bs.festival_kind({**base, "crowd_pct": -6.0, "rain_days": 13.0})["kind"] == "indoor"   # 비 잦음
    assert bs.festival_kind({**base, "crowd_pct": -6.0, "temp_c": 7.0})["kind"] == "indoor"       # 추움


def test_risks_and_peak():
    d = _brief()
    # 가짜 날씨: 최대 순간풍속 20 m/s, 1월 평균기온 6℃ → 강풍 없음 · 추위 있음
    jan = d["months"][0]
    assert [r["kind"] for r in jan["risks"]] == ["cold"]
    # 3월 뒤 처음 오는 성수기(+3% 이상) = 4월(shape 110), 준비는 2개월 전 2월까지
    assert d["peak"] == {"year_month": "2027-04", "crowd_pct": d["festival_calendar"][3]["crowd_pct"], "prepare_by": "2027-02"}


def test_pick_prefers_outdoor_then_quieter():
    d = _brief()
    pick = d["festival_pick"]
    kinds = {m["year_month"]: m["festival"]["kind"] for m in d["months"]}
    if "outdoor" in kinds.values():
        assert pick["kind"] == "outdoor"
    assert pick["year_month"] in kinds


def test_recent_years_needs_full_year():
    rows = [VisitorIslandMonthly(year_month=f"2025-{m:02d}", total_visitors=1) for m in range(1, 13)]
    rows += [VisitorIslandMonthly(year_month="2026-01", total_visitors=1)]
    assert bs.recent_years(rows) == [2025]
    assert bs.month_profile(rows, [WeatherStationMonthly(station_id=184, year_month="2025-01")], []) == []


def test_api_briefing(team_db):
    from app.main import app
    r = TestClient(app).get("/api/briefing")
    assert r.status_code == 200
    d = r.json()
    assert len(d["months"]) == 3 and len(d["festival_calendar"]) == 12
    assert all(m["level"] in ("붐빔", "보통", "한산") for m in d["months"])
