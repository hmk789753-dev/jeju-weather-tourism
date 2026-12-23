"""뭐에 쓰젠(계절 소비) 서비스 (2026-12-22 김경철, routers/season.py 에서 옮김). DB를 모릅니다 — 리포지토리가 읽어 온 행으로 계산만."""
from collections import defaultdict

from app.schemas.season import (
    AgeSpendItem, AgeSpendResponse, ConsumerItem, ConsumerResponse, CountryShareItem, CountryShareResponse, CountrySpendItem, CountrySpendResponse, DecomposeItem, DecomposeResponse,
    FlowItem, FlowPoint, FlowResponse, FlowWord,
    IndustryAgeItem, IndustryAgeRegion, IndustryAgeResponse, IndustrySeasonItem, IndustrySeasonResponse, PerVisitorPoint, PerVisitorResponse, PerVisitorSeason, SeasonValues,
)
from app.services.season_calc import SEASONS, add_yoy, clip, group_by_season_year, in_months, r1, season_of, seasonal_index, sv

TOTAL = "관광총소비"
MIN_DAILY_KRW = 10_000_000  # 1일 평균 1천만 원 미만 업종은 지수가 크게 흔들림 → reliable=false
STANDOUT_GAP = 5.0  # 평소(네 계절 평균)와 5% 넘게 차이 나는 업종만 "많다·적다"고 말함
PRICE_NOTE = "제주 외식 메뉴 8개 평균 가격 기준 (전체 물가 근사치)"


# 늘고 있나 줄고 있나: 화면 이름 → (관광수요 지수 세부지표, '그대로'로 볼 해마다 변화 폭).
#   연령별 소비 지수는 실제 금액(내국인 소비 × 연령 비중)과 곧은 비례(상관 0.95~1.0)이고 금액 2%가 지수 약 0.07~0.08 → 0.1점 (첫 타일의 '2% 안쪽은 그대로'와 같은 뜻)
#   외지인 소비 비중 지수는 달라진 폭이 커서(최근 3년 해마다 1점 안팎) 지수의 2%인 1.4점
TOURIST_SHARE = "외지인 소비 비중"
FLOW_INDICATORS = {**{f"{a} 소비": (f"{a} 소비액", 0.1) for a in ("20대", "30대", "40대", "50대", "60대", "70대")},
                   TOURIST_SHARE: ("전체 대비 외지인소비액 비중", 1.4)}
FLOW_BASIS = "한국관광 데이터랩 관광수요 지수 세부지표 (제주 전체, 금액·%가 아닌 지수, 물가가 오른 몫 포함). 석 달이 다 찬 계절끼리 비교"


def flow_word(vals: list[float], step: float) -> tuple[str, int] | None:
    """해마다 값의 흐름을 한 마디로 (화면 첫 타일 trendWord 와 같은 규칙). step 보다 작은 변화는 '그대로'로 봄. 값이 하나뿐이면 None."""
    if len(vals) < 2:
        return None
    dirs = [1 if b > a else -1 for a, b in zip(vals, vals[1:]) if abs(b - a) >= step]
    runs = [d for i, d in enumerate(dirs) if not i or d != dirs[i - 1]]
    if not runs:
        return "거의 그대로예요", 0
    if len(vals) == 2:
        return ("늘었어요", 1) if runs[0] > 0 else ("줄었어요", -1)
    if len(runs) == 1:
        return ("늘고 있어요", 1) if runs[0] > 0 else ("줄고 있어요", -1)
    if len(runs) == 2:
        return ("줄다가 다시 늘고 있어요", 1) if runs[1] > 0 else ("늘다가 줄고 있어요", -1)
    # 방향이 두 번 넘게 바뀌면 전체 기울기로 큰 방향만 (첫 타일: 2% 와 5% → step 의 2.5배)
    mid, avg = (len(vals) - 1) / 2, sum(vals) / len(vals)
    slope = sum((i - mid) * (v - avg) for i, v in enumerate(vals)) / sum((i - mid) ** 2 for i in range(len(vals)))
    if slope > 2.5 * step:
        return "오르내리며 늘고 있어요", 1
    return ("오르내리며 줄고 있어요", -1) if slope < -2.5 * step else ("오르내리고 있어요", 0)


