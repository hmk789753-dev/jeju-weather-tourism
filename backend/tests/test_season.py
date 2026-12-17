"""계절별 관광 추이 API 테스트 (팀 DB를 읽기만 함, AI 서버는 부르지 않음).

실행 (backend/ 폴더에서): python -m pytest tests/test_season.py -q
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


def get(url, status=200, **params):
    r = client.get(url, params=params)
    assert r.status_code == status, r.text
    return r.json()


def test_summary_fields_and_season_year():
    rows = get("/api/season/summary")
    assert {r["season"] for r in rows} == {"봄", "여름", "가을", "겨울"}
    assert rows[0]["season_year"] == 2018  # 2017-12 는 2018 겨울 계산에만 씀
    w = next(r for r in rows if r["season_year"] == 2019 and r["season"] == "겨울")
    assert w["vs_2019_pct"] == 0.0 and not w["is_partial"]
    # 2026 가을은 9~10월만 → 진행 중, 그해 비중 없음
    fall26 = next(r for r in rows if r["season_year"] == 2026 and r["season"] == "가을")
    assert fall26["is_partial"] and fall26["share_pct"] is None
    # 한 해 네 계절 비중 합 = 100
    assert abs(sum(r["share_pct"] for r in rows if r["season_year"] == 2025) - 100) < 0.5


def test_summary_filter():
    rows = get("/api/season/summary", season="여름")
    assert rows and all(r["season"] == "여름" for r in rows)
    get("/api/season/summary", status=422, season="장마")


def test_when_filters_by_season():
    all_ = get("/api/season/when")
    assert set(all_["weekday"]) == {"봄", "여름", "가을", "겨울"}
    assert all_["monthly"][0]["ym"] == "2017-12" and all_["monthly"][-1]["ym"] == "2026-10"
    one = get("/api/season/when", season="겨울")
    assert set(one["weekday"]) == {"겨울"} and set(one["weather"]) == {"겨울"}
    assert [p["period"] for p in one["periods"]["겨울"]] == ["코로나 전", "코로나", "회복기"]
    assert len(one["weekday"]["겨울"]) == 7


def test_where_top_and_lift():
    d = get("/api/season/where", season="여름")
    assert set(d["top"]) == {"여름"} and len(d["top"]["여름"]) == 10
    counts = [x["n"] for x in d["top"]["여름"]]
    assert counts == sorted(counts, reverse=True)
    lifts = [x["lift"] for x in d["lift"]["여름"]]
    assert lifts == sorted(lifts, reverse=True) and lifts[0] > 1
    assert len(d["spot_xy"]) >= 180


def test_region_click():
    d = get("/api/season/region", region_name="애월읍", season="여름")
    assert d["sigungu"] == "제주시" and d["spots"]
    assert 0 < d["search_share_pct"] < 100
    assert d["weather"]["avg_temp_c"] > 20  # 여름
    get("/api/season/region", status=404, region_name="없는동")


def test_insight_preview_has_only_aggregates():
    d = get("/api/season/insight", tab="where", season="봄", preview="true")
    assert d["result"] is None and "봄 검색 Top 5" in d["prompt"] and "JSON" in d["prompt"]
    d = get("/api/season/insight", tab="when", season="전체", preview="true")
    assert all(s in d["prompt"] for s in ["봄:", "여름:", "가을:", "겨울:"])
