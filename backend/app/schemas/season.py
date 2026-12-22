"""계절 API 응답 모양 (2026-12-21~22 김경철, routers/season.py 에서 옮김). 누게 오맨 · 뭐에 쓰젠이 함께 씀."""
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
    total_visitors: int
    share_pct: float | None
    domestic_share_pct: float | None
    foreign_share_pct: float | None


# ── 뭐에 쓰젠: 업종별 소비 계절 지수 (2026-12-22 routers/season.py 에서 옮김) ──
class IndustrySeasonItem(BaseModel):
    industry_large: str
    industry_mid: str | None
    index: SeasonValues
    daily_avg_krw: SeasonValues
    avg_daily_krw: int
    spread: float | None
    peak_season: str | None
    low_season: str | None
    reliable: bool


class IndustrySeasonResponse(BaseModel):
    visitor_type: str
    by: str
    start: str
    end: str
    months_per_season: dict[str, int]
    total: IndustrySeasonItem
    items: list[IndustrySeasonItem]


# ── 뭐에 쓰젠: 관광객 vs 도민 (BC카드) ──
class ConsumerItem(BaseModel):
    consumer_type: str
    index: SeasonValues
    daily_avg_krw: SeasonValues
    spread: float | None
    peak_season: str | None
    low_season: str | None


class ConsumerResponse(BaseModel):
    industry_name: str | None
    start: str
    end: str
    months_per_season: dict[str, int]
    items: list[ConsumerItem]


# ── 뭐에 쓰젠: 외국인 카드 소비 국가별 ──
class CountrySpendItem(BaseModel):
    country: str
    spending_krw: SeasonValues
    daily_avg_krw: SeasonValues
    share_pct: SeasonValues
    per_use_krw: SeasonValues
    industry_share_pct: dict[str, SeasonValues]


class CountrySpendResponse(BaseModel):
    start: str
    end: str
    industries: list[str]
    months_per_season: dict[str, int]
    items: list[CountrySpendItem]


# ── 뭐에 쓰젠: 1인당 소비 ──
class PerVisitorSeason(BaseModel):
    season: str
    domestic_krw: int
    foreign_krw: int


class PerVisitorPoint(SeasonPoint):
    domestic_krw: int | None
    foreign_krw: int | None


class PerVisitorResponse(BaseModel):
    start: str
    end: str
    seasons: list[PerVisitorSeason]
    trend: list[PerVisitorPoint]


# ── 뭐에 쓰젠: 계절연도별 소비 추이 ──
class SpendingSeasonPoint(SeasonPoint):
    spending_krw: int
    daily_avg_krw: int
    share_pct: float | None
    yoy_pct: float | None


# ── 뭐에 쓰젠: 소비 변화 분해 ──
class DecomposeItem(BaseModel):
    season: str
    visitor_type: str
    base_range: str
    target_range: str
    spending_change_pct: float
    visitors_change_pct: float
    per_capita_change_pct: float
    price_change_pct: float | None
    real_per_capita_change_pct: float | None
    real_spending_change_pct: float | None
    base_per_capita_krw: int
    target_per_capita_krw: int


class DecomposeResponse(BaseModel):
    base_year: int
    target_year: int
    price_note: str
    items: list[DecomposeItem]


# ── 뭐에 쓰젠: 연령별 관광소비 비중 (2026-12-22) ──
class AgeSpendItem(BaseModel):
    age_group: str
    share_pct: SeasonValues      # 계절마다 관광소비 중 이 연령대 몫 (%)
    avg_pct: float | None        # 자료 있는 계절들의 평균
    diff_pp: SeasonValues        # 평균보다 몇 %p 많고 적은지


class AgeSpendResponse(BaseModel):
    start: str
    end: str
    basis: str
    months_per_season: dict[str, int]
    items: list[AgeSpendItem]

