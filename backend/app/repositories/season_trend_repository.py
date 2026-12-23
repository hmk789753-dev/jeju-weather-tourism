"""언제 왐서 · 어디 감나 조회 (2026-12-22 최글라라). SQL 문장 대신 ORM(select)으로 읽기만 합니다.
계산은 services/season_*_service.py. 모든 함수는 고른 기간(p = (시작 연월, 끝 연월)) 안의 달만 읽습니다.
순위를 매기는 조회는 꼭 정렬해서 읽습니다: 값이 같은 곳은 먼저 읽힌 쪽이 앞 순위라, 정렬이 없으면 부를 때마다 순위가 바뀔 수 있음 (2026-12-23)."""
from sqlalchemy import Float, case, cast, func, select
from sqlalchemy.orm import Session

from app.models import (
    CardRegionIndustrySales as Card,
    DatalabCenterSpotMonthly as Center,
    DimMonth,
    DimRegion,
    MarineRegionCoastalType as Coastal,
    PopularSpot,
    PopularSpotMonthly as Search,
    VisitjejuPlace as Place,
    VisitorIslandMonthly as Visitor,
    WeatherRegionMonthly as RegionWx,
    WeatherStationMonthly as Wx,
)

Period = tuple[str, str]


def _rows(db: Session, stmt) -> list[dict]:
    return [dict(r) for r in db.execute(stmt).mappings()]


# ── 입도객 · 제주 전체 날씨 ──
def visitors_monthly(db: Session, p: Period) -> list[dict]:
    """달마다 내국인·외국인 입도객과 그달 날 수"""
    return _rows(db, select(Visitor.year_month, Visitor.domestic_visitors, Visitor.foreign_visitors, Visitor.days_in_month)
                 .where(Visitor.year_month.between(*p)).order_by(Visitor.year_month))


def weather_monthly(db: Session, p: Period) -> dict[str, dict]:
    """{연월: 관측소 4곳 평균 날씨}. 순간풍속은 4곳 평균(gust_avg)과 4곳 중 최대(gust_max) 둘 다"""
    stmt = (
        select(Wx.year_month, func.avg(Wx.avg_temp_c).label("temp"), func.avg(Wx.rain_mm).label("rain"), func.avg(Wx.rain_days).label("rain_days"),
               func.avg(Wx.heatwave_days).label("heat"), func.max(Wx.max_gust_ms).label("gust_max"), func.avg(Wx.max_gust_ms).label("gust_avg"))
        .where(Wx.year_month.between(*p))
        .group_by(Wx.year_month)
    )
    return {r["year_month"]: r for r in _rows(db, stmt)}


# ── 인기관광지 검색 ──
def search_rows(db: Session, p: Period, age_group: str | None = None) -> list[dict]:
    """달 × 연령대 × 관광지 검색 수 → {ym, y, m, age, name, n}. age_group 을 주면 그 연령대만"""
    stmt = (
        select(Search.year_month.label("ym"), DimMonth.year.label("y"), DimMonth.month.label("m"),
               Search.age_group.label("age"), Search.spot_name.label("name"), Search.search_count.label("n"))
        .join(DimMonth, DimMonth.year_month == Search.year_month)
        .where(Search.year_month.between(*p))
        .order_by(Search.year_month, Search.age_group, Search.search_count.desc(), Search.spot_name)
    )
    return _rows(db, stmt.where(Search.age_group == age_group) if age_group else stmt)


def spot_regions(db: Session) -> dict[str, str]:
    """{관광지: 읍면동} (읍면동을 모르면 '-')"""
    return {n: rg or "-" for n, rg in db.execute(select(PopularSpot.spot_name, PopularSpot.region_name))}


def region_search_monthly(db: Session, region_name: str, p: Period) -> list[dict]:
    """달마다 제주 전체 검색 수(tot)와 그중 이 읍면동 몫(reg), 전 연령"""
    stmt = (
        select(Search.year_month.label("ym"), func.sum(Search.search_count).label("tot"),
               func.sum(case((PopularSpot.region_name == region_name, Search.search_count), else_=0)).label("reg"))
        .outerjoin(PopularSpot, PopularSpot.spot_name == Search.spot_name)
        .where(Search.age_group == "전체", Search.year_month.between(*p))
        .group_by(Search.year_month)
    )
    return _rows(db, stmt)


