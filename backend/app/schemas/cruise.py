"""크루즈 API 응답 모양 (2026-12-23 김경철, routers/season.py 에서 옮김)."""
from pydantic import BaseModel

from app.schemas.season import SeasonPoint


class CruisePoint(SeasonPoint):
    foreign_visitors: int
    cruise_passengers: int
    cruise_share_pct: float | None
    foreign_per_capita_krw: int | None


class CruiseMonth(BaseModel):
    year_month: str
    foreign_visitors: int
    cruise_passengers: int


class CruiseCountry(BaseModel):
    country: str
    cruise_passengers: int
    foreign_visitors: int
    cruise_share_pct: float | None


class CruiseShip(BaseModel):
    ship_name: str
    passengers: int
    foreign_passengers: int
    months: int
    share_pct: float


class CruiseDetailResponse(BaseModel):
    start: str
    end: str
    data_start: str
    data_end: str
    months: list[CruiseMonth]
    all_months: list[CruiseMonth]
    countries: list[CruiseCountry]
    ship_count: int
    ship_passengers: int
    top_ships: list[CruiseShip]
