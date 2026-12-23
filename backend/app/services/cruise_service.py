"""크루즈 계산 (2026-12-23 김경철, routers/season.py 에서 옮김). DB를 모릅니다 — 리포지토리가 읽어 온 값으로 계산만."""
from app.schemas.cruise import CruiseCountry, CruiseDetailResponse, CruiseMonth, CruisePoint, CruiseShip
from app.services.season_calc import group_by_season_year, r1

TOP_SHIPS = 5
OTHER = "그 외 나라"   # 원본 이름은 '기타'
# 이름이 바뀐 같은 배 (대문자·공백 제거한 이름 → 묶을 이름)
SHIP_ALIAS = {
    "MEDITERRANEA": "ADORAMEDITERRANEA",   # 2024 MEDITERRANEA → 2025~ Adora Mediterranea (같은 선사 배, 이름 변경으로 봄)
    "MILLENNIUM": "CELEBRITYMILLENNIUM",   # 2024 Millennium → 2025~ Celebrity Millennium
}


def season_points(rows: list[dict]) -> list[CruisePoint]:
    """rows: 달마다 {year_month, year, month, days_in_month, fv, cr, fs} → 계절연도마다 크루즈 몫과 외국인 1인당 소비."""
    return [
        CruisePoint(
            **{k: p[k] for k in ("season_year", "season", "start_month", "end_month", "months", "is_complete")},
            foreign_visitors=round(p["fv"]), cruise_passengers=round(p["cr"]),
            cruise_share_pct=r1(100 * p["cr"] / p["fv"]) if p["fv"] else None,
            foreign_per_capita_krw=round(p["fs"] / p["fv"]) if p["fv"] and p["fs"] else None,
        )
        for p in group_by_season_year(rows, ["fv", "cr", "fs"])
    ]


def known_months(rows: list[dict]) -> list[CruiseMonth]:
    """크루즈 자료와 입도객 자료가 둘 다 있는 달만."""
    return [CruiseMonth(year_month=r["year_month"], foreign_visitors=r["fv"], cruise_passengers=r["cr"]) for r in rows if r["cr"] is not None]


def countries(cruise: dict[str, int], visitors: dict[str, int]) -> list[CruiseCountry]:
    """나라마다 입도객 중 크루즈 비중 (두 자료에 다 있는 나라만, 크루즈 승객이 많은 순서)."""
    return [
        CruiseCountry(country=OTHER if k == "기타" else k, cruise_passengers=n, foreign_visitors=visitors[k],
                      cruise_share_pct=r1(100 * n / visitors[k]) if visitors[k] else None)
        for k, n in sorted(cruise.items(), key=lambda kv: (-kv[1], kv[0])) if k in visitors
    ]


def ships(rows: list[dict]) -> list[dict]:
    """같은 배끼리 합쳐 승객이 많은 순서로 {ship_name, p 전체 승객, f 외국인 승객, months}.
    원본 이름은 해마다 대소문자·띄어쓰기가 달라(ADORA MAGIC CITY / Adora Magic City, ASUKA2 / Asuka 2) 대문자·공백 제거로 묶고,
    이름이 바뀐 배는 SHIP_ALIAS 로 합침 · 화면 이름은 가장 최근 달의 표기
    (같은 달에 둘이면 대문자로만 쓴 것보다 읽기 쉬운 쪽)."""
    acc: dict[str, dict] = {}
    for r in sorted(rows, key=lambda r: (r["year_month"], not r["ship_name"].isupper(), r["ship_name"])):
        k = r["ship_name"].replace(" ", "").upper()
        a = acc.setdefault(SHIP_ALIAS.get(k, k), {"p": 0, "f": 0, "ym": set()})
        a["ship_name"] = r["ship_name"]
        a["p"] += r["total_passengers"]
        a["f"] += r["foreign_passengers"]
        a["ym"].add(r["year_month"])
    out = [{"ship_name": a["ship_name"], "p": a["p"], "f": a["f"], "months": len(a["ym"])} for a in acc.values()]
    return sorted(out, key=lambda s: (-s["p"], s["ship_name"]))


def detail(start: str, end: str, all_months: list[CruiseMonth], months: list[CruiseMonth],
           cruise: dict[str, int], visitors: dict[str, int], ship_rows: list[dict]) -> CruiseDetailResponse:
    """months = 고른 기간 안에서 자료가 있는 달 (한 달 이상). 화면 그래프는 all_months 전체를 그리고 고른 기간만 강조."""
    by_ship = ships(ship_rows)
    total = sum(s["p"] for s in by_ship)
    return CruiseDetailResponse(
        start=start, end=end, data_start=months[0].year_month, data_end=months[-1].year_month,
        months=months, all_months=all_months, countries=countries(cruise, visitors),
        ship_count=len(by_ship), ship_passengers=total,
        top_ships=[CruiseShip(ship_name=s["ship_name"], passengers=s["p"], foreign_passengers=s["f"], months=s["months"],
                              share_pct=r1(100 * s["p"] / (total or 1))) for s in by_ship[:TOP_SHIPS]],
    )
