"""렌터카 API (데이터 담당: 강경식). 명세: docs/04_API_명세.md

  rentcar_operation_monthly  월별 등록 대수, 대여 시간(승용·승합), 가동률 %. 현재 2023-01 ~ 2025-10
"""
from typing import Annotated

import psycopg
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.common import DEFAULT_END, DEFAULT_START, EndMonth, StartMonth, check_range
from app.db import get_conn

router = APIRouter(prefix="/api/rentcar", tags=["렌터카"])
Conn = Annotated[psycopg.Connection, Depends(get_conn)]


class RentcarMonthly(BaseModel):
    year_month: str
    registered_cars: int | None
    total_rental_hours: int | None
    car_rental_hours: int | None
    van_rental_hours: int | None
    utilization_rate_pct: float | None


@router.get("/monthly", response_model=list[RentcarMonthly], summary="월별 렌터카 등록 대수·대여 시간·가동률")
def monthly(conn: Conn, start: StartMonth = DEFAULT_START, end: EndMonth = DEFAULT_END):
    check_range(start, end)
    return conn.execute(
        """
        SELECT year_month, registered_cars, total_rental_hours, car_rental_hours, van_rental_hours,
               utilization_rate AS utilization_rate_pct
        FROM rentcar_operation_monthly
        WHERE year_month BETWEEN %(start)s AND %(end)s
        ORDER BY year_month
        """,
        {"start": start, "end": end},
    ).fetchall()