# ── 지도 좌표 ──
def spot_points(db: Session) -> list[tuple]:
    """관광지 (이름, 위도, 경도)"""
    return [tuple(r) for r in db.execute(select(PopularSpot.spot_name, PopularSpot.lat, PopularSpot.lon).where(PopularSpot.lat.is_not(None)))]


def town_points(db: Session) -> list[tuple]:
    """읍·면 (이름, 위도, 경도) — 비짓제주 장소가 10곳 이상인 곳의 평균 좌표"""
    stmt = (
        select(Place.region_name, func.avg(Place.lat), func.avg(Place.lon))
        .where(Place.region_name.regexp_match("(읍|면)$"), Place.lat.is_not(None))
        .group_by(Place.region_name).having(func.count() >= 10)
    )
    return [tuple(r) for r in db.execute(stmt)]


def region_points(db: Session) -> list[tuple]:
    """읍면동 43곳 (이름, 위도, 경도) — 비짓제주 장소 평균 좌표"""
    stmt = (
        select(Place.region_name, func.avg(Place.lat), func.avg(Place.lon))
        .where(Place.region_name.is_not(None), Place.lat.is_not(None))
        .group_by(Place.region_name)
    )
    return [tuple(r) for r in db.execute(stmt)]


# ── 읍면동 하나 ──
def region_info(db: Session, region_name: str) -> dict | None:
    """읍면동의 시 · 연안 구분. 없는 읍면동이면 None"""
    stmt = (
        select(DimRegion.sigungu, Coastal.coastal_type)
        .outerjoin(Coastal, Coastal.region_name == DimRegion.region_name)
        .where(DimRegion.region_name == region_name)
    )
    row = db.execute(stmt).mappings().first()
    return dict(row) if row else None


def region_weather_avg(db: Session, region_name: str, months: list[int], p: Period) -> dict:
    """이 읍면동의 고른 달(1~12) 평균기온 · 강수량"""
    stmt = (
        select(func.avg(RegionWx.avg_temp_c).label("temp"), func.avg(RegionWx.rain_mm).label("rain"))
        .where(RegionWx.region_name == region_name, RegionWx.month.in_(months), RegionWx.year_month.between(*p))
    )
    return dict(db.execute(stmt).mappings().one())


def region_weather_monthly(db: Session, region_name: str, p: Period) -> dict[str, dict]:
    """{연월: 이 읍면동 평균기온 · 강수량}"""
    stmt = (
        select(RegionWx.year_month, func.avg(RegionWx.avg_temp_c).label("temp"), func.avg(RegionWx.rain_mm).label("rain"))
        .where(RegionWx.region_name == region_name, RegionWx.year_month.between(*p))
        .group_by(RegionWx.year_month)
    )
    return {r["year_month"]: r for r in _rows(db, stmt)}


# ── 실제 동선 · 소비 ──
# 교통 거점: 공항, 'OO항'(성산항·모슬포항 등), 여객터미널·선착장·정기여객선. 포구(판포포구 등)는 관광지라 남김
CENTER_EXCLUDE = r"(공항|여객터미널|선착장|여객선|항$)"


def center_rows(db: Session, p: Period) -> list[dict]:
    """달마다 동선 중심 관광지 (숙박 · 교통 거점은 뺌)"""
    stmt = (
        select(Center.year_month.label("ym"), Center.poi_id.label("id"), Center.spot_name.label("name"), Center.sigungu,
               Center.category_mid.label("kind"), Center.centrality, Center.lat, Center.lon)
        .where(Center.year_month.between(*p), Center.category_large.is_distinct_from("숙박"), ~Center.spot_name.regexp_match(CENTER_EXCLUDE))
        .order_by(Center.year_month, Center.rank, Center.poi_id)
    )
    return _rows(db, stmt)


def card_rows(db: Session, consumer: str, p: Period, months: list[str] | None = None) -> list[dict]:
    """달 × 읍면동 × 업종 카드 매출(원). months(연월 목록)를 주면 그 달만 읽음 — 한 계절만 볼 때 4계절을 다 읽지 않게 (2026-12-23)"""
    stmt = (
        select(Card.year_month.label("ym"), Card.region_name.label("region"), Card.industry_name.label("industry"),
               cast(func.sum(Card.sales_krw), Float).label("krw"))
        .where(Card.consumer_type == consumer, Card.year_month.between(*p))
        .group_by(Card.year_month, Card.region_name, Card.industry_name)
        .order_by(Card.year_month, Card.region_name, Card.industry_name)
    )
    return _rows(db, stmt if months is None else stmt.where(Card.year_month.in_(months)))
