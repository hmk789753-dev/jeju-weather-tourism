"""계절별 관광 추이 API 테스트 (팀 DB를 읽기만 함, AI 서버는 부르지 않음).

실행 (backend/ 폴더에서): python -m pytest tests/test_season_trend.py -q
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
    assert (rows[0]["season_year"], rows[0]["season"]) == (2018, "봄")  # 2017 겨울(2017.12~2018.02)은 뺌
    # 겨울 = 12월이 속한 해 (김경철 계절 API와 같은 기준), 겨울 비교 기준은 2018 겨울
    w = next(r for r in rows if r["season_year"] == 2018 and r["season"] == "겨울")
    assert w["vs_2019_pct"] == 0.0 and not w["is_partial"]
    # 2025 겨울 = 2025.12~2026.02 → 데이터가 2026-10 까지라 온전함, 2026 겨울은 아직 없음
    assert not next(r for r in rows if r["season_year"] == 2025 and r["season"] == "겨울")["is_partial"]
    assert not any(r["season_year"] == 2026 and r["season"] == "겨울" for r in rows)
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


# ---------- 기관 질문 API (v3) ----------
def test_q1_offpeak_ratio():
    d = get("/api/season/offpeak")
    assert d["base"]["year"] == 2019 and d["base"]["peak_low_ratio"] > 1
    assert d["latest"]["year"] == 2025 and not d["latest"]["is_partial"]
    assert d["years"][-1]["is_partial"]  # 2026 은 1~10월
    assert d["ratio_change"] == round(d["latest"]["peak_low_ratio"] - d["base"]["peak_low_ratio"], 2)
    get("/api/season/offpeak", status=422, start_year=2025, end_year=2019)


def test_q2_recovery():
    d = get("/api/season/recovery", visitor_type="외국인")
    assert len(d["seasons"]) == 4 and d["slowest"] == d["seasons"][0]["season"]
    for s in d["seasons"]:
        assert s["base_season_year"] == (2018 if s["season"] == "겨울" else 2019)  # 2019 겨울엔 코로나 시작(2020-02)이 섞임
        base = next(x for x in s["series"] if x["season_year"] == s["base_season_year"])
        assert base["recovery_pct"] == 100.0 and s["base_per_day"] == base["per_day"]
    assert len(get("/api/season/recovery", season="겨울")["seasons"]) == 1


def test_q7_region_change():
    d = get("/api/season/region-change", limit=3)
    assert len(d["rising"]) == 3 and all(x["change_pp"] > 0 for x in d["rising"])
    assert all(x["change_pp"] < 0 for x in d["falling"])
    assert abs(sum(x["share_pct"] for x in d["regions"]) - 100) < 1
    assert abs(d["top3_share_pct"]["recent"] - sum(x["share_pct"] for x in d["regions"][:3])) < 0.3


def test_q9_spots():
    d = get("/api/season/spots", season="가을", age_group="20대", limit=5)
    top = d["seasons"]["가을"]["top"]
    assert len(top) == 5 and [x["search"] for x in top] == sorted((x["search"] for x in top), reverse=True)
    assert all(x["is_new"] == (x["rank_2019"] is None or x["rank_2019"] > 5) for x in top)
    # 비교 구간 = 언제 오나와 같은 세 구간 (3개월 다 있는 계절만): 코로나 전 2018~19, 겨울만 2018
    assert d["seasons"]["가을"]["periods"] == {"코로나 전": [2018, 2019], "회복기": [2023, 2024, 2025]}
    w = get("/api/season/spots", season="겨울", limit=3)["seasons"]["겨울"]["periods"]
    assert w["코로나 전"] == [2018] and w["회복기"][0] == 2023


def test_where_periods():
    W = get("/api/season/where")
    assert W["periods"]["봄"]["코로나 전"] == [2018, 2019] and W["periods"]["겨울"]["코로나"] == [2019, 2020, 2021, 2022]
    assert set(W["rank_pre"]["여름"]) <= {x["name"] for x in W["top"]["여름"]}


def test_datalab_spots():
    r = client.get("/api/season/datalab-spots", params={"season": "여름", "limit": 5})
    if r.status_code == 503:
        pytest.skip("데이터랩 표 적재 전")
    d = r.json()["seasons"]["여름"]
    assert d["periods"]["외지인"]["코로나 전"] == [2018, 2019] and 2023 in d["periods"]["외지인"]["회복기"]
    for vt in ("전체", "외지인", "현지인"):
        top = d["spots"][vt]
        assert len(top) == 5 and [x["search"] for x in top] == sorted((x["search"] for x in top), reverse=True)
        assert "제주국제공항" not in {x["name"] for x in top}          # 교통시설은 뺌
    assert set(d["spots"]["외지인만"]) <= {x["name"] for x in d["spots"]["외지인"]}
    a = d["attractions"]["전체"]
    assert a["n_both"] > 0 and a["yearly"][0]["season_year"] == 2018
    assert all(x["change_pct"] > 0 for x in a["rising"][:1])


def test_q11_weather_impact():
    d = get("/api/season/weather-impact", visitor_type="내국인")
    c = {x["condition"]: x for x in d["conditions"]}
    assert set(c) == {"rain", "heavy_rain", "strong_wind", "heat"}
    assert c["heavy_rain"]["days"] < c["rain"]["days"]          # 30mm 이상은 1mm 이상의 일부
    assert c["heavy_rain"]["vs_expected_pct"] < 0               # 큰비 오는 날은 평소보다 적음
    assert get("/api/season/weather-impact", season="겨울")["total_days"] < d["total_days"]


def test_q12_weather_kind():
    d = get("/api/season/weather-kind")
    assert len(d["monthly_weather"]) == 12 and d["n_months"] > 60
    beach = next(x for x in d["kinds"] if x["kind"] == "해변·바다")
    assert beach["r_season"] > 0.5 and beach["per_step_pp"] > 0  # 더울수록 해변 검색 비중이 큼
    get("/api/season/weather-kind", status=422, weather="snow")
