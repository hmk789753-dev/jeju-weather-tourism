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
    # 2026-12-21: 기본 기간 2023-03 ~ 2026-02, 응답은 기간 안 계절만 (2019 비교 없음)
    rows = get("/api/season/summary")
    assert {r["season"] for r in rows} == {"봄", "여름", "가을", "겨울"}
    assert (rows[0]["season_year"], rows[0]["season"]) == (2023, "봄") and (rows[-1]["season_year"], rows[-1]["season"]) == (2025, "겨울")
    assert all("vs_2019_pct" not in r for r in rows)
    # 코로나 표시 = 2020-01 ~ 2023-12 → 2023 봄~가을은 코로나, 2023 겨울(2023.12~2024.02)도 12월이 걸려 코로나, 2024 부터 아님
    assert all(r["is_covid"] == (r["season_year"] <= 2023) for r in rows)
    # 겨울 = 12월이 속한 해: 2025 겨울 = 2025.12~2026.02
    assert not rows[-1]["is_partial"]
    # 2026 가을은 9~10월만 → 진행 중, 그해 비중 없음
    fall26 = next(r for r in get("/api/season/summary", start="2020-01", end="2026-10") if r["season_year"] == 2026 and r["season"] == "가을")
    assert fall26["is_partial"] and fall26["share_pct"] is None
    # 한 해 네 계절 비중 합 = 100
    assert abs(sum(r["share_pct"] for r in rows if r["season_year"] == 2024) - 100) < 0.5


def test_summary_filter():
    rows = get("/api/season/summary", season="여름")
    assert rows and all(r["season"] == "여름" for r in rows)
    get("/api/season/summary", status=422, season="장마")


def test_when_filters_by_season():
    all_ = get("/api/season/when")
    assert "weekday" not in all_ and "periods" not in all_   # 일별 자료(요일)·2019 비교 없음
    assert all_["period"] == ["2023-03", "2026-02"]
    assert all_["monthly"][0]["ym"] == "2023-03" and all_["monthly"][-1]["ym"] == "2026-02"
    one = get("/api/season/when", season="겨울")
    assert set(one["weather"]) == {"겨울"} and {r["season"] for r in one["summary"]} == {"겨울"}


def test_where_top_and_lift():
    d = get("/api/season/where", season="여름")
    assert set(d["top"]) == {"여름"} and len(d["top"]["여름"]) == 10
    counts = [x["n"] for x in d["top"]["여름"]]
    assert counts == sorted(counts, reverse=True)
    for x in d["lift"]["여름"]:   # 팝업 근거: 배수 = 그 계절 비중 ÷ 1년 비중 · 항구는 관광지 순위에 없음
        assert abs(x["share"] / x["base"] - x["lift"]) < 0.15 and x["by"]["여름"] == x["share"] and not x["name"].endswith("항")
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
    assert not any("회복률" in f or "요일" in f or "2019" in f for f in d["facts"])
    assert any("날씨가 나쁜 달" in f for f in d["facts"])
    w = get("/api/season/insight/where", season="여름", preview="true")
    assert any("카드 매출" in f for f in w["facts"]) and not any("입장객" in f for f in w["facts"])
    assert "방문객 수가 아니다" in w["prompt"]   # 검색 = 관심도 주의
    assert "2024-06 ~ 2025-08" in get("/api/season/insight/where", season="여름", start="2024-06", end="2025-08", preview="true")["facts"][0]
    get("/api/season/insight/when", 422, season="장마")


def test_question_api_with_fake_ai(monkeypatch):
    # 실제 AI 서버는 부르지 않음 (팀 토큰 규칙) — 잘린 가짜 답(#13)으로 확인
    from app import ai_client
    monkeypatch.setattr(ai_client, "generate", lambda prompt, *a: '{"summary": "겨울은 토요일에 가장 붐벼요. 화요일은')
    d = get("/api/season/insight/when", season="겨울", question="언제 붐벼?")
    assert d["is_mock"] is False and d["facts"]
    assert d["result"]["summary"] == "겨울은 토요일에 가장 붐벼요." and d["result"]["truncated"] is True


