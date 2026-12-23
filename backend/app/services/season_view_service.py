"""언제 왐서 · 어디 감나 AI 창에서 AI 없이 바로 보여 줄 것 (2026-12-23 최글라라). DB를 모릅니다.

AI 창을 열면 '데이터로 바로 본 핵심'(headlines, 주제마다 한 줄)이 먼저 나오고, 주제 탭을 누르면 막대 묶음(topics)이 나옵니다.
- 뭐에 쓰젠 · 누게 오맨의 AI 창(김경철)과 같은 틀. AI는 'AI 해설 받기'를 누르거나 질문할 때만 부릅니다.
- 숫자는 모두 여기서 계산하고 화면은 그리기만 합니다. 고른 기간 안의 자료만 씁니다.
- 막대 묶음 = { title, chart('그래프 보기'로 갈 칸), note, signed(0 기준 좌우 막대), rows[{ name, v(막대 길이), text(보이는 값), dim(코로나), on(고른 계절) }] }
"""
from app.services import season_when_service as when_svc, season_where_service as where_svc
from app.services.season_calc import SEASONS, season_of
from app.services.season_period import covid_season, pct

TOPICS = {"when": ("change", "offpeak", "weather"), "where": ("region", "spot", "flow", "wkind")}


def _man(v: float) -> str:
    """입도객 표시: 1,024,987 → '102만', 829,000 → '82.9만' (화면과 같은 자릿수)"""
    return f"{v / 1e4:.0f}만" if v >= 1e6 else f"{v / 1e4:.1f}만"


def _row(name: str, v: float, text: str, **extra) -> dict:
    return {"name": name, "v": round(v, 4), "text": text, **extra}


def _block(title: str, rows: list[dict], chart: str, note: str = "", signed: bool = False) -> dict:
    return {"title": title, "rows": rows, "chart": chart, "note": note, "signed": signed}


def _pack(heads: dict[str, str], topics: dict[str, list[dict]]) -> dict:
    return {"headlines": [{"kind": k, "text": t} for k, t in heads.items() if t],
            "topics": {k: [b for b in bs if b["rows"]] for k, bs in topics.items()}}


# ── 언제 왐서 ──
def when_view(s: str, rec: list[dict], agg: dict, rows: list[dict], conds: list[dict], factors: list[dict]) -> dict:
    """rec = 비교할 해(오래된 해부터) · agg = 계절별 합계 · conds = 날씨가 나쁜 달 · factors = 날씨별 상관"""
    avg = {r["season_year"]: agg[(r["season_year"], s)]["v"] / agg[(r["season_year"], s)]["n"] for r in rec}
    heads, topics = {}, {}
    heads["change"] = _change_head(s, rec, avg)
    topics["change"] = [
        _block(f"해마다 {s} 월평균 입도객", [_row(f"{y}", v, _man(v) + " 명", dim=covid_season(y, s)) for y, v in avg.items()], "kpi",
               "옅은 막대 = 코로나 기간(2020~2023년)" if any(covid_season(y, s) for y in avg) else ""),
        _block(f"해마다 {s} 외국인 비중", [_row(f"{r['season_year']}", r["foreign_pct"], f"{r['foreign_pct']}%", dim=r["is_covid"]) for r in rec], "kpi"),
    ]
    heads["offpeak"], topics["offpeak"] = _offpeak(s, agg, rows)
    heads["weather"], topics["weather"] = _weather(s, conds, factors)
    return _pack(heads, topics)


def _change_head(s: str, rec: list[dict], avg: dict[int, float]) -> str:
    a, b = rec[0], rec[-1]
    if a is b:
        return f"{b['season_year']} {s} 월평균 {_man(avg[b['season_year']])} 명 · 외국인 비중 {b['foreign_pct']}% (기간 안에 {s}이 한 번뿐이라 비교는 없어요)"
    x, y = avg[a["season_year"]], avg[b["season_year"]]
    part = [str(r["season_year"]) for r in (a, b) if r["is_partial"]]
    covid = [str(r["season_year"]) for r in (a, b) if r["is_covid"]]
    return (f"{a['season_year']}→{b['season_year']} {s} 월평균 입도객 {_man(x)} → {_man(y)} 명 ({pct(round(y), round(x)):+.1f}%) · 외국인 비중 {a['foreign_pct']}% → {b['foreign_pct']}%"
            + (f" · {'·'.join(covid)}년은 코로나 기간" if covid else "")
            + (f" · {'·'.join(part)}년은 석 달이 다 없어 있는 달만 평균" if part else ""))


