"""지역 API: 읍면동 목록, 해수욕장, 비짓제주 장소, 연안(해양관광) 방문자 (데이터 담당: 홍미경).
명세: docs/04_API_명세.md

  region_weather_station + marine_region_coastal_type  43개 읍면동 기준표
  beach_info / beach_visitor_yearly                    해수욕장 12곳 시설, 연간 이용객
  visitjeju_place                                      비짓제주 장소 (언급 수, 좌표)
  marine_visitor_monthly                               연안 유형별 월 방문자
  marine_visitor_region_yearly                         읍면동별 연간 방문자 (기준연도: 전년 12월 ~ 그해 11월)
"""
from typing import Annotated, Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.common import DEFAULT_END, DEFAULT_START, EndMonth, RegionName, StartMonth, check_range
from app.db import get_conn

router = APIRouter(prefix="/api/region", tags=["지역 (읍면동·해수욕장·장소·연안)"])
Conn = Annotated[psycopg.Connection, Depends(get_conn)]

CoastalType = Literal["연안 도시", "연안 어촌", "비연안"]
Sigungu = Annotated[Literal["제주시", "서귀포시"] | None, Query(description="시군 (비우면 전체)")]


def ensure_region(conn: psycopg.Connection, region_name: str | None) -> None:
    if region_name is None:
        return
    found = conn.execute(
        "SELECT 1 FROM region_weather_station WHERE region_name = %(r)s", {"r": region_name}
    ).fetchone()
    if not found:
        raise HTTPException(status_code=404, detail=f"없는 읍면동입니다: {region_name}")


class Region(BaseModel):
    adm_cd: str
    sigungu: str
    region_name: str
    region_type: str | None
    coastal_type: str | None
    station_id: int


@router.get("/list", response_model=list[Region], summary="읍면동 43곳 (연안 유형, 날씨 관측소)")
def region_list(conn: Conn, sigungu: Sigungu = None):
    return conn.execute(
        """
        SELECT r.adm_cd, r.sigungu, r.region_name, r.region_type, m.coastal_type, r.station_id
        FROM region_weather_station r
        LEFT JOIN marine_region_coastal_type m USING (region_name)
        WHERE %(sg)s::text IS NULL OR r.sigungu = %(sg)s
        ORDER BY r.adm_cd
        """,
        {"sg": sigungu},
    ).fetchall()


class Beach(BaseModel):
    beach_name: str
    sigungu: str
    region_name: str
    sand_area_m2: int | None
    sand_length_m: int | None
    toilet_count: int | None
    shower_count: int | None
    water_fountain_count: int | None
    parking_spaces: int | None


@router.get("/beaches", response_model=list[Beach], summary="해수욕장 12곳 시설 정보")
def beaches(conn: Conn):
    return conn.execute("SELECT * FROM beach_info ORDER BY sigungu, beach_name").fetchall()


class BeachYearly(BaseModel):
    year: int
    beach_name: str
    region_name: str
    visitors: int | None
    is_missing: bool
    is_approx: bool


@router.get("/beaches/yearly", response_model=list[BeachYearly], summary="해수욕장 연간 이용객")
def beaches_yearly(
    conn: Conn,
    start_year: Annotated[int, Query(ge=2016, le=2026)] = 2021,
    end_year: Annotated[int, Query(ge=2016, le=2026)] = 2025,
    beach_name: Annotated[str | None, Query(description="해수욕장 이름 (비우면 전체)", examples=["협재"])] = None,
):
    if start_year > end_year:
        raise HTTPException(status_code=422, detail="start_year 가 end_year 보다 늦습니다.")
    rows = conn.execute(
        """
        SELECT year, beach_name, region_name, visitors, is_missing, is_approx
        FROM beach_visitor_yearly
        WHERE year BETWEEN %(s)s AND %(e)s
          AND (%(b)s::text IS NULL OR beach_name = %(b)s)
        ORDER BY beach_name, year
        """,
        {"s": start_year, "e": end_year, "b": beach_name},
    ).fetchall()
    if beach_name and not rows:
        raise HTTPException(status_code=404, detail=f"없는 해수욕장이거나 기간에 자료가 없습니다: {beach_name}")
    return rows


class Place(BaseModel):
    place_name: str
    mention_count: int
    sigungu: str | None
    region_name: str | None
    lat: float | None
    lon: float | None
    road_address: str | None


@router.get("/places", response_model=list[Place], summary="비짓제주 장소 (언급 많은 순)")
def places(
    conn: Conn,
    region_name: RegionName = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 20,
    exclude_transport: Annotated[bool, Query(description="공항·항구 제외 (언급 수가 너무 커서)")] = True,
):
    ensure_region(conn, region_name)
    return conn.execute(
        """
        SELECT place_name, mention_count, sigungu, region_name, lat, lon, road_address
        FROM visitjeju_place
        WHERE (%(r)s::text IS NULL OR region_name = %(r)s)
          AND (NOT %(ex)s OR place_name !~ '(공항|항|여객터미널)$')
        ORDER BY mention_count DESC, place_name
        LIMIT %(limit)s
        """,
        {"r": region_name, "ex": exclude_transport, "limit": limit},
    ).fetchall()


class MarineMonthly(BaseModel):
    year_month: str
    visitor_group: str
    region_count: int | None
    avg_visitors: float | None
    total_visitors: int | None


@router.get("/marine/monthly", response_model=list[MarineMonthly], summary="연안 유형별 월 방문자")
def marine_monthly(
    conn: Conn,
    start: StartMonth = DEFAULT_START,
    end: EndMonth = DEFAULT_END,
    visitor_group: Annotated[
        Literal["제주 전체", "연안 전체", "연안 도시", "연안 어촌", "비연안", "전국 연안"] | None,
        Query(description="구분 (비우면 전체)"),
    ] = None,
):
    check_range(start, end)
    return conn.execute(
        """
        SELECT year_month, visitor_group, region_count, avg_visitors::float AS avg_visitors, total_visitors
        FROM marine_visitor_monthly
        WHERE year_month BETWEEN %(start)s AND %(end)s
          AND (%(g)s::text IS NULL OR visitor_group = %(g)s)
        ORDER BY year_month, visitor_group
        """,
        {"start": start, "end": end, "g": visitor_group},
    ).fetchall()


class MarineYearly(BaseModel):
    base_year: int
    period_start: str
    period_end: str
    sigungu: str
    region_name: str
    coastal_type: str | None
    visitors: int


@router.get(
    "/marine/yearly",
    response_model=list[MarineYearly],
    summary="읍면동별 연간 방문자 (기준연도: 전년 12월 ~ 그해 11월)",
)
def marine_yearly(
    conn: Conn,
    base_year: Annotated[int | None, Query(ge=2019, le=2026, description="기준연도 (비우면 전체)")] = None,
    region_name: RegionName = None,
    coastal_type: Annotated[CoastalType | None, Query(description="연안 유형")] = None,
):
    ensure_region(conn, region_name)
    return conn.execute(
        """
        SELECT base_year, period_start, period_end, sigungu, region_name, coastal_type, visitors
        FROM marine_visitor_region_yearly
        WHERE (%(y)s::int IS NULL OR base_year = %(y)s)
          AND (%(r)s::text IS NULL OR region_name = %(r)s)
          AND (%(c)s::text IS NULL OR coastal_type = %(c)s)
        ORDER BY base_year, visitors DESC
        """,
        {"y": base_year, "r": region_name, "c": coastal_type},
    ).fetchall()