def test_ai_panel_view_without_ai():
    # 2026-12-23 최글라라: AI 창을 열면 AI 없이 계산한 핵심 한 줄과 주제별 막대가 바로 나옴
    for tab, topics in {"when": ["change", "offpeak", "weather"], "where": ["region", "spot", "flow", "wkind"]}.items():
        d = get("/api/season/insight", tab=tab, season="겨울", preview="true")
        v = d["data"]["view"]
        assert d["result"] is None and [h["kind"] for h in v["headlines"]] == topics
        for k in topics:
            assert v["topics"][k] and all(b["rows"] and b["chart"] for b in v["topics"][k])
    # 한 해뿐인 기간: 비교를 지어내지 않음
    P = {"start": "2024-12", "end": "2025-11", "preview": "true"}
    one = {h["kind"]: h["text"] for h in get("/api/season/insight", tab="when", season="겨울", **P)["data"]["view"]["headlines"]}
    assert "비교는 없어요" in one["change"] and "→" not in one["change"]
    assert "region" not in [h["kind"] for h in get("/api/season/insight", tab="where", season="겨울", **P)["data"]["view"]["headlines"]]
    # 자료가 없는 계절
    none = {"start": "2026-10", "end": "2026-10", "season": "봄", "preview": "true"}
    assert "view" not in get("/api/season/insight", tab="when", **none)["data"]
    assert get("/api/season/insight", tab="where", **none)["data"]["view"]["headlines"] == []


def test_ai_panel_topic(monkeypatch):
    # 주제 탭에서 받은 해설은 그 주제의 근거만 보냄. 질문이 있으면 모든 근거 (AI는 가짜 답)
    from app import ai_client
    sent = []
    monkeypatch.setattr(ai_client, "generate", lambda prompt, *a: sent.append(prompt) or '{"summary": "괜찮아요.", "basis": [1], "risks": [], "actions": []}')
    allf = get("/api/season/insight", tab="when", season="겨울", preview="true")["facts"]
    d = get("/api/season/insight", tab="when", season="겨울", topic="weather")
    assert d["params"]["topic"] == "weather" and 1 < len(d["facts"]) < len(allf) and set(d["facts"]) <= set(allf)
    assert "날씨 대응" in sent[0] and "비수기 ·" not in sent[0]
    q = get("/api/season/insight", tab="when", season="겨울", topic="weather", question="언제 한산해?")
    assert q["params"]["topic"] is None and q["facts"] == allf
    get("/api/season/insight", 422, tab="when", season="겨울", topic="spot")      # 어디 감나의 주제
    get("/api/season/insight", 422, tab="when", season="전체", topic="weather")   # 계절을 하나 골라야 함
    get("/api/season/insight", 404, tab="where", season="겨울", topic="region", start="2024-12", end="2025-11")   # 비교할 해가 없음
    assert len(sent) == 2


# ---------- 기관 질문 API (v3) ----------
def test_q1_offpeak_ratio():
    d = get("/api/season/offpeak")
    assert d["years"][0]["year"] == 2020 and d["base"]["year"] == 2020 and d["base"]["peak_low_ratio"] > 1
    assert d["latest"]["year"] == 2025 and not d["latest"]["is_partial"]
    assert d["years"][-1]["is_partial"]  # 2026 은 1~10월
    assert d["ratio_change"] == round(d["latest"]["peak_low_ratio"] - d["base"]["peak_low_ratio"], 2)
    get("/api/season/offpeak", status=422, start_year=2025, end_year=2023)
    get("/api/season/offpeak", status=422, start_year=2019)   # 2020 전은 자료 없음


def test_recovery_removed():
    # 2026-12-21: 코로나 전(2019) 대비 회복률은 2019 자료를 안 쓰기로 해서 삭제
    assert client.get("/api/season/recovery").status_code == 404


def test_q7_region_change():
    d = get("/api/season/region-change", limit=3)
    assert len(d["rising"]) == 3 and all(x["change_pp"] > 0 for x in d["rising"])
    assert all(x["change_pp"] < 0 for x in d["falling"])
    assert abs(sum(x["share_pct"] for x in d["regions"]) - 100) < 1
    assert abs(d["top3_share_pct"]["recent"] - sum(x["share_pct"] for x in d["regions"][:3])) < 0.3


