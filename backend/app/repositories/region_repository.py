"""읍면동 · 해수욕장 · 비짓제주 장소 · 연안 방문자 조회 (2026-12-23 최글라라). SQL 문장 대신 ORM(select)으로 읽기만 합니다."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    BeachInfo,
    BeachVisitorYearly,
    MarineRegionCoastalType,
    MarineVisitorMonthly,
    MarineVisitorRegionYearly,
    RegionWeatherStation,
    VisitjejuPlace,
)

TRANSPORT = "(공항|항|여객터미널)$"   # 언급 수가 너무 커서 기본으로 빼는 장소


def region_exists(db: Session, region_name: str) -> bool:
    """읍면동 43곳에 있는 이름인지."""
    stmt = select(RegionWeatherStation.adm_cd).where(RegionWeatherStation.region_name == region_name).limit(1)
    return db.scalar(stmt) is not None


def list_regions(db: Session, sigungu: str | None) -> list[dict]:
    """읍면동과 연안 유형, 날씨 관측소."""
    r, m = RegionWeatherStation, MarineRegionCoastalType
    stmt = (
        select(r.adm_cd, r.sigungu, r.region_name, r.region_type, m.coastal_type, r.station_id)
        .outerjoin(m, m.region_name == r.region_name)
        .order_by(r.adm_cd)
    )
    if sigungu is not None:
        stmt = stmt.where(r.sigungu == sigungu)
    return [dict(x) for x in db.execute(stmt).mappings()]


def list_beaches(db: Session) -> list[BeachInfo]:
    """해수욕장 12곳 시설."""
    return list(db.scalars(select(BeachInfo).order_by(BeachInfo.sigungu, BeachInfo.beach_name)))


def beach_yearly(db: Session, start_year: int, end_year: int, beach_name: str | None) -> list[BeachVisitorYearly]:
    """해수욕장 연간 이용객 (start_year ~ end_year, 포함)."""
    b = BeachVisitorYearly
    stmt = select(b).where(b.year.between(start_year, end_year)).order_by(b.beach_name, b.year)
    if beach_name is not None:
        stmt = stmt.where(b.beach_name == beach_name)
    return list(db.scalars(stmt))


def list_places(db: Session, region_name: str | None, exclude_transport: bool, limit: int) -> list[dict]:
    """비짓제주 장소 (언급 많은 순). 쓰는 열만 읽음."""
    p = VisitjejuPlace
    stmt = (
        select(p.place_name, p.mention_count, p.sigungu, p.region_name, p.lat, p.lon, p.road_address)
        .order_by(p.mention_count.desc(), p.place_name)
        .limit(limit)
    )
    if region_name is not None:
        stmt = stmt.where(p.region_name == region_name)
    if exclude_transport:
        stmt = stmt.where(~p.place_name.regexp_match(TRANSPORT))
    return [dict(x) for x in db.execute(stmt).mappings()]


def marine_monthly(db: Session, start: str, end: str, visitor_group: str | None) -> list[MarineVisitorMonthly]:
    """연안 유형별 월 방문자 (start ~ end, 포함)."""
    m = MarineVisitorMonthly
    stmt = select(m).where(m.year_month.between(start, end)).order_by(m.year_month, m.visitor_group)
    if visitor_group is not None:
        stmt = stmt.where(m.visitor_group == visitor_group)
    return list(db.scalars(stmt))


def marine_yearly(
    db: Session, base_year: int | None, region_name: str | None, coastal_type: str | None
) -> list[MarineVisitorRegionYearly]:
    """읍면동별 연간 방문자 (해마다 많은 순)."""
    m = MarineVisitorRegionYearly
    stmt = select(m).order_by(m.base_year, m.visitors.desc())
    if base_year is not None:
        stmt = stmt.where(m.base_year == base_year)
    if region_name is not None:
        stmt = stmt.where(m.region_name == region_name)
    if coastal_type is not None:
        stmt = stmt.where(m.coastal_type == coastal_type)
    return list(db.scalars(stmt))
