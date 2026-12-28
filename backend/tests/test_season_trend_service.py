"""언제 왐서 · 어디 감나 계산 테스트 (DB 없이 가짜 숫자로, 2026-12-22 최글라라). API 전체 확인은 test_season_trend.py"""
import pytest

from app.services import insight_service, season_insight_service as insight_svc, season_place_service as place_svc
from app.services import season_part_service as part_svc, season_when_service as when_svc, season_where_service as where_svc
from app.services.correlation_service import ALL, correlate
from app.services.season_period import NoData, months_in, recent_years, season_months, span_years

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


def test_region_change_ties_keep_the_same_order():
    # 변화 폭이 같으면 지금 비중이 큰 동네 → 이름 순 (예전에는 서버를 켤 때마다 순서가 바뀌었음)
    first = {"애월읍": 40, "성산읍": 35, "조천읍": 10, "대정읍": 5, "남원읍": 5, "구좌읍": 5}
    last = {"한경면": 5, "표선면": 5, "대정읍": 10, "남원읍": 10, "구좌읍": 10, "조천읍": 15, "성산읍": 20, "애월읍": 25}
    rows = [search(f"{y}-{m}", rg, n) for y, d in ((2024, first), (2025, last)) for m in ("03", "04", "05") for rg, n in d.items()]
    r = where_svc.region_change(where_svc.group_search(rows, {rg: rg for rg in last}, P), "봄", 6)
    assert {x["change_pp"] for x in r["rising"]} == {5.0} and {x["change_pp"] for x in r["falling"]} == {-15.0}
    assert [x["region_name"] for x in r["rising"]] == ["조천읍", "구좌읍", "남원읍", "대정읍", "표선면", "한경면"]
    assert [x["region_name"] for x in r["falling"]] == ["애월읍", "성산읍"]
    assert [x["region_name"] for x in r["regions"]] == ["애월읍", "성산읍", "조천읍", "구좌읍", "남원읍", "대정읍", "표선면", "한경면"]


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
    monkeypatch.setattr(insight_service.ai_client, "generate", lambda prompt, *a: order.append("ai") or '{"basis": [2, 9], "summary": "요약", "actions": []}')
    pairs = [("입도객 10명", "kpi"), ("날씨 맑음", "weather")]
    out = insight_svc.insight("when", "봄", None, P, pairs, {}, False, before_ai=lambda: order.append("close"))
    assert order == ["close", "ai"] and out["result"]["basis"] == [2]
    assert "- [1] 입도객 10명" in out["prompt"] and [e["n"] for e in out["evidence"]] == [1, 2]


def springs_and_summers(first):
    """봄에는 나오름, 여름에는 가해변을 많이 찾은 두 해"""
    return [search(f"{y}-{m:02d}", n, v) for y in (first, 2025) for m in range(3, 9) for n, v in (("가해변", 100 if m < 6 else 300), ("나오름", 300 if m < 6 else 100 + y % 10))]


def where_ai(rows, p, s="봄", topic=None):
    pairs, data = insight_svc.where_facts(s, where_svc.group_search(rows, REGIONS, p), rows, [], [], {})
    return insight_svc.insight("where", s, None, p, insight_svc.pick_topic("where", topic, pairs), data, True, before_ai=lambda: None, topic=topic)


def test_ai_window_warns_about_2023_search_gap():
    # 2023년 4~8월 검색 자료는 11곳이 비어 있음 → 핵심 한 줄 · 근거 카드 · AI 프롬프트에 모두 '참고만'
    p = ("2023-03", "2026-02")
    out = where_ai(springs_and_summers(2023), p)
    head = {h["kind"]: h["text"] for h in out["data"]["view"]["headlines"]}
    assert "참고만" in head["region"] and where_svc.GAP_NOTE in out["prompt"]
    assert all("참고만" in e["text"] for e in out["evidence"] if "2023" in e["text"]) and any("→2025" in e["text"] for e in out["evidence"])
    assert where_svc.GAP_NOTE not in where_ai(springs_and_summers(2023), p, topic="wkind")["prompt"]   # 2024~ 달만 쓰는 주제
    assert "참고만" not in str(where_ai(springs_and_summers(2024), P))                                  # 빈 달이 없는 기간
    assert not where_svc.gap_compare("가을", [2023, 2025]) and not where_svc.gap_compare("봄", [2023]) and not where_svc.gap_compare("봄", [2022, 2024])