def test_q9_spots():
    d = get("/api/season/spots", season="가을", age_group="20대", limit=5)
    g = d["seasons"]["가을"]
    top = g["top"]
    assert len(top) == 5 and [x["search"] for x in top] == sorted((x["search"] for x in top), reverse=True)
    assert g["first_year"] == 2023   # 비교 기준 = 기간 첫해 (2019 아님)
    assert all(x["is_new"] == (x["rank_first"] is None or x["rank_first"] > 5) for x in top)


def test_where_first_last_span():
    """어디 가나: 기간 첫해 → 마지막 해 (석 달이 다 있는 계절만)"""
    W = get("/api/season/where")
    assert W["span"]["봄"] == [2023, 2024, 2025]                               # 기본 = 2023-03 ~ 2026-02
    W = get("/api/season/where", start="2020-03", end="2026-08")
    assert W["span"]["여름"][0] == 2020 and W["span"]["여름"][-1] == 2026 and W["span"]["겨울"][-1] == 2025
    assert set(W["rank_first"]["여름"]) <= {x["name"] for x in W["top"]["여름"]}
    assert abs(sum(W["region"]["여름"]["first"].values()) - 100) < 1
    d = get("/api/season/region-change", season="여름", start="2020-03", end="2026-08", limit=3)
    assert d["span"] == {"여름": [2020, 2026]}
    assert all(x["change_pp"] > 0 for x in d["rising"]) and all(x["change_pp"] < 0 for x in d["falling"])
    assert get("/api/season/region-change")["span"]["봄"] == [2023, 2025]
    get("/api/season/region-change", 404, season="여름", start="2025-06", end="2025-08")   # 한 해뿐 → 비교 불가


def test_center_spots():
    # 2026-12-21: 유료관광지 입장객 대신 데이터랩 중심 관광지 (내비게이션 동선의 중심, 2020-01 ~ 2026-10)
    r = client.get("/api/season/center-spots", params={"season": "여름", "start": "2020-03", "end": "2022-08"})
    if r.status_code == 503:
        pytest.skip("중심 관광지 표 적재 전")
    d = r.json()["seasons"]["여름"]
    assert d["span"][0] == 2020 and len(d["top"]) == 5 and [x["rank"] for x in d["top"]] == [1, 2, 3, 4, 5]
    assert [x["score"] for x in d["top"]] == sorted((x["score"] for x in d["top"]), reverse=True)
    assert all(x["latlon"] and 33 < x["latlon"][0] < 34 for x in d["top"])
    assert all(x["rank_change"] > 0 for x in d["rising"]) and all(x["rank_change"] < 0 for x in d["falling"])
    assert all(x["is_covid"] for x in d["yearly"])
    # 교통 거점(공항·항구·여객터미널)과 숙박은 뺌
    allx = get("/api/season/center-spots", start="2020-01", end="2026-10", limit=30)["seasons"]
    names = {x["name"] for g in allx.values() for x in g["top"] + g["rising"] + g["falling"]}
    assert "제주국제공항" not in names and not any(n.endswith("항") or "여객터미널" in n for n in names)
    assert all(x["kind"] != "숙박" for g in allx.values() for x in g["top"])
    # 기간이 한 계절뿐이면 순위 변화 비교 없음
    one = get("/api/season/center-spots", season="여름", start="2021-06", end="2021-08")["seasons"]["여름"]
    assert one["span"] == [2021, 2021] and one["rising"] == [] and one["new_in_top"] == []
    assert client.get("/api/season/attractions").status_code == 404   # 유료관광지 API 삭제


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
    assert [y["season_year"] for y in w["yearly"]] == [2023, 2024, 2025]   # 기간 안 계절만
    first = get("/api/season/card-region", season="겨울", start="2020-01", end="2026-10")["seasons"]["겨울"]["yearly"][0]
    assert first["season_year"] == 2019 and first["months"] == 2 and first["is_covid"]   # 2019 겨울 중 기간 안 1·2월만
    # 기간을 주면 그 기간 안 계절만, 1년이면 변화 비교 없음
    one = get("/api/season/card-region", season="여름", start="2025-06", end="2025-08")["seasons"]["여름"]
    assert one["span"] == [2025, 2025] and one["rising"] == [] and one["total_change_pct"] is None
    get("/api/season/card-region", 422, consumer_type="외국인 관광객")


