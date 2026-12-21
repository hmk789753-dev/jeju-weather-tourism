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


def test_question_api_preview_facts():
    # 2026-12-21 최글라라: 언제 왐서·어디 감나 질문 API — AI 에는 집계값(facts)만
    d = get("/api/season/insight/when", season="winter", question="겨울 비수기 대책은?", preview="true")
    assert d["result"] is None and d["params"]["season"] == "겨울" and d["params"]["question"] == "겨울 비수기 대책은?"
    assert d["facts"] and all(f in d["prompt"] for f in d["facts"]) and "겨울 비수기 대책은?" in d["prompt"]
    assert any("회복률" in f for f in d["facts"]) and any("요일" in f for f in d["facts"])
    w = get("/api/season/insight/where", season="여름", preview="true")
    assert any("카드 매출" in f for f in w["facts"]) and any("입장객" in f for f in w["facts"])
    assert "방문객 수가 아니다" in w["prompt"]   # 검색 = 관심도 주의
    assert "2024-06 ~ 2025-08" in get("/api/season/insight/where", season="여름", start="2024-06", end="2025-08", preview="true")["facts"][0]
    get("/api/season/insight/when", 422, season="장마")


def test_question_api_with_fake_ai(monkeypatch):
    # 실제 AI 서버는 부르지 않음 (팀 토큰 규칙) — 잘린 가짜 답(#13)으로 확인
    from app import ai_client
    monkeypatch.setattr(ai_client, "generate", lambda prompt: '{"summary": "겨울은 토요일에 가장 붐벼요. 화요일은')
    d = get("/api/season/insight/when", season="겨울", question="언제 붐벼?")
    assert d["is_mock"] is False and d["facts"]
    assert d["result"]["summary"] == "겨울은 토요일에 가장 붐벼요." and d["result"]["truncated"] is True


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


def test_where_first_last_span():
    """어디 가나: 코로나 전 대신 기간 첫해 → 마지막 해 (석 달이 다 있는 계절만)"""
    W = get("/api/season/where")
    assert W["span"]["봄"] == [2023, 2024, 2025]                               # 기본 = 최근 3년
    W = get("/api/season/where", start="2018-03", end="2026-08")
    assert W["span"]["여름"][0] == 2018 and W["span"]["여름"][-1] == 2026 and W["span"]["겨울"][-1] == 2025
    assert set(W["rank_first"]["여름"]) <= {x["name"] for x in W["top"]["여름"]}
    assert abs(sum(W["region"]["여름"]["first"].values()) - 100) < 1
    d = get("/api/season/region-change", season="여름", compare="기간 처음", start="2018-03", end="2026-08", limit=3)
    assert d["span"] == {"여름": [2018, 2026]} and d["params"]["compare"] == "기간 처음"
    assert all(x["change_pp"] > 0 for x in d["rising"]) and all(x["change_pp"] < 0 for x in d["falling"])
    assert get("/api/season/region-change")["span"] is None                    # 기본은 예전과 같음 (코로나 전 비교)


def test_attractions():
    r = client.get("/api/season/attractions", params={"season": "여름", "start": "2018-03", "end": "2026-08"})
    if r.status_code == 503:
        pytest.skip("유료관광지 입장객 표 적재 전")
    d = r.json()["seasons"]["여름"]
    # 입장객은 2025-12 까지만 공개 (2026 은 데이터랩에 아직 없음) → 기간을 2026-08 까지 줘도 마지막 해는 2025
    assert d["span"] == [2018, 2025] and d["yearly"][0]["season_year"] == 2018
    assert any(x["is_covid"] for x in d["yearly"]) and len(d["top"]) == 5
    assert [x["visitors"] for x in d["top"]] == sorted((x["visitors"] for x in d["top"]), reverse=True)
    assert all(x["change_pct"] > 0 for x in d["rising"][:1]) and d["n_both"] > 0
    # 2025 겨울(2025-12~2026-02)은 입장객 자료가 2025-12 까지라 석 달이 안 됨 → 마지막 해 2024
    assert get("/api/season/attractions", season="겨울")["seasons"]["겨울"]["span"] == [2023, 2024]