def flows(start: str, end: str, rows: list[dict]) -> FlowResponse:
    """rows: 월별 {k 세부지표, year_month, year, month, days_in_month, v} → 계절마다 평균 지수와 고른 기간 동안의 흐름."""
    items = []
    for name, (key, step) in FLOW_INDICATORS.items():
        mine = [r for r in rows if r["k"] == key]
        if not mine:
            continue
        pts = [(p, p["v"] / p["months"]) for p in group_by_season_year(mine, ["v"])]
        avg, words = {}, {}
        for s in SEASONS:
            xs = [r["v"] for r in mine if season_of(r["month"]) == s]
            avg[s] = sum(xs) / len(xs) if xs else None
            full = [(p["season_year"], v) for p, v in pts if p["season"] == s and p["is_complete"]]
            w = flow_word([v for _, v in full], step)
            words[s] = FlowWord(text=w[0], direction=w[1], base_year=full[0][0], target_year=full[-1][0]) if w else None
        items.append(FlowItem(
            name=name, avg=sv(avg), flow=words,
            trend=[FlowPoint(**{f: p[f] for f in ("season_year", "season", "start_month", "end_month", "months", "is_complete")}, value=round(v, 2)) for p, v in pts],
        ))
    return FlowResponse(start=start, end=end, basis=FLOW_BASIS, items=items)


def industry_item(large: str, mid: str | None, st: dict) -> IndustrySeasonItem:
    base = st["base"] or 0
    return IndustrySeasonItem(
        industry_large=large, industry_mid=mid,
        index=sv(st["index"]), daily_avg_krw=sv(st["daily"]), avg_daily_krw=round(base),
        spread=r1(st["spread"]), peak_season=st["peak"], low_season=st["low"],
        reliable=base >= MIN_DAILY_KRW,
    )


def season_standouts(items: list[IndustrySeasonItem], season: str, top: int = 3) -> tuple[list[tuple[str, float]], list[tuple[str, float]]]:
    """이 계절에 평소(그 업종의 네 계절 하루 평균)보다 많이 쓰는 업종·적게 쓰는 업종 (이름, 증감 %). 차이 큰 순으로 top개씩.

    뺌: 금액이 작아 흔들리는 업종(reliable=false), 네 계절이 다 없는 업종(spread=None, '평소'를 말할 수 없음),
    항공운송(해마다 잡히는 금액이 크게 달라 계절 차이로 볼 수 없음, 2026-12-23).
    """
    gaps = [(i.industry_mid or i.industry_large, r1(getattr(i.index, season) - 100)) for i in items
            if i.reliable and i.spread is not None and i.industry_mid != "항공운송"]
    more = sorted((g for g in gaps if g[1] >= STANDOUT_GAP), key=lambda g: -g[1])[:top]
    less = sorted((g for g in gaps if g[1] <= -STANDOUT_GAP), key=lambda g: g[1])[:top]
    return more, less


