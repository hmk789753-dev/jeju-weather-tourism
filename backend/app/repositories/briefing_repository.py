"""기관 브리핑에 더 붙이는 자료 읽기 (2026-12-23 홍미경) — 외국인 국적 · 요일별 입도객 · 야간 관광 · 인기관광지(몰릴 곳)
· 선택한 달 살펴보기(/api/briefing/months: 누가 오나 · 뜨는 관광지 · 날씨 달력). ORM(select)으로 읽기만.

합계 · 평균(GROUP BY)은 DB에서 하고, 비율 · 판단은 services/briefing_extra.py 에서 합니다.
"""
from datetime import date

from sqlalchemy import case, extract, func, select
from sqlalchemy.orm import Session

from app.models import (DatalabPopularSpotMonthly, DomesticVisitorPurposeMonthly, DomesticVisitorTypeMonthly, ForeignVisitorCountryMonthly,
                        VisitorGenderAgeMonthly, VisitorOriginSigunguMonthly, WeatherStationDaily, NightPoiRank, NightSpendingRatioMonthly, NightVisitorMonthly,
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



# ── 선택한 달 살펴보기: months(최근 3년 36달)를 '달(01~12)'별로 묶어 합계. 비율 · 비교는 briefing_extra.month_details ──
def _by_month(db: Session, col_month, keys: tuple, value, where) -> list[dict]:
    mm = func.substr(col_month, 6, 2).label("mm")
    stmt = select(mm, *keys, func.sum(value).label("v")).where(*where).group_by(mm, *keys)
    return [dict(r) for r in db.execute(stmt).mappings()]


def purpose_by_month(db: Session, months: list[str]) -> list[dict]:
    """[{mm, purpose, v}] 내국인 방문 목적."""
    t = DomesticVisitorPurposeMonthly
    return _by_month(db, t.year_month, (t.purpose,), t.visitors, (t.year_month.in_(months),))


def travel_type_by_month(db: Session, months: list[str]) -> list[dict]:
    """[{mm, travel_type, v}] 내국인 방문 형태 (개별여행 · 패키지 · 부분패키지)."""
    t = DomesticVisitorTypeMonthly
    return _by_month(db, t.year_month, (t.travel_type,), t.visitors, (t.year_month.in_(months),))


def age_by_month(db: Session, months: list[str]) -> list[dict]:
    """[{mm, age_group, v}] 방문객 연령대 (남녀 합)."""
    t = VisitorGenderAgeMonthly
    return _by_month(db, t.year_month, (t.age_group,), t.visitors, (t.year_month.in_(months),))


def origin_by_month(db: Session, months: list[str]) -> list[dict]:
    """[{mm, origin_sido, v}] 방문 관광객 거주 시도 (통신 기반 방문 건수)."""
    t = VisitorOriginSigunguMonthly
    return _by_month(db, t.year_month, (t.origin_sido,), t.visitors, (t.year_month.in_(months),))


def country_by_month(db: Session, months: list[str]) -> list[dict]:
    """[{mm, country, v}] 외국인 국적 (대륙별 '기타'는 합침)."""
    t = ForeignVisitorCountryMonthly
    return _by_month(db, t.year_month, (t.country,), t.visitors, (t.year_month.in_(months),))


def popular_by_month(db: Session, months: list[str], visitor_type: str = "외지인") -> list[dict]:
    """[{mm, spot_name, category, v}] 관광객(외지인) 인기관광지 검색 수 (숙박 · 교통 · 면세점 제외)."""
    p = DatalabPopularSpotMonthly
    return _by_month(db, p.year_month, (p.spot_name, p.category), p.search_count,
                     (p.year_month.in_(months), p.visitor_type == visitor_type, p.category.not_in(NOT_SPOT), p.spot_name.is_not(None)))


def weather_tendays(db: Session, first_year: int, last_year: int) -> list[dict]:
    """[{mm, part(1 상순 · 2 중순 · 3 하순), days, rain_days, wind_days, heat_days, temp}] 관측소 4곳 × 해마다 하루씩 센 값.
    비 = 0.1mm 이상(기상청 강수일), 강풍 = 순간풍속 20m/s 이상(강풍주의보 기준), 폭염 = 최고 33℃ 이상."""
    d = WeatherStationDaily
    day = extract("day", d.obs_date)
    part = case((day <= 10, 1), (day <= 20, 2), else_=3).label("part")
    mm = func.substr(d.year_month, 6, 2).label("mm")
    stmt = (select(mm, part, func.count().label("days"),
                   func.count().filter(d.rain_mm >= 0.1).label("rain_days"),
                   func.count().filter(d.max_gust_ms >= 20).label("wind_days"),
                   func.count().filter(d.max_temp_c >= 33).label("heat_days"),
                   func.avg(d.avg_temp_c).label("temp"))
            .where(d.obs_date >= date(first_year, 1, 1), d.obs_date <= date(last_year, 12, 31))
            .group_by(mm, part))
    return [{**dict(r), "temp": float(r["temp"]) if r["temp"] is not None else None} for r in db.execute(stmt).mappings()]
