"""날씨 × 일별 관광 소비 API 응답 모양 (2026-12-23 김경철, routers/analysis_spending.py 에서 옮김)."""
from datetime import date

from pydantic import BaseModel


class IndustryEffect(BaseModel):
    industry_large: str
    industry_mid: str
    hit_days: int
    other_days: int
    avg_daily_krw: int
    hit_vs_expected_pct: float | None
    other_vs_expected_pct: float | None
    difference_pct: float | None
    reliable: bool


class SpendingConditionEffect(BaseModel):
    condition: str
    description: str
    visitor_type: str
    station_id: int
    start_date: date
    end_date: date
    total: IndustryEffect | None
    industries: list[IndustryEffect]


class RainLevel(BaseModel):
    level: str
    label: str
    day_count: int
    total_pct: float | None
    outdoor_pct: float | None
    indoor_pct: float | None
    lodging_pct: float | None
    reliable: bool


class RainProfile(BaseModel):
    by: str
    visitor_type: str
    station_id: int
    start_date: date
    end_date: date
    groups: dict[str, list[str]]
    levels: list[RainLevel]