def industry_season(
    visitor_type: str, by: str, industry_large: str | None, start: str, end: str, rows: list[dict], months: dict[str, int],
) -> IndustrySeasonResponse:
    """rows: 데이터랩 업종별 월 소비 {l, mid, year_month, month, days_in_month, v} ('전체' 총합 행 포함)."""
    total_rows = [dict(r, k=TOTAL) for r in rows if r["l"] == "전체"]
    body = [r for r in rows if r["l"] != "전체" and (not industry_large or r["l"] == industry_large)]
    if by == "large":
        agg: dict[tuple, dict] = {}
        for r in body:
            a = agg.setdefault((r["l"], r["year_month"]), dict(r, k=r["l"], v=0.0))
            a["v"] += r["v"]
        stats = seasonal_index(list(agg.values()))
        items = [industry_item(k, None, st) for k, st in stats.items()]
    else:
        names = {r["mid"]: r["l"] for r in body}
        stats = seasonal_index([dict(r, k=r["mid"]) for r in body])
        items = [industry_item(names[k], k, st) for k, st in stats.items()]
    items.sort(key=lambda i: (not i.reliable, -(i.spread or 0)))
    return IndustrySeasonResponse(
        visitor_type=visitor_type, by=by, start=start, end=end, months_per_season=months,
        total=industry_item("전체", TOTAL, seasonal_index(total_rows)[TOTAL]),
        items=items,
    )


def consumer(industry_name: str | None, start: str, end: str, rows: list[dict], months: dict[str, int]) -> ConsumerResponse:
    """rows: BC카드 소비주체별 월 소비 {k, month, days_in_month, v}."""
    items = [
        ConsumerItem(consumer_type=k, index=sv(st["index"]), daily_avg_krw=sv(st["daily"]),
                     spread=r1(st["spread"]), peak_season=st["peak"], low_season=st["low"])
        for k, st in seasonal_index(rows).items()
    ]
    items.sort(key=lambda i: -(i.spread or 0))
    return ConsumerResponse(industry_name=industry_name, start=start, end=end, months_per_season=months, items=items)


def country(start: str, end: str, rows: list[dict], months: dict[str, int], days: dict[str, int]) -> CountrySpendResponse:
    """rows: 국가·업종·계절별 합계 {c, ind, season, v 금액, n 건수} / days: 자료 있는 달만의 계절별 날수."""
    inds = sorted({r["ind"] for r in rows})
    agg: dict[str, dict] = defaultdict(lambda: {"v": defaultdict(float), "n": defaultdict(float), "i": defaultdict(lambda: defaultdict(float))})
    tot: dict[str, float] = defaultdict(float)
    for r in rows:
        a = agg[r["c"]]
        a["v"][r["season"]] += r["v"]; a["n"][r["season"]] += r["n"]; a["i"][r["season"]][r["ind"]] += r["v"]  # noqa: E702
        tot[r["season"]] += r["v"]
    items = []
    for c, a in agg.items():
        v = a["v"]
        items.append(CountrySpendItem(
            country=c,
            spending_krw=SeasonValues(**{s: round(v[s]) if s in v else None for s in SEASONS}),
            daily_avg_krw=SeasonValues(**{s: round(v[s] / days[s]) if s in v and days.get(s) else None for s in SEASONS}),
            share_pct=sv({s: 100 * v[s] / tot[s] if s in v and tot[s] else None for s in SEASONS}),
            per_use_krw=SeasonValues(**{s: round(v[s] / a["n"][s]) if a["n"].get(s) else None for s in SEASONS}),
            industry_share_pct={i: sv({s: 100 * a["i"][s][i] / v[s] if v.get(s) else None for s in SEASONS}) for i in inds},
        ))
    items.sort(key=lambda i: -sum(getattr(i.spending_krw, s) or 0 for s in SEASONS))
    return CountrySpendResponse(start=start, end=end, industries=inds, months_per_season=months, items=items)


def country_share(start: str, end: str, rows: list[dict]) -> CountryShareResponse:
    """rows: 월별 {year_month, season, c 나라, p %, w 그 달 외국인 소비} → 계절마다 소비 금액으로 가중 평균한 나라별 비중.
    그 달에 행이 없는 나라는 0%로 보고, 계절 내내 없으면 None. 기간 전체에서 큰 순서, '기타'는 '그 외 나라'로 맨 뒤."""
    weight = {(r["season"], r["year_month"]): r["w"] for r in rows}
    tot = {s: sum(w for (q, _), w in weight.items() if q == s) for s in SEASONS}
    amt: dict[str, dict[str, float]] = defaultdict(dict)
    for r in rows:
        a = amt[r["c"]]
        a[r["season"]] = a.get(r["season"], 0.0) + r["p"] * r["w"]
    return CountryShareResponse(
        start=start, end=end, months_per_season={s: sum(q == s for q, _ in weight) for s in SEASONS},
        items=[
            CountryShareItem(country="그 외 나라" if c == "기타" else c, share_pct=sv({s: a[s] / tot[s] if s in a else None for s in SEASONS}))
            for c, a in sorted(amt.items(), key=lambda x: (x[0] == "기타", -sum(x[1].values()), x[0]))
        ],
    )


