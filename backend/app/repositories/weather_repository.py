"""날씨 조회 (2026-12-22 홍미경 · 12-23 최글라라: /api/weather 전환). ORM(select)으로 읽기만 합니다."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import RegionWeatherStation, WeatherMonsoon, WeatherRegionMonthly, WeatherStation, WeatherStationMonthly

# 월 날씨 값 17개 (표의 열 이름 = 응답 이름)
MONTHLY_VALUES = [
    "avg_temp_c", "avg_max_temp_c", "avg_min_temp_c", "max_temp_c", "min_temp_c",
    "rain_mm", "max_daily_rain_mm", "rain_days",
    "avg_wind_ms", "max_gust_ms", "avg_humidity_pct", "sunshine_hr",
    "heatwave_days", "tropical_night_days", "discomfort_index", "apparent_temp_c", "wbgt_c",
]


def list_monthly(db: Session) -> list[WeatherStationMonthly]:
    """관측소 4곳의 월별 날씨 전체 (오래된 달부터)."""
    stmt = select(WeatherStationMonthly).order_by(WeatherStationMonthly.year_month, WeatherStationMonthly.station_id)
    return list(db.scalars(stmt))


def list_stations(db: Session) -> list[dict]:
    """관측소 4곳과 연결된 읍면동 수."""
    s, r = WeatherStation, RegionWeatherStation
    stmt = (
        select(s.station_id, s.station_name, s.lat, s.lon, func.count(r.adm_cd).label("region_count"))
        .outerjoin(r, r.station_id == s.station_id)
        .group_by(s.station_id, s.station_name, s.lat, s.lon)
        .order_by(s.station_id)
    )
    return [dict(x) for x in db.execute(stmt).mappings()]


def list_regions(db: Session, sigungu: str | None) -> list[dict]:
    """읍면동과 연결된 관측소."""
    s, r = WeatherStation, RegionWeatherStation
    stmt = (
        select(r.adm_cd, r.sigungu, r.region_name, r.region_type, r.station_id, s.station_name)
        .join(s, s.station_id == r.station_id)
        .order_by(r.sigungu, r.adm_cd)
    )
    if sigungu is not None:
        stmt = stmt.where(r.sigungu == sigungu)
    return [dict(x) for x in db.execute(stmt).mappings()]


def region_monthly(db: Session, start: str, end: str, region_name: str | None, sigungu: str | None) -> list[WeatherRegionMonthly]:
    """읍면동별 월 날씨 (start ~ end, 포함)."""
    w = WeatherRegionMonthly
    stmt = select(w).where(w.year_month.between(start, end)).order_by(w.year_month, w.sigungu, w.adm_cd)
    if region_name is not None:
        stmt = stmt.where(w.region_name == region_name)
    if sigungu is not None:
        stmt = stmt.where(w.sigungu == sigungu)
    return list(db.scalars(stmt))


def station_monthly(db: Session, start: str, end: str, station_id: int | None) -> list[WeatherStationMonthly]:
    """관측소별 월 날씨 (start ~ end, 포함)."""
    w = WeatherStationMonthly
    stmt = select(w).where(w.year_month.between(start, end)).order_by(w.year_month, w.station_id)
    if station_id is not None:
        stmt = stmt.where(w.station_id == station_id)
    return list(db.scalars(stmt))


def jeju_monthly(db: Session, start: str, end: str) -> list[dict]:
    """달마다 관측소 4곳 평균 (최고기온은 최댓값, 최저기온은 최솟값). 반올림은 서비스에서."""
    w = WeatherStationMonthly
    how = {"max_temp_c": func.max, "min_temp_c": func.min}
    values = [how.get(c, func.avg)(getattr(w, c)).label(c) for c in MONTHLY_VALUES]
    stmt = (
        select(w.year_month, func.count().label("station_count"), *values)
        .where(w.year_month.between(start, end))
        .group_by(w.year_month)
        .order_by(w.year_month)
    )
    return [dict(x) for x in db.execute(stmt).mappings()]


def monsoon(db: Session, start_year: int, end_year: int, station_id: int | None) -> list[WeatherMonsoon]:
    """해마다 관측소별 장마."""
    m = WeatherMonsoon
    stmt = select(m).where(m.year.between(start_year, end_year)).order_by(m.year, m.station_id)
    if station_id is not None:
        stmt = stmt.where(m.station_id == station_id)
    return list(db.scalars(stmt))