def _offpeak(s: str, agg: dict, rows: list[dict]) -> tuple[str, list[dict]]:
    """4계절 중 몇 번째로 붐비나 · 그 계절에서 가장 한산한 달"""
    by: dict[str, list[float]] = {x: [0, 0] for x in SEASONS}
    ms: dict[int, list[int]] = {}
    for (_, x), o in agg.items():
        by[x][0] += o["v"]; by[x][1] += o["n"]
    for r in rows:
        m = int(r["year_month"][5:])
        if season_of(m) == s:
            ms.setdefault(m, []).append(when_svc.visitors_of(r))
    four = {x: v / n for x, (v, n) in by.items() if n}
    months = {m: sum(v) / len(v) for m, v in ms.items()}
    order = sorted(four, key=lambda x: -four[x])
    head = []
    if len(order) > 1:
        top = order[0]
        among = "4계절 중" if len(order) == 4 else f"기간 안 계절 {len(order)}개 중"
        i = order.index(s)
        rank = "가장 붐벼요" if i == 0 else "가장 한산해요" if i == len(order) - 1 else f"{i + 1}번째로 붐벼요"
        head.append(f"{s}은 {among} {rank} (월평균 {_man(four[s])} 명" + (f", 1위 {top} {_man(four[top])} 명)" if top != s else ")"))
    if len(months) > 1:
        low = min(months, key=lambda m: months[m])
        head.append(f"{s}에서 가장 한산한 달은 {low}월 (월평균 {_man(months[low])} 명)")
    return " · ".join(head), [
        _block("계절마다 월평균 입도객", [_row(x, four[x], _man(four[x]) + " 명", on=x == s) for x in SEASONS if x in four] if len(four) > 1 else [], "kpi"),
        _block(f"{s} 달마다 월평균 입도객", [_row(f"{m}월", v, _man(v) + " 명") for m, v in months.items()], "달과 해마다"),
    ]


def _weather(s: str, conds: list[dict], factors: list[dict]) -> tuple[str, list[dict]]:
    """가장 함께 움직인 날씨. 우연 수준(chance)을 못 넘으면 '뚜렷한 날씨가 없다'고 말함 ('그래서' 해석과 같은 기준)"""
    wc = sorted(({"label": x["label"], **x["by_season"][s]} for x in factors if s in x["by_season"] and x["by_season"][s]["raw"] is not None), key=lambda x: -abs(x["raw"]))
    bad = _block(f"날씨가 나빴던 {s} 달 입도객", [_row(c["label"].split(" (")[0], c["vs_expected_pct"], f"{c['vs_expected_pct']:+.1f}% ({c['months']}달)") for c in conds],
                 "어떤 날씨와 관계있나", "같은 달 다른 해 평균과 비교 (코로나 기간 달 제외)", signed=True)
    if not wc:
        return f"고른 기간에 {s} 달이 적어 날씨와의 관계를 말하기 어려워요 (기간을 넓히면 볼 수 있어요)", [bad]
    w = wc[0]
    if abs(w["raw"]) < w["chance"]:
        head = f"{s} 입도객과 뚜렷하게 함께 움직인 날씨는 없어요 · 가장 큰 것이 {w['label']}(r {w['raw']:+.2f}, {w['n']}달)인데 우연일 수 있는 크기예요"
    else:
        head = f"{s} 입도객과 가장 함께 움직인 날씨는 {w['label']}(r {w['raw']:+.2f}, {w['n']}달) · 값이 클수록 입도객이 {'많은' if w['raw'] > 0 else '적은'} 편이에요"
        same = w["same_month"]
        if same is None or same * w["raw"] <= 0 or abs(same) < w["chance"]:
            head += " (같은 달끼리 비교하면 뚜렷하지 않아 계절 영향일 수 있어요)"
    return head, [_block("입도객과 함께 움직인 정도 (상관 r)", [_row(x["label"], x["raw"], f"{x['raw']:+.2f}") for x in wc[:5]], "어떤 날씨와 관계있나",
                         f"{w['n']}달로 계산 · {w['chance']}보다 작으면 우연일 수 있음 · 원인이라는 뜻은 아님", signed=True), bad]


