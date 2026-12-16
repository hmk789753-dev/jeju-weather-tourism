"""날씨 API (담당: 최글라라). 명세: docs/04_API_명세.md

테이블 (모두 weather/etl_weather.py 로 적재, 2016-01 ~ 2026-10)
  weather_station          기상청 제주 관측소 4곳 (184 제주시, 185 고산, 188 성산, 189 서귀포)
  region_weather_station   43개 읍면동 ↔ 가장 가까운 관측소
  weather_region_monthly   읍면동 × 연월 날씨 (가까운 관측소 값). 다른 팀 데이터와 year_month + region_name 으로 연결
  weather_station_monthly  관측소 × 연월 날씨
  weather_station_daily    관측소 × 날짜 날씨
  weather_monsoon          관측소 × 연도 장마

제주 전체 단위 데이터(입도객, 렌터카 등)와 비교할 때는 /jeju/monthly(관측소 4곳 평균)를 씁니다.
"""
from datetime import date, timedelta
from typing import Annotated

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.common import DEFAULT_END, DEFAULT_START, EndMonth, RegionName, StartMonth, check_range
from app.db import get_conn

router = APIRouter(prefix="/api/weather", tags=["날씨"])

Conn = Annotated[psycopg.Connection, Depends(get_conn)]
StationId = Annotated[
    int | None, Query(description="관측소 번호 184 제주시 / 185 고산 / 188 성산 / 189 서귀포 (비우면 전부)")
]
Sigungu = Annotated[str | None, Query(description="제주시 / 서귀포시 (비우면 전부)")]

MAX_DAILY_DAYS = 366

# 월 단위 응답에 넣는 날씨 값 (DB 컬럼 이름 그대로). numeric 은 float 로 바꿔서 보냄
MONTHLY_VALUES = [
    "avg_temp_c", "avg_max_temp_c", "avg_min_temp_c", "max_temp_c", "min_temp_c",
    "rain_mm", "max_daily_rain_mm", "rain_days",
    "avg_wind_ms", "max_gust_ms", "avg_humidity_pct", "sunshine_hr",
    "heatwave_days", "tropical_night_days", "discomfort_index", "apparent_temp_c", "wbgt_c",
]
DAY_COUNTS = {"rain_days", "heatwave_days", "tropical_night_days"}


def value_sql(cols: list[str], prefix: str = "") -> str:
    """SELECT 절: numeric → float, 일수(smallint)는 그대로. 고정 목록이라 SQL에 넣어도 안전."""
    return ",\n".join(
        f"{prefix}{c}" if c in DAY_COUNTS else f"{prefix}{c}::float AS {c}" for c in cols
    )


class MonthlyValues(BaseModel):
    avg_temp_c: float | None
    avg_max_temp_c: float | None
    avg_min_temp_c: float | None
    max_temp_c: float | None
    min_temp_c: float | None
    rain_mm: float | None
    max_daily_rain_mm: float | None
    rain_days: int | None
    avg_wind_ms: float | None
    max_gust_ms: float | None
    avg_humidity_pct: float | None
    sunshine_hr: float | None
    heatwave_days: int | None
    tropical_night_days: int | None
    discomfort_index: float | None
    apparent_temp_c: float | None
    wbgt_c: float | None


# ---------------------------------------------------------------------------
# 기준 정보
# ---------------------------------------------------------------------------
class Station(BaseModel):
    station_id: int
    station_name: str
    lat: float
    lon: float
    region_count: int


@router.get("/stations", response_model=list[Station], summary="기상 관측소 목록 (4곳)")
def stations(conn: Conn):
    return conn.execute(
        """
        SELECT s.station_id, s.station_name, s.lat, s.lon, COUNT(r.adm_cd)::int AS region_count
        FROM weather_station s
        LEFT JOIN region_weather_station r USING (station_id)
        GROUP BY s.station_id, s.station_name, s.lat, s.lon
        ORDER BY s.station_id
        """
    ).fetchall()


class Region(BaseModel):
    adm_cd: str
    sigungu: str
    region_name: str
    region_type: str
    station_id: int
    station_name: str


