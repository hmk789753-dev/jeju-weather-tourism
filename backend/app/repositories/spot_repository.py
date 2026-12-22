"""관광지 창 · 지역 창 보강 조회 (2026-12-22 최글라라). SQL 문장 대신 ORM(select)으로 읽기만 합니다.
계산은 services/spot_service.py. 화면: 어디 감나 지도에서 관광지 기호 · 읍면동 칸을 눌렀을 때."""
from sqlalchemy import Float, cast, distinct, func, select, true
from sqlalchemy.orm import Session

from app.models import (
    DatalabCenterSpotMonthly as Center,
    DimMonth,
    DimRegion,
    NavigationArrivalRegionMonthly as Nav,
    PopularSpot,
    PopularSpotMonthly as Search,
    VisitjejuPlace,
    WeatherRegionMonthly as Wx,
)


def _mm(col, mm: list[str] | None):
    """연월 열에서 달(MM)만 골라 거름. mm=None 이면 거르지 않음."""
    return func.substr(col, 6, 2).in_(mm) if mm is not None else true()


# ── 관광지 이름 ──────────────────────────────────────────────
def popular_spots(db: Session) -> list[dict]:
    """검색 Top 30 관광지 목록: 이름 · 시 · 읍면동."""
    rows = db.execute(select(PopularSpot.spot_name, PopularSpot.sigungu, PopularSpot.region_name))
    return [dict(r._mapping) for r in rows]


def popular_names_matching(db: Session, pattern: str) -> set[str]:
    """이름이 정규식 pattern 에 맞는 검색 관광지 (공항·항구 등을 순위에서 빼려고)."""
    return set(db.scalars(select(PopularSpot.spot_name).where(PopularSpot.spot_name.regexp_match(pattern))))


def center_names(db: Session) -> list[str]:
    """동선 중심 관광지에 한 번이라도 든 이름."""
    return list(db.scalars(select(distinct(Center.spot_name))))


# ── 검색 수 ──────────────────────────────────────────────────
def search_rows(db: Session, start: str, end: str) -> list[dict]:
    """기간 안 달마다 연령대별 관광지 검색 수 → {ym, y, m, age, name, n} (순위 계산용, 모든 관광지)."""
    stmt = (
        select(Search.year_month.label("ym"), DimMonth.year.label("y"), DimMonth.month.label("m"),
               Search.age_group.label("age"), Search.spot_name.label("name"), Search.search_count.label("n"))
        .join(DimMonth, DimMonth.year_month == Search.year_month)
        .where(Search.year_month.between(start, end))
    )
    return [dict(r._mapping) for r in db.execute(stmt)]


def spot_search_monthly(db: Session, name: str, start: str, end: str) -> dict[str, float]:
    """한 관광지의 달마다 검색 수 (연령 전체)."""
    stmt = (
        select(Search.year_month, func.sum(Search.search_count))
        .where(Search.spot_name == name, Search.age_group == "전체", Search.year_month.between(start, end))
        .group_by(Search.year_month)
    )
    return {ym: float(n) for ym, n in db.execute(stmt)}


# ── 동선 중심 관광지 (내비) ───────────────────────────────────
def center_rows(db: Session, name: str, start: str, end: str) -> list[dict]:
    """한 관광지의 달마다 동선 중심 순위 · 좌표 · 분류."""
    stmt = select(Center.year_month.label("ym"), Center.rank, Center.lat, Center.lon, Center.category_mid).where(
        Center.spot_name == name, Center.year_month.between(start, end))
    return [dict(r._mapping) for r in db.execute(stmt)]


def center_month_count(db: Session, start: str, end: str, mm: list[str] | None) -> int:
    """기간(과 고른 달) 안에서 동선 중심 자료가 있는 달 수."""
    stmt = select(func.count(distinct(Center.year_month))).where(Center.year_month.between(start, end), _mm(Center.year_month, mm))
    return db.scalar(stmt) or 0


def center_spot_agg(db: Session, start: str, end: str, mm: list[str] | None, not_pattern: str) -> list[dict]:
    """동선 중심 관광지별 평균 좌표 · 든 달 수 · 평균 순위. '관광지' 분류만(숙박 빼고), 이름이 not_pattern 인 곳 빼고."""
    stmt = (
        select(Center.spot_name.label("name"), func.max(Center.category_mid).label("kind"),
               func.avg(Center.lat).label("la"), func.avg(Center.lon).label("lo"),
               func.count().label("n"), cast(func.avg(Center.rank), Float).label("ar"))
        .where(Center.year_month.between(start, end), _mm(Center.year_month, mm),
               Center.category_large == "관광지", ~Center.spot_name.regexp_match(not_pattern))
        .group_by(Center.spot_name)
    )
    return [dict(r._mapping) for r in db.execute(stmt)]


# ── 읍면동 ───────────────────────────────────────────────────
def region_sigungu(db: Session, region_name: str) -> str | None:
    return db.scalar(select(DimRegion.sigungu).where(DimRegion.region_name == region_name))


def region_weather_monthly(db: Session, region_name: str, start: str, end: str) -> dict[str, dict]:
    """읍면동의 달마다 평균기온 · 강수량."""
    stmt = (
        select(Wx.year_month, func.avg(Wx.avg_temp_c).label("t"), func.avg(Wx.rain_mm).label("rn"))
        .where(Wx.region_name == region_name, Wx.year_month.between(start, end))
        .group_by(Wx.year_month)
    )
    return {ym: {"t": t, "rn": rn} for ym, t, rn in db.execute(stmt)}   # (Row.t 는 SQLAlchemy 예약 이름이라 풀어서 받음)


def nav_by_region(db: Session, start: str, end: str, mm: list[str]) -> dict[str, float]:
    """읍면동별 내비 도착 수 합계 (기간 · 고른 달)."""
    stmt = (
        select(Nav.region_name, func.sum(Nav.arrivals))
        .where(Nav.year_month.between(start, end), _mm(Nav.year_month, mm))
        .group_by(Nav.region_name)
    )
    return {rg: float(s or 0) for rg, s in db.execute(stmt)}


def nav_monthly(db: Session, region_name: str, start: str, end: str) -> dict[str, int]:
    """한 읍면동의 달마다 내비 도착 수."""
    stmt = (
        select(Nav.year_month, func.sum(Nav.arrivals))
        .where(Nav.region_name == region_name, Nav.year_month.between(start, end))
        .group_by(Nav.year_month)
    )
    return {ym: int(a) for ym, a in db.execute(stmt) if a is not None}


def place_points(db: Session) -> list[tuple[float, float, str]]:
    """비짓제주 장소 중 읍면동 경계 안에 든 곳의 (위도, 경도, 읍면동) — 좌표 → 읍면동 찾기용."""
    stmt = select(VisitjejuPlace.lat, VisitjejuPlace.lon, VisitjejuPlace.region_name).where(
        VisitjejuPlace.region_name.is_not(None), VisitjejuPlace.lat.is_not(None), VisitjejuPlace.region_method == "경계 안")
    return [(float(a), float(b), c) for a, b, c in db.execute(stmt)]
