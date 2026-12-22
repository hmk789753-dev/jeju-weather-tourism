"""관측소 월별 날씨 조회 (2026-12-22 홍미경). ORM(select)으로 읽기만 합니다."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import WeatherStationMonthly


def list_monthly(db: Session) -> list[WeatherStationMonthly]:
    """관측소 4곳의 월별 날씨 전체 (오래된 달부터)."""
    stmt = select(WeatherStationMonthly).order_by(WeatherStationMonthly.year_month, WeatherStationMonthly.station_id)
    return list(db.scalars(stmt))
