"""언제 왐서 · 어디 감나 AI 해설: 근거 문장 · 프롬프트 (2026-12-22 최글라라). DB를 모릅니다. AI 부르기는 insight_service.py.

관광 기관(제주관광공사·제주도 관광 부서·관광협회) 판단용입니다.
- 근거는 화면과 같은 집계값: 언제 왐서 = 비수기 · 기간 처음→끝 · 날씨 / 어디 감나 = 지역 관심 · 홍보 소재 · 실제 동선·소비 · 날씨별 유형
- 근거마다 [번호]를 붙여 보내고, AI가 쓴 번호(basis)를 돌려받아 화면에 '근거 데이터'로 함께 보여 줍니다.
- 고른 기간 안의 달만 씁니다. 기간 밖 전년·2019 비교는 없습니다.
"""
from collections import defaultdict
from collections.abc import Callable
from typing import Any

from app.services import insight_service, season_place_service as place_svc, season_weather_service as weather_svc
from app.services import season_view_service as view_svc, season_when_service as when_svc, season_where_service as where_svc
from app.services.season_calc import SEASONS, season_of
from app.services.season_period import NoData, Period, compare_years, pct, recent_years
from app.services.season_where_service import AGES, KINDS, Search

Facts = list[tuple[str, str]]   # [(근거 문장, 화면 그래프 키)]

SEASON_ROLE = ("너는 제주관광공사·제주도 관광 부서·관광협회 같은 관광 기관의 정책·마케팅 담당자를 돕는 분석가야. "
               "담당자는 이 답을 보고 '언제(시기)·어디(지역)·누구(내국인·외국인)에게·무엇을(홍보 소재·대응)' 할지 정한다. "
               "아래 근거 숫자만으로 판단에 필요한 핵심을 짚어 줘.")
SEASON_CAUTION = ("주의: 고른 기간 안의 숫자만 있다. 근거에 없는 연도·기간과의 비교는 만들지 마. "
                  "2020-01~2023-12는 코로나 기간이라 수준이 낮거나 회복 중이니, 비교에 그 해가 들어 있으면 꼭 밝혀. "
                  "숫자는 함께 나타난 현상일 뿐이니 원인(방학·연휴·축제·항공편·환율·날씨)은 단정하지 말고 가능성으로만 말해. "
                  "질문에 답할 숫자가 없으면 '이 화면 자료로는 알 수 없다'고 말해.")
WHERE_CAUTION = (" 검색 수는 관심도이지 방문객 수가 아니다. 카드 매출은 BC카드 '내국인 관광객'만(지역 자료에 외국인 없음)이고, "
                 "용담2동에는 제주국제공항이 있어 공항 소비가 섞인다. 중심 관광지는 내비게이션 동선의 연결 점수라 방문객 수가 아니다.")
SEASON_OUTPUT_RULE = (
    "반드시 JSON 한 개로만 답해. 다른 글은 쓰지 마. 전체 답은 500자 이내.\n"
    '{"basis": [해설에 쓴 근거 데이터 번호 2~4개], "summary": "기관이 알아야 할 핵심 2~3문장, 200자 이내", '
    '"actions": ["기관이 할 일 한 문장(60자 이내, 시기·지역·대상 중 하나 이상을 숫자 근거와 함께)", "두 번째 할 일"]}\n'
    "basis 는 위 [근거 데이터]의 [번호] 중 해설과 제안에 실제로 쓴 것. actions 는 2개. "
    "문장 안에는 영어 단어·키 이름·코드·기호(JSON, summary 등)와 [번호]를 쓰지 말고 한국어로만 써."
)
WHY_TASK = (" '왜'를 묻는 질문이니 원인을 정하지 말고, 비교한 달들이 무엇이 달랐는지(몇 월인지, 어느 해인지) 먼저 말해. "
            "그다음 짐작할 수 있는 이유는 '가능성'으로만 말하고, 이 자료로 확인할 수 없는 것도 한 번 밝혀.")
