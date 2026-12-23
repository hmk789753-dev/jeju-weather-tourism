"""지역 API 응답 모양 (2026-12-23, routers/region.py 에서 옮김)."""
from pydantic import BaseModel, ConfigDict


class Region(BaseModel):
    adm_cd: str
    sigungu: str
    region_name: str
    region_type: str | None
    coastal_type: str | None
    station_id: int


class Beach(BaseModel):
    model_config = ConfigDict(from_attributes=True)   # 계산이 없어 ORM 객체를 그대로 받음

    beach_name: str
    sigungu: str
    region_name: str
    sand_area_m2: int | None
    sand_length_m: int | None
    toilet_count: int | None
    shower_count: int | None
    water_fountain_count: int | None
    parking_spaces: int | None


class BeachYearly(BaseModel):
    model_config = ConfigDict(from_attributes=True)   # 계산이 없어 ORM 객체를 그대로 받음

    year: int
    beach_name: str
    region_name: str
    visitors: int | None
    is_missing: bool
    is_approx: bool


class Place(BaseModel):
    place_name: str
    mention_count: int
    sigungu: str | None
    region_name: str | None
    lat: float | None
    lon: float | None
    road_address: str | None


class MarineMonthly(BaseModel):
    model_config = ConfigDict(from_attributes=True)   # 계산이 없어 ORM 객체를 그대로 받음

    year_month: str
    visitor_group: str
    region_count: int | None
    avg_visitors: float | None
    total_visitors: int | None


class MarineYearly(BaseModel):
    model_config = ConfigDict(from_attributes=True)   # 계산이 없어 ORM 객체를 그대로 받음

    base_year: int
    period_start: str
    period_end: str
    sigungu: str
    region_name: str
    coastal_type: str | None
    visitors: int
