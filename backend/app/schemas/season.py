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


# ── 누게 오맨: 전국과 비교한 제주 (관광수요 지수, 2026-12-23) ──
class NationalPoint(SeasonPoint):
    jeju: float
    national: float
    diff: float


class NationalItem(BaseModel):
    name: str
    jeju: SeasonValues          # 고른 기간 이 계절 달들의 평균 지수
    national: SeasonValues
    diff: SeasonValues          # 제주 − 전국평균
    trend: list[NationalPoint]  # 계절연도별


class NationalResponse(BaseModel):
    start: str
    end: str
    basis: str
    months_per_season: dict[str, int]
    items: list[NationalItem]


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


class CountryShareItem(BaseModel):
    country: str
    share_pct: float


class CountryShareYear(BaseModel):
    year: int
    start: str
    end: str
    items: list[CountryShareItem]


class CountryShareResponse(BaseModel):
    start: str
    end: str
    default_year: int
    years: list[CountryShareYear]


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
class IndustryAgeItem(BaseModel):
    industry_mid: str
    share_pct: dict[str, float]  # 이 업종 관광소비 중 연령대 몫 (%), 합 100
    diff_pp: dict[str, float]    # 그 시의 관광소비 전체에서 같은 연령대 몫보다 몇 %p 많고 적은지


class IndustryAgeRegion(BaseModel):
    sigungu_name: str
    total_pct: dict[str, float]  # 관광소비 전체에서 연령대 몫 (%)
    items: list[IndustryAgeItem]


class IndustryAgeResponse(BaseModel):
    start: str
    end: str
    basis: str
    months: int
    age_groups: list[str]
    regions: list[IndustryAgeRegion]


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


# ── 뭐에 쓰젠: 늘고 있나 줄고 있나 (관광수요 지수 세부지표, 2026-12-23) ──
class FlowPoint(SeasonPoint):
    value: float


class FlowWord(BaseModel):
    text: str        # "늘고 있어요" · "줄다가 다시 늘고 있어요" …
    direction: int   # 1 늘어남 / -1 줄어듦 / 0 그대로·오르내림
    base_year: int   # 고른 기간의 처음 → 마지막 계절연도
    target_year: int


class FlowItem(BaseModel):
    name: str
    avg: SeasonValues                    # 고른 기간 이 계절 달들의 평균 지수
    flow: dict[str, FlowWord | None]     # 계절마다 (석 달이 다 찬 해가 하나뿐이면 null)
    trend: list[FlowPoint]


class FlowResponse(BaseModel):
    start: str
    end: str
    basis: str
    items: list[FlowItem]


# ── 두 탭 데이터 분석: 추세 · 평소와 다른 달 · 두 해 비교 (2026-12-23) ──
class AnalysisHeadline(BaseModel):
    kind: str   # trend / anomaly / compare
    text: str


class AnalysisPoint(BaseModel):
    season_year: int
    value: float   # 하루 평균 (명 또는 원)
    text: str
    covid: bool


class AnalysisTrend(BaseModel):
    name: str
    text: str        # "늘고 있어요" … (해가 하나뿐이면 빈 글자)
    direction: int
    points: list[AnalysisPoint]


class AnalysisIndustry(BaseModel):
    name: str
    change: float             # 하루 평균이 처음 해보다 늘거나 준 금액 (원)
    change_text: str          # "+0.6억 원"
    change_pct: float | None  # 처음 해에 소비가 없으면 None
    pct_text: str
    points: list[AnalysisPoint]


class AnalysisIndustryTrend(BaseModel):
    who: str                       # 내국인 / 외국인
    total: list[AnalysisPoint]     # 이 계절 전체 하루 평균 (항공운송 제외)
    change_text: str
    up: list[AnalysisIndustry]     # 금액이 많이 늘어난 순
    down: list[AnalysisIndustry]   # 금액이 많이 줄어든 순


class AnalysisUnusual(BaseModel):
    year_month: str
    who: str
    value: str
    expected: str    # 그 해 수준 × 그 달의 계절 높낮이
    diff_pct: float
    text: str
    together: list[str]   # 같은 방향으로 함께 나타난 것 (원인 아님)


class AnalysisAnomaly(BaseModel):
    items: list[AnalysisUnusual]
    more: int            # 화면에 다 싣지 못한 수
    judged_months: int   # 판단할 수 있었던 이 계절 달 수
    note: str


class AnalysisCompareRow(BaseModel):
    name: str
    base: str
    target: str
    change: float | None
    change_text: str
    note: str


class AnalysisCompare(BaseModel):
    years: list[int]     # 고를 수 있는 해 (고른 기간 안, 석 달이 다 찬 이 계절)
    base: int
    target: int
    covid: list[int]
    rows: list[AnalysisCompareRow]
    note: str


class SeasonAnalysisResponse(BaseModel):
    tab: str
    season: str
    start: str
    end: str
    headlines: list[AnalysisHeadline]
    trend: list[AnalysisTrend]
    industries: list[AnalysisIndustryTrend]   # 어떤 업종이 소비를 움직였나 (뭐에 쓰젠만, 해가 하나뿐이면 빈 목록)
    unusual: AnalysisAnomaly
    compare: AnalysisCompare | None