def test_q11_weather_impact():
    # 2026-12-21: 월 단위 (일별 자료 안 씀) — 같은 달(다른 해) 평균 대비, 코로나 구간 제외
    d = get("/api/season/weather-impact", visitor_type="내국인")
    c = {x["condition"]: x for x in d["conditions"]}
    assert set(c) == {"rainy", "heavy_rain", "strong_wind", "heat"}
    assert d["total_months"] == 26 and all(0 <= x["months"] <= 26 for x in c.values())   # 2024-01 ~ 2026-02 (코로나 2020~2023 제외)
    assert "days" not in c["rainy"]
    full = get("/api/season/weather-impact", start="2020-01", end="2026-10")
    assert full["total_months"] == 34   # 2024-01 ~ 2026-10 (코로나 2020-01 ~ 2023-12 제외)
    assert get("/api/season/weather-impact", season="겨울")["total_months"] < d["total_months"]


def test_q12_weather_kind():
    d = get("/api/season/weather-kind")
    assert len(d["monthly_weather"]) == 12 and d["n_months"] == 26   # 기본 기간 2023-03~2026-02 중 2024-01 ~ 2026-02 (코로나 제외)
    assert get("/api/season/weather-kind", start="2020-01", end="2026-10")["n_months"] == 34
    assert get("/api/season/weather-kind", start="2024-03", end="2025-02")["n_months"] == 12   # 기간이 바뀌면 쓰는 달도 바뀜
    get("/api/season/weather-kind", status=404, start="2021-03", end="2023-02")               # 전부 코로나 → 자료 없음
    get("/api/season/weather-kind", status=422, start="2019-03", end="2020-02")
    beach = next(x for x in d["kinds"] if x["kind"] == "해변·바다")
    assert beach["r_season"] > 0.5 and beach["per_step_pp"] > 0  # 더울수록 해변 검색 비중이 큼
    get("/api/season/weather-kind", status=422, weather="snow")


# ---------------------------------------------------------------------------
# 분석 기간 (start·end, 대시보드 기간 달력)
# ---------------------------------------------------------------------------
# 2026-12-21: 아무 달이나 되지만 2020-01 ~ 2026-10 밖은 '자료 없음' (하나만·거꾸로도 막음)
@pytest.mark.parametrize("params", [
    {"start": "2025-03"},                     # 하나만
    {"start": "2025-03", "end": "2024-02"},   # 거꾸로
    {"start": "2019-03", "end": "2020-02"},   # 2020 전
    {"start": "2026-01", "end": "2026-12"},   # 2026-10 뒤
])
def test_period_bad(params):
    for url in ["/api/season/when", "/api/season/where", "/api/season/spots", "/api/season/region-change", "/api/season/weather-impact", "/api/season/summary"]:
        assert client.get(url, params=params).status_code == 422


def test_period_default_is_recent_3_years():
    # 기본 = 2023-03 ~ 2026-02
    assert get("/api/season/spots", season="여름")["seasons"] == get("/api/season/spots", season="여름", start="2023-03", end="2026-02")["seasons"]
    assert get("/api/season/region-change", season="겨울")["rising"] == get("/api/season/region-change", season="겨울", start="2023-03", end="2026-02")["rising"]


def test_period_when_and_summary():
    # /when 은 월별·날씨·요약 모두 기간 안만 (강사 피드백: 요청한 기간만 보내기)
    w = get("/api/season/when", season="봄", start="2020-03", end="2022-02")
    assert w["recent"] == [2020, 2021]
    assert w["monthly"][0]["ym"] == "2020-03" and w["monthly"][-1]["ym"] == "2022-02"
    assert all(r["is_covid"] for r in w["summary"])
    rows = get("/api/season/summary", start="2024-12", end="2025-11")
    assert [(r["season_year"], r["season"]) for r in rows] == [(2024, "겨울"), (2025, "봄"), (2025, "여름"), (2025, "가을")]


