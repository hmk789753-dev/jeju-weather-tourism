"""날씨 API (담당: 최글라라). 명세: docs/04_API_명세.md

테이블 (모두 weather/etl_weather.py 로 적재, 2016-01 ~ 2026-10. API 는 2020-01 ~ 2026-10 월별만 — 2026-12-21)
  weather_station          기상청 제주 관측소 4곳 (184 제주시, 185 고산, 188 성산, 189 서귀포)
  region_weather_station   43개 읍면동 ↔ 가장 가까운 관측소
  weather_region_monthly   읍면동 × 연월 날씨 (가까운 관측소 값). 다른 팀 데이터와 year_month + region_name 으로 연결
  weather_station_monthly  관측소 × 연월 날씨
  weather_station_daily    관측소 × 날짜 날씨 (API 에서는 안 씀)
  weather_monsoon          관측소 × 연도 장마

제주 전체 단위 데이터(입도객 등)와 비교할 때는 /jeju/monthly(관측소 4곳 평균)를 씁니다.
"""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.common import DEFAULT_END, DEFAULT_START, EndMonth, RegionName, StartMonth
from app.data_range import DATA_END_YEAR, DATA_START_YEAR, check_month_range
from app.database import get_db
from app.repositories import weather_repository
from app.schemas.weather import JejuMonthly, Monsoon, Region, RegionMonthly, Station, StationMonthly
from app.services import weather_service

router = APIRouter(prefix="/api/weather", tags=["날씨"])

Db = Annotated[Session, Depends(get_db)]
StationId = Annotated[
    int | None, Query(description="관측소 번호 184 제주시 / 185 고산 / 188 성산 / 189 서귀포 (비우면 전부)")
]
Sigungu = Annotated[str | None, Query(description="제주시 / 서귀포시 (비우면 전부)")]


# ---------------------------------------------------------------------------
# 기준 정보
# ---------------------------------------------------------------------------
@router.get("/stations", response_model=list[Station], summary="기상 관측소 목록 (4곳)")
def stations(db: Db):
    return weather_repository.list_stations(db)


@router.get(
    "/regions",
    response_model=list[Region],
    summary="읍면동 43곳과 연결된 관측소",
    description="읍면동 날씨는 이 표의 가장 가까운 관측소 값을 씁니다.",
)
def regions(db: Db, sigungu: Sigungu = None):
    return weather_repository.list_regions(db, sigungu)


# ---------------------------------------------------------------------------
# 월 단위
# ---------------------------------------------------------------------------
@router.get(
    "/region/monthly",
    response_model=list[RegionMonthly],
    summary="읍면동별 월 날씨",
    description="다른 팀 데이터와 `year_month` + `region_name` 으로 연결하는 기본 API입니다.",
)
def region_monthly(
    db: Db,
    start: StartMonth = DEFAULT_START,
    end: EndMonth = DEFAULT_END,
    region_name: RegionName = None,
    sigungu: Sigungu = None,
):
    check_month_range(start, end)
    rows = weather_repository.region_monthly(db, start, end, region_name, sigungu)
    if region_name and not rows:
        raise HTTPException(status_code=404, detail=f"읍면동 '{region_name}' 이(가) 없습니다.")
    return rows


@router.get("/station/monthly", response_model=list[StationMonthly], summary="관측소별 월 날씨")
def station_monthly(
    db: Db,
    start: StartMonth = DEFAULT_START,
    end: EndMonth = DEFAULT_END,
    station_id: StationId = None,
):
    check_month_range(start, end)
    return weather_repository.station_monthly(db, start, end, station_id)


@router.get(
    "/jeju/monthly",
    response_model=list[JejuMonthly],
    summary="제주 전체 월 날씨 (관측소 4곳 평균)",
    description=(
        "입도객처럼 제주 전체 단위 데이터와 `year_month` 로 비교할 때 씁니다. "
        "모든 값은 관측소 4곳의 평균이고, 최고·최저기온만 4곳 중 최댓값·최솟값입니다."
    ),
)
def jeju_monthly(db: Db, start: StartMonth = DEFAULT_START, end: EndMonth = DEFAULT_END):
    check_month_range(start, end)
    return weather_service.jeju_monthly(weather_repository.jeju_monthly(db, start, end))


# 2026-12-21 최글라라: /station/daily(관측소 일 날씨)는 뺌 — 팀 규칙 "월별 자료만".


# ---------------------------------------------------------------------------
# 장마
# ---------------------------------------------------------------------------
@router.get("/monsoon", response_model=list[Monsoon], summary="연도별 장마 기간·강수량")
def monsoon(
    db: Db,
    start_year: Annotated[int, Query(ge=DATA_START_YEAR, le=DATA_END_YEAR)] = 2021,
    end_year: Annotated[int, Query(ge=DATA_START_YEAR, le=DATA_END_YEAR)] = 2025,
    station_id: StationId = None,
):
    if start_year > end_year:
        raise HTTPException(status_code=422, detail="start_year 가 end_year 보다 늦습니다.")
    return weather_repository.monsoon(db, start_year, end_year, station_id)
