"""읍면동 정보 테이블 ORM 모델 (2026-12-21 최글라라). 열 정의는 db/migrations/versions/0001_baseline.py 와 같음."""
from sqlalchemy import CHAR, Integer, Numeric, SmallInteger, Text, VARCHAR
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class RegionWeatherStation(Base):
    """제주 43개 읍면동과 가장 가까운 기상 관측소 연결표."""

    __tablename__ = "region_weather_station"

    adm_cd: Mapped[str] = mapped_column(VARCHAR(10), primary_key=True, comment="행정동 코드")
    sigungu: Mapped[str | None] = mapped_column(Text, comment="시 (제주시 / 서귀포시)")
    region_name: Mapped[str | None] = mapped_column(Text, comment="읍면동 이름")
    region_type: Mapped[str | None] = mapped_column(Text, comment="읍면 / 동")
    station_id: Mapped[int | None] = mapped_column(Integer, comment="기상청 관측소 번호")


class MarineRegionCoastalType(Base):
    """제주 43개 읍면동의 연안 구분 (연안 도시 / 연안 어촌 / 비연안)."""

    __tablename__ = "marine_region_coastal_type"

    region_name: Mapped[str] = mapped_column(Text, primary_key=True, comment="읍면동 이름")
    sigungu: Mapped[str | None] = mapped_column(Text, comment="행정시")
    coastal_type: Mapped[str | None] = mapped_column(Text, comment="연안 구분")


class DimRegion(Base):
    """제주 읍면동 43곳 기준표 (2026-12-22 추가)."""

    __tablename__ = "dim_region"

    adm_cd: Mapped[str] = mapped_column(VARCHAR(10), primary_key=True)
    region_name: Mapped[str | None] = mapped_column(Text)
    sigungu: Mapped[str | None] = mapped_column(Text)


class WeatherRegionMonthly(Base):
    """읍면동마다 가까운 관측소의 달 날씨 (2026-12-22 추가, 쓰는 열만)."""

    __tablename__ = "weather_region_monthly"

    year_month: Mapped[str] = mapped_column(CHAR(7), primary_key=True)
    adm_cd: Mapped[str] = mapped_column(VARCHAR(10), primary_key=True)
    month: Mapped[int | None] = mapped_column(SmallInteger)
    region_name: Mapped[str | None] = mapped_column(Text)
    avg_temp_c: Mapped[float | None] = mapped_column(Numeric(5, 1))
    rain_mm: Mapped[float | None] = mapped_column(Numeric(6, 1))
    # 2026-12-23 /api/weather 전환 때 추가
    sigungu: Mapped[str | None] = mapped_column(Text)
    station_name: Mapped[str | None] = mapped_column(Text)
    avg_max_temp_c: Mapped[float | None] = mapped_column(Numeric(5, 1))
    avg_min_temp_c: Mapped[float | None] = mapped_column(Numeric(5, 1))
    max_temp_c: Mapped[float | None] = mapped_column(Numeric(5, 1))
    min_temp_c: Mapped[float | None] = mapped_column(Numeric(5, 1))
    avg_wind_ms: Mapped[float | None] = mapped_column(Numeric(5, 1))
    max_gust_ms: Mapped[float | None] = mapped_column(Numeric(5, 1))
    avg_humidity_pct: Mapped[float | None] = mapped_column(Numeric(5, 1))
    max_daily_rain_mm: Mapped[float | None] = mapped_column(Numeric(6, 1))
    sunshine_hr: Mapped[float | None] = mapped_column(Numeric(6, 1))
    rain_days: Mapped[int | None] = mapped_column(SmallInteger)
    heatwave_days: Mapped[int | None] = mapped_column(SmallInteger)
    tropical_night_days: Mapped[int | None] = mapped_column(SmallInteger)
    discomfort_index: Mapped[float | None] = mapped_column(Numeric(5, 2))
    apparent_temp_c: Mapped[float | None] = mapped_column(Numeric(5, 2))
    wbgt_c: Mapped[float | None] = mapped_column(Numeric(5, 2))


class NavigationArrivalRegionMonthly(Base):
    """읍면동마다 달 내비게이션 도착 수 (차량, 제주관광공사) — 2026-12-22 추가."""

    __tablename__ = "ijto_navigation_arrival_region_monthly"

    year_month: Mapped[str] = mapped_column(CHAR(7), primary_key=True)
    adm_cd: Mapped[str] = mapped_column(VARCHAR(10), primary_key=True)
    region_name: Mapped[str | None] = mapped_column(Text)
    arrivals: Mapped[int | None] = mapped_column(Integer)
