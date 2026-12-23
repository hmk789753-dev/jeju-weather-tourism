"""평소와 다른 달에 '함께 나타난 것'을 찾는 조회 (2026-12-23 김경철). 계산은 services/season_analysis_service.py.

날씨·항공·크루즈 표는 여기서 몇 열만 읽어 모델 클래스 없이 table()/column() 으로 적습니다
(관측소 날씨 모델은 다른 브랜치에서 만드는 중 — 같은 표를 두 번 정의하면 합칠 때 오류가 남).
"""
from sqlalchemy import Float, cast, column, func, select, table
from sqlalchemy.orm import Session

from app.models import DatalabTourSpendingIndustryMonthly as Dl
from app.models import ForeignVisitorCountryMonthly as Country
from app.repositories.spending_season_repository import NET_TOTAL

_WX = table("weather_station_monthly", column("year_month"), column("rain_mm"), column("rain_days"))
_AIR = table("ijto_air_monthly", column("year_month"), column("flights"))
_CRUISE = table("ijto_cruise_ship_monthly", column("year_month"), column("foreign_passengers"))
CRUISE_START = "2024-01"   # 그 전 달은 0으로 적재돼 있어 제외


def context_monthly(db: Session, start: str, end: str) -> dict[str, dict[str, float]]:
    """기간 안 달마다 {rain_days 관측소 4곳 평균 강수일수, rain_mm, flights 항공편, cruise 크루즈 외국인 승객}. 자료가 없는 달은 그 열쇠가 없음."""
    out: dict[str, dict[str, float]] = {}
    for t, lo, cols in (
        (_WX, start, {"rain_days": func.avg(_WX.c.rain_days), "rain_mm": func.avg(_WX.c.rain_mm)}),
        (_AIR, start, {"flights": func.sum(_AIR.c.flights)}),
        (_CRUISE, max(start, CRUISE_START), {"cruise": func.sum(_CRUISE.c.foreign_passengers)}),
    ):
        stmt = select(t.c.year_month, *[cast(v, Float).label(k) for k, v in cols.items()]).where(t.c.year_month.between(lo, end)).group_by(t.c.year_month)
        for r in db.execute(stmt).mappings():
            out.setdefault(r["year_month"], {}).update({k: r[k] for k in cols if r[k] is not None})
    return out


def country_monthly(db: Session, start: str, end: str) -> list[dict]:
    """기간 안 달마다 국적별 외국인 입도객 {year_month, k, v} ('기타' 묶음은 뺌)."""
    stmt = (
        select(Country.year_month, Country.country.label("k"), cast(func.sum(Country.visitors), Float).label("v"))
        .where(Country.year_month.between(start, end), Country.country != "기타")
        .group_by(Country.year_month, Country.country)
    )
    return [dict(r) for r in db.execute(stmt).mappings()]


def industry_mid_monthly(db: Session, visitor_type: str, start: str, end: str) -> list[dict]:
    """기간 안 달마다 업종 중분류별 관광 소비 {year_month, k, v} (총합 행·항공운송 제외)."""
    stmt = (
        select(Dl.year_month, Dl.industry_mid.label("k"), cast(func.sum(Dl.spending_krw), Float).label("v"))
        .where(Dl.visitor_type == visitor_type, NET_TOTAL, Dl.year_month.between(start, end))
        .group_by(Dl.year_month, Dl.industry_mid)
    )
    return [dict(r) for r in db.execute(stmt).mappings()]
