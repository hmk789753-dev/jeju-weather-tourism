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


def test_correlation_tour_spending():
    for target in ["tour_spending_domestic", "tour_spending_foreign"]:
        r = get("/api/analysis/correlation", weather="rain_days", target=target)
        assert r["n"] == 60 and -1 <= r["r_seasonal_adjusted"] <= 1

def test_daily_apis_removed_and_range_checked():
    # 2026-12-21 팀 규칙: 월별 자료만 · 2020-01 ~ 2026-10
    assert client.get("/api/analysis/visitors/daily-condition").status_code == 404
    assert client.get("/api/analysis/spending/daily").status_code == 404
    r = client.get("/api/analysis/visitors/monthly", params={"start": "2019-01", "end": "2020-12"})
    assert r.status_code == 422 and "자료 없음" in r.json()["detail"]
