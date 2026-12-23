"""날씨 API 응답 모양 (2026-12-23, routers/weather.py 에서 옮김)."""
from datetime import date

from pydantic import BaseModel, ConfigDict


class MonthlyValues(BaseModel):
    model_config = ConfigDict(from_attributes=True)   # ORM 객체를 그대로 받음

    avg_temp_c: float | None
    avg_max_temp_c: float | None
    avg_min_temp_c: float | None
    max_temp_c: float | None
    min_temp_c: float | None
    rain_mm: float | None
    max_daily_rain_mm: float | None
    rain_days: int | None
    avg_wind_ms: float | None
    max_gust_ms: float | None
    avg_humidity_pct: float | None
    sunshine_hr: float | None
    heatwave_days: int | None
    tropical_night_days: int | None
    discomfort_index: float | None
    apparent_temp_c: float | None
    wbgt_c: float | None


class Station(BaseModel):
    station_id: int
    station_name: str
    lat: float
    lon: float
    region_count: int


class Region(BaseModel):
    adm_cd: str
    sigungu: str
    region_name: str
    region_type: str
    station_id: int
    station_name: str


class RegionMonthlyKeys(BaseModel):
    year_month: str
    region_name: str
    sigungu: str
    station_name: str


class RegionMonthly(MonthlyValues, RegionMonthlyKeys):  # 응답에서 키 컬럼이 앞에 오도록
    pass


class StationMonthlyKeys(BaseModel):
    year_month: str
    station_id: int
    station_name: str


class StationMonthly(MonthlyValues, StationMonthlyKeys):
    pass


class JejuMonthlyKeys(BaseModel):
    year_month: str
    station_count: int


class JejuMonthly(MonthlyValues, JejuMonthlyKeys):
    # 4곳 평균이라 일수도 소수 (예: 강수일수 6.8일)
    rain_days: float | None
    heatwave_days: float | None
    tropical_night_days: float | None


class Monsoon(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    year: int
    station_id: int
    station_name: str
    start_date: date | None
    end_date: date | None
    monsoon_days: int | None
    monsoon_rain_days: int | None
    monsoon_rain_mm: float | None
