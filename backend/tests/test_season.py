"""계절 분석 API 테스트 (팀 DB를 읽기만 함).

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
SEASONS = ["봄", "여름", "가을", "겨울"]


# test_season_year_rule 은 DB 없이 돌도록 tests/test_season_calc.py 로 옮김 (2026-12-22)


@pytest.mark.parametrize("dim", ["country", "purpose", "travel_type", "age", "gender", "visitor_type", "origin"])
def test_segments(dim):
    r = client.get("/api/visitors/season/segments", params={"dim": dim})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["months_per_season"] == {s: 9 for s in SEASONS}  # 기본 기간 3년
    for i in d["items"]:
        idx = [i["index"][s] for s in SEASONS]
        assert abs(sum(idx) / 4 - 100) < 0.5  # 기간 평균 = 100
    for s in SEASONS:  # 계절 안 몫의 합 = 100%
        assert abs(sum(i["share_pct"][s] for i in d["items"]) - 100) < 0.5
    spreads = [i["spread"] for i in d["items"]]
    assert spreads == sorted(spreads, reverse=True)


def test_segments_findings():
    """교육여행은 겨울에 거의 없고, 일본은 가을형·겨울 최저."""
    by = {i["name"]: i for i in client.get("/api/visitors/season/segments", params={"dim": "purpose"}).json()["items"]}
    assert by["교육여행"]["index"]["겨울"] < 10
    jp = {i["name"]: i for i in client.get("/api/visitors/season/segments").json()["items"]}["일본"]
    assert jp["peak_season"] == "가을" and jp["low_season"] == "겨울"


def test_segments_origin():
    """출발 권역은 시도 이름이 바뀌어도 6개 권역으로만 묶이고(기타 없음), 수도권이 가장 큼."""
    for start, end in [("2020-03", "2021-02"), ("2025-03", "2026-02")]:  # 2026-07 전남광주통합특별시 이전·이후 모두
        items = client.get("/api/visitors/season/segments", params={"dim": "origin", "start": start, "end": end}).json()["items"]
        names = {i["name"] for i in items}
        assert names == {"수도권", "충청권", "호남권", "대구·경북", "부산·울산·경남", "강원"}
        top = max(items, key=lambda i: i["share_pct"]["겨울"])
        assert top["name"] == "수도권"
    items = client.get("/api/visitors/season/segments", params={"dim": "origin", "start": "2026-03", "end": "2026-08"}).json()["items"]
    assert "기타" not in {i["name"] for i in items}


# 2026-12-21: 고른 달 그대로 받음 (계절 경계가 아니어도 됨) → 막는 건 거꾸로 된 기간·자료 기간(2020-01 ~ 2026-10) 밖
@pytest.mark.parametrize("params", [{"start": "2026-03", "end": "2023-02"}, {"start": "2019-03", "end": "2020-02"}, {"start": "2025-03", "end": "2026-11"}])
def test_season_period_in_data_range(params):
    for url in ["/api/visitors/season/segments", "/api/spending/season", "/api/spending/season/consumer",
                "/api/spending/season/per-visitor", "/api/spending/season/age", "/api/spending/season/industry-age", "/api/visitors/season/national"]:
        assert client.get(url, params=params).status_code == 422


def test_season_any_months():
    """아무 달이나 고르면 그 달로만 계산 (2024-07 ~ 2024-09 → 여름 7·8월, 가을 9월)."""
    pts = client.get("/api/visitors/season/trend", params={"start": "2024-07", "end": "2024-09"}).json()
    assert [(p["season"], p["months"]) for p in pts] == [("여름", 2), ("가을", 1)]
    assert client.get("/api/spending/season", params={"start": "2024-07", "end": "2024-09"}).status_code == 200


def test_season_period_any_month():
    """기간 달력이 월 단위라 아무 달이나 받음 (예: '전체' 2020-01 ~ 2026-10)."""
    for url in ["/api/visitors/season/segments", "/api/spending/season", "/api/spending/season/consumer",
                "/api/spending/season/per-visitor", "/api/spending/season/age", "/api/spending/season/industry-age", "/api/visitors/season/national"]:
        assert client.get(url, params={"start": "2020-01", "end": "2026-10"}).status_code == 200, url


def test_age_spending():
    """연령별 관광 소비 비중 (2026-12-22): 다섯 칸 합 100, 여름엔 40대가 평균보다 큼."""
    d = client.get("/api/spending/season/age").json()
    assert [i["age_group"] for i in d["items"]] == ["20대 이하", "30대", "40대", "50대", "60대 이상"]
    for s in ["봄", "여름", "가을", "겨울"]:
        assert abs(sum(i["share_pct"][s] for i in d["items"]) - 100) < 0.3
    forty = next(i for i in d["items"] if i["age_group"] == "40대")
    assert forty["diff_pp"]["여름"] > 0
    part = client.get("/api/spending/season/age", params={"start": "2024-07", "end": "2024-09"}).json()
    assert part["months_per_season"] == {"봄": 0, "여름": 2, "가을": 1, "겨울": 0}


def test_age_spending_by_city():
    """제주시·서귀포시로 나눠도 합 100, 제주 전체 값은 두 시 사이에 있음. 없는 시 이름은 422."""
    get = lambda **k: client.get("/api/spending/season/age", params=k)
    whole, a, b = (get(**k).json()["items"] for k in ({}, {"sigungu": "제주시"}, {"sigungu": "서귀포시"}))
    for s in ["봄", "여름", "가을", "겨울"]:
        assert all(abs(sum(i["share_pct"][s] for i in x) - 100) < 0.3 for x in (a, b))
        assert all(min(p["share_pct"][s], q["share_pct"][s]) - 0.1 <= w["share_pct"][s] <= max(p["share_pct"][s], q["share_pct"][s]) + 0.1 for w, p, q in zip(whole, a, b))
    assert a != b and get(sigungu="서울시").status_code == 422


def test_industry_age():
    """업종마다 누가 쓰나 (2026-12-23): 두 시 × 업종 8개, 연령 합 100, 골프장은 두 시 모두 50대 몫이 가장 큼."""
    d = client.get("/api/spending/season/industry-age").json()
    assert d["months"] == 36 and [r["sigungu_name"] for r in d["regions"]] == ["제주시", "서귀포시"]
    for r in d["regions"]:
        assert len(r["items"]) == 8 and all(abs(sum(i["share_pct"].values()) - 100) < 0.3 for i in r["items"])
        golf = next(i for i in r["items"] if i["industry_mid"] == "골프장")
        assert max(golf["share_pct"], key=golf["share_pct"].get) == "50대" and golf["diff_pp"]["50대"] > 10


def test_visitor_trend():
    pts = client.get("/api/visitors/season/trend").json()
    assert pts[0]["season_year"] == 2019 and pts[0]["season"] == "겨울" and not pts[0]["is_complete"]  # 자료 2020.1~2만
    w = next(p for p in pts if p["season_year"] == 2024 and p["season"] == "겨울")
    assert (w["start_month"], w["end_month"], w["months"]) == ("2024-12", "2025-02", 3)
    assert pts[-1]["is_complete"] is False  # 데이터 끝 계절
    # 기간을 자르면 그 안에서만 계산 → 기간 첫 계절은 전년이 기간 밖이라 전년 대비 없음, 코로나 전 비교 없음
    cut = client.get("/api/visitors/season/trend", params={"start": "2025-03", "end": "2026-10"}).json()
    assert cut[0]["season_year"] == 2025 and cut[0]["season"] == "봄" and cut[0]["start_month"] >= "2025-03"
    assert cut[0]["total_yoy_pct"] is None and all("vs_2019_pct" not in p for p in cut)   # 2019 비교 필드 삭제 (2026-12-21 팀 결정)


def test_spending_season_large_and_mid():
    d = client.get("/api/spending/season", params={"visitor_type": "외국인"}).json()
    assert d["total"]["industry_mid"] == "관광총소비"
    assert len(d["items"]) == 7 and all(i["industry_mid"] is None for i in d["items"])
    mid = client.get("/api/spending/season", params={"by": "mid", "industry_large": "여가서비스업"}).json()
    names = {i["industry_mid"]: i for i in mid["items"]}
    assert set(i["industry_large"] for i in mid["items"]) == {"여가서비스업"}
    assert names["골프장"]["low_season"] == "겨울"
    assert client.get("/api/spending/season", params={"by": "mid", "industry_large": "없음"}).status_code == 404


def test_consumer_residents_flat():
    """도민 소비는 계절을 거의 안 타고, 관광객이 계절을 만든다."""
    by = {i["consumer_type"]: i for i in client.get("/api/spending/season/consumer").json()["items"]}
    assert by["도민"]["spread"] < 5
    assert by["외국인 관광객"]["spread"] > 20 and by["내국인 관광객"]["spread"] > 10


def test_per_visitor():
    d = client.get("/api/spending/season/per-visitor").json()
    assert [s["season"] for s in d["seasons"]] == SEASONS
    assert all(100_000 < s["domestic_krw"] < 500_000 for s in d["seasons"])
    assert len(d["trend"]) == 12


def test_spending_trend_shares():
    pts = client.get("/api/spending/season/trend", params={"industry_mid": "골프장"}).json()
    full = [p for p in pts if p["season_year"] == 2024]
    assert len(full) == 4 and abs(sum(p["share_pct"] for p in full) - 100) < 0.5
    assert all(p["share_pct"] is None for p in pts if not p["is_complete"])
    assert client.get("/api/spending/season/trend", params={"industry_mid": "없는업종"}).status_code == 404


def test_visitor_trend_shares():
    pts = client.get("/api/visitors/season/trend").json()
    y = [p for p in pts if p["season_year"] == 2024]
    for k in ("share_pct", "domestic_share_pct", "foreign_share_pct"):
        assert abs(sum(p[k] for p in y) - 100) < 0.5
    assert all(p["share_pct"] is None for p in pts if not p["is_complete"])


def test_decompose_identity():
    """(1+소비) = (1+사람) × (1+1인당), 실질 1인당 = 1인당 ÷ 물가."""
    d = client.get("/api/spending/season/decompose").json()
    assert len(d["items"]) == 8  # 4계절 × 내·외국인
    for i in d["items"]:
        lhs = 1 + i["spending_change_pct"] / 100
        rhs = (1 + i["visitors_change_pct"] / 100) * (1 + i["per_capita_change_pct"] / 100)
        assert abs(lhs - rhs) < 0.002
        real = (1 + i["per_capita_change_pct"] / 100) / (1 + i["price_change_pct"] / 100)
        assert abs(real - (1 + i["real_per_capita_change_pct"] / 100)) < 0.002
    assert client.get("/api/spending/season/decompose", params={"base_year": 2025, "target_year": 2019}).status_code == 422


def test_cruise():
    pts = client.get("/api/visitors/season/cruise").json()
    assert pts[0]["start_month"] >= "2023-12" and not pts[0]["is_complete"]
    full = [p for p in pts if p["is_complete"]]
    assert full and all(0 < p["cruise_share_pct"] < 100 for p in full)


def test_season_insight_preview():
    for tab in ["who", "what"]:
        r = client.get("/api/insights/season", params={"tab": tab, "season": "겨울", "preview": "true"})
        assert r.status_code == 200
        d = r.json()
        assert d["result"] is None and d["facts"]
        assert "[근거 데이터: 집계값]" in d["prompt"] and "JSON" in d["prompt"]
    r = client.get("/api/insights/season", params={"tab": "who", "season": "여름", "question": "여름 외국인 유치 방안?", "preview": "true"})
    assert "여름 외국인 유치 방안?" in r.json()["prompt"]


def test_who_insight_matches_screen():
    """누게 오맨 AI 근거 = 화면 기준: 기간 처음 → 끝 계절 대비 · 월별 추이 · 비중 % · 국적 처음 vs 끝 (코로나 전 비교 없음)."""
    d = client.get("/api/insights/season", params={"tab": "who", "season": "겨울", "preview": "true"}).json()
    text = "\n".join(d["facts"])
    assert "2023 겨울" in text and "코로나 기간 포함(2023)" in text and "연평균" in text and "년 같은 달" in text and "기간 안 월 최고·최저" in text
    assert "(2023 " in text and "2025 겨울" in text and "비중(최근 3년, 큰 순)" in text  # 기본 기간의 겨울 = 2023 → 2025
    assert "코로나 전" not in text and "2019 대비" not in text and "계절 지수" not in text
    assert "전국과 비교(" in text and "추세(" in text and "평소와 다른 달" in text   # 2026-12-23
    assert [f[0] for f in d["facts"][1:]] == sorted(f[0] for f in d["facts"][1:])  # ①②③ 화면 순서
    assert "① 어디서 오나" in d["prompt"] and "처음 계절 → 마지막 계절" in d["prompt"]


def test_spending_country_share():
    """나라별 비중 (데이터랩 월별 → 계절별 가중 평균): 계절마다 합 100, '그 외 나라'는 맨 뒤, 고른 기간을 따름."""
    get = lambda a, b: client.get("/api/spending/season/country-share", params={"start": a, "end": b})  # noqa: E731
    d = get("2023-03", "2026-02").json()
    assert d["months_per_season"] == {"봄": 9, "여름": 9, "가을": 9, "겨울": 9} and len(d["items"]) > 20
    for s in ("봄", "여름", "가을", "겨울"):
        assert abs(sum(i["share_pct"][s] or 0 for i in d["items"]) - 100) < 1.5
    assert d["items"][-1]["country"] == "그 외 나라"
    one = get("2025-03", "2025-05").json()
    assert one["items"][0]["share_pct"]["봄"] and one["items"][0]["share_pct"]["여름"] is None
    assert get("2018-03", "2019-02").status_code == 422


def test_spending_country():
    r = client.get("/api/spending/season/country", params={"start": "2025-03", "end": "2026-02"})
    assert r.status_code == 200
    d = r.json()
    assert len(d["industries"]) == 5 and all(v == 3 for v in d["months_per_season"].values())
    names = [i["country"] for i in d["items"]]
    assert "중국" in names and "그 외 나라" in names and "기타" not in names
    for s in ["봄", "여름", "가을", "겨울"]:
        assert abs(sum(i["share_pct"][s] or 0 for i in d["items"]) - 100) < 0.5   # 나라 비중 합 = 100
    cn = next(i for i in d["items"] if i["country"] == "중국")
    assert abs(sum(v["여름"] for v in cn["industry_share_pct"].values()) - 100) < 0.5   # 업종 구성 합 = 100
    assert cn["per_use_krw"]["여름"] > 0
    assert client.get("/api/spending/season/country", params={"start": "2018-03", "end": "2019-02"}).status_code == 422  # 자료 기간 2020-01 ~ 밖


def test_cruise_detail():
    r = client.get("/api/visitors/season/cruise/detail", params={"start": "2024-12", "end": "2025-11"})
    assert r.status_code == 200
    d = r.json()
    assert d["data_start"] == "2024-12" and d["data_end"] == "2025-11" and len(d["months"]) == 12
    assert all(m["cruise_passengers"] <= m["foreign_visitors"] for m in d["months"])   # 크루즈 ⊂ 외국인 입도객
    names = [c["country"] for c in d["countries"]]
    assert names[0] == "중국" and "그 외 나라" in names and "기타" not in names
    assert len(d["top_ships"]) == 5 and d["ship_count"] >= 5
    assert d["top_ships"][0]["passengers"] >= d["top_ships"][1]["passengers"]
    assert abs(sum(m["cruise_passengers"] for m in d["months"]) - sum(c["cruise_passengers"] for c in d["countries"])) < 5
    # 크루즈 자료는 2024-01부터 → 그 전 기간은 404, 입도객 자료 뒤의 달(2026-11~)은 쓰지 않음
    assert client.get("/api/visitors/season/cruise/detail", params={"start": "2020-03", "end": "2021-02"}).status_code == 404
    late = client.get("/api/visitors/season/cruise/detail", params={"start": "2025-12", "end": "2026-10"}).json()
    assert late["data_end"] <= "2026-10"
    # all_months = 기간과 상관없이 2024-01~ 전체 (화면 그래프용) · months 는 그 안의 고른 기간
    am = [m["year_month"] for m in d["all_months"]]
    assert am[0] == "2024-01" and am[-1] <= "2026-10" and set(m["year_month"] for m in d["months"]) <= set(am)


def test_what_insight_matches_screen():
    """뭐에 쓰젠 AI 근거 = 화면 기준: 기간 처음 → 끝 대비 · 월별 소비 · 업종 비중 % · 나라별 · 소비 분해 처음→끝 (도민 비교·코로나 전 비교 없음)."""
    d = client.get("/api/insights/season", params={"tab": "what", "season": "여름", "preview": "true"}).json()
    text = "\n".join(d["facts"])
    assert "2023 여름" in text and "년 같은 달" in text and "소비 비중(최근 3년, 큰 순)" in text
    assert "여름 2023→2025(2023 여름, 코로나 기간 포함(2023)" in text and "BC카드" not in text and "도민" not in text and "카드 발급 국가 기준" in text and "중분류" in text  # 기본 기간의 여름 = 2023 → 2025 (외국인 집계 변화 전)
    assert "2019" not in text and "코로나 전" not in text
    assert [f[0] for f in d["facts"][1:]] == sorted(f[0] for f in d["facts"][1:])  # ①②③ 화면 순서
    assert "① 얼마나 쓰나" in d["prompt"] and "처음 계절 → 마지막 계절" in d["prompt"]


def test_what_insight_standout_industries():
    """이 계절에 평소보다 많이·적게 쓰는 업종: 화면 API(/api/spending/season?by=mid)의 지수와 같은 값, 외국인은 집계 변화(2026-03) 뒤가 들면 뺌."""
    ask = lambda **k: client.get("/api/insights/season", params={"tab": "what", "season": "겨울", "preview": "true", **k}).json()
    d = ask()
    ev = [e for e in d["evidence"] if "업종 계절 차이" in e["text"]]
    assert [e["opt"] for e in ev] == [{"vt": "dom"}, {"vt": "fo"}] and all(e["unit"] == "chg" and e["chart"] == "ind" for e in ev)
    for e, vt in zip(ev, ("내국인", "외국인")):
        idx = {i["industry_mid"]: i for i in client.get("/api/spending/season", params={"visitor_type": vt, "by": "mid"}).json()["items"]}
        assert e["bars"] and all(idx[b["name"]]["reliable"] and abs(idx[b["name"]]["index"]["겨울"] - 100 - b["v"]) < 0.11 for b in e["bars"])
    text = "\n".join(ask(start="2024-03", end="2026-10")["facts"])
    assert "내국인 업종 계절 차이" in text and "외국인 업종 계절 차이" not in text


def test_what_insight_demand_vs_national():
    """관광지·맛집 찾는 정도(지수): 화면 API(/api/visitors/season/national)와 같은 값 · 계절이 하나뿐이면 처음 → 끝 없음."""
    ask = lambda **k: client.get("/api/insights/season", params={"tab": "what", "season": "여름", "preview": "true", **k}).json()
    d = ask()
    e = next(e for e in d["evidence"] if "관광지·맛집 찾는 정도" in e["text"])
    i = next(i for i in client.get("/api/visitors/season/national").json()["items"] if i["name"] == "관광자원수요")
    assert (e["chart"], e["bars"]) == ("sum", None) and d["data"]["demand"]["diff"] == i["diff"]["여름"]
    assert f"차이 {i['diff']['여름']:+.1f}점" in e["text"] and "2023 여름" in e["text"] and "2025 여름" in e["text"]
    assert "꼭 한 문장" in d["prompt"] and "-0.0점" not in "".join(ask(season="겨울")["facts"])
    one = next(f for f in ask(start="2020-03", end="2021-02")["facts"] if "관광지·맛집 찾는 정도" in f)
    assert "→" not in one


def test_season_insight_needs_token(monkeypatch):
    monkeypatch.setenv("AI_TEAM_TOKEN", "")
    r = client.get("/api/insights/season", params={"tab": "what", "season": "봄"})
    assert r.status_code == 503


def test_season_insight_follows_period():
    """AI 근거도 화면처럼 고른 기간(start·end)을 따름 · 석 달이 다 찬 계절이 없으면 404 '해당 기간의 데이터는 없습니다'."""
    d = client.get("/api/insights/season", params={"tab": "who", "season": "여름", "preview": "true", "start": "2024-03", "end": "2025-02"}).json()
    text = "\n".join(d["facts"])
    assert "2024-06~2024-08" in text and "2024.03~2025.02 여름 평균" in text and "최근 3년" not in text and "2023" not in text   # 기간 밖 해 없음 · 국적 = 기간 평균 (2026-12-22)
    w = client.get("/api/insights/season", params={"tab": "what", "season": "여름", "preview": "true", "start": "2020-03", "end": "2021-02"}).json()
    assert "2020-06~2020-08" in "\n".join(w["facts"])
    r = client.get("/api/insights/season", params={"tab": "what", "season": "가을", "preview": "true", "start": "2025-12", "end": "2026-08"})
    assert r.status_code == 404 and "해당 기간의 데이터는 없습니다" in r.json()["detail"]


def test_season_insight_compares_first_to_last():
    """비교 = 고른 기간 안 처음 계절 → 마지막 계절 · 기간 안에 하나뿐이면 비교 없음(기간 밖 전년 안 씀) · 코로나(2020~2023)면 표시."""
    q = lambda tab, a, b: "\n".join(client.get("/api/insights/season", params={"tab": tab, "season": "여름", "preview": "true", "start": a, "end": b}).json()["facts"])
    t = q("who", "2020-03", "2023-02")      # 2020 → 2022 여름
    assert "2020 여름" in t and "연평균" in t and "코로나 기간 포함(2020·2022)" in t
    t = q("who", "2021-03", "2022-02")      # 여름 하나뿐 → 비교 없음, 기간 밖(2020) 안 씀
    assert "전년(" not in t and "기간 밖" not in t and "2020 여름" not in t
    t = q("what", "2020-03", "2023-02")     # 소비 분해도 2020 → 2022
    assert "여름 2020→2022" in t
    t = q("who", "2024-03", "2026-02")      # 2024 → 2025: 코로나 밖이면 문구 없음
    assert "코로나 기간 포함" not in t
    t = q("who", "2020-03", "2021-02")      # 여름 하나뿐인데 전년(2019)은 자료 밖 → 비교 없음 (2019 비교 없음)
    assert "2019" not in t


def test_season_ai_prompt_is_short():
    """AI 서버가 답을 자르므로 두 탭 전용 답 형식은 짧게 · 한국어만 · 주의할 점(risks)은 받지 않음."""
    p = client.get("/api/insights/season", params={"tab": "who", "season": "봄", "preview": "true"}).json()["prompt"]
    assert "500자 이내" in p and "영어 단어" in p and '"risks"' not in p


def test_ai_evidence_for_screen():
    """AI 인사이트 근거: 번호 붙은 근거 문장 + 화면 그래프 연결 + 작은 막대 + 기간 · AI 답의 basis 번호 읽기."""
    from app.routers.season import _basis, _whole_sentences
    assert _whole_sentences("비중이 80.7%로 줄었다. 하루 평균은 3.") == "비중이 80.7%로 줄었다." and _whole_sentences("끝난 문장이다.") == "끝난 문장이다."
    d = client.get("/api/insights/season", params={"tab": "who", "season": "봄", "preview": "true"}).json()
    ev = d["evidence"]
    assert [e["n"] for e in ev] == list(range(1, len(d["facts"]))) and "- [1] " in d["prompt"] and '"basis"' in d["prompt"]
    assert {e["chart"] for e in ev} >= {"map", "kpi", "monthly", "dim"}
    assert next(e for e in ev if e["opt"] == {"dim": "age"})["bars"][0]["v"] > 0
    assert d["period"]["label"] == "최근 3년" and d["period"]["compare"]["base"] == 2023 and d["period"]["compare"]["now"] == 2025
    w = client.get("/api/insights/season", params={"tab": "what", "season": "봄", "preview": "true"}).json()["evidence"]
    wf = [e for e in w if e["chart"] == "wf"]
    assert [e["opt"] for e in wf] == [{"trView": "year"}] * 3 and "추세(" in wf[0]["text"] and wf[0]["bars"] is None
    wf = wf[1:]   # 소비 분해 (내국인·외국인)
    assert wf[0]["unit"] == "chg" and [b["name"] for b in wf[0]["bars"]][:3] == ["입도객", "1인당", "결제액"]
    assert any("나라별 국기 카드" in e["label"] and e["opt"] == {"vt": "fo"} and e["bars"] for e in w) and any(e["opt"] == {"vt": "fo"} for e in w)
    assert _basis('{"basis": [2, 5,7], "summary": "x"') == [2, 5, 7] and _basis('{"summary": "x"}') == []


def test_spending_flow():
    """늘고 있나 줄고 있나 (관광수요 지수 세부지표): 연령 6개 + 외지인 소비 비중 · 기간을 바꾸면 비교 해가 바뀜 · 계절이 하나뿐이면 null · AI 근거와 같은 말."""
    d = client.get("/api/spending/season/flow").json()
    by = {i["name"]: i for i in d["items"]}
    assert list(by) == ["20대 소비", "30대 소비", "40대 소비", "50대 소비", "60대 소비", "70대 소비", "외지인 소비 비중"]
    w = by["20대 소비"]["flow"]["봄"]
    assert (w["base_year"], w["target_year"], w["direction"]) == (2023, 2025, -1)
    full = {i["name"]: i for i in client.get("/api/spending/season/flow", params={"start": "2020-01", "end": "2026-10"}).json()["items"]}
    assert (full["20대 소비"]["flow"]["봄"]["base_year"], full["20대 소비"]["flow"]["봄"]["target_year"]) == (2020, 2026)
    one = client.get("/api/spending/season/flow", params={"start": "2020-03", "end": "2021-02"}).json()["items"]
    assert all(v is None for i in one for v in i["flow"].values())
    q = client.get("/api/insights/season", params={"tab": "what", "season": "봄", "preview": "true"}).json()
    e = next(e for e in q["evidence"] if "연령대별 소비 흐름" in e["text"])
    assert e["chart"] == "who" and f"20대 {w['text']}" in e["text"] and "2023→2025 봄" in e["text"]
    t = next(e for e in q["evidence"] if "관광객 소비가 차지하는 정도" in e["text"])
    assert t["chart"] == "sum" and f"봄 {by['외지인 소비 비중']['avg']['봄']:.1f}" in t["text"]


def test_season_analysis():
    """추세 · 평소와 다른 달 · 두 해 비교: 화면 숫자와 같은 값, 고른 기간 안에서만, AI 를 부르지 않음."""
    ask = lambda **k: client.get("/api/insights/season/analysis", params={"tab": "who", "season": "봄", **k})  # noqa: E731
    d = ask().json()
    tr = {(p["season_year"], p["season"]): p for p in client.get("/api/visitors/season/trend", params={"start": "2023-03", "end": "2026-02"}).json()}
    dom = next(t for t in d["trend"] if t["name"] == "내국인")
    assert [p["season_year"] for p in dom["points"]] == [2023, 2024, 2025] and all(abs(p["value"] - tr[p["season_year"], "봄"]["domestic_daily"]) < 1 for p in dom["points"])
    assert dom["direction"] == -1 and [h["kind"] for h in d["headlines"]] == ["trend", "anomaly", "compare"]
    assert all(abs(i["diff_pct"]) >= 10 and i["year_month"][5:] in ("03", "04", "05") for i in d["unusual"]["items"])
    feb = next(i for i in ask(season="겨울").json()["unusual"]["items"] if i["year_month"] == "2025-02" and i["who"] == "내국인")
    assert feb["diff_pct"] < 0 and any("설(1월 29일)" in x for x in feb["together"])
    c = ask(base=2024, target=2025).json()["compare"]
    assert (c["base"], c["target"], c["years"], c["covid"]) == (2024, 2025, [2023, 2024, 2025], [])
    w = client.get("/api/insights/season/analysis", params={"tab": "what", "season": "봄"}).json()["compare"]
    dec = next(i for i in client.get("/api/spending/season/decompose", params={"base_year": 2023, "target_year": 2025}).json()["items"] if i["season"] == "봄" and i["visitor_type"] == "내국인")
    by = {r["name"]: r["change"] for r in w["rows"]}
    assert by["내국인 하루 소비, 물가 빼면"] == dec["real_spending_change_pct"] and by["내국인 1인당 소비"] == dec["per_capita_change_pct"]
    one = ask(start="2020-03", end="2021-02").json()   # 봄이 하나뿐 → 비교·추세·판단 없음
    assert one["compare"] is None and one["headlines"] == [] and "3번 이상" in one["unusual"]["note"]
    assert ask(base=2025, target=2024).status_code == 422 and ask(base=2020, target=2025).status_code == 404   # 기간 밖 해
    assert ask(start="2025-12", end="2026-02").status_code == 404


def test_season_insight_modes_and_question():
    """분석 종류마다 필요한 근거만 · 질문이면 다른 계절과 질문에 나온 달까지."""
    ask = lambda **k: client.get("/api/insights/season", params={"tab": "what", "season": "가을", "preview": "true", **k})  # noqa: E731
    full = len(ask().json()["facts"])
    for mode, word in (("trend", "추세("), ("anomaly", "평소와 다른 달"), ("compare", "두 해 비교(")):
        d = ask(mode=mode).json()
        assert word in d["facts"][1] and len(d["facts"]) < full and [e["n"] for e in d["evidence"]] == list(range(1, len(d["facts"])))
    assert "두 해 비교(2024 가을 → 2025 가을)" in "\n".join(ask(mode="compare", base=2024).json()["facts"])
    assert ask(mode="compare", start="2020-03", end="2021-02").status_code == 404
    q = ask(question="2025년 2월과 2019-02 는 왜 달라?").json()
    text = "\n".join(q["facts"])
    assert "네 계절 비교(" in text and "질문한 달 2025년 2월: 내국인 방문객" in text and "2019년 2월은 고른 기간" in text
    assert "이 자료로는 알 수 없습니다" in q["prompt"]


def test_spending_total_excludes_airline():
    """관광 소비 총액·1인당·분해·AI 분석은 모두 항공운송을 뺀 같은 값 (2026-12-23) · 업종 비중에는 그대로 있음."""
    q = {"start": "2024-09", "end": "2024-11", "visitor_type": "내국인"}
    get = lambda **k: sum(r["spending_krw"] for r in client.get("/api/spending/tour/industry/monthly", params={**q, **k}).json())  # noqa: E731
    net = get(industry_large="전체") - get(industry_mid="항공운송")
    tr = client.get("/api/spending/season/trend", params={"visitor_type": "내국인", "start": "2024-09", "end": "2024-11"}).json()
    assert abs(tr[0]["spending_krw"] - net) < 100_000 < get(industry_mid="항공운송")  # 원본 전체 행과 업종 합의 반올림 차이(천 원 단위)
    p = next(x for x in client.get("/api/spending/season/per-visitor", params={"start": "2024-09", "end": "2024-11"}).json()["trend"])
    a = client.get("/api/insights/season/analysis", params={"tab": "what", "season": "가을"}).json()
    y = next(x for x in a["trend"][0]["points"] if x["season_year"] == 2024)
    assert abs(y["value"] * 91 - net) < 100_000 and p
    assert "항공운송(항공권 결제)을 뺀" in a["compare"]["note"] and not any("항공운송" in r["name"] for r in a["compare"]["rows"])
    mids = [i["industry_mid"] for i in client.get("/api/spending/season", params={"visitor_type": "내국인", "by": "mid"}).json()["items"]]
    assert "항공운송" in mids


def test_season_industry_trend():
    """뭐에 쓰젠 '업종별 추세': 전체는 첫 타일과 같은 값, 업종은 원본 합과 같음, 해가 하나뿐이면 비어 있음."""
    ask = lambda **k: client.get("/api/insights/season/analysis", params={"tab": "what", "season": "가을", **k}).json()  # noqa: E731
    d = ask()
    for g, t in zip(d["industries"], d["trend"]):
        assert g["who"] == t["name"] and all(abs(a["value"] - b["value"]) < 1 for a, b in zip(g["total"], t["points"]))
        assert all(i["change"] > 0 for i in g["up"]) and all(i["change"] < 0 for i in g["down"]) and len(g["up"]) <= 3
    i = d["industries"][0]["down"][0]
    tr = client.get("/api/spending/season/trend", params={"visitor_type": "내국인", "industry_mid": i["name"], "start": "2023-03", "end": "2026-02"}).json()
    auto = [x["daily_avg_krw"] for x in tr if x["season"] == "가을" and x["is_complete"]]
    assert [round(p["value"]) for p in i["points"]] == auto
    assert ask(start="2020-03", end="2021-02")["industries"] == [] and ask(tab="who")["industries"] == []
    p = client.get("/api/insights/season", params={"tab": "what", "season": "가을", "mode": "trend", "preview": "true"}).json()
    assert "내국인 업종별 추세(" in p["facts"][1] and "외국인 업종별 추세(" in p["facts"][2] and "업종 때문인지" in p["prompt"]
    assert [e["opt"] for e in p["evidence"][:2]] == [{"vt": "dom"}, {"vt": "fo"}]
