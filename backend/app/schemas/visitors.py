"""입도객 API 응답 모양 (2026-12-23, routers/visitors.py 에서 옮김)."""
from datetime import date

from pydantic import BaseModel, ConfigDict


class VisitorsMonthly(BaseModel):
    year_month: str
    season: str
    domestic_visitors: int
    foreign_visitors: int
    total_visitors: int
    daily_avg_visitors: float
    foreign_ratio_pct: float | None
    yoy_change_pct: float | None


class VisitorsDaily(BaseModel):
    model_config = ConfigDict(from_attributes=True)   # 계산이 없어 ORM 객체를 그대로 받음

    visit_date: date
    weekday: str
    domestic_visitors: int
    foreign_visitors: int
    total_visitors: int
    is_interpolated: bool


class VisitorsByMonth(BaseModel):
    month: int
    years: int
    avg_daily_visitors: float
    avg_foreign_ratio_pct: float | None
