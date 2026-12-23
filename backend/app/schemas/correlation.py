"""날씨 × 입도객 상관분석 API 응답 모양 (2026-12-22 최글라라). GET /api/season/correlation — 언제 왐서."""
from pydantic import BaseModel


class SeasonCorr(BaseModel):
    n: int                              # 그 계절에서 짝지은 달 수
    raw: float | None = None            # 그 계절 달만으로 낸 r
    same_month: float | None = None     # 같은 달(다른 해)끼리 비교한 r
    chance: float | None = None         # 이보다 0 에 가까우면 우연일 수 있는 크기


class Factor(BaseModel):
    key: str
    label: str
    unit: str
    values: list[float | None]          # months 순서대로 (관측소 4곳 평균)
    by_season: dict[str, SeasonCorr]    # 이 날씨를 보는 계절만 (예: 폭염일은 여름만). 4계절 공통 날씨는 '전체'(모든 달) 도 있음


class CorrelationResponse(BaseModel):
    period: list[str]
    months: list[str]
    visitors: list[float | None]        # 전체 입도객 (내국인 + 외국인)
    factors: list[Factor]