def test_one_season_period_has_no_season_ranking():
    # 기간에 봄만 있으면 모두 1.0배 · 1위라서, '봄에만 뜨는 곳' · '4계절 중 1위'를 AI에 보내지 않음
    one = where_ai(two_springs(), P)
    assert one["data"]["lift"] == [] and not any("에만 뜨는 곳" in e["text"] for e in one["evidence"]) and "×1.0" not in one["prompt"]
    assert any("봄에만 뜨는 곳" in e["text"] and "나오름 ×" in e["text"] for e in where_ai(springs_and_summers(2024), P)["evidence"])
    spring = [visitors(f"2025-{m}", 90, 10) for m in ("03", "04", "05")]
    first = lambda rows: insight_svc.when_facts("봄", P, rows, {}, [])[0][0][0]  # noqa: E731
    assert "위" not in first(spring)
    assert first(spring + [visitors("2025-07", 200, 0)]).endswith("기간 안 계절 2개 중 2위")


# ---------- '그래서' 자리 AI 해석 (2026-12-23) ----------
def fake_correlation():
    """봄 6달: 비가 많을수록 입도객이 적음"""
    months = [f"{y}-{m}" for y in (2024, 2025) for m in ("03", "04", "05")]
    v, rain = [100, 120, 140, 90, 110, 150], [12, 8, 5, 14, 10, 3]
    by = {s: correlate(dict(zip(months, v)), dict(zip(months, rain)), s) for s in ("봄", ALL)}
    return {"months": months, "visitors": v, "factors": [{"key": "rain_days", "label": "비 온 날", "unit": "일", "values": rain, "by_season": by}]}


def test_part_facts_use_only_that_part():
    wc = fake_correlation()
    mon = part_svc.mon_facts("봄", wc, False)
    assert "봄 월평균 입도객 118명 (6달)" == mon[0]                       # 기간에 봄만 있으면 '모든 달 평균'과 비교하지 않음
    assert "2024년 3월 100명, +5.3%" in mon[1] and "비 온 날 12.0일(같은 달 평균 13.0일)" in mon[1]
    assert "비 온 날 -1.00" in mon[-1] and not any("종합" in f for f in mon)
    assert any(f.startswith("종합 비교") for f in part_svc.mon_facts("봄", wc, True))   # 종합 비교를 켰을 때만
    assert "값이 작은 3달 평균 137명 → 큰 3달 평균 100명 (-26.8%)" in part_svc.wx_facts("봄", wc, False)[1]
    assert [f[:2] for f in part_svc.plan_facts("봄", wc, False)[:3]] == ["3월", "4월", "5월"]


def test_part_facts_without_data():
    empty = {"months": [], "visitors": [], "factors": []}
    sr = where_svc.group_search([], {}, P)
    assert "자료가 없음" in part_svc.mon_facts("봄", empty, False)[0] and part_svc.wx_facts("봄", empty, False)
    assert "자료가 없음" in part_svc.plan_facts("봄", empty, False)[0]
    for f in (part_svc.spots_facts("봄", sr, [], [], empty), part_svc.age_facts("봄", sr, [], empty), part_svc.card_facts("봄", sr, [], empty),
              part_svc.kind_facts("봄", sr, [], empty, True), part_svc.wkind_facts(None, [], {}, P)):
        assert "없음" in f[0][0] and part_svc.plain("spots", "봄", False, empty, []) is None


def test_part_insight_prompt_and_order(monkeypatch):
    order = []
    monkeypatch.setattr(insight_service.ai_client, "generate", lambda prompt, *a: order.append("ai") or '{"basis": [1, 7], "summary": "비가 많은 달에 30% 적었어요.", "actions": []}')
    out = part_svc.insight("wkind", "봄", False, "해변·바다", ("2023-03", "2026-02"), ["근거 하나"], 9, None, False, before_ai=lambda: order.append("close"))
    assert order == ["close", "ai"] and out["result"]["basis"] == [1] and out["result"]["unverified"] == ["30%"]
    assert "해변·바다" in out["prompt"] and "방문객 수가 아니다" in out["prompt"] and out["period"]["label"] == "2023.03~2026.02"
    gap = lambda part, p: where_svc.GAP_NOTE in part_svc.insight(part, "봄", False, None, p, ["x"], 9, None, True, before_ai=lambda: None)["facts"]  # noqa: E731
    assert gap("spots", ("2023-03", "2026-02")) and not gap("spots", ("2024-03", "2026-02")) and not gap("mon", ("2023-03", "2026-02"))


