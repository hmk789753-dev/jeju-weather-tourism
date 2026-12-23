"""지역 API: 읍면동 목록, 해수욕장, 비짓제주 장소, 연안(해양관광) 방문자 (데이터 담당: 홍미경).
명세: docs/04_API_명세.md

  region_weather_station + marine_region_coastal_type  43개 읍면동 기준표
  beach_info / beach_visitor_yearly                    해수욕장 12곳 시설, 연간 이용객
  visitjeju_place                                      비짓제주 장소 (언급 수, 좌표)
  marine_visitor_monthly                               연안 유형별 월 방문자
  marine_visitor_region_yearly                         읍면동별 연간 방문자 (기준연도: 전년 12월 ~ 그해 11월)

층 구조 (2026-12-23 ORM 전환): 여기는 주소 · 요청 검사만. 계산이 없어 서비스는 두지 않음
  DB 읽기 repositories/region_repository.py · 응답 모양 schemas/region.py
"""
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.common import DEFAULT_END, DEFAULT_START, EndMonth, RegionName, StartMonth, check_range
from app.database import get_db
from app.repositories import region_repository
from app.schemas.region import Beach, BeachYearly, MarineMonthly, MarineYearly, Place, Region

router = APIRouter(prefix="/api/region", tags=["지역 (읍면동·해수욕장·장소·연안)"])
Db = Annotated[Session, Depends(get_db)]

CoastalType = Literal["연안 도시", "연안 어촌", "비연안"]
Sigungu = Annotated[Literal["제주시", "서귀포시"] | None, Query(description="시군 (비우면 전체)")]


def ensure_region(db: Session, region_name: str | None) -> None:
    if region_name is not None and not region_repository.region_exists(db, region_name):
        raise HTTPException(status_code=404, detail=f"없는 읍면동입니다: {region_name}")


@router.get("/list", response_model=list[Region], summary="읍면동 43곳 (연안 유형, 날씨 관측소)")
def region_list(db: Db, sigungu: Sigungu = None):
    return region_repository.list_regions(db, sigungu)


@router.get("/beaches", response_model=list[Beach], summary="해수욕장 12곳 시설 정보")
def beaches(db: Db):
    return region_repository.list_beaches(db)


@router.get("/beaches/yearly", response_model=list[BeachYearly], summary="해수욕장 연간 이용객")
def beaches_yearly(
    db: Db,
    start_year: Annotated[int, Query(ge=2016, le=2026)] = 2021,
    end_year: Annotated[int, Query(ge=2016, le=2026)] = 2025,
    beach_name: Annotated[str | None, Query(description="해수욕장 이름 (비우면 전체)", examples=["협재"])] = None,
):
    if start_year > end_year:
        raise HTTPException(status_code=422, detail="start_year 가 end_year 보다 늦습니다.")
    rows = region_repository.beach_yearly(db, start_year, end_year, beach_name)
    if beach_name and not rows:
        raise HTTPException(status_code=404, detail=f"없는 해수욕장이거나 기간에 자료가 없습니다: {beach_name}")
    return rows


@router.get("/places", response_model=list[Place], summary="비짓제주 장소 (언급 많은 순)")
def places(
    db: Db,
    region_name: RegionName = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 20,
    exclude_transport: Annotated[bool, Query(description="공항·항구 제외 (언급 수가 너무 커서)")] = True,
):
    ensure_region(db, region_name)
    return region_repository.list_places(db, region_name, exclude_transport, limit)


@router.get("/marine/monthly", response_model=list[MarineMonthly], summary="연안 유형별 월 방문자")
def marine_monthly(
    db: Db,
    start: StartMonth = DEFAULT_START,
    end: EndMonth = DEFAULT_END,
    visitor_group: Annotated[
        Literal["제주 전체", "연안 전체", "연안 도시", "연안 어촌", "비연안", "전국 연안"] | None,
        Query(description="구분 (비우면 전체)"),
    ] = None,
):
    check_range(start, end)
    return region_repository.marine_monthly(db, start, end, visitor_group)


@router.get(
    "/marine/yearly",
    response_model=list[MarineYearly],
    summary="읍면동별 연간 방문자 (기준연도: 전년 12월 ~ 그해 11월)",
)
def marine_yearly(
    db: Db,
    base_year: Annotated[int | None, Query(ge=2019, le=2026, description="기준연도 (비우면 전체)")] = None,
    region_name: RegionName = None,
    coastal_type: Annotated[CoastalType | None, Query(description="연안 유형")] = None,
):
    ensure_region(db, region_name)
    return region_repository.marine_yearly(db, base_year, region_name, coastal_type)
