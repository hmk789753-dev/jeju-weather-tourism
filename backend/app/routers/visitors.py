"""입도 관광객 API (데이터 담당: 홍미경). 명세: docs/04_API_명세.md

  visitor_island_monthly  월별 입도객 (내국인·외국인·합계, 일평균, 외국인 비율, 전년 동월 대비)
  visitor_island_daily    일별 입도객. is_interpolated=true 는 원본이 비어 앞뒤 값으로 채운 날

층 구조 (2026-12-23 ORM 전환): 여기는 주소 · 요청 검사만
  계산 services/visitor_service.py · DB 읽기 repositories/visitor_repository.py · 응답 모양 schemas/visitors.py
"""
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.common import DEFAULT_END, DEFAULT_START, EndMonth, StartMonth, check_range
from app.database import get_db
from app.repositories import visitor_repository
from app.schemas.visitors import VisitorsByMonth, VisitorsDaily, VisitorsMonthly
from app.services import visitor_service

router = APIRouter(prefix="/api/visitors", tags=["입도객"])
Db = Annotated[Session, Depends(get_db)]

MAX_DAYS = 366


@router.get("/monthly", response_model=list[VisitorsMonthly], summary="월별 입도객")
def monthly(db: Db, start: StartMonth = DEFAULT_START, end: EndMonth = DEFAULT_END):
    check_range(start, end)
    return visitor_service.monthly(visitor_repository.list_monthly(db, start, end))


@router.get("/daily", response_model=list[VisitorsDaily], summary=f"일별 입도객 (최대 {MAX_DAYS}일)")
def daily(
    db: Db,
    start_date: Annotated[date, Query(description="시작 날짜")] = date(2025, 1, 1),
    end_date: Annotated[date, Query(description="끝 날짜")] = date(2025, 12, 31),
):
    if start_date > end_date:
        raise HTTPException(status_code=422, detail="start_date 가 end_date 보다 늦습니다.")
    if (end_date - start_date).days + 1 > MAX_DAYS:
        raise HTTPException(status_code=422, detail=f"한 번에 {MAX_DAYS}일까지 조회할 수 있습니다.")
    return visitor_repository.list_daily(db, start_date, end_date)


@router.get(
    "/by-month",
    response_model=list[VisitorsByMonth],
    summary="달(1~12월)별 평균 일평균 입도객 (계절 패턴)",
)
def by_month(db: Db, start: StartMonth = DEFAULT_START, end: EndMonth = DEFAULT_END):
    check_range(start, end)
    return visitor_service.by_month(visitor_repository.average_by_month(db, start, end))