def test_card_region():
    # 2026-12-21 최글라라: BC카드 읍면동 매출 (어디 감나 '실제 소비 지역')
    w = get("/api/season/card-region", season="겨울")["seasons"]["겨울"]
    assert w["span"] == [2023, 2025]  # 2025 겨울(2025.12~2026.02)까지 석 달이 다 있음
    top = w["top"]
    assert len(top) == 5 and [x["rank"] for x in top] == [1, 2, 3, 4, 5]
    assert top[0]["region_name"] == "용담2동" and top[0]["is_airport"]  # 공항 소비 표시
    assert abs(sum(x["share_pct"] for x in w["regions"]) - 100) < 0.5
    assert abs(sum(x["share_pct"] for x in w["industries"]) - 100) < 0.5
    # 검색 순위가 있는 지역은 gap = 검색 순위 - 카드 순위
    x = next(r for r in w["regions"] if r["search_rank"])
    assert x["gap"] == x["search_rank"] - x["rank"]
    assert all(r["first_eok"] >= 10 for r in w["rising"] + w["falling"])
    assert w["yearly"][0]["season_year"] == 2019 and w["yearly"][0]["is_covid"]  # 카드 자료는 2020-01 부터 → 2019 겨울은 두 달
    # 기간을 주면 그 기간 안 계절만, 1년이면 변화 비교 없음
    one = get("/api/season/card-region", season="여름", start="2025-06", end="2025-08")["seasons"]["여름"]
    assert one["span"] == [2025, 2025] and one["rising"] == [] and one["total_change_pct"] is None
    get("/api/season/card-region", 422, consumer_type="외국인 관광객")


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


# ---------------------------------------------------------------------------
# 분석 기간 (start·end, 대시보드 기간 달력)
# ---------------------------------------------------------------------------
# 2026-12-21: 계절 단위·최소 1년 규칙을 없애 아무 달이나 됨 (하나만 주거나 거꾸로 준 것만 막음)
@pytest.mark.parametrize("params", [
    {"start": "2025-03"},                     # 하나만
    {"start": "2025-03", "end": "2024-02"},   # 거꾸로
])
def test_period_bad(params):
    for url in ["/api/season/when", "/api/season/where", "/api/season/recovery", "/api/season/spots", "/api/season/region-change", "/api/season/weather-impact"]:
        assert client.get(url, params=params).status_code == 422


def test_period_default_is_recent_3_years():
    # 2023-03 ~ 2026-02 = 기본 '최근 3년(2023~2025 계절연도)'과 같은 결과
    assert get("/api/season/spots", season="여름")["seasons"] == get("/api/season/spots", season="여름", start="2023-03", end="2026-02")["seasons"]
    assert get("/api/season/region-change", season="겨울")["rising"] == get("/api/season/region-change", season="겨울", start="2023-03", end="2026-02")["rising"]


def test_period_when_and_summary():
    # /when 은 recent(계절연도)만 기간으로 바뀌고 월별은 전체 그대로 (화면이 코로나 전과 비교하므로)
    w = get("/api/season/when", season="봄", start="2018-03", end="2020-02")
    assert w["recent"] == [2018, 2019]
    assert len(w["monthly"]) == len(get("/api/season/when", season="봄")["monthly"])
    assert get("/api/season/when", start="2023-03", end="2026-02")["weather"] == get("/api/season/when")["weather"]
    rows = get("/api/season/summary", start="2024-12", end="2025-11")
    assert [(r["season_year"], r["season"]) for r in rows] == [(2024, "겨울"), (2025, "봄"), (2025, "여름"), (2025, "가을")]


def test_period_recovery_and_offpeak():
    d = get("/api/season/recovery", season="여름", start="2018-03", end="2020-02")
    s = d["seasons"][0]
    assert s["latest_season_year"] == 2019 and s["recovery_pct"] == 100.0  # 기준(2019 여름) 자신
    assert [x["season_year"] for x in s["series"]] == [2018, 2019]
    # 기간에 2019가 없어도 비교 기준은 그대로 나옴
    o = get("/api/season/offpeak", start_year=2023, end_year=2026)
    assert o["base"]["year"] == 2019 and o["years"][0]["year"] == 2023 and o["latest"]["year"] == 2025