SEASON_KEYS = {"spring": "봄", "summer": "여름", "autumn": "가을", "winter": "겨울", "all": "전체"}
SEASON_ROLE_TASK = {
    "when": ("{s}에 날씨와 입도객이 함께 움직이는지 짚어 줘: ① 상관이 가장 큰 날씨와 방향 ② 같은 달끼리 비교해도 남는 관계인지, 우연일 수 있는 크기인지 "
             "③ 날씨가 나쁜 달 얼마나 빠지나. 상관을 원인처럼 쓰지 말고, 날씨 예보를 보고 언제 무엇을 준비할지 2개 제안해."),
    "where": ("{s}에 관광객 관심과 동선이 어디로 가는지 기관 질문 순서대로 짚어 줘: ① 관심이 늘고 준 지역과 상위 지역 쏠림 "
              "② 이 계절에만 뜨는 곳·검색 상위(홍보 소재) ③ 실제 동선 중심·돈 쓴 지역과 관심의 차이 ④ 날씨에 따라 찾는 유형. "
              "그리고 관광객 분산·계절 홍보를 위해 어느 지역·관광지를 무엇으로 알릴지 2개 제안해."),
}
# 근거 카드의 '그래프 보기' → 화면에서 이 글자가 제목에 들어간 칸으로 스크롤 (charts.js EV_FIND 대신 제목 글자를 그대로 씀)
EV_WHEN = {**{k: ("kpi", "숫자 카드") for k in ("kpi", "share", "peak", "four")}, "month": ("달과 해마다", "달마다 입도객"),
           "weather": ("어떤 날씨와 관계있나", "날씨별 입도객 분포"), "info": ("달과 해마다", "달마다 날씨와 입도객"), "wxcorr": ("어떤 날씨와 관계있나", "입도객 × 날씨 상관")}
EV_WHERE = {"top": ("검색 Top", "검색 순위"), "lift": ("에만 뜨는 곳", "이 계절에만 뜨는 곳"), "kind": ("유형을 찾나", "찾는 유형"),
            "age": ("연령대마다", "연령대별"), "region": ("돈도 쓸까", "지역 관심 변화"), "center": ("동선 중심 Top", "동선 중심"),
            "card": ("돈도 쓸까", "돈 쓴 지역"), "gap": ("돈도 쓸까", "관심 vs 소비"), "wkind": ("날씨에 따라 찾는 유형", "날씨별 유형")}

# AI 창의 주제 탭 (2026-12-23): 탭을 고르고 'AI 해설 받기'를 누르면 그 주제의 근거만 보냄. 탭 = season_view_service.TOPICS
TOPIC_OF = {"when": {"kpi": "change", "share": "offpeak", "peak": "offpeak", "four": "offpeak", "month": "offpeak", "weather": "weather", "wxcorr": "weather", "info": "weather"},
            "where": {"region": "region", "lift": "spot", "top": "spot", "kind": "spot", "age": "spot", "center": "flow", "card": "flow", "gap": "flow", "wkind": "wkind"}}
TOPIC_TASK = {
    "change": "{s} 입도객과 외국인 비중이 기간 처음부터 끝까지 어떻게 달라졌는지 짚어 줘. 누구(내국인·외국인)를 겨냥해 무엇을 할지 2개 제안해.",
    "offpeak": "{s}이 1년 중 얼마나 한산하거나 붐비는지, 그 안에서 가장 한산한 달이 언제인지 짚어 줘. 언제 무엇을 홍보할지 2개 제안해.",
    "weather": SEASON_ROLE_TASK["when"],
    "region": "{s}에 관심이 늘고 준 지역과 상위 지역 쏠림이 어떻게 달라졌는지 짚어 줘. 관광객 분산을 위해 어느 지역에 무엇을 할지 2개 제안해.",
    "spot": "{s}에만 뜨는 곳, 검색 상위, 유형, 연령대별 1위를 보고 홍보 소재로 쓸 만한 것을 짚어 줘. 누구에게 무엇을 알릴지 2개 제안해.",
    "flow": "{s}에 실제 동선의 중심과 돈을 쓴 지역, 관심과 소비가 다른 지역을 짚어 줘. 어느 지역의 소비를 늘리려면 무엇을 할지 2개 제안해.",
    "wkind": "날씨에 따라 찾는 관광지 유형이 달라지는지, 계절(휴가철) 영향일 수 있는지 짚어 줘. 상관을 원인처럼 쓰지 말고, 무엇을 준비할지 2개 제안해.",
}


def pick_topic(tab: str, topic: str | None, pairs: Facts) -> Facts:
    """고른 주제의 근거만. 주제를 안 고르면 모두"""
    return [(t, k) for t, k in pairs if TOPIC_OF[tab][k] == topic] if topic else pairs


def season_name(season: str) -> str | None:
    """'winter' · '겨울' → '겨울'. 모르는 이름이면 None"""
    s = SEASON_KEYS.get(season, season)
    return s if s in ("전체", *SEASONS) else None