def test_period_offpeak():
    o = get("/api/season/offpeak", start_year=2023, end_year=2026)
    assert o["base"]["year"] == 2023 and o["years"][0]["year"] == 2023 and o["latest"]["year"] == 2025


def test_period_weather_impact_counts_only_period_months():
    all_m = get("/api/season/weather-impact", season="여름", start="2020-01", end="2026-10")["total_months"]
    one = get("/api/season/weather-impact", season="여름", start="2024-03", end="2026-02")["total_months"]
    assert 0 < one < all_m and one == 6


def test_one_year_period_stays_inside_period():
    # 기간 밖 해(2024 겨울 등)를 비교 기준으로 끌어오지 않음
    P = dict(start="2025-12", end="2026-10")
    w = get("/api/season/when", **P)
    assert w["recent"] == [2025, 2026]
    facts = get("/api/season/insight/when", season="겨울", preview="true", **P)["facts"]
    head = next(f for f in facts if f.startswith("기간 변화 · 기간 처음 → 끝"))
    assert "2025" in head and "2024" not in head and "한 번뿐" in head
    # 진행 중인 가을(2026 9~10월)은 '일부 달만'으로 표시하고 기간 밖 2025 가을로 대신하지 않음
    fa = next(f for f in get("/api/season/insight/when", season="가을", preview="true", **P)["facts"] if f.startswith("기간 변화 · 기간 처음 → 끝"))
    assert "2026 (기간 안 일부 달만)" in fa and "2025" not in fa
    # 비수기 깊이는 1~12월이 다 기간 안인 해만 → 이 기간엔 없음 (기간 밖 달을 끌어오지 않음)
    assert not any(f.startswith("비수기 · 비수기 깊이") for f in facts)


def test_one_month_period_uses_only_that_month():
    # 2026-12-21 최글라라: 9월만 고르면 9월만 계산 (계절 단위·최소 1년으로 늘리지 않음)
    P = dict(start="2026-09", end="2026-09")
    w = get("/api/season/when", **P)
    assert w["recent"] == [2026, 2026]
    assert [(r["season_year"], r["season"]) for r in w["summary"]] == [(2026, "가을")]
    g = w["summary"][0]
    sep = next(r for r in w["monthly"] if r["ym"] == "2026-09")
    assert g["per_day"] == round((sep["dom"] + sep["fgn"]) / sep["days"]) and g["is_partial"]
    assert [r["ym"] for r in w["monthly"]] == ["2026-09"]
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
    assert any("9월" in f and "10월" not in f for f in fa if f.startswith("홍보 시기 참고 · 가을 달별"))
    assert not any(f.startswith("비수기 · 비수기 깊이") for f in fa)   # 1년이 안 되는 기간 → 비수기 깊이 생략   # 1년이 안 되는 기간 → 비수기 깊이 생략


# ---------- AI 인사이트: 관광 기관 판단용 (2026-12-22) ----------
def test_insight_for_agency_prompt_and_evidence():
    # 기관 담당자 역할 · 기관 질문(비수기·기간 변화·날씨 / 지역 관심·홍보 소재) · 근거 번호 · '그래프 보기' 칸 제목
    for tab, must in [("when", ["비수기 · ", "기간 변화 · "]), ("where", ["지역 관심 · ", "홍보 소재 · "])]:
        d = get("/api/season/insight", tab=tab, season="가을", start="2023-03", end="2025-02", preview="true")
        assert "제주관광공사" in d["prompt"] and "[1]" in d["prompt"] and '"basis"' in d["prompt"]
        assert all(any(f.startswith(m) for f in d["facts"]) for m in must)
        assert [e["n"] for e in d["evidence"]] == list(range(1, len(d["facts"])))
        assert all(e["chart"] and e["label"] for e in d["evidence"])
        assert d["period"]["start"] == "2023-03" and d["period"]["end"] == "2025-02"
        assert not any(y in " ".join(d["facts"]) for y in ["2019", "2022 ", "2025 가을"])   # 기간 밖 연도 없음
    c = get("/api/season/insight", tab="when", season="가을", start="2023-03", end="2025-02", preview="true")["period"]["compare"]
    assert c == {"base": 2023, "now": 2024, "label": "코로나 기간 포함(2023)"}


