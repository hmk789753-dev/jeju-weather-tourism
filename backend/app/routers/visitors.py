"""입도 관광객 API (데이터 담당: 홍미경). 명세: docs/04_API_명세.md

  visitor_island_monthly  월별 입도객 (내국인·외국인·합계, 일평균, 외국인 비율, 전년 동월 대비)
  visitor_island_daily    일별 입도객. is_interpolated=true 는 원본이 비어 앞뒤 값으로 채운 날
"""
from datetime import date
from typing import Annotated

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.common import DEFAULT_END, DEFAULT_START, EndMonth, StartMonth, check_range
from app.db import get_conn

router = APIRouter(prefix="/api/visitors", tags=["입도객"])
Conn = Annotated[psycopg.Connection, Depends(get_conn)]

MAX_DAYS = 366


class VisitorsMonthly(BaseModel):
    year_month: str
    season: str
    domestic_visitors: int
    foreign_visitors: int
    total_visitors: int
    daily_avg_visitors: float
    foreign_ratio_pct: float | None
    yoy_change_pct: float | None


@router.get("/monthly", response_model=list[VisitorsMonthly], summary="월별 입도객")
def monthly(conn: Conn, start: StartMonth = DEFAULT_START, end: EndMonth = DEFAULT_END):
    check_range(start, end)
    return conn.execute(
        """
        SELECT year_month, season, domestic_visitors, foreign_visitors, total_visitors,
               daily_avg_visitors::float AS daily_avg_visitors,
               ROUND(100 * foreign_ratio, 2)::float   AS foreign_ratio_pct,
               ROUND(100 * yoy_change_rate, 2)::float AS yoy_change_pct
        FROM visitor_island_monthly
        WHERE year_month BETWEEN %(start)s AND %(end)s
        ORDER BY year_month
        """,
        {"start": start, "end": end},
    ).fetchall()


class VisitorsDaily(BaseModel):
    visit_date: date
    weekday: str
    domestic_visitors: int
    foreign_visitors: int
    total_visitors: int
    is_interpolated: bool


@router.get("/daily", response_model=list[VisitorsDaily], summary=f"일별 입도객 (최대 {MAX_DAYS}일)")
def daily(
    conn: Conn,
    start_date: Annotated[date, Query(description="시작 날짜")] = date(2025, 1, 1),
    end_date: Annotated[date, Query(description="끝 날짜")] = date(2025, 12, 31),
):
    if start_date > end_date:
        raise HTTPException(status_code=422, detail="start_date 가 end_date 보다 늦습니다.")
    if (end_date - start_date).days + 1 > MAX_DAYS:
        raise HTTPException(status_code=422, detail=f"한 번에 {MAX_DAYS}일까지 조회할 수 있습니다.")
    return conn.execute(
        """
        SELECT visit_date, weekday, domestic_visitors, foreign_visitors, total_visitors, is_interpolated
        FROM visitor_island_daily
        WHERE visit_date BETWEEN %(s)s AND %(e)s
        ORDER BY visit_date
        """,
        {"s": start_date, "e": end_date},
    ).fetchall()


class VisitorsByMonth(BaseModel):
    month: int
    years: int
    avg_daily_visitors: float
    avg_foreign_ratio_pct: float | None


@router.get(
    "/by-month",
    response_model=list[VisitorsByMonth],
    summary="달(1~12월)별 평균 일평균 입도객 (계절 패턴)",
)
def by_month(conn: Conn, start: StartMonth = DEFAULT_START, end: EndMonth = DEFAULT_END):
    check_range(start, end)
    return conn.execute(
        """
        SELECT month, COUNT(*)::int AS years,
               ROUND(AVG(daily_avg_visitors), 1)::float     AS avg_daily_visitors,
               ROUND(100 * AVG(foreign_ratio), 2)::float    AS avg_foreign_ratio_pct
        FROM visitor_island_monthly
        WHERE year_month BETWEEN %(start)s AND %(end)s
        GROUP BY month
        ORDER BY month
        """,
        {"start": start, "end": end},
    ).fetchall()
