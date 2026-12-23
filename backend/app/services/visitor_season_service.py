"""누게 오맨(계절 방문객) 서비스 (2026-12-21 김경철). DB를 모릅니다 — 리포지토리가 읽어 온 행으로 계산만."""
from app.schemas.season import NationalItem, NationalPoint, NationalResponse, SegmentItem, SegmentsResponse
from app.services.season_calc import (
    SEASONS, add_shares, add_yoy, clip, group_by_season_year, in_months, r1, season_of, season_shares, seasonal_index, sv,
)

SEGMENT_DESC = {
    "country": "외국인 입도객, 11개국 + 기타 2",
    "purpose": "내국인 방문 목적 6종",
    "travel_type": "내국인 여행 형태 3종",
    "age": "입도객 연령대",
    "gender": "입도객 성별",
    "visitor_type": "내국인 / 외국인 입도객",
    "origin": "내국인 관광객 거주 권역 6개 (통신 기반 방문 건수라 사람 수가 아님 → 비중·지수로만)",
}


# 전국과 비교할 관광수요 지수 대분류. '관광 수요 강도'는 뺌: 숙박 자료가 2023-07~2024-03 에 끊겨(spending/CLEANING.md) 해마다 비교할 수 없음
DEMAND_CATEGORIES = ["관광 이동거리", "관광 다양성", "관광자원수요"]
DEMAND_BASIS = "한국관광 데이터랩 관광수요 지수 (여러 자료를 합친 점수, 사람 수·금액·km 아님), 전국평균은 데이터랩 제공값"


def national(start: str, end: str, rows: list[dict]) -> NationalResponse:
    """rows: 월별 {k, year_month, year, month, days_in_month, jeju, national} → 계절마다 달 평균과 전국 차이 + 계절연도별 차이."""
    months = {s: len({r["year_month"] for r in rows if season_of(r["month"]) == s}) for s in SEASONS}
    items = []
    for k in DEMAND_CATEGORIES:
        mine = [r for r in rows if r["k"] == k]
        if not mine:
            continue
        mean = {f: {s: _mean([r[f] for r in mine if season_of(r["month"]) == s]) for s in SEASONS} for f in ("jeju", "national")}
        trend = []
        for p in group_by_season_year(mine, ["jeju", "national"]):
            j, n = p["jeju"] / p["months"], p["national"] / p["months"]
            trend.append(NationalPoint(**{f: p[f] for f in ("season_year", "season", "start_month", "end_month", "months", "is_complete")},
                                       jeju=r1(j), national=r1(n), diff=r1(j - n)))
        items.append(NationalItem(
            name=k, jeju=sv(mean["jeju"]), national=sv(mean["national"]),
            diff=sv({s: mean["jeju"][s] - mean["national"][s] for s in SEASONS if mean["jeju"][s] is not None}), trend=trend,
        ))
    return NationalResponse(start=start, end=end, basis=DEMAND_BASIS, months_per_season=months, items=items)


def _mean(xs: list[float]) -> float | None:
    return sum(xs) / len(xs) if xs else None


def segments(dim: str, start: str, end: str, rows: list[dict], months: dict[str, int]) -> SegmentsResponse:
    """rows: 달마다 집단별 입도객 {k, v, month, days_in_month} / months: 계절마다 자료 있는 달 수."""
    stats = seasonal_index(rows)
    shares = season_shares(stats)
    items = [
        SegmentItem(
            name=k,
            index=sv(st["index"]),
            share_pct=sv(shares[k]),
            daily_avg=sv({s: (round(v) if v is not None else None) for s, v in st["daily"].items()}),
            spread=r1(st["spread"]),
            peak_season=st["peak"],
            low_season=st["low"],
        )
        for k, st in stats.items()
    ]
    items.sort(key=lambda i: -(i.spread or 0))
    return SegmentsResponse(
        dim=dim, description=SEGMENT_DESC[dim], start=start, end=end,
        months_per_season={s: months.get(s, 0) for s in SEASONS}, items=items,
    )


def trend(rows: list[dict], start: str | None, end: str | None) -> list[dict]:
    """rows: 월별 {year_month, year, month, days_in_month, d 내국인, f 외국인} 전체 → 계절연도별 1일 평균·외국인 비율·전년 대비·계절 몫.
    고른 기간 안 달로만 계산 (전년 대비도 기간 안끼리, 2026-12-21 팀 규칙)."""
    pts = group_by_season_year(in_months(rows, start, end), ["d", "f"])
    for p in pts:
        p["domestic_daily"] = round(p["d"] / p["days"])
        p["foreign_daily"] = round(p["f"] / p["days"])
        p["total_daily"] = p["domestic_daily"] + p["foreign_daily"]
        p["tot"] = p["d"] + p["f"]
        p["foreign_ratio_pct"] = r1(100 * p["f"] / p["tot"]) if p["tot"] else None
    add_yoy(pts, "total_daily", "total_yoy_pct")
    prev = {(p["season_year"], p["season"]): p for p in pts}
    for p in pts:
        q = prev.get((p["season_year"] - 1, p["season"]))
        ok = q and p["is_complete"] and q["is_complete"] and p["foreign_ratio_pct"] is not None and q["foreign_ratio_pct"] is not None
        p["foreign_ratio_yoy_pp"] = r1(p["foreign_ratio_pct"] - q["foreign_ratio_pct"]) if ok else None
        p["total_visitors"] = round(p["tot"])
    add_shares(pts, {"tot": "share_pct", "d": "domestic_share_pct", "f": "foreign_share_pct"})
    return clip(pts, start, end)
