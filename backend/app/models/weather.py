"""관측소 월별 날씨 ORM 모델 (2026-12-22 최글라라, 언제 왐서 상관분석용 · 쓰는 열만).
열 정의는 db/migrations/versions/0001_baseline.py 와 같음."""
from datetime import date
from decimal import Decimal

from sqlalchemy import CHAR, Date, Double, Integer, Numeric, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class WeatherStation(Base):
    """기상청 제주 관측소 4곳 (184 제주시 · 185 고산 · 188 성산 · 189 서귀포)."""

    __tablename__ = "weather_station"

    station_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    station_name: Mapped[str | None] = mapped_column(Text)
    lat: Mapped[float | None] = mapped_column(Double)
    lon: Mapped[float | None] = mapped_column(Double)


class WeatherStationMonthly(Base):
    """관측소 4곳(제주·고산·성산·서귀포)의 달 날씨."""

    __tablename__ = "weather_station_monthly"

    station_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    year_month: Mapped[str] = mapped_column(CHAR(7), primary_key=True)
    avg_temp_c: Mapped[Decimal | None] = mapped_column(Numeric)
    avg_max_temp_c: Mapped[Decimal | None] = mapped_column(Numeric)
    avg_min_temp_c: Mapped[Decimal | None] = mapped_column(Numeric)
    min_temp_c: Mapped[Decimal | None] = mapped_column(Numeric)
    rain_mm: Mapped[Decimal | None] = mapped_column(Numeric)
    rain_days: Mapped[Decimal | None] = mapped_column(Numeric)
    avg_wind_ms: Mapped[Decimal | None] = mapped_column(Numeric)
    max_gust_ms: Mapped[Decimal | None] = mapped_column(Numeric)
    avg_humidity_pct: Mapped[Decimal | None] = mapped_column(Numeric)
    sunshine_hr: Mapped[Decimal | None] = mapped_column(Numeric)
    heatwave_days: Mapped[Decimal | None] = mapped_column(Numeric)
    tropical_night_days: Mapped[Decimal | None] = mapped_column(Numeric)
    # 2026-12-23 /api/weather 전환 때 추가
    station_name: Mapped[str | None] = mapped_column(Text)
    max_temp_c: Mapped[Decimal | None] = mapped_column(Numeric)
    max_daily_rain_mm: Mapped[Decimal | None] = mapped_column(Numeric)
    discomfort_index: Mapped[Decimal | None] = mapped_column(Numeric)
    apparent_temp_c: Mapped[Decimal | None] = mapped_column(Numeric)
    wbgt_c: Mapped[Decimal | None] = mapped_column(Numeric)


class WeatherStationDaily(Base):
    """관측소 하루 날씨. 화면에는 달로 센 값만 씀 (언제 왐서: 영하인 날 수 ·
    기관 브리핑: 상순 · 중순 · 하순별 비 · 강풍 · 폭염 날 비율, 2026-12-23 홍미경 열 추가)."""

    __tablename__ = "weather_station_daily"

    station_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    obs_date: Mapped[date] = mapped_column(Date, primary_key=True)
    year_month: Mapped[str] = mapped_column(CHAR(7))
    avg_temp_c: Mapped[Decimal | None] = mapped_column(Numeric)
    max_temp_c: Mapped[Decimal | None] = mapped_column(Numeric)
    min_temp_c: Mapped[Decimal | None] = mapped_column(Numeric)
    rain_mm: Mapped[Decimal | None] = mapped_column(Numeric)
    max_gust_ms: Mapped[Decimal | None] = mapped_column(Numeric)


class WeatherMonsoon(Base):
    """해마다 장마 시작·종료일 (기상청 통계)."""

    __tablename__ = "weather_monsoon"

    station_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    # 2026-12-23 /api/weather 전환 때 추가
    station_name: Mapped[str | None] = mapped_column(Text)
    monsoon_days: Mapped[int | None] = mapped_column(Integer)
    monsoon_rain_days: Mapped[int | None] = mapped_column(Integer)
    monsoon_rain_mm: Mapped[Decimal | None] = mapped_column(Numeric)


class WeatherColdwaveDaily(Base):
    """제주(184) 겨울 하루 체감온도 (기상청 한파 자료, 2020-12~ 겨울 달만). 열 정의는 0006_weather_coldwave.py"""

    __tablename__ = "weather_coldwave_daily"

    station_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    obs_date: Mapped[date] = mapped_column(Date, primary_key=True)
    year_month: Mapped[str] = mapped_column(CHAR(7))
    min_windchill_c: Mapped[Decimal | None] = mapped_column(Numeric)   # 따뜻한 날은 빈칸
