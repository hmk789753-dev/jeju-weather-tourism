"""날씨 × 관광 결합 분석 API (담당: 최글라라). 명세: docs/04_API_명세.md

다른 API의 결과를 이어 붙이지 않고, DB에서 테이블끼리 바로 JOIN 합니다.

비교 방법: "같은 달 평균 대비"
  관광객·매출은 계절 영향이 커서 그대로 날씨와 비교하면 "8월은 덥고 사람이 많다" 같은 계절 효과만 보입니다.
  그래서 각 값을 '조회 기간 안의 같은 월(예: 모든 8월) 평균'과 비교한 차이(편차)로 바꾼 뒤 날씨 편차와 비교합니다.

자료: 2020-01 ~ 2026-10 월별만 (2026-12-21, 일 단위 API 삭제). 그 밖의 기간은 422.
주의: 2020~2023년은 코로나 구간이라 연도별 수준 차이가 남습니다.

층: URL·검사는 여기, SQL 은 repositories/analysis_repository.py, 해석 문장은 services/analysis_service.py (2026-12-22).
"""
from typing import Annotated, Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.common import DEFAULT_END, DEFAULT_START, EndMonth, RegionName, StartMonth
from app.data_range import check_month_range, check_two_years
from app.db import get_conn
from app.repositories import analysis_repository as repo
from app.repositories.analysis_repository import pct  # noqa: F401  (analysis_spending.py 가 여기서 가져감)
from app.services.analysis_service import describe

router = APIRouter(prefix="/api/analysis", tags=["분석 (날씨 × 관광)"])

Conn = Annotated[psycopg.Connection, Depends(get_conn)]

# ---------------------------------------------------------------------------
# 1. 월별 입도객 × 제주 날씨
# ---------------------------------------------------------------------------
class VisitorsMonthly(BaseModel):
    year_month: str
    avg_temp_c: float | None
    rain_mm: float | None
    rain_days: float | None
    heatwave_days: float | None
    max_gust_ms: float | None
    total_visitors: int
    domestic_visitors: int
    foreign_visitors: int
    daily_avg_visitors: float
    visitors_vs_month_avg_pct: float | None
    rain_vs_month_avg_mm: float | None


@router.get(
    "/visitors/monthly",
    response_model=list[VisitorsMonthly],
    summary="월별 입도객과 제주 날씨",
    description=(
        "입도객(visitor_island_monthly)과 제주 전체 날씨(관측소 4곳 평균)를 `year_month`로 합칩니다. "
        "`visitors_vs_month_avg_pct`: 일평균 입도객이 조회 기간 안 같은 월 평균보다 몇 % 많은지/적은지. "
        "`rain_vs_month_avg_mm`: 강수량이 같은 월 평균보다 몇 mm 많은지. 기간이 1년 이하면 비교 대상이 없어 0이 됩니다."
    ),
)
def visitors_monthly(conn: Conn, start: StartMonth = DEFAULT_START, end: EndMonth = DEFAULT_END):
    check_month_range(start, end)
    return repo.visitors_monthly(conn, start, end)


# ---------------------------------------------------------------------------
# 2. 읍면동별 카드 매출 × 읍면동 날씨
# ---------------------------------------------------------------------------
class RegionSpendingMonthly(BaseModel):
    year_month: str
    region_name: str
    sigungu: str
    avg_temp_c: float | None
    rain_mm: float | None
    rain_days: int | None
    heatwave_days: int | None
    sales_krw: int
    sales_vs_month_avg_pct: float | None


@router.get(
    "/region/spending/monthly",
    response_model=list[RegionSpendingMonthly],
    summary="읍면동별 월 카드 매출과 날씨",
    description=(
        "카드 매출(card_region_industry_sales, 업종 합계)과 읍면동 날씨(weather_region_monthly)를 "
        "`year_month` + `region_name`으로 합칩니다. "
        "`sales_vs_month_avg_pct`: 같은 읍면동의 같은 월 평균보다 매출이 몇 % 많은지/적은지."
    ),
)
def region_spending_monthly(
    conn: Conn,
    start: StartMonth = DEFAULT_START,
    end: EndMonth = DEFAULT_END,
    region_name: RegionName = None,
    consumer_type: Annotated[
        str | None, Query(description="도민 / 내국인 관광객 (비우면 합계)")
    ] = None,
):
    check_month_range(start, end)
    rows = repo.region_spending_monthly(conn, start, end, region_name, consumer_type)
    if region_name and not rows:
        raise HTTPException(status_code=404, detail=f"읍면동 '{region_name}' 의 데이터가 없습니다.")
    return rows