# ── 언제 왐서 ──
def when_facts(s: str, p: Period, rows: list[dict], wx: dict[str, dict], factors: list[dict]) -> tuple[Facts, dict]:
    """한 계절 근거 — 화면 숫자 카드와 같은 기준(기간 평균 + 기간 처음 → 끝, 월평균). factors = correlation_service 의 날씨별 상관"""
    rec = compare_years([r for r in when_svc.season_summary(rows) if r["season"] == s and r["season_year"] in recent_years(s, p)])
    if not rec:
        return [(f"{s}: 고른 기간 안에 {s} 자료가 없음 (다른 계절을 고르거나 기간을 넓혀야 함)", "kpi")], {}
    agg = when_svc.season_agg(rows)
    a, b = rec[0], rec[-1]
    covid = [str(r["season_year"]) for r in rec if r["is_covid"]]
    conds = [c for c in weather_svc.weather_impact(rows, wx, s, "전체", p)["conditions"] if c["months"] >= 3]
    f = _change_facts(s, rec, agg, covid) + _offpeak_facts(s, rec, agg, rows, p) + _when_weather_facts(s, wx, conds, factors)
    compare = {"base": a["season_year"], "now": b["season_year"], "label": "코로나 기간 포함(" + ", ".join(covid) + ")" if covid else ""} if a is not b else None
    return f, {"first": a, "last": b, "weather_months": conds, "compare": compare, "view": view_svc.when_view(s, rec, agg, rows, conds, factors)}


def _season_avg(agg: dict, s: str) -> tuple[float, float] | None:
    """기간 안 그 계절의 (월평균 입도객, 외국인 비중)"""
    os_ = [o for (_, x), o in agg.items() if x == s]
    return (sum(o["v"] for o in os_) / sum(o["n"] for o in os_), 100 * sum(o["f"] for o in os_) / sum(o["v"] for o in os_)) if os_ else None


def _season_rank(agg: dict) -> list[tuple[float, str]]:
    return sorted([(v[0], x) for x in SEASONS if (v := _season_avg(agg, x)) and v[0]], reverse=True)


def _change_facts(s: str, rec: list[dict], agg: dict, covid: list[str]) -> Facts:
    """기간 평균 · 기간 처음 → 끝"""
    avg, fp = _season_avg(agg, s)
    order = [x for _, x in _season_rank(agg)]
    # 기간에 계절이 하나뿐이면 순위를 말하지 않음 ('4계절 중 1위'라는 틀린 근거가 AI에 가지 않게)
    rk = f" · {'기간 안 4계절' if len(order) == 4 else f'기간 안 계절 {len(order)}개'} 중 {order.index(s) + 1}위" if len(order) > 1 else ""
    a, b = rec[0], rec[-1]
    month_avg = lambda r: round(agg[(r["season_year"], s)]["v"] / agg[(r["season_year"], s)]["n"])  # noqa: E731
    lab = lambda r: f"{r['season_year']}{' (기간 안 일부 달만)' if r['is_partial'] else ''}"  # noqa: E731
    f = [(f"기간 변화 · {s} 월평균 입도객(기간 평균, {sum(o['n'] for (_, x), o in agg.items() if x == s)}달): {round(avg):,}명 · 외국인 비중 {fp:.1f}%{rk}", "kpi")]
    if a is b:
        return f + [(f"기간 변화 · 기간 처음 → 끝: 기간 안에 {s}이 {lab(b)} 한 번뿐이라 비교 없음", "kpi")]
    return f + [(f"기간 변화 · 기간 처음 → 끝 {s}(월평균): {lab(a)} {month_avg(a):,}명 → {lab(b)} {month_avg(b):,}명 ({pct(month_avg(b), month_avg(a)):+.1f}%), "
                 f"외국인 비중 {a['foreign_pct']}% → {b['foreign_pct']}%" + (f" · 코로나 기간 포함({', '.join(covid)})" if covid else ""), "kpi")]


