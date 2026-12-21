"""다음 3개월 입도객 예측 응답 모양 (2026-12-21 홍미경)."""
from pydantic import BaseModel, Field


class BacktestRow(BaseModel):
    year_month: str
    actual: int
    predicted: int
    error_pct: float


class MonthForecast(BaseModel):
    year_month: str
    months_ahead: int = Field(description="자료 마지막 달에서 몇 개월 뒤인지 (1~3)")
    season: str
    predicted: int
    low: int = Field(description="80% 범위 아래 (10번 중 8번은 low~high 안)")
    high: int
    band_pct: float
    accuracy_pct: float = Field(description="예측 정확도(%) = 100 − 최근 12개월 같은 거리 예측의 평균 오차")
    backtest_mape_pct: float
    last_year_actual: int | None
    yoy_pct: float | None = Field(description="작년 같은 달 대비 증감(%)")
    backtest: list[BacktestRow]


class ForecastItem(BaseModel):
    visitor_type: str
    method: str
    months: list[MonthForecast]


class VisitorsForecast(BaseModel):
    base_month: str
    target_months: list[str]
    items: list[ForecastItem]
    note: str
