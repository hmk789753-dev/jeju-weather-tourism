"""기관 브리핑에 더 붙이는 자료 읽기 (2026-12-23 홍미경) — 외국인 국적 · 요일별 입도객 · 야간 관광 · 인기관광지(몰릴 곳). ORM(select)으로 읽기만.

합계 · 평균(GROUP BY)은 DB에서 하고, 비율 · 판단은 services/briefing_extra.py 에서 합니다.
"""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (DatalabPopularSpotMonthly, ForeignVisitorCountryMonthly, NightPoiRank, NightSpendingRatioMonthly, NightVisitorMonthly,
                        NightVisitorRegion, VisitorIslandDaily)


def country_totals(db: Session, months: list[str]) -> list[dict]:
    """months(연월 목록) 동안 나라별 외국인 입도객 합."""
    c = ForeignVisitorCountryMonthly
    stmt = (select(c.country, func.sum(c.visitors).label("visitors"))
            .where(c.year_month.in_(months)).group_by(c.country).order_by(func.sum(c.visitors).desc()))
    return [dict(r) for r in db.execute(stmt).mappings()]


def weekday_avg(db: Session, months: list[str]) -> list[dict]:
    """months 동안 요일별 하루 평균 입도객 (앞뒤로 채운 날은 뺌)."""
    d = VisitorIslandDaily
    stmt = (select(d.weekday, func.avg(d.total_visitors).label("avg"), func.count().label("days"))
            .where(d.year_month.in_(months), d.is_interpolated.is_not(True)).group_by(d.weekday))
    return [{"weekday": r["weekday"], "avg": float(r["avg"]), "days": r["days"]} for r in db.execute(stmt).mappings()]


def night_visitors(db: Session) -> list[NightVisitorMonthly]:
    """월별 야간 방문객 전체 (내국인 · 외국인)."""
    stmt = select(NightVisitorMonthly).order_by(NightVisitorMonthly.year_month)
    return list(db.scalars(stmt))


def night_spending_ratio(db: Session, visitor_type: str = "외지인") -> list[NightSpendingRatioMonthly]:
    """월별 야간 소비 비율 (기본: 외지인 = 관광객)."""
    t = NightSpendingRatioMonthly
    return list(db.scalars(select(t).where(t.visitor_type == visitor_type).order_by(t.year_month)))


def latest_night_regions(db: Session, limit: int = 3) -> list[NightVisitorRegion]:
    """가장 최근 기간의 야간 방문 비율 상위 읍면동 (내국인 · 외국인 각각 limit 곳)."""
    t = NightVisitorRegion
    last = db.scalar(select(func.max(t.year_month_start)))
    stmt = select(t).where(t.year_month_start == last, t.rank <= limit).order_by(t.visitor_type, t.rank)
    return list(db.scalars(stmt))


def latest_night_pois(db: Session, limit: int = 5, skip: tuple[str, ...] = ("숙박",)) -> list[NightPoiRank]:
    """가장 최근 기간의 야간 인기 관광지 (숙박은 빼고 limit 곳)."""
    t = NightPoiRank
    last = db.scalar(select(func.max(t.year_month_start)))
    stmt = select(t).where(t.year_month_start == last, t.category_mid.not_in(skip)).order_by(t.rank).limit(limit)
    return list(db.scalars(stmt))


# 숙박 · 교통 · 면세점은 '몰릴 관광지'에서 뺌
NOT_SPOT = ("펜션/민박", "호텔", "기타숙박", "호스텔", "콘도미니엄", "교통시설", "면세점")


def popular_spot_names(db: Session, months: list[str], limit: int = 40, visitor_type: str = "외지인") -> list[str]:
    """months 동안 관광객(외지인) 검색이 많은 관광지 이름 (많은 순)."""
    p = DatalabPopularSpotMonthly
    total = func.sum(p.search_count)
    stmt = (select(p.spot_name).where(p.year_month.in_(months), p.visitor_type == visitor_type, p.category.not_in(NOT_SPOT))
            .group_by(p.spot_name).order_by(total.desc()).limit(limit))
    return [n for n in db.scalars(stmt) if n]