def _offpeak_facts(s: str, rec: list[dict], agg: dict, rows: list[dict], p: Period) -> Facts:
    """비수기: 1년 중 몫 · 4계절 순위 · 비수기 깊이 · 달별 평균"""
    f: Facts = []
    sh = [r for r in rec if r["share_pct"] is not None]
    if sh:
        last = f" → {sh[-1]['season_year']} {sh[-1]['share_pct']}%" if len(sh) > 1 else ""
        f.append((f"비수기 · 1년(계절연도) 중 {s} 몫: {sh[0]['season_year']} {sh[0]['share_pct']}%{last} (4계절이 고르면 25%)", "share"))
    rank = _season_rank(agg)
    if len(rank) > 1:
        f.append(("비수기 · 기간 평균 월평균 입도객 4계절 순위: " + ", ".join(f"{x} {round(v):,}명" for v, x in rank), "four"))
    full = [y for y in range(2020, 2027) if p[0] <= f"{y}-01" and f"{y}-12" <= p[1]]   # 1~12월이 다 기간 안인 해만
    if full:
        oy = [x for x in when_svc.offpeak(rows, "전체", full[0], full[-1])["years"] if not x["is_partial"]]
        if oy:
            last = f" → {oy[-1]['year']} {oy[-1]['peak_low_ratio']}배" if len(oy) > 1 else ""
            f.append((f"비수기 · 비수기 깊이(가장 붐비는 달 ÷ 가장 한산한 달): {oy[0]['year']} {oy[0]['peak_low_ratio']}배{last}", "peak"))
    ms: dict[int, list[int]] = defaultdict(list)
    for r in rows:
        if season_of(m := int(r["year_month"][5:])) == s:
            ms[m].append(when_svc.visitors_of(r))
    if ms:
        f.append((f"홍보 시기 참고 · {s} 달별 월평균 입도객(기간 평균): " + ", ".join(f"{m}월 {round(sum(v) / len(v)):,}명" for m, v in ms.items()), "month"))
    return f


def _when_weather_facts(s: str, wx: dict[str, dict], conds: list[dict], factors: list[dict]) -> Facts:
    f: Facts = []
    if conds:
        f.append((f"날씨 대응 · {s} 날씨가 나쁜 달 입도객(같은 달 다른 해 평균 대비, 코로나 달 제외): " + ", ".join(f"{c['label']} {c['months']}달 {c['vs_expected_pct']:+.1f}%" for c in conds), "weather"))
    wc = sorted(({"label": x["label"], **x["by_season"][s]} for x in factors if s in x["by_season"] and x["by_season"][s]["raw"] is not None),
                key=lambda x: -abs(x["raw"]))   # 이 계절 달만으로 낸 r, 큰 순 (화면과 같은 계산)
    if wc:
        f.append((f"날씨 대응 · {s} 달만으로 낸 입도객 × 날씨 상관 r({wc[0]['n']}달, 절댓값이 {wc[0]['chance']}보다 작으면 우연일 수 있음, 그대로 / 같은 달끼리 비교한 값): "
                  + ", ".join(f"{x['label']} {x['raw']:+.2f} / " + (f"{x['same_month']:+.2f}" if x["same_month"] is not None else "계산 불가") for x in wc[:5]), "wxcorr"))
    w = when_svc.season_weather(wx).get(s)
    if w:
        f.append((f"{s} 날씨(기간 평균): 평균기온 {w['temp']}℃, 월 강수량 {w['rain']}mm, 비 온 날 월 {w['rain_days']}일", "info"))
    return f


def when_all_facts(p: Period, rows: list[dict]) -> tuple[Facts, dict]:
    """4계절 한눈에: 계절마다 한 줄 (기간 평균 + 처음 → 끝)"""
    summ, agg = when_svc.season_summary(rows), when_svc.season_agg(rows)
    month_avg = lambda r: agg[(r["season_year"], r["season"])]["v"] / agg[(r["season_year"], r["season"])]["n"]  # noqa: E731
    f: Facts = []
    data = {}
    for s in SEASONS:
        rs = compare_years([r for r in summ if r["season"] == s and r["season_year"] in recent_years(s, p)])
        if not rs:
            f.append((f"{s}: 고른 기간 안에 자료 없음", "four")); continue
        a, b = rs[0], rs[-1]
        f.append((f"{s}: 기간 평균 월 {round(_season_avg(agg, s)[0]):,}명"
                  + (f", {a['season_year']} → {b['season_year']} {pct(month_avg(b), month_avg(a)):+.1f}%" if a is not b else ", 기간 안에 한 번뿐")
                  + f", 외국인 비중 {b['foreign_pct']}%", "four"))
        data[s] = {"first": a, "last": b}
    return f, data