def country_season_gaps(d: CountryShareResponse, season: str, gap: float = 3.0, top: int = 2) -> list[dict]:
    """이 계절 비중이 자료 있는 계절 평균과 gap %p 이상 다른 나라 {country, share, avg, diff, seasons 계절 수}: 커진 나라 → 작아진 나라, 차이 큰 순으로 top개씩.
    자료 있는 계절이 하나뿐이면 비교할 수 없어 빈 목록."""
    seasons = [s for s in SEASONS if d.months_per_season.get(s)]
    if len(seasons) < 2 or season not in seasons:
        return []
    out = []
    for i in d.items:
        if i.country == "그 외 나라":
            continue
        v = getattr(i.share_pct, season) or 0.0
        avg = sum(getattr(i.share_pct, s) or 0.0 for s in seasons) / len(seasons)
        if abs(v - avg) >= gap:
            out.append({"country": i.country, "share": v, "avg": r1(avg), "diff": r1(v - avg), "seasons": len(seasons)})
    up = sorted((x for x in out if x["diff"] > 0), key=lambda x: -x["diff"])[:top]
    return up + sorted((x for x in out if x["diff"] < 0), key=lambda x: x["diff"])[:top]


def country_standouts(d: CountrySpendResponse, season: str) -> list[dict]:
    """나라마다 외국인 평균보다 가장 두드러지게 많이 쓰는 업종 {country, industry, times 배}. 화면 나라 창과 같은 기준: 3%p 이상이면서 1.15배 이상."""
    xs = [(i, getattr(i.spending_krw, season)) for i in d.items]
    xs = [(i, v) for i, v in xs if v]
    tot = sum(v for _, v in xs)
    if not tot:
        return []
    part = lambda i, k: getattr(i.industry_share_pct[k], season) or 0  # noqa: E731
    avg = {k: sum(part(i, k) * v for i, v in xs) / tot for k in d.industries}
    out = []
    for i, _ in xs:
        c = [(part(i, k) / avg[k], k) for k in d.industries if avg[k] and part(i, k) - avg[k] >= 3 and part(i, k) / avg[k] >= 1.15]
        if c and i.country != "그 외 나라":
            m, k = max(c)
            out.append({"country": i.country, "industry": k, "times": round(m, 1)})
    return out


def per_visitor(start: str, end: str, rows: list[dict]) -> PerVisitorResponse:
    """rows: 월별 {year_month, year, month, days_in_month, dv, fv 입도객, ds, fs 소비} → 계절별(기간 합산)·계절연도별 1인당 소비."""
    pooled = {s: [0.0, 0.0, 0.0, 0.0] for s in SEASONS}
    for r in rows:
        p = pooled[season_of(r["month"])]
        p[0] += r["ds"] or 0; p[1] += r["dv"] or 0; p[2] += r["fs"] or 0; p[3] += r["fv"] or 0  # noqa: E702
    seasons = [
        PerVisitorSeason(season=s, domestic_krw=round(p[0] / p[1]) if p[1] else 0,
                         foreign_krw=round(p[2] / p[3]) if p[3] else 0)
        for s, p in pooled.items()
    ]
    trend = [
        PerVisitorPoint(
            **{k: p[k] for k in ("season_year", "season", "start_month", "end_month", "months", "is_complete")},
            domestic_krw=round(p["ds"] / p["dv"]) if p["dv"] else None,
            foreign_krw=round(p["fs"] / p["fv"]) if p["fv"] else None,
        )
        for p in group_by_season_year(rows, ["ds", "dv", "fs", "fv"])
    ]
    return PerVisitorResponse(start=start, end=end, seasons=seasons, trend=trend)