def test_insight_basis_with_fake_ai(monkeypatch):
    # 실제 AI 서버는 부르지 않음 (팀 토큰 규칙) — 가짜 답의 basis 번호 중 근거 범위 안의 것만 남김
    from app import ai_client
    monkeypatch.setattr(ai_client, "generate", lambda prompt, *a: '{"basis": [1, 3, 99], "summary": "가을은 4계절 중 3위입니다.", "actions": ["11월 비수기 할인", "외국인 대상 홍보"]}')
    d = get("/api/season/insight/when", season="가을", start="2023-03", end="2025-02")
    assert d["result"]["basis"] == [1, 3] and d["result"]["actions"] == ["11월 비수기 할인", "외국인 대상 홍보"]


def test_insight_again_reaches_ai(monkeypatch):
    # AI 창의 '다시 받기'(again)를 눌렀을 때만 기억한 답 대신 새로 물음
    from app import ai_client
    seen = []
    monkeypatch.setattr(ai_client, "generate", lambda prompt, rule, again: seen.append(again) or '{"summary": "요약", "actions": []}')
    for more in ({}, {"again": 1766466000000}):
        get("/api/season/insight", tab="when", season="가을", **more)
    assert seen == [False, True]


def test_monthly_visitors_with_weather_and_corr():
    # 2026-12-22: 월별(하루 평균 아님) · 달마다 날씨 · 지역 창 관심 × 날씨 · AI 근거에 상관 r
    m = get("/api/season/when", season="전체", start="2024-01", end="2024-12")["monthly"]
    assert len(m) == 12 and all(set(["temp", "rain", "rain_days"]) <= set(r) for r in m)
    rg = get("/api/season/region", region_name="애월읍", season="여름", start="2023-03", end="2025-02")["monthly"]
    assert rg and all(r["ym"][5:] in ("06", "07", "08") and "share" in r and "temp" in r for r in rg)
    d = get("/api/season/insight", tab="when", season="여름", start="2022-01", end="2025-12", preview="true")
    fx = " ".join(d["facts"])
    assert "하루" not in fx and "월평균" in fx
    assert any(f.startswith("날씨 대응 · 여름 달만으로 낸 입도객 × 날씨 상관 r") for f in d["facts"])


def test_region_rank_and_spot_rank_all():
    # 2026-12-22: 지역 창 — 읍면동 관심 순위 · 관광지 제주 전체 순위
    d = get("/api/season/region", region_name="조천읍", season="여름", start="2022-01", end="2025-12")
    assert d["search_rank"] and 1 <= d["search_rank"] <= d["region_count"]
    assert all(s["rank_all"] >= 1 for s in d["spots"]) and d["spots"][0]["rank_all"] <= d["spots"][-1]["rank_all"]
    assert get("/api/season/region", region_name="일도1동", season="여름", start="2022-01", end="2025-12")["search_rank"] is None


def test_region_has_data_for_every_dong():
    # 2026-12-22: 검색 Top 30 관광지가 없는 동네도 내비 도착 순위·관광지(동선 중심 또는 비짓제주)가 있음
    for rg in ["일도2동", "서홍동", "이도1동"]:
        d = get("/api/season/region", region_name=rg, season="여름", start="2022-01", end="2025-12")
        assert d["arrivals"]["rank"] and d["arrivals"]["count"] == 43
        assert all(not __import__("re").search("공항|항$|부두|터미널|호텔|리조트|마트|면세점", x["name"]) for x in d["center_spots"] + d["spots"])
        assert any(m["arrivals"] for m in d["monthly"])


