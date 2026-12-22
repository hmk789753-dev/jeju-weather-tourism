"""뭐에 쓰젠(계절 소비) 서비스 (2026-12-22 김경철, routers/season.py 에서 옮김). DB를 모릅니다 — 리포지토리가 읽어 온 행으로 계산만."""
from collections import defaultdict

from app.schemas.season import (
    AgeSpendItem, AgeSpendResponse, ConsumerItem, ConsumerResponse, CountrySpendItem, CountrySpendResponse, DecomposeItem, DecomposeResponse,
    IndustrySeasonItem, IndustrySeasonResponse, PerVisitorPoint, PerVisitorResponse, PerVisitorSeason, SeasonValues,
)
from app.services.season_calc import SEASONS, add_yoy, clip, group_by_season_year, in_months, r1, season_of, seasonal_index, sv

TOTAL = "관광총소비"
MIN_DAILY_KRW = 10_000_000  # 1일 평균 1천만 원 미만 업종은 지수가 크게 흔들림 → reliable=false
STANDOUT_GAP = 5.0  # 평소(네 계절 평균)와 5% 넘게 차이 나는 업종만 "많다·적다"고 말함
PRICE_NOTE = "제주 외식 메뉴 8개 평균 가격 기준 (전체 물가 근사치)"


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

    뺌: 금액이 작아 흔들리는 업종(reliable=false), 네 계절이 다 없는 업종(spread=None, '평소'를 말할 수 없음).
    """
    gaps = [(i.industry_mid or i.industry_large, r1(getattr(i.index, season) - 100)) for i in items if i.reliable and i.spread is not None]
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
             "읍면동 비율을 그 달 내국인 관광객 카드 매출로 가중해 제주 전체로 합침 · 금액이 아닌 비율")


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