def trend(rows: list[dict], start: str | None, end: str | None) -> list[dict]:
    """rows: 한 업종의 월 소비 {year_month, year, month, days_in_month, v} → 계절연도별 합계·1일 평균·계절 비중·전년 대비.
    모든 값은 고른 기간 안 달로만 계산 (in_months)."""
    pts = group_by_season_year(in_months(rows, start, end), ["v"])
    by_year: dict[int, list[dict]] = defaultdict(list)
    for p in pts:
        p["spending_krw"] = round(p["v"])
        p["daily_avg_krw"] = round(p["v"] / p["days"])
        by_year[p["season_year"]].append(p)
    for ps in by_year.values():
        full = len(ps) == 4 and all(p["is_complete"] for p in ps)
        tot = sum(p["v"] for p in ps)
        for p in ps:
            p["share_pct"] = r1(100 * p["v"] / tot) if full and tot else None
    add_yoy(pts, "daily_avg_krw", "yoy_pct")
    return clip(pts, start, end)


def pct(a: float, b: float) -> float:
    return round(100 * (b / a - 1), 1)


def season_year_totals(rows: list[dict]) -> dict[tuple[int, str], dict]:
    """rows: 월별 입도객·소비·외식 물가 {…, dv, fv, ds, fs, price, price_n} → (계절연도, 계절)별 합계."""
    rows = [dict(r, price_months=1 if r["price_n"] else 0, price=r["price"] or 0.0) for r in rows]
    return {(p["season_year"], p["season"]): p for p in group_by_season_year(rows, ["dv", "fv", "ds", "fs", "price", "price_months"])}


def decompose(base_year: int, target_year: int, rows: list[dict]) -> DecomposeResponse:
    """같은 계절끼리 소비 변화 = 입도객 변화 × 1인당 변화 (÷ 외식 물가). 네 계절이 다 찬 계절만 — 없으면 items 가 빔."""
    t = season_year_totals(rows)
    items = []
    for s in SEASONS:
        a, b = t.get((base_year, s)), t.get((target_year, s))
        if not a or not b or not a["is_complete"] or not b["is_complete"]:
            continue
        price_ok = a["price_months"] == 3 and b["price_months"] == 3
        price_chg = pct(a["price"], b["price"]) if price_ok else None
        for vt, v, sp in (("내국인", "dv", "ds"), ("외국인", "fv", "fs")):
            pa, pb = a[sp] / a[v], b[sp] / b[v]
            items.append(DecomposeItem(
                season=s, visitor_type=vt,
                base_range=f"{a['start_month']}~{a['end_month']}", target_range=f"{b['start_month']}~{b['end_month']}",
                spending_change_pct=pct(a[sp], b[sp]), visitors_change_pct=pct(a[v], b[v]),
                per_capita_change_pct=pct(pa, pb), price_change_pct=price_chg,
                real_per_capita_change_pct=pct(pa, pb / (b["price"] / a["price"])) if price_ok else None,
                real_spending_change_pct=pct(a[sp], b[sp] / (b["price"] / a["price"])) if price_ok else None,
                base_per_capita_krw=round(pa), target_per_capita_krw=round(pb),
            ))
    return DecomposeResponse(base_year=base_year, target_year=target_year, price_note=PRICE_NOTE, items=items)


# 연령 구간: 원본 10대~80대 8칸 → 화면 5칸 (10대·80대는 1% 미만이라 이웃 칸에 합침)
AGE_BANDS = {"10대": "20대 이하", "20대": "20대 이하", "30대": "30대", "40대": "40대", "50대": "50대",
             "60대": "60대 이상", "70대": "60대 이상", "80대": "60대 이상"}
