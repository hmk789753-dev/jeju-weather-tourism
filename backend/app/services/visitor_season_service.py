"""누게 오맨(계절 방문객) 서비스 (2026-12-21 김경철). DB를 모릅니다 — 리포지토리가 읽어 온 행으로 계산만."""
from app.schemas.season import SegmentItem, SegmentsResponse
from app.services.season_calc import (
    SEASONS, add_shares, add_yoy, clip, group_by_season_year, r1, season_shares, seasonal_index, sv,
)

SEGMENT_DESC = {
    "country": "외국인 입도객, 11개국 + 기타 2 (2016~)",
    "purpose": "내국인 방문 목적 6종 (2016~)",
    "travel_type": "내국인 여행 형태 3종 (2016~)",
    "age": "입도객 연령대 (2019~)",
    "gender": "입도객 성별 (2019~)",
    "visitor_type": "내국인 / 외국인 입도객 (2016~)",
    "origin": "내국인 관광객 거주 권역 6개 (2019~, 통신 기반 방문 건수라 사람 수가 아님 → 비중·지수로만)",
}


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
    """rows: 월별 {year, month, days_in_month, d 내국인, f 외국인} 전체 → 계절연도별 1일 평균·외국인 비율·전년/2019 대비·계절 몫."""
    pts = group_by_season_year(rows, ["d", "f"])
    base2019 = {p["season"]: (p["d"] + p["f"]) / p["days"] for p in pts if p["season_year"] == 2019 and p["is_complete"]}
    for p in pts:
        p["domestic_daily"] = round(p["d"] / p["days"])
        p["foreign_daily"] = round(p["f"] / p["days"])
        p["total_daily"] = p["domestic_daily"] + p["foreign_daily"]
        p["tot"] = p["d"] + p["f"]
        p["foreign_ratio_pct"] = r1(100 * p["f"] / p["tot"]) if p["tot"] else None
        b = base2019.get(p["season"])
        p["vs_2019_pct"] = r1(100 * (p["tot"] / p["days"] / b - 1)) if b and p["is_complete"] else None
    add_yoy(pts, "total_daily", "total_yoy_pct")
    prev = {(p["season_year"], p["season"]): p for p in pts}
    for p in pts:
        q = prev.get((p["season_year"] - 1, p["season"]))
        ok = q and p["is_complete"] and q["is_complete"] and p["foreign_ratio_pct"] is not None and q["foreign_ratio_pct"] is not None
        p["foreign_ratio_yoy_pp"] = r1(p["foreign_ratio_pct"] - q["foreign_ratio_pct"]) if ok else None
        p["total_visitors"] = round(p["tot"])
    add_shares(pts, {"tot": "share_pct", "d": "domestic_share_pct", "f": "foreign_share_pct"})
    return clip(pts, start, end)