@router.get(
    "/regions",
    response_model=list[Region],
    summary="읍면동 43곳과 연결된 관측소",
    description="읍면동 날씨는 이 표의 가장 가까운 관측소 값을 씁니다.",
)
def regions(conn: Conn, sigungu: Sigungu = None):
    return conn.execute(
        """
        SELECT r.adm_cd, r.sigungu, r.region_name, r.region_type, r.station_id, s.station_name
        FROM region_weather_station r
        JOIN weather_station s USING (station_id)
        WHERE (%(sigungu)s::text IS NULL OR r.sigungu = %(sigungu)s)
        ORDER BY r.sigungu, r.adm_cd
        """,
        {"sigungu": sigungu},
    ).fetchall()


# ---------------------------------------------------------------------------
# 월 단위
# ---------------------------------------------------------------------------
class RegionMonthlyKeys(BaseModel):
    year_month: str
    region_name: str
    sigungu: str
    station_name: str


class RegionMonthly(MonthlyValues, RegionMonthlyKeys):  # 응답에서 키 컬럼이 앞에 오도록
    pass


@router.get(
    "/region/monthly",
    response_model=list[RegionMonthly],
    summary="읍면동별 월 날씨",
    description="다른 팀 데이터와 `year_month` + `region_name` 으로 연결하는 기본 API입니다.",
)
def region_monthly(
    conn: Conn,
    start: StartMonth = DEFAULT_START,
    end: EndMonth = DEFAULT_END,
    region_name: RegionName = None,
    sigungu: Sigungu = None,
):
    check_range(start, end)
    rows = conn.execute(
        f"""
        SELECT year_month, region_name, sigungu, station_name,
               {value_sql(MONTHLY_VALUES)}
        FROM weather_region_monthly
        WHERE year_month BETWEEN %(start)s AND %(end)s
          AND (%(region)s::text  IS NULL OR region_name = %(region)s)
          AND (%(sigungu)s::text IS NULL OR sigungu = %(sigungu)s)
        ORDER BY year_month, sigungu, adm_cd
        """,
        {"start": start, "end": end, "region": region_name, "sigungu": sigungu},
    ).fetchall()
    if region_name and not rows:
        raise HTTPException(status_code=404, detail=f"읍면동 '{region_name}' 이(가) 없습니다. /api/weather/regions 참고")
    return rows


class StationMonthlyKeys(BaseModel):
    year_month: str
    station_id: int
    station_name: str


class StationMonthly(MonthlyValues, StationMonthlyKeys):
    pass


@router.get("/station/monthly", response_model=list[StationMonthly], summary="관측소별 월 날씨")
def station_monthly(
    conn: Conn,
    start: StartMonth = DEFAULT_START,
    end: EndMonth = DEFAULT_END,
    station_id: StationId = None,
):
    check_range(start, end)
    return conn.execute(
        f"""
        SELECT year_month, station_id, station_name,
               {value_sql(MONTHLY_VALUES)}
        FROM weather_station_monthly
        WHERE year_month BETWEEN %(start)s AND %(end)s
          AND (%(station)s::int IS NULL OR station_id = %(station)s)
        ORDER BY year_month, station_id
        """,
        {"start": start, "end": end, "station": station_id},
    ).fetchall()


class JejuMonthlyKeys(BaseModel):
    year_month: str
    station_count: int


class JejuMonthly(MonthlyValues, JejuMonthlyKeys):
    # 4곳 평균이라 일수도 소수 (예: 강수일수 6.8일)
    rain_days: float | None
    heatwave_days: float | None
    tropical_night_days: float | None


@router.get(
    "/jeju/monthly",
    response_model=list[JejuMonthly],
    summary="제주 전체 월 날씨 (관측소 4곳 평균)",
    description=(
        "입도객·렌터카처럼 제주 전체 단위 데이터와 `year_month` 로 비교할 때 씁니다. "
        "모든 값은 관측소 4곳의 평균이고, 최고·최저기온만 4곳 중 최댓값·최솟값입니다."
    ),
)
def jeju_monthly(conn: Conn, start: StartMonth = DEFAULT_START, end: EndMonth = DEFAULT_END):
    check_range(start, end)
    agg = []
    for c in MONTHLY_VALUES:
        fn = {"max_temp_c": "MAX", "min_temp_c": "MIN"}.get(c, "AVG")
        agg.append(f"ROUND({fn}({c})::numeric, 1)::float AS {c}")
    return conn.execute(
        f"""
        SELECT year_month, COUNT(*)::int AS station_count,
               {", ".join(agg)}
        FROM weather_station_monthly
        WHERE year_month BETWEEN %(start)s AND %(end)s
        GROUP BY year_month
        ORDER BY year_month
        """,
        {"start": start, "end": end},
    ).fetchall()


