"""다음 3개월 입도객 예측 응답 모양 (2026-12-21 홍미경)."""
from pydantic import BaseModel, Field


class BacktestRow(BaseModel):
    year_month: str
    actual: int
    predicted: int
    error_pct: float


class MonthForecast(BaseModel):
    year_month: str
    months_ahead: int = Field(description="자료 마지막 달에서 몇 개월 뒤인지")
    months_from_now: int = Field(description="오늘 기준 몇 개월 뒤인지 (1 = 다음 달, 0 = 이번 달, 음수 = 지난 달)")
    pending: bool = Field(description="이미 지났거나 이번 달인데 통계가 아직 안 나온 달 (예측값)")
    season: str
    predicted: int
    low: int = Field(description="예상 범위 아래 (최근 12번 시험 중 9번은 low~high 안)")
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
    base_month: str = Field(description="DB 입도객 마지막 달")
    today: str = Field(description="기준 날짜 (YYYY-MM-DD)")
    target_months: list[str] = Field(description="오늘 기준 다음 달부터 ahead 개월 (카드)")
    pending_months: list[str] = Field(description="마지막 자료 뒤 ~ 이번 달: 통계 발표 전이라 예측값")
    items: list[ForecastItem]
    note: str
    weather: "ForecastWeather | None" = Field(None, description="달별 평년·실제 날씨 · 기상청 전망 · 날씨 시나리오")


# ── 날씨 (2026-12-22) ──
class WeatherValues(BaseModel):
    temp_c: float | None
    rain_mm: float
    rain_days: float
    max_gust_ms: float
    heatwave_days: float


class WeatherNormal(WeatherValues):
    years: str = Field(description="평년 계산에 쓴 해 (예: 2016–2025)")


class WeatherObserved(WeatherValues):
    days: int = Field(description="관측한 날 수")
    days_in_month: int
    complete: bool = Field(description="그 달이 다 끝났는지")
    until: str = Field(description="관측 마지막 날 (YYYY-MM-DD)")


class WeatherOutlook(BaseModel):
    temp: str | None = None
    temp_prob: dict[str, int] | None = None
    rain: str | None = None
    rain_prob: dict[str, int] | None = None


class WeatherScenario(BaseModel):
    condition: str
    label: str
    short: str
    effect_pct: float = Field(description="그 날씨였던 달의 전체 입도객 차이(%p, 2024년 이후)")
    effect_months: int
    chance: str = Field(description="최근 10년 같은 달 중 그 날씨였던 횟수")
    chance_pct: int
    predicted: int = Field(description="전체 예측 × (1 + 효과)")


class WeatherMonth(BaseModel):
    year_month: str
    normal: WeatherNormal
    observed: WeatherObserved | None = Field(None, description="이미 시작된 달의 실제 날씨 (기상청 ASOS API)")
    outlook: WeatherOutlook | None = Field(None, description="기상청 3개월 전망 (손으로 입력)")
    scenarios: list[WeatherScenario]
    happened: list[str] | None = Field(None, description="다 끝난 달: 실제로 일어난 날씨 조건")
    adjusted: int | None = Field(None, description="다 끝난 달: 실제 날씨를 반영한 전체 예측")


class ForecastWeather(BaseModel):
    months: list[WeatherMonth]
    effect_basis: str | None
    outlook_issued: str | None
    note: str


VisitorsForecast.model_rebuild()
