"""계절 API 응답 모양 (2026-12-21 김경철, routers/season.py 에서 옮김). 누게 오맨 · 뭐에 쓰젠이 함께 씀."""
from pydantic import BaseModel


class SeasonValues(BaseModel):
    봄: float | None = None
    여름: float | None = None
    가을: float | None = None
    겨울: float | None = None


class SeasonPoint(BaseModel):
    """계절연도 × 계절 한 점 (공통 모양)."""

    season_year: int
    season: str
    start_month: str
    end_month: str
    months: int
    is_complete: bool


# ── 누게 오맨: 집단별 계절 지수 ──
class SegmentItem(BaseModel):
    name: str
    index: SeasonValues
    share_pct: SeasonValues
    daily_avg: SeasonValues
    spread: float | None
    peak_season: str | None
    low_season: str | None


class SegmentsResponse(BaseModel):
    dim: str
    description: str
    start: str
    end: str
    months_per_season: dict[str, int]
    items: list[SegmentItem]


# ── 누게 오맨: 계절연도별 입도객 추이 ──
class VisitorSeasonPoint(SeasonPoint):
    domestic_daily: float
    foreign_daily: float
    total_daily: float
    foreign_ratio_pct: float | None
    total_yoy_pct: float | None
    foreign_ratio_yoy_pp: float | None
    vs_2019_pct: float | None
    total_visitors: int
    share_pct: float | None
    domestic_share_pct: float | None
    foreign_share_pct: float | None