def test_part_insight_too_few_months_and_tone(monkeypatch):
    # 달이 6달보다 적으면 AI를 부르지 않음 (토큰도 안 씀) · 다시 묻기 조건은 프롬프트에만 더해짐
    asked = []
    monkeypatch.setattr(insight_service.ai_client, "generate", lambda prompt, *a: asked.append(prompt) or '{"basis": [1], "summary": "요약", "actions": []}')
    ask = lambda n, tone=None: part_svc.insight("wx", "봄", False, None, P, ["근거"], n, "숫자 해석", False, before_ai=lambda: None, tone=tone)  # noqa: E731
    few = ask(3)
    assert not asked and few["result"] is None and few["data"] == {"months": 3, "min_months": 6, "plain": None}
    assert ask(6)["result"]["summary"] == "요약"
    ask(6, "easy")
    assert "쉬운 말로" not in asked[0] and "쉬운 말로" in asked[1]


def test_part_months():
    wc = {**fake_correlation(), "months": ["2024-03", "2024-04", "2024-07"]}
    assert [part_svc.n_months(*a, wc) for a in (("wx", "봄", False), ("wx", "봄", True), ("kind", "봄", True))] == [2, 3, 2]
    assert part_svc.n_kind_months([{"ym": "2023-05"}, {"ym": "2024-05"}, {"ym": "2024-05"}, {"ym": "2024-06"}], {"2023-05": {}, "2024-05": {}}) == 1


def test_plain_says_only_what_numbers_say():
    # AI 없이 만든 해석: 우연 수준을 넘은 날씨만, 같은 달끼리도 그런지에 따라 말이 달라짐
    wc = fake_correlation()
    rel = part_svc.relations([("입도객", dict(zip(wc["months"], wc["visitors"])))], wc, "봄")
    wx = part_svc.plain("wx", "봄", False, wc, rel)
    assert wx == "봄엔 비 온 날이 많은 달일수록 입도객이 함께 줄었고, 같은 달끼리 비교해도 그래요. 비 온 날이 많은 절반의 달은 나머지 절반보다 입도객이 26.8% 적았어요."
    assert "가장 적게 온 2025년 3월(-5.3%)의 비 온 날은 14.0일, 평소엔 13.0일" in part_svc.plain("mon", "봄", False, wc, rel)
    assert "가장 한산한 3월의 비 온 날은 13.0일, 가장 붐비는 5월은 4.0일이에요." in part_svc.plain("plan", "봄", False, wc, rel)
    say = lambda *r: part_svc.plain("spots", "봄", False, wc, [(n, {"평균기온": (raw, .65, same, .65)}) for n, raw, same in r])  # noqa: E731
    assert "뚜렷하게 함께 움직인 날씨가 없어요" in say(("성산일출봉", .5, .9))
    assert "계절 영향일 수 있어요" in say(("성산일출봉", .8, .2))
    assert say(("함덕해수욕장", .9, .7), ("비자림", .8, .1), ("협재해수욕장", .2, .1)).endswith("그런 것은 함덕해수욕장이에요. (3곳 중 2곳)")


def test_part_answer_is_at_most_1000_chars():
    assert part_svc._cap("짧은 글이에요.") == "짧은 글이에요."
    long = part_svc._cap("바람이 강한 달에는 입도객이 적었어요. " * 80)
    assert 900 < len(long) <= 1000 and long.endswith("적었어요.")


def test_wkind_without_correlation():
    # 고른 유형의 검색이 하나도 없으면 상관을 낼 수 없음 → 오류 대신 해석을 만들지 않음
    months = [f"2024-{m:02d}" for m in range(1, 13)]
    rows = [{"ym": ym, "age": "전체", "name": "함덕해수욕장", "n": 10} for ym in months]
    wx = {ym: {"temp": i, "rain": 10 * i, "gust_avg": 20 + i % 5} for i, ym in enumerate(months)}
    facts, rels = part_svc.wkind_facts("오름·산", rows, wx, ("2024-01", "2024-12"))
    assert "계산 불가" in facts[1] and rels == [("오름·산", {})]
    assert part_svc.plain("wkind", "봄", False, {}, rels) is None


