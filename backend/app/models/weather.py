"""관측소 월별 날씨 ORM 모델 (2026-12-22 홍미경, 읽기 전용).

테이블 원본·적재: db/migrations/versions/0001_baseline.py · weather/etl_weather.py (담당 최글라라).
예측(3개월)에 쓰는 열만 적었습니다. Alembic은 ORM 모델을 보지 않아(target_metadata=None) 이 클래스가 표를 바꾸지 않습니다.
"""
from datetime import date

from sqlalchemy import CHAR, Date, Integer, Numeric, SmallInteger, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class WeatherStationMonthly(Base):
    """관측소 4곳(184 제주 · 185 고산 · 188 성산 · 189 서귀포) × 연월 날씨."""

    __tablename__ = "weather_station_monthly"

    station_id: Mapped[int] = mapped_column(Integer, primary_key=True, comment="기상청 관측소 번호")
    year_month: Mapped[str] = mapped_column(CHAR(7), primary_key=True, comment="연월 YYYY-MM")
    station_name: Mapped[str | None] = mapped_column(Text)
    avg_temp_c: Mapped[float | None] = mapped_column(Numeric(5, 1), comment="평균기온 (℃)")
    rain_mm: Mapped[float | None] = mapped_column(Numeric, comment="월 강수량 (mm)")
    rain_days: Mapped[int | None] = mapped_column(SmallInteger, comment="강수일수 (0.1mm 이상)")
    max_gust_ms: Mapped[float | None] = mapped_column(Numeric(5, 1), comment="최대 순간풍속 (m/s)")
    heatwave_days: Mapped[int | None] = mapped_column(SmallInteger, comment="폭염일수 (최고 33℃ 이상)")


class WeatherStationDaily(Base):
    """관측소 하루 날씨 (2026-12-23 홍미경, 기관 브리핑 '날씨 달력' — 상순 · 중순 · 하순 평년). 쓰는 열만.
    #28(최글라라)에도 같은 이름 클래스가 있음 → 병합할 때 열을 합침."""

    __tablename__ = "weather_station_daily"

    station_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    obs_date: Mapped[date] = mapped_column(Date, primary_key=True)
    year_month: Mapped[str | None] = mapped_column(CHAR(7))
    avg_temp_c: Mapped[float | None] = mapped_column(Numeric)
    max_temp_c: Mapped[float | None] = mapped_column(Numeric)
    min_temp_c: Mapped[float | None] = mapped_column(Numeric)
    rain_mm: Mapped[float | None] = mapped_column(Numeric)
    max_gust_ms: Mapped[float | None] = mapped_column(Numeric)
