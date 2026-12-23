"""언제 왐서 · 어디 감나 계산 테스트 (DB 없이 가짜 숫자로, 2026-12-22 최글라라). API 전체 확인은 test_season_trend.py"""
import pytest

from app.services import insight_service, season_insight_service as insight_svc, season_place_service as place_svc
from app.services import season_when_service as when_svc, season_where_service as where_svc
from app.services.season_period import NoData, recent_years, season_months, span_years

P = ("2024-03", "2026-02")
REGIONS = {"가해변": "애월읍", "나오름": "성산읍", "다공항": "용담2동"}


def search(ym, name, n, age="전체"):
    return {"ym": ym, "y": int(ym[:4]), "m": int(ym[5:]), "age": age, "name": name, "n": n}


def visitors(ym, dom, forn, days=30):
    return {"year_month": ym, "domestic_visitors": dom, "foreign_visitors": forn, "days_in_month": days}


def two_springs():
    """2024 봄: 가해변 100 · 나오름 300 / 2025 봄: 가해변 300 · 나오름 100"""
    rows = []
    for y, a, b in ((2024, 100, 300), (2025, 300, 100)):
        for m in ("03", "04", "05"):
            rows += [search(f"{y}-{m}", "가해변", a), search(f"{y}-{m}", "나오름", b)]
    return rows


def test_winter_belongs_to_december_year():
    assert season_months(2024, "겨울") == ["2024-12", "2025-01", "2025-02"]
    assert recent_years("겨울", P) == [2024, 2025]
    # 석 달이 다 있는 해만 비교에 씀
    assert span_years({(2024, "겨울"): {"2024-12", "2025-01", "2025-02"}, (2025, "겨울"): {"2025-12"}}, "겨울", P) == [2024]


def test_season_summary_change_and_foreign_share():
    rows = [visitors(f"{y}-{m}", d, f) for y, d, f in ((2024, 90, 10), (2025, 150, 50)) for m in ("03", "04", "05")]
    a, b = when_svc.season_summary(rows)
    assert (a["season_year"], b["season_year"]) == (2024, 2025)
    assert (a["foreign_pct"], b["foreign_pct"], b["vs_prev_pct"]) == (10.0, 25.0, 100.0)
    assert a["vs_prev_pct"] is None and not a["is_partial"]


def test_region_change_first_to_last_year():
    r = where_svc.region_change(where_svc.group_search(two_springs(), REGIONS, P), "봄", 5)
    assert r["span"] == {"봄": [2024, 2025]}
    assert [(x["region_name"], x["change_pp"]) for x in r["rising"] + r["falling"]] == [("애월읍", 50.0), ("성산읍", -50.0)]


def test_region_change_needs_two_years():
    with pytest.raises(NoData):
        where_svc.region_change(where_svc.group_search(two_springs()[:6], REGIONS, P), "봄", 5)


def test_where_data_does_not_invent_seasons():
    # 자료가 없는 계절을 읽어도 빈 계절이 응답에 생기지 않음
    w = where_svc.where_data(where_svc.group_search(two_springs(), REGIONS, P), ["봄", "겨울"])
    assert [(x["sy"], x["season"]) for x in w["kind_share"]] == [(2024, "봄"), (2025, "봄")]
    assert w["top"]["겨울"] == [] and w["span"]["겨울"] == []


def test_card_region_marks_airport_and_gap():
    cards = [{"ym": f"2025-{m}", "region": rg, "industry": "음식", "krw": won} for m in ("03", "04", "05") for rg, won in (("성산읍", 3e8), ("애월읍", 1e8), ("용담2동", 5e8))]
    s = place_svc.card_region(cards, where_svc.group_search(two_springs(), REGIONS, P), "봄", "내국인 관광객", 5)["seasons"]["봄"]
    by = {x["region_name"]: x for x in s["regions"]}
    assert by["용담2동"]["is_airport"] and by["용담2동"]["sales_eok"] == 15.0
    assert (by["성산읍"]["rank"], by["성산읍"]["search_rank"], by["성산읍"]["gap"]) == (2, 2, 0)


def test_ai_answer_keeps_only_known_evidence(monkeypatch):
    # AI가 없는 근거 번호(9)를 쓰면 버리고, 부르기 직전에 before_ai(=DB 닫기)가 먼저 불림
    order = []
    monkeypatch.setattr(insight_service.ai_client, "generate", lambda prompt: order.append("ai") or '{"basis": [2, 9], "summary": "요약", "actions": []}')
    pairs = [("입도객 10명", "kpi"), ("날씨 맑음", "weather")]
    out = insight_svc.insight("when", "봄", None, P, pairs, {}, False, before_ai=lambda: order.append("close"))
    assert order == ["close", "ai"] and out["result"]["basis"] == [2]
    assert "- [1] 입도객 10명" in out["prompt"] and [e["n"] for e in out["evidence"]] == [1, 2]
