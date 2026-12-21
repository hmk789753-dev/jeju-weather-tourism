"""다음 달 입도객 예측 응답 모양 (2026-12-21 홍미경)."""
from pydantic import BaseModel


class BacktestRow(BaseModel):
    year_month: str
    actual: int
    predicted: int
    error_pct: float


class ForecastItem(BaseModel):
    visitor_type: str
    method: str
    predicted: int
    low: int
    high: int
    band_pct: float
    backtest_mape_pct: float
    last_year_actual: int | None
    backtest: list[BacktestRow]


class VisitorsForecast(BaseModel):
    base_month: str
    target_month: str
    items: list[ForecastItem]
    note: str
