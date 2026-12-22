"""관측소 월별 날씨 ORM 모델 (2026-12-22 최글라라, 쓰는 열만). 열 정의는 db/migrations/versions/0001_baseline.py 와 같음."""
from decimal import Decimal

from sqlalchemy import CHAR, Integer, Numeric, SmallInteger
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class WeatherStationMonthly(Base):
    """관측소 4곳(184 제주 · 185 고산 · 188 성산 · 189 서귀포)의 달 날씨."""

    __tablename__ = "weather_station_monthly"

    station_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    year_month: Mapped[str] = mapped_column(CHAR(7), primary_key=True)
    avg_temp_c: Mapped[Decimal | None] = mapped_column(Numeric(5, 1))
    rain_mm: Mapped[Decimal | None] = mapped_column(Numeric(6, 1))
    rain_days: Mapped[int | None] = mapped_column(SmallInteger)
    max_gust_ms: Mapped[Decimal | None] = mapped_column(Numeric(5, 1))
    heatwave_days: Mapped[int | None] = mapped_column(SmallInteger)