def test_period_weather_impact_counts_only_period_days():
    all_days = get("/api/season/weather-impact", season="여름")["total_days"]
    one = get("/api/season/weather-impact", season="여름", start="2025-03", end="2026-02")["total_days"]
    assert 0 < one < all_days and one <= 92


def test_one_year_period_stays_inside_period():
    # 2026-12-21 최글라라: 2026.09 하루만 골라도 계산 기간은 2025-12 ~ 2026-11 (계절 단위·최소 1년)
    #  → 기간 밖 해(2024 겨울 등)를 비교 기준으로 끌어오지 않음
    P = dict(start="2025-12", end="2026-11")
    w = get("/api/season/when", **P)
    assert w["recent"] == [2025, 2026]
    # 요일 지수도 그 기간의 날만 → 전체 기간 값과 달라야 함
    assert w["weekday"]["겨울"] != get("/api/season/when")["weekday"]["겨울"]
    facts = get("/api/season/insight/when", season="겨울", preview="true", **P)["facts"]
    head = next(f for f in facts if f.startswith("겨울 하루 평균 입도객"))
    assert "2025" in head and "2024" not in head and "한 해뿐" in head
    # 진행 중인 가을(2026 9~10월)은 '일부 달만'으로 표시하고 기간 밖 2025 가을로 대신하지 않음
    fa = next(f for f in get("/api/season/insight/when", season="가을", preview="true", **P)["facts"] if f.startswith("가을 하루 평균 입도객"))
    assert "2026 (기간 안 일부 달만)" in fa and "2025" not in fa
    # 비수기 깊이도 기간과 겹치는 달력 연도(2026)만
    off = [f for f in facts if f.startswith("1년 중 가장 붐비는 달")]
    assert off and "2019" not in off[0] and "2025" not in off[0]


def test_one_month_period_uses_only_that_month():
    # 2026-12-21 최글라라: 9월만 고르면 9월만 계산 (계절 단위·최소 1년으로 늘리지 않음)
    P = dict(start="2026-09", end="2026-09")
    w = get("/api/season/when", **P)
    assert w["recent"] == [2026, 2026]
    assert [(r["season_year"], r["season"]) for r in w["summary"]] == [(2026, "가을")]
    g = w["summary"][0]
    sep = next(r for r in w["monthly"] if r["ym"] == "2026-09")
    assert g["per_day"] == round((sep["dom"] + sep["fgn"]) / sep["days"]) and g["is_partial"]
    # 요일 지수는 9월 날만 → 가을만 있음
    assert set(w["weekday"]) == {"가을"}
    # 검색·카드·입장객도 9월만 (기간 밖 해 X)
    wh = get("/api/season/where", **P)
    assert wh["top"]["가을"] and not wh["top"]["겨울"]
    assert wh["span"]["가을"] == []   # 석 달이 다 있는 가을이 없음 → 첫해·마지막 해 비교 없음
    cr = get("/api/season/card-region", season="가을", **P)["seasons"]["가을"]
    assert all(y["season_year"] == 2026 for y in cr["yearly"]) and cr["total_change_pct"] is None
    # 질문용 숫자: 기간 안에 없는 겨울은 '자료 없음', 가을은 9월만
    fw = get("/api/season/insight/when", season="겨울", preview="true", **P)["facts"]
    assert any("자료가 없음" in f for f in fw) and not any("2025" in f for f in fw[1:])
    fa = get("/api/season/insight/when", season="가을", preview="true", **P)["facts"]
    assert any("9월" in f and "10월" not in f for f in fa if f.startswith("가을 달별"))
    assert not any(f.startswith("1년 중 가장 붐비는 달") for f in fa)   # 1년이 안 되는 기간 → 비수기 깊이 생략