AGE_ORDER = ["20대 이하", "30대", "40대", "50대", "60대 이상"]
AGE_BASIS = ("한국관광 데이터랩 읍면동 관광소비 연령 구성비 · 내국인 카드 결제(외지인 + 현지인 약 5%) · "
             "읍면동 비율을 그 달 내국인 관광객 카드 매출로 가중해 합침 · 금액이 아닌 비율")


# 업종마다 누가 쓰나 (2026-12-23): 두 시 모두 자료가 있고 달마다 크게 흔들리지 않는 업종만.
# 뺀 예: 여행업·콘도·캠핑장/펜션·수상운송(한 달에 수십 %p 흔들림), 렌터카(서귀포시 자료 없음)
AGE_INDUSTRIES = ["제과음료업", "일반외식업", "관광유원시설", "문화서비스", "면세점", "대형쇼핑몰", "호텔", "골프장"]
INDUSTRY_AGE_BASIS = "한국관광 데이터랩 업종별 연령 구성비의 월 평균 · 내국인·외국인 구분 없음 · 금액이 아닌 비율"


def industry_age(start: str, end: str, rows: list[dict]) -> IndustryAgeResponse:
    """rows: {sigungu, industry, age_group, share, months} → 시마다 업종별 연령대 5칸 몫(합 100)과 관광소비 전체 대비 %p."""
    raw: dict[tuple[str, str], dict[str, float]] = {}
    for r in rows:
        band = raw.setdefault((r["sigungu"], r["industry"]), dict.fromkeys(AGE_ORDER, 0.0))
        band[AGE_BANDS[r["age_group"]]] += r["share"]
    share = {k: {a: 100 * v / sum(b.values()) for a, v in b.items()} for k, b in raw.items() if sum(b.values())}
    regions = []
    for c in ("제주시", "서귀포시"):
        total = share.get((c, TOTAL))
        if not total:
            continue
        regions.append(IndustryAgeRegion(
            sigungu_name=c, total_pct={a: r1(v) for a, v in total.items()},
            items=[IndustryAgeItem(industry_mid=i, share_pct={a: r1(v) for a, v in share[c, i].items()},
                                   diff_pp={a: r1(v - total[a]) for a, v in share[c, i].items()})
                   for i in AGE_INDUSTRIES if (c, i) in share],
        ))
    return IndustryAgeResponse(start=start, end=end, basis=INDUSTRY_AGE_BASIS, months=max((r["months"] for r in rows), default=0),
                               age_groups=AGE_ORDER, regions=regions)


def age_spending(start: str, end: str, rows: list[dict]) -> AgeSpendResponse:
    """rows: {season, age_group, sw, w, months} → 계절마다 연령대 5칸 비중(합 100)과 평균 대비 %p."""
    raw: dict[str, dict[str, float]] = {}
    months: dict[str, int] = {s: 0 for s in SEASONS}
    for r in rows:
        if not r["w"]:
            continue
        band = raw.setdefault(r["season"], {})
        band[AGE_BANDS[r["age_group"]]] = band.get(AGE_BANDS[r["age_group"]], 0.0) + r["sw"] / r["w"]
        months[r["season"]] = max(months[r["season"]], r["months"])
    share = {s: {a: 100 * v / sum(b.values()) for a, v in b.items()} for s, b in raw.items() if sum(b.values())}
    items = []
    for a in AGE_ORDER:
        vals = {s: share[s].get(a) for s in SEASONS if s in share}
        avg = sum(vals.values()) / len(vals) if vals else None
        items.append(AgeSpendItem(
            age_group=a, share_pct=sv(vals), avg_pct=r1(avg),
            diff_pp=sv({s: v - avg for s, v in vals.items()} if avg is not None else {}),
        ))
    return AgeSpendResponse(start=start, end=end, basis=AGE_BASIS, months_per_season=months, items=items)