# ---------------------------------------------------------------------------
# 일 단위
# ---------------------------------------------------------------------------
DAILY_VALUES = [
    "avg_temp_c", "max_temp_c", "min_temp_c", "rain_mm", "max_hourly_rain_mm",
    "avg_wind_ms", "max_gust_ms", "avg_humidity_pct", "sunshine_hr",
    "discomfort_index", "apparent_temp_c", "wbgt_c",
]


class StationDaily(BaseModel):
    obs_date: date
    year_month: str
    station_id: int
    station_name: str
    avg_temp_c: float | None
    max_temp_c: float | None
    min_temp_c: float | None
    rain_mm: float | None
    max_hourly_rain_mm: float | None
    avg_wind_ms: float | None
    max_gust_ms: float | None
    avg_humidity_pct: float | None
    sunshine_hr: float | None
    discomfort_index: float | None
    apparent_temp_c: float | None
    wbgt_c: float | None


@router.get(
    "/station/daily",
    response_model=list[StationDaily],
    summary="관측소별 일 날씨",
    description=(
        f"한 번에 최대 {MAX_DAILY_DAYS}일까지 조회합니다. "
        "일별 입도객(visitor_island_daily)과는 `obs_date = visit_date` 로 연결합니다."
    ),
)
def station_daily(
    conn: Conn,
    start_date: Annotated[date, Query(description="시작 날짜 (포함)", examples=["2025-08-01"])],
    end_date: Annotated[date, Query(description="끝 날짜 (포함)", examples=["2025-08-31"])],
    station_id: StationId = None,
):
    if start_date > end_date:
        raise HTTPException(status_code=422, detail="start_date 가 end_date 보다 늦습니다.")
    if end_date - start_date >= timedelta(days=MAX_DAILY_DAYS):
        raise HTTPException(status_code=422, detail=f"기간은 최대 {MAX_DAILY_DAYS}일입니다.")
    return conn.execute(
        f"""
        SELECT obs_date, year_month, station_id, station_name,
               {value_sql(DAILY_VALUES)}
        FROM weather_station_daily
        WHERE obs_date BETWEEN %(s)s AND %(e)s
          AND (%(station)s::int IS NULL OR station_id = %(station)s)
        ORDER BY obs_date, station_id
        """,
        {"s": start_date, "e": end_date, "station": station_id},
    ).fetchall()


# ---------------------------------------------------------------------------
# 장마
# ---------------------------------------------------------------------------
class Monsoon(BaseModel):
    year: int
    station_id: int
    station_name: str
    start_date: date | None
    end_date: date | None
    monsoon_days: int | None
    monsoon_rain_days: int | None
    monsoon_rain_mm: float | None


@router.get("/monsoon", response_model=list[Monsoon], summary="연도별 장마 기간·강수량")
def monsoon(
    conn: Conn,
    start_year: Annotated[int, Query(ge=2016, le=2026)] = 2021,
    end_year: Annotated[int, Query(ge=2016, le=2026)] = 2025,
    station_id: StationId = None,
):
    if start_year > end_year:
        raise HTTPException(status_code=422, detail="start_year 가 end_year 보다 늦습니다.")
    return conn.execute(
        """
        SELECT year, station_id, station_name, start_date, end_date,
               monsoon_days, monsoon_rain_days, monsoon_rain_mm::float AS monsoon_rain_mm
        FROM weather_monsoon
        WHERE year BETWEEN %(sy)s AND %(ey)s
          AND (%(station)s::int IS NULL OR station_id = %(station)s)
        ORDER BY year, station_id
        """,
        {"sy": start_year, "ey": end_year, "station": station_id},
    ).fetchall()