def test_spot_info():
    # 2026-12-22: 지도 기호를 누르면 관광지 정보 — 검색 Top 30 관광지 · 동선 중심 관광지(이름에 / 있어도) 모두
    d = get("/api/season/spot", spot_name="함덕해수욕장", season="여름", start="2022-01", end="2025-12")
    assert d["rank"] and d["region_name"] == "조천읍" and set(d["by_season"]) == {"봄", "여름", "가을", "겨울"}
    assert len(d["by_age"]) == 5 and d["yearly"] and any(m["search"] for m in d["monthly"])
    v = get("/api/season/spot", spot_name="아쿠아플라넷/제주", season="봄", start="2023-01", end="2025-12")
    assert v["name"] == "아쿠아플라넷제주" and v["center"]["months"]
    c = get("/api/season/spot", spot_name="서귀포매일올레시장", season="봄", start="2023-01", end="2025-12")
    assert c["center"]["avg_rank"] and c["region_name"]


def test_correlation():
    # 2026-12-22: 언제 왐서 — 계절마다 그 계절 달만으로 · 전체 입도객 · 계절에 맞는 날씨만
    d = get("/api/season/correlation")
    assert d["period"] == ["2023-03", "2026-02"] and len(d["months"]) == len(d["visitors"]) == 36
    f = {x["key"]: x for x in d["factors"]}
    assert set(f["heatwave_days"]["by_season"]) == set(f["monsoon_days"]["by_season"]) == {"여름"} and set(f["freezing_days"]["by_season"]) == {"겨울"}
    if "chill_days" in f:   # 팀 DB 에 마이그레이션 0006(한파 표)를 적용한 뒤
        assert set(f["chill_days"]["by_season"]) == {"겨울"} and all(v is None or 0 <= v <= 31 for v in f["chill_days"]["values"])
    assert set(f["temp_range_c"]["by_season"]) == {"봄", "가을"} and set(f["avg_temp_c"]["by_season"]) == {"봄", "여름", "가을", "겨울", "전체"}
    for x in d["factors"]:
        assert len(x["values"]) == 36
        assert all(r["n"] == (36 if s == "전체" else 9) and all(v is None or -1 <= v <= 1 for v in (r["raw"], r["same_month"])) for s, r in x["by_season"].items())
    assert len({r["raw"] for r in f["avg_temp_c"]["by_season"].values()}) == 5   # 계절마다 값이 다름
    one = get("/api/season/correlation", start="2025-03", end="2025-05")   # 달이 모자라면 r 없음 (오류 아님)
    assert all(r["raw"] is None and r["chance"] is None for x in one["factors"] for r in x["by_season"].values())


def test_correlate_math():
    from app.services.correlation_service import correlate
    v = {f"{y}-{m:02d}": 100 + 10 * m + (y - 2023) * 5 for y in (2023, 2024, 2025) for m in range(1, 13)}
    same = correlate(v, {k: x * 2 for k, x in v.items()}, "봄")
    assert same["n"] == 9 and same["raw"] == 1 and same["same_month"] == 1
    # 달 모양만 같고 해마다 변화는 반대 → 그대로는 +, 같은 달끼리는 -
    opp = correlate(v, {k: 10 * int(k[5:]) - 5 * (int(k[:4]) - 2023) for k in v}, "봄")
    assert opp["raw"] > 0 and opp["same_month"] == -1
    # 전체 = 모든 달
    assert correlate(v, v, "전체")["n"] == 36 and correlate(v, v, "전체")["raw"] == 1
    # 다른 계절 달은 결과에 영향을 주지 않음
    assert correlate({**v, "2024-01": 9999}, v, "봄") == correlate(v, v, "봄")


def test_year_compare_starts_at_first_full_season():
    """2020-01 부터 고르면 1~2월은 12월이 없는 겨울 → 해끼리 비교에 '2019 겨울'이 나오지 않음 (2026-12-23)"""
    from app.services.season_period import compare_years
    r = lambda y, part: {"season_year": y, "is_partial": part}  # noqa: E731
    assert [x["season_year"] for x in compare_years([r(2019, True), r(2020, False), r(2021, True)])] == [2020, 2021]
    assert [x["season_year"] for x in compare_years([r(2024, True), r(2025, True)])] == [2025]
    assert compare_years([]) == []
    for season in ("winter", "전체"):
        d = get("/api/season/insight", tab="when", season=season, preview="true", start="2020-01", end="2026-10")
        assert "2019" not in " ".join(str(f) for f in d["facts"])