# ── 어디 감나 ──
def where_facts(s: str, sr: Search, search: list[dict], center: list[dict], cards: list[dict], wx: dict[str, dict]) -> tuple[Facts, dict]:
    """한 계절 근거 — 지역 관심 · 홍보 소재 · 실제 동선·소비 · 날씨별 유형. search·center·cards = 기간 안 검색 · 동선 중심 · 카드 매출 행"""
    W = where_svc.where_data(sr, [s])
    data: dict[str, Any] = {"top": W["top"][s][:5], "lift": where_svc.hot_spots(W, s)[:3]}
    try:
        rc = where_svc.region_change(sr, s, 3)
    except NoData:
        rc = None   # 기간 안에 비교할 해가 없음
    f = (_region_facts(s, rc) if rc else []) + _spot_facts(s, W)
    cs = place_svc.center_spots(center, s, 5, sr.p)["seasons"][s]
    if cs["top"]:
        f.append((f"실제 동선 · {s} 중심 관광지(내비게이션 동선의 중심, 방문객 수 아님) Top 5: " + ", ".join(f"{x['name']}({x['kind']})" for x in cs["top"])
                  + (f" / {cs['span'][0]}→{cs['span'][1]} 순위가 오른 곳: " + ", ".join(f"{x['name']} {x['first_rank']}→{x['last_rank']}위" for x in cs["rising"][:3])
                     if cs["rising"] else ""), "center"))
        data["center_spots"] = cs["top"]
    cr = place_svc.card_region(cards, sr, s, "내국인 관광객", 5)["seasons"][s]
    if cr["top"]:
        f += _card_facts(s, cr["regions"])
        data["card"] = [x for x in cr["regions"] if not x["is_airport"]][:3]
    wk = None
    try:
        wk = weather_svc.weather_kind([r for r in search if r["age"] == "전체"], wx, "avg_temp_c", "전체", sr.p)
        f.append((f"날씨 대응 · 날씨별 유형(12개월 평균): {wk['summary']}", "wkind"))
    except NoData:
        pass
    data["view"] = view_svc.where_view(s, W, rc, cs, cr, wk)
    return f, data


def _region_facts(s: str, rc: dict) -> Facts:
    names = lambda xs: ", ".join(f"{x['region_name']} {x['change_pp']:+.1f}%p" for x in xs) or "없음"  # noqa: E731
    a, b = rc["span"][s]
    care = _care(s, [a, b])
    return [(f"지역 관심 · 읍면동 검색 비중 변화({a}→{b} {s}): 늘어난 곳 {names(rc['rising'])} / 줄어든 곳 {names(rc['falling'])}{care}", "region"),
            (f"지역 관심 · 상위 3개 읍면동 검색 쏠림: {rc['top3_share_pct']['base']}% → {rc['top3_share_pct']['recent']}%{care}", "region")]


def _care(s: str, years: list[int]) -> str:
    """검색 자료가 빈 2023 봄·여름과 견준 근거에 붙이는 말. 근거 카드와 AI 프롬프트에 함께 나감"""
    return " (2023년 4~8월 검색 자료에 협재·곽지·이호테우 등 11곳이 빠져 있어 참고만 할 것)" if where_svc.gap_compare(s, years) else ""


def _spot_facts(s: str, W: dict) -> Facts:
    """홍보 소재: 뜨는 곳 · 검색 Top · 유형 변화 · 연령대별 1위"""
    hot = where_svc.hot_spots(W, s)[:3]
    f = [(f"홍보 소재 · {s}에만 뜨는 곳(1년 평균 대비 검색 비중 배수, 홍보 소재 후보): " + ", ".join(f"{x['name']} ×{x['lift']}" for x in hot), "lift")] if hot else []
    f += [(f"홍보 소재 · {s} 검색 Top 5: " + ", ".join(f"{x['name']}({x['region']}·{x['kind']})" for x in W["top"][s][:5]), "top")]
    ys = W["span"][s]
    ks = {x["sy"]: x for x in W["kind_share"] if x["sy"] in ys}
    if len(ks) > 1:
        k0, k1 = ks[ys[0]], ks[ys[-1]]
        f.append((f"홍보 소재 · {s} 관광지 유형 검색 비중 {ys[0]} → {ys[-1]}: " + ", ".join(f"{k} {k0[k]:.1f}→{k1[k]:.1f}%" for k in KINDS[:4]) + _care(s, ys), "kind"))
    age = W["by_age"][s]
    if any(age[a] for a in AGES):
        f.append((f"홍보 대상 참고 · {s} 연령대별 검색 1위: " + ", ".join(f"{a} {age[a][0]}" for a in AGES if age[a]), "age"))
    return f