# ── 어디 감나 ──
def where_view(s: str, W: dict, change: dict | None, center: dict, card: dict, wkind: dict | None) -> dict:
    """W = 검색 자료 · change = 읍면동 관심 변화(비교할 해가 없으면 None) · center = 동선 중심 · card = 카드 매출 지역 · wkind = 날씨별 유형(없으면 None)"""
    heads, topics = {}, {}
    heads["region"], topics["region"] = _region(s, change)
    heads["spot"], topics["spot"] = _spot(s, W)
    heads["flow"], topics["flow"] = _flow(s, center, card)
    heads["wkind"] = wkind["summary"].replace("봐야 함", "봐야 해요") if wkind else ""
    topics["wkind"] = [_block(f"{wkind['label']}이 {wkind['step']}{wkind['unit']} 오를 때 유형별 검색 비중 변화",
                              [_row(k["kind"], k["per_step_pp"], f"{k['per_step_pp']:+.1f}%p") for k in wkind["kinds"]], "날씨에 따라 찾는 유형",
                              "코로나 뒤 달의 1~12월 평균으로 계산 · 휴가철 같은 계절 영향이 섞여 있음", signed=True)] if wkind else []
    return _pack(heads, topics)


def _region(s: str, rc: dict | None) -> tuple[str, list[dict]]:
    if not rc:
        return "", []
    a, b = rc["span"][s]
    up, down, top3 = rc["rising"], rc["falling"], rc["top3_share_pct"]
    moved = [f"가장 {w} 동네 {xs[0]['region_name']} {xs[0]['change_pp']:+.1f}%p" for w, xs in (("늘어난", up), ("줄어든", down)) if xs]
    gap = where_svc.gap_compare(s, [a, b])   # 2023 봄·여름 검색 자료는 11곳이 비어 있음 → 화면 카드처럼 '참고만'
    care = " · 2023년 4~8월 검색 자료에 협재 등 11곳이 빠져 있어 참고만 하세요" if gap else ""
    return (f"{a}→{b} {s} 검색 비중: " + " · ".join([*moved, f"상위 3개 동네 몫 {top3['base']}% → {top3['recent']}%"]) + care, [
        _block(f"{a}→{b} 관심이 달라진 동네", [_row(x["region_name"], x["change_pp"], f"{x['change_pp']:+.1f}%p") for x in [*up, *down[::-1]]], "돈도 쓸까", "제주 전체 검색 중 그 동네 관광지의 비중" + care, signed=True),
        _block("상위 3개 동네에 몰린 정도", [_row(f"{a}", top3["base"], f"{top3['base']}%"), _row(f"{b}", top3["recent"], f"{top3['recent']}%")], "돈도 쓸까"),
    ])


def _spot(s: str, W: dict) -> tuple[str, list[dict]]:
    lift, top = where_svc.hot_spots(W, s)[:5], W["top"][s][:5]
    head = [f"{s}에 유독 많이 찾는 곳 {lift[0]['name']} (검색 비중이 1년 평균의 {lift[0]['lift']:.1f}배)"] if lift else []
    head += [f"{s} 검색 1위 {top[0]['name']}"] if top else []
    return " · ".join(head), [
        _block(f"{s}에만 뜨는 곳", [_row(x["name"], x["lift"], f"{x['lift']:.1f}배") for x in lift], "에만 뜨는 곳", "검색 비중이 1년 평균의 몇 배인지"),
        _block(f"{s} 검색 Top 5", [_row(x["name"], x["n"], f"{x['n'] / 1e4:.1f}만 회") for x in top], "검색 Top", "고른 기간 합계 · 관심도이며 방문객 수가 아님"),
    ]


def _flow(s: str, center: dict, card: dict) -> tuple[str, list[dict]]:
    """실제 동선(내비) · 소비(카드) · 관심과 소비 순위가 가장 다른 곳. 공항이 있는 용담2동은 뺌"""
    cs, rs = center["top"][:5], [x for x in card["regions"] if not x["is_airport"]]
    gap = max((x for x in rs if x["search_rank"]), key=lambda x: x["gap"], default=None)
    head = [f"내비 동선의 중심 1위 {cs[0]['name']}"] if cs else []
    head += [f"관광객 카드 매출 1위 {rs[0]['region_name']} {rs[0]['sales_eok']:,.0f}억 원"] if rs else []
    head += [f"{gap['region_name']}은 검색 {gap['search_rank']}위인데 매출은 {gap['rank']}위"] if gap and gap["gap"] > 0 else []
    return " · ".join(head), [
        _block(f"{s} 내비 동선의 중심 Top 5", [_row(x["name"], x["score"], f"{x['rank']}위") for x in cs], "동선 중심 Top", "막대 = 다른 관광지와 이어지는 정도 · 방문객 수가 아님"),
        _block(f"{s} 관광객 카드 매출 상위 동네", [_row(x["region_name"], x["sales_eok"], f"{x['sales_eok']:,.0f}억 원") for x in rs[:5]], "돈도 쓸까", "BC카드 내국인 관광객 · 계절 평균 · 공항이 있는 용담2동 제외"),
    ]