def test_wkind_needs_all_twelve_months(monkeypatch):
    # 1~12월이 다 없으면 관계를 계산할 수 없음 → 0달로 세어 AI에게 묻지 않음
    from app.routers import season_trend as router

    months = [f"2024-{m:02d}" for m in range(1, 13)]
    rows = [{"ym": ym, "age": "전체", "name": "함덕해수욕장", "n": 10 + i} for i, ym in enumerate(months)]
    wx = {ym: {"temp": i, "rain": 10 * i, "gust_avg": 20 + i % 5} for i, ym in enumerate(months)}
    monkeypatch.setattr(router.repo, "weather_monthly", lambda db, p: wx)

    def count(n):
        monkeypatch.setattr(router.repo, "search_rows", lambda db, p, *a: rows[:n])
        return router.part_facts(None, "wkind", "봄", False, "해변·바다", ("2024-01", "2024-12"))[1]
    assert count(12) == 12 and count(11) == 0


def test_months_in_keeps_only_that_season_in_period():
    # 카드 매출은 이 달들만 읽음 (한 계절만 볼 때 4계절을 다 읽지 않게)
    assert months_in("겨울", ("2024-01", "2025-01")) == ["2024-01", "2024-02", "2024-12", "2025-01"]
    assert months_in("봄", ("2024-09", "2024-11")) == []
    assert sorted(months_in("전체", ("2020-01", "2020-04"))) == ["2020-01", "2020-02", "2020-03", "2020-04"]


# ---------- 질문에 날씨 이름이 있을 때 더하는 근거 (2026-12-24) ----------
def summer_correlation():
    """팀 DB 2023-03 ~ 2026-02 의 여름 9달"""
    months = [f"{y}-{m}" for y in (2023, 2024, 2025) for m in ("06", "07", "08")]
    v = [1156180, 1136079, 1178442, 1188378, 1216963, 1299920, 1200051, 1312159, 1329111]
    hot = [0, 2.25, 4, 0, 5.25, 11.25, 0.25, 5.25, 9]
    by = {"여름": correlate(dict(zip(months, v)), dict(zip(months, hot)), "여름")}
    return {"months": months, "visitors": v, "factors": [{"key": "heatwave_days", "label": "폭염일", "unit": "일", "values": hot, "by_season": by}]}


def test_question_facts_show_which_months():
    f = part_svc.question_facts("여름", summer_correlation(), "폭염이 많았던 달에 왜 입도객이 더 많았을까?")
    assert "작은 4달 평균 1,170,172명 → 큰 4달 평균 1,289,538명 (+10.2%)" in f[0]
    assert all(m in f[1] for m in ("2024년 7월", "2024년 8월", "2025년 7월", "2025년 8월")) and "6월" not in f[1]
    assert all(m in f[2] for m in ("2023년 6월", "2023년 7월", "2024년 6월", "2025년 6월"))
    assert "2024년 8월 → 2025년 8월 폭염일 11.2일 → 9.0일, 입도객 +2.2%" in f[3] and "2023" not in f[3]
    assert "2024년 7월 → 2025년 7월 폭염일 5.2일 → 5.2일, 입도객 +7.8%" in f[3]   # 폭염일이 같아도 입도객은 늘었음
    assert "가능성" in f[-1]


def test_question_facts_only_when_weather_is_asked():
    wc = summer_correlation()
    assert part_svc.question_facts("여름", wc, "언제 한산해?") == [] == part_svc.question_facts("여름", wc, None)
    assert part_svc.question_facts("여름", {**wc, "factors": [{**wc["factors"][0], "key": "rain_days"}]}, "여름 비수기에 무엇을 준비해?") == []   # '비'가 들어간 다른 말
    assert part_svc.question_facts("겨울", wc, "폭염이 많으면?") == []                                        # 그 계절에 없는 날씨
    assert part_svc.question_facts("여름", {"months": [], "visitors": [], "factors": []}, "폭염?") == []      # 자료 없음


def test_why_question_does_not_fix_the_cause():
    ask = lambda tab, q: insight_svc.insight(tab, "여름", q, P, [("근거", "kpi" if tab == "when" else "top")], {}, True, before_ai=lambda: None)["prompt"]  # noqa: E731
    assert insight_svc.WHY_TASK in ask("when", "왜 많았을까?")
    assert insight_svc.WHY_TASK not in ask("when", "언제 한산해?") and insight_svc.WHY_TASK not in ask("where", "왜 많았을까?")