# ---------------------------------------------------------------------------
# 3. 상관계수: 날씨가 관광 지표와 함께 움직이는 정도
# ---------------------------------------------------------------------------
WeatherMetric = Literal[
    "rain_mm", "rain_days", "avg_temp_c", "heatwave_days", "tropical_night_days", "max_gust_ms", "discomfort_index"
]
TargetMetric = Literal[
    "visitors", "domestic_visitors", "foreign_visitors", "card_sales",
    "night_spending_ratio", "bccard_leisure", "bccard_lodging", "bccard_food", "bccard_resident",
    "tour_spending_domestic", "tour_spending_foreign",
]

class Correlation(BaseModel):
    weather: str
    target: str
    region_name: str | None
    start: str
    end: str
    n: int
    r_raw: float | None
    r_seasonal_adjusted: float | None
    interpretation: str


@router.get(
    "/correlation",
    response_model=Correlation,
    summary="날씨와 관광 지표의 상관계수",
    description=(
        "`r_raw`: 값을 그대로 비교한 상관계수 (계절 효과가 섞임). "
        "`r_seasonal_adjusted`: 둘 다 '같은 월 평균 대비 편차'로 바꾼 뒤의 상관계수 (날씨 영향 판단에 이 값을 씀). "
        "-1~1이고 0에 가까울수록 관계가 약합니다. 기간은 24개월 이상이어야 합니다. "
        "연도별 수준 차이(예: 2020~2023 코로나 구간)는 빠지지 않으니, 그 시기와 겹치는 지표(폭염 등)는 해석에 주의하세요. "
        "`target=card_sales`일 때 `region_name`을 주면 그 읍면동, 안 주면 43곳 전체(읍면동×월)로 계산합니다. "
        "소비 지표(`night_spending_ratio`: 내국인 야간 소비 비율, `bccard_leisure`·`bccard_lodging`·`bccard_food`: "
        "내국인 관광객 BC카드 여가·숙박·음식점업 소비, `bccard_resident`: 도민 BC카드 소비, "
        "`tour_spending_domestic`·`tour_spending_foreign`: 데이터랩 내국인·외국인 관광 총소비)는 제주 전체 날씨와 비교합니다."
    ),
)
def correlation(
    conn: Conn,
    weather: Annotated[WeatherMetric, Query(description="날씨 지표")] = "rain_days",
    target: Annotated[TargetMetric, Query(description="관광 지표")] = "visitors",
    start: StartMonth = DEFAULT_START,
    end: EndMonth = DEFAULT_END,
    region_name: RegionName = None,
):
    check_month_range(start, end)
    check_two_years(start, end)
    if region_name and target != "card_sales":
        raise HTTPException(status_code=422, detail="region_name 은 target=card_sales 일 때만 쓸 수 있습니다.")

    r = repo.correlation(conn, weather, target, start, end, region_name)
    return {
        "weather": weather, "target": target, "region_name": region_name, "start": start, "end": end,
        **r, "interpretation": describe(r["r_seasonal_adjusted"], weather, target),
    }


# 2026-12-21 최글라라: 일 단위 API(날씨 조건별 일 입도객 · 일별 소비 · 조건별 일 소비)는 뺌.
# 팀 규칙 "월별 자료만" (월 자료를 날로 쪼개거나 일별 자료를 섞지 않음). 날씨 조건 효과는 /api/season/weather-impact (월 단위).

# 날씨 조건 목록 — 김경철 analysis_spending.py(일 소비 × 날씨)가 가져다 써서 상수만 남김
CONDITIONS = {
    # 이름: (설명, SQL 조건) — 고정 목록이라 SQL에 넣어도 안전
    "rain": ("비 온 날 (강수 1mm 이상)", "w.rain_mm >= 1"),
    "heavy_rain": ("많은 비 (강수 30mm 이상)", "w.rain_mm >= 30"),
    "strong_wind": ("강풍 (최대 순간풍속 20m/s 이상)", "w.max_gust_ms >= 20"),
    "heat": ("폭염 (최고기온 33℃ 이상)", "w.max_temp_c >= 33"),
}