def _card_facts(s: str, regions: list[dict]) -> Facts:
    """실제 소비 상위 지역 · 관심과 소비 순위가 가장 다른 곳 (공항이 있는 용담2동 제외)"""
    rs = [x for x in regions if not x["is_airport"]]
    f = [(f"실제 소비 · {s} 관광객 카드 매출 상위 지역(공항 용담2동 제외, 계절 평균): "
          + ", ".join(f"{x['region_name']} {x['sales_eok']:,.0f}억 원(주 업종 {x['main_industry']} {x['main_industry_pct']}%)" for x in rs[:3]), "card")]
    rk = [x for x in rs if x["search_rank"]]
    hid, low = max(rk, key=lambda x: x["gap"], default=None), min(rk, key=lambda x: x["gap"], default=None)
    if hid and low and hid["gap"] > 0 > low["gap"]:
        f.append((f"관심 vs 소비: {hid['region_name']}은 검색 {hid['search_rank']}위·카드 {hid['rank']}위(관심보다 돈을 더 씀), "
                  f"{low['region_name']}은 검색 {low['search_rank']}위·카드 {low['rank']}위(관심보다 돈을 덜 씀)", "gap"))
    return f


def where_all_facts(sr: Search) -> tuple[Facts, dict]:
    """4계절 한눈에: 계절마다 검색 Top · 뜨는 곳"""
    W = where_svc.where_data(sr, SEASONS)
    f: Facts = []
    for s in SEASONS:
        f.append((f"{s} 검색 Top 5: " + ", ".join(f"{x['name']}({x['kind']})" for x in W["top"][s][:5]), "top"))
        if hot := where_svc.hot_spots(W, s)[:3]:
            f.append((f"{s}에만 뜨는 곳(1년 평균 대비 검색 비중 배수): " + ", ".join(f"{x['name']} ×{x['lift']}" for x in hot), "lift"))
    return f, {s: {"top": W["top"][s][:5], "lift": where_svc.hot_spots(W, s)[:3]} for s in SEASONS}


# ── 답 만들기 ──
def period_line(p: Period) -> str:
    """근거 맨 앞에 붙이는 기간 안내 ('그래서' 해석 season_part_service.py 도 같이 씀)"""
    return (f"분석 기간: {p[0]} ~ {p[1]}, 월별 자료만, 계절은 3개월 단위(겨울 = 12월이 속한 해, 2024 겨울 = 2024.12~2025.02), "
            f"기간 밖 달은 계산·비교에 넣지 않음, 코로나 = 2020-01~2023-12")


def insight(tab: str, season: str, question: str | None, p: Period, pairs: Facts, data: dict, preview: bool, before_ai: Callable[[], None],
            topic: str | None = None, again: bool = False) -> dict:
    """근거 → 프롬프트 → AI 답. before_ai = AI를 부르기 직전에 할 일 (라우터가 DB 세션 닫기를 넘김). topic = 주제 탭 (질문이 있으면 라우터가 비움).
    again = '다시 받기': 기억한 답 대신 새로 물음"""
    q = (question or "").strip()
    gap = tab == "where" and topic != "wkind" and where_svc.has_gap(p)   # wkind 는 코로나 뒤(2024~) 달만 씀
    facts = [period_line(p) + (f". {where_svc.GAP_NOTE}" if gap else "")] + [t for t, _ in pairs]
    task = (f"담당자 질문: \"{q}\" — 아래 숫자로만 이 질문에 답하고, 관광 기관이 할 일 2개를 제안해."
            + (WHY_TASK if tab == "when" and "왜" in q else "") if q
            else (TOPIC_TASK[topic] if topic else SEASON_ROLE_TASK[tab]).format(s=season if season != "전체" else "4계절"))
    prompt = insight_service.numbered_prompt(SEASON_ROLE, task, facts, SEASON_CAUTION + (WHERE_CAUTION if tab == "where" else ""), SEASON_OUTPUT_RULE)
    before_ai()
    params = {"tab": tab, "season": season, "question": q or None, "topic": topic, "start": p[0], "end": p[1]}
    out = insight_service.answer_with_evidence(f"season-{tab}", params, data, prompt, facts, preview, again=again)
    charts = EV_WHEN if tab == "when" else EV_WHERE
    out["evidence"] = [{"n": n, "text": t, "chart": charts[k][0], "label": charts[k][1], "opt": None, "bars": None} for n, (t, k) in enumerate(pairs, 1)]
    out["period"] = {"start": p[0], "end": p[1], "label": f"{p[0].replace('-', '.')}~{p[1].replace('-', '.')}", "compare": data.get("compare")}
    return out