# ---------- '그래서' 자리 AI 해석 (2026-12-23) ----------
@pytest.mark.parametrize("part", ["mon", "wx", "plan", "spots", "age", "card", "kind", "wkind"])
def test_insight_part_preview(part):
    # 칸마다 그 주제의 집계값과 날씨 상관만 · 고른 기간 그대로 · AI 는 부르지 않음
    for season in ("봄", "여름", "가을", "겨울"):
        d = get("/api/season/insight/part", part=part, season=season, compare="true", preview="true", start="2024-01", end="2025-12")
        assert d["result"] is None and "2024-01 ~ 2025-12" in d["facts"][0] and any("상관 r" in f for f in d["facts"])
        assert not any(y in f for f in d["facts"][1:] for y in ("2022년", "2026년", "nan", "None"))
    assert len(d["prompt"]) < 4500


def test_insight_part_short_period_and_bad_input():
    for part in ("mon", "wx", "plan", "spots", "age", "card", "kind", "wkind"):   # 그 계절이 아예 없는 짧은 기간도 오류 없이
        assert len(get("/api/season/insight/part", part=part, season="봄", preview="true", start="2025-06", end="2025-08")["facts"]) > 1
    get("/api/season/insight/part", 422, part="없는칸", season="봄")
    get("/api/season/insight/part", 422, part="mon", season="전체")


def test_insight_part_numbers_match_screen():
    # AI 근거의 월평균이 화면(입도객 월별 값)과 같음
    w = [r["dom"] + r["fgn"] for r in get("/api/season/when")["monthly"] if r["ym"][5:] in ("03", "04", "05")]
    f = get("/api/season/insight/part", part="mon", season="봄", preview="true")["facts"][1]
    assert f"{round(sum(w) / len(w)):,}명 ({len(w)}달)" in f


def test_correlation_reads_each_table_once():
    # 2026-12-22 강사 피드백: 한 요청에서 같은 표를 여러 번 읽지 않기 (전에는 월별 날씨 표를 11번 읽었음)
    from sqlalchemy import event
    from app.database import engine
    seen = []
    log = lambda conn, cursor, sql, *rest: seen.append(sql)  # noqa: E731
    event.listen(engine, "before_cursor_execute", log)
    try:
        d = get("/api/season/correlation")
    finally:
        event.remove(engine, "before_cursor_execute", log)
    assert sum("FROM weather_station_monthly" in q for q in seen) == 1 and sum("FROM visitor_island_monthly" in q for q in seen) == 1
    assert [f["key"] for f in d["factors"]][:3] == ["avg_temp_c", "rain_mm", "rain_days"] and any(f["key"] == "monsoon_days" for f in d["factors"])


def test_ranking_rows_are_sorted():
    # 값이 같은 곳의 순위가 부를 때마다 바뀌지 않게, 순위용 조회는 정렬해서 읽음 (2026-12-23)
    from app.database import SessionLocal
    from app.repositories import season_trend_repository as repo
    p = ("2024-01", "2025-12")
    with SessionLocal() as db:
        search, center, card = repo.search_rows(db, p, "전체"), repo.center_rows(db, p), repo.card_rows(db, "내국인 관광객", p)
    for rows, key in ((search, lambda r: (r["ym"], -r["n"])), (center, lambda r: r["ym"]), (card, lambda r: r["ym"])):
        keys = [key(r) for r in rows]
        assert keys and keys == sorted(keys)


def test_card_rows_of_one_season_are_the_same_rows():
    # 그 계절 달만 읽어도, 다 읽고 고른 것과 행이 똑같아야 함 (2026-12-23)
    from app.database import SessionLocal
    from app.repositories import season_trend_repository as repo
    from app.services.season_period import months_in
    p = ("2023-03", "2026-02")
    with SessionLocal() as db:
        ms = months_in("겨울", p)
        some, every = repo.card_rows(db, "내국인 관광객", p, ms), repo.card_rows(db, "내국인 관광객", p)
        assert repo.card_rows(db, "내국인 관광객", p, []) == []
    assert some and some == [r for r in every if r["ym"] in ms]
