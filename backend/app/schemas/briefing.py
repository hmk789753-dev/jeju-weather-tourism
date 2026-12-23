"""기관 브리핑 응답 모양 (2026-12-23 홍미경)."""
from pydantic import BaseModel, Field


class Risk(BaseModel):
    kind: str = Field(description="wind(강풍) · rain(비 잦음) · heat(폭염) · cold(추위)")
    label: str


class Festival(BaseModel):
    kind: str = Field(description="outdoor(야외 행사 추천) · indoor(실내 · 야간 행사 추천) · busy(이미 붐빔)")
    label: str


class BriefMonth(BaseModel):
    year_month: str
    season: str
    predicted: int = Field(description="예측 입도객 (전체, 명)")
    low: int
    high: int
    daily_avg: int = Field(description="예측 하루 평균 입도객")
    yoy_pct: float | None = Field(description="작년 같은 달 대비 (%)")
    accuracy_pct: float
    vs_usual_pct: float | None = Field(description="평소(최근 3년 하루 평균) 대비 붐빔 (%) — 예측 하루 평균으로 비교")
    level: str | None = Field(description="붐빔(+5% 이상) · 보통 · 한산(−5% 이하)")
    risks: list[Risk] = Field(description="그 달 평년 날씨 위험")
    festival: Festival | None


class MonthProfile(BaseModel):
    month: int
    crowd_pct: float = Field(description="최근 3년 그 달 하루 평균 입도객이 1년 하루 평균보다 몇 % 많은지")
    rain_days: float | None
    temp_c: float | None
    heatwave_days: float | None
    kind: str
    label: str


class FestivalPick(MonthProfile):
    year_month: str


class Peak(BaseModel):
    year_month: str = Field(description="예측 기간 뒤 처음 오는 성수기 달")
    crowd_pct: float
    prepare_by: str = Field(description="인력 · 안전 준비를 마칠 달 (성수기 2개월 전)")


class Briefing(BaseModel):
    today: str
    base_month: str = Field(description="입도객 자료 마지막 달")
    usual_years: str | None = Field(description="평소 기준 해 (예: 2023–2025)")
    usual_daily: int | None = Field(description="평소(최근 3년) 하루 평균 입도객")
    months: list[BriefMonth] = Field(description="다음 3개월 (오늘 기준)")
    festival_pick: FestivalPick | None = Field(description="다음 3개월 중 행사 추천 달")
    festival_calendar: list[MonthProfile] = Field(description="1~12월 행사 적합도")
    peak: Peak | None
    note: str
