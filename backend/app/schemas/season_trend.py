"""언제 왐서 · 어디 감나 응답 모양 (2026-12-22 최글라라, routers/season_trend.py 에서 옮김)."""
from typing import Any

from pydantic import BaseModel


class SeasonRow(BaseModel):
    season_year: int
    season: str
    per_day: int
    foreign_pct: float
    share_pct: float | None
    vs_prev_pct: float | None
    is_partial: bool
    is_covid: bool


class WhenResponse(BaseModel):
    season: str
    period: list[str]
    summary: list[SeasonRow]
    monthly: list[dict[str, Any]]
    weather: dict[str, dict[str, float]]
    recent: list[int]


class RegionSpot(BaseModel):
    name: str
    kind: str
    search: int
    rank_in_region: int


class RegionResponse(BaseModel):
    region_name: str
    sigungu: str | None
    coastal_type: str | None
    season: str
    search_share_pct: float | None
    spots: list[RegionSpot]
    kind_share: dict[str, float]
    weather: dict[str, float | None]
    monthly: list[dict[str, Any]] = []   # 2026-12-22: 달마다 이 지역 검색 비중 · 기온 · 강수량 (관심 × 날씨 그래프)
