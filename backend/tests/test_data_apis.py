"""입도객·지역·렌터카·AI 인사이트 API 테스트 (팀 DB를 읽기만 함, AI 서버는 부르지 않음).

실행 (backend/ 폴더에서): python -m pytest tests -q
"""
import pytest
from fastapi.testclient import TestClient

from app import ai_client
from app.db import connect
from app.main import app

try:
    connect().close()
except Exception as e:
    pytest.skip(f"DB 연결 안 됨: {e}", allow_module_level=True)

client = TestClient(app)


def get(url, status=200, **params):
    r = client.get(url, params=params)
    assert r.status_code == status, r.text
    return r.json()


def test_visitors_monthly_matches_analysis():
    rows = get("/api/visitors/monthly")
    assert len(rows) == 60
    aug = next(r for r in rows if r["year_month"] == "2025-08")
    assert aug["total_visitors"] == 1329111
    assert aug["total_visitors"] == aug["domestic_visitors"] + aug["foreign_visitors"]


def test_visitors_daily_limit():
    assert len(get("/api/visitors/daily", start_date="2025-08-01", end_date="2025-08-31")) == 31
    get("/api/visitors/daily", status=422, start_date="2024-01-01", end_date="2025-12-31")


def test_visitors_by_month():
    rows = get("/api/visitors/by-month")
    assert [r["month"] for r in rows] == list(range(1, 13))
    assert all(r["years"] == 5 for r in rows)


def test_region_list_and_errors():
    rows = get("/api/region/list")
    assert len(rows) == 43 and all(r["coastal_type"] for r in rows)
    assert len(get("/api/region/list", sigungu="제주시")) == 26
    get("/api/region/places", status=404, region_name="없는동")
    get("/api/region/beaches/yearly", status=404, beach_name="없는해변")


def test_beaches_and_places():
    assert len(get("/api/region/beaches")) == 12
    places = get("/api/region/places", limit=5)
    assert len(places) == 5 and all("공항" not in p["place_name"] for p in places)
    counts = [p["mention_count"] for p in places]
    assert counts == sorted(counts, reverse=True)


def test_marine():
    m = get("/api/region/marine/monthly", start="2025-08", end="2025-08", visitor_group="제주 전체")
    assert len(m) == 1 and m[0]["region_count"] == 43
    y = get("/api/region/marine/yearly", base_year=2025)
    assert len(y) == 43


def test_rentcar():
    rows = get("/api/rentcar/monthly", start="2025-01", end="2025-10")
    assert len(rows) == 10 and all(0 < r["utilization_rate_pct"] <= 100 for r in rows)


@pytest.mark.parametrize(
    "url,params",
    [
        ("/api/insights/weather-visitors", {}),
        ("/api/insights/month", {"year_month": "2025-08"}),
        ("/api/insights/region", {"region_name": "애월읍"}),
    ],
)
def test_insight_preview(url, params):
    j = get(url, preview="true", **params)
    assert j["result"] is None
    assert j["prompt"].startswith("너는 제주 관광 데이터 분석가야")
    assert '"summary"' in j["prompt"]


def test_insight_with_fake_ai(monkeypatch):
    monkeypatch.setattr(ai_client, "generate", lambda prompt: '{"summary": "요약", "risks": [], "actions": ["제안"]}')
    j = get("/api/insights/month", year_month="2025-08")
    assert j["result"] == {"summary": "요약", "risks": [], "actions": ["제안"], "parsed": True, "truncated": False}
    assert j["is_mock"] is False


def test_insight_unknown():
    get("/api/insights/month", status=404, year_month="2010-01", preview="true")
    get("/api/insights/region", status=404, region_name="없는동", preview="true")
