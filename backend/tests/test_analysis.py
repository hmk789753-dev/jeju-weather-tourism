"""날씨 × 관광 결합 분석 API 테스트 (팀 DB를 읽기만 함).

실행 (backend/ 폴더에서): python -m pytest tests -q
"""
import pytest
from fastapi.testclient import TestClient

from app.db import connect
from app.main import app

try:
    connect().close()
except Exception as e:
    pytest.skip(f"DB 연결 안 됨: {e}", allow_module_level=True)

client = TestClient(app)


def get(url, **params):
    r = client.get(url, params=params)
    assert r.status_code == 200, r.text
    return r.json()


def test_visitors_monthly():
    rows = get("/api/analysis/visitors/monthly")
    assert len(rows) == 60
    aug = next(r for r in rows if r["year_month"] == "2025-08")
    assert aug["total_visitors"] == 1329111  # visitor_island_monthly 원본 값
    # 같은 월 평균 대비 편차는 월마다 합이 0 근처
    augs = [r["visitors_vs_month_avg_pct"] for r in rows if r["year_month"].endswith("-08")]
    assert len(augs) == 5 and abs(sum(augs)) < 1


def test_region_spending_monthly():
    rows = get("/api/analysis/region/spending/monthly", start="2025-08", end="2025-08")
    assert len(rows) == 43
    one = get("/api/analysis/region/spending/monthly", region_name="노형동", consumer_type="도민")
    assert len(one) == 60 and all(r["region_name"] == "노형동" for r in one)


def test_region_spending_matches_spending_api():
    a = get("/api/analysis/region/spending/monthly", start="2025-08", end="2025-08", region_name="노형동")
    s = get("/api/spending/region/monthly", start="2025-08", end="2025-08", region_name="노형동")
    assert a[0]["sales_krw"] == s[0]["sales_krw"]


def test_correlation_visitors():
    r = get("/api/analysis/correlation", weather="rain_mm", target="visitors")
    assert r["n"] == 60
    assert -1 <= r["r_seasonal_adjusted"] <= 1
    assert r["interpretation"]


def test_correlation_card_region():
    r = get("/api/analysis/correlation", weather="rain_days", target="card_sales", region_name="노형동")
    assert r["n"] == 60


@pytest.mark.parametrize(
    "target", ["night_spending_ratio", "bccard_leisure", "bccard_lodging", "bccard_food", "bccard_resident"]
)
def test_correlation_spending_targets(target):
    r = get("/api/analysis/correlation", weather="rain_days", target=target)
    assert r["n"] == 60
    assert -1 <= r["r_seasonal_adjusted"] <= 1
    assert r["interpretation"]


def test_correlation_spending_no_region():
    r = client.get("/api/analysis/correlation", params={"target": "bccard_food", "region_name": "노형동"})
    assert r.status_code == 422


def test_correlation_needs_24_months():
    r = client.get("/api/analysis/correlation", params={"start": "2025-01", "end": "2025-12"})
    assert r.status_code == 422


def test_correlation_region_only_for_card():
    r = client.get("/api/analysis/correlation", params={"target": "visitors", "region_name": "노형동"})
    assert r.status_code == 422


@pytest.mark.parametrize("condition", ["rain", "heavy_rain", "strong_wind", "heat"])
def test_daily_condition(condition):
    r = get("/api/analysis/visitors/daily-condition", condition=condition)
    assert {g["group"] for g in r["groups"]} <= {"해당", "해당 안 됨"}
    assert sum(g["day_count"] for g in r["groups"]) > 1500


def test_daily_condition_short_period():
    r = client.get(
        "/api/analysis/visitors/daily-condition",
        params={"start_date": "2025-08-01", "end_date": "2025-08-10"},
    )
    assert r.status_code == 422


def test_correlation_tour_spending():
    for target in ["tour_spending_domestic", "tour_spending_foreign"]:
        r = get("/api/analysis/correlation", weather="rain_days", target=target)
        assert r["n"] == 60 and -1 <= r["r_seasonal_adjusted"] <= 1


def test_spending_daily():
    rows = get("/api/analysis/spending/daily", start_date="2025-01-01", end_date="2025-12-31")
    assert len(rows) == 365
    assert rows[0]["date"] == "2025-01-01" and rows[0]["weekday"] == "수"
    assert all(r["total_visitors"] and r["rain_mm"] is not None for r in rows)


def test_spending_daily_spans_two_tables():
    # 2023-12(김경철 테이블)과 2024-01(최글라라 테이블)이 끊기지 않고 이어짐
    rows = get("/api/analysis/spending/daily", start_date="2023-12-25", end_date="2024-01-07", visitor_type="내국인")
    assert len(rows) == 14


def test_spending_daily_too_long():
    r = client.get("/api/analysis/spending/daily", params={"start_date": "2024-01-01", "end_date": "2025-06-30"})
    assert r.status_code == 422


def test_spending_daily_unknown_category():
    r = client.get("/api/analysis/spending/daily", params={"category": "없는업종"})
    assert r.status_code == 404


@pytest.mark.parametrize("condition", ["rain", "heavy_rain", "strong_wind", "heat"])
def test_spending_daily_condition(condition):
    r = get("/api/analysis/spending/category-condition", condition=condition,
            start_date="2018-01-01", end_date="2026-10-31")
    assert sum(g["day_count"] for g in r["groups"]) > 3000
