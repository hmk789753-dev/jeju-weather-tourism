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
    rank_all: int | None = None   # 2026-12-22: 제주 전체 관광지 중 순위 (같은 계절·기간 검색 수)


class RegionResponse(BaseModel):
    region_name: str
    sigungu: str | None
    coastal_type: str | None
    season: str
    search_share_pct: float | None
    search_rank: int | None = None    # 2026-12-22: 읍면동 중 검색 비중 순위 (검색된 읍면동만)
    region_count: int | None = None   # 순위를 매긴 읍면동 수
    spots: list[RegionSpot]
    kind_share: dict[str, float]
    weather: dict[str, float | None]
    monthly: list[dict[str, Any]] = []   # 2026-12-22: 달마다 이 지역 검색 비중 · 내비 도착 · 기온 · 강수량 (관심 × 날씨 그래프)
    # 2026-12-22: 읍면동 43곳 모두 자료가 있게 — 검색 Top 30에 든 관광지가 없는 동네도 비어 보이지 않게
    arrivals: dict[str, Any] | None = None   # 내비 도착 수 {total, rank, count} (읍면동 43곳 중 순위)
    center_spots: list[dict[str, Any]] = []   # 내비 동선 중심 관광지 Top 100에 든 이 동네 관광지 (평균 순위 순)
    center_scope: str | None = None           # 'season' = 고른 계절 달 · 'period' = 그 계절에 없어 기간 전체 달
