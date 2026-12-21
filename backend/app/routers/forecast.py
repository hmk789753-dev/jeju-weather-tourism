"""다음 달 입도객 예측 API (담당: 홍미경). 명세: docs/04_API_명세.md

층 구조 (2026-12-21 ORM 전환 · 팀 본보기)
  라우터(여기)  : URL · 요청/응답만      → routers/forecast.py
  서비스        : 계산 · 판단            → services/forecast_service.py, services/forecast_methods.py
  리포지토리    : DB 읽기 (ORM select)   → repositories/visitor_repository.py
  모델 · 세션   : 테이블 = 클래스         → models/visitor.py, database.py
  스키마        : 응답 모양(Pydantic)     → schemas/forecast.py

DB 마지막 달의 "다음 달"을 예측합니다. 부를 때마다 최신 자료로 다시 계산하므로
매달 새 자료가 적재되면 예측도 자동으로 한 달 앞으로 넘어갑니다 (API 키·외부 호출 없음).
"""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.database import db_unavailable, get_db
from app.repositories import visitor_repository
from app.schemas.forecast import VisitorsForecast
from app.services import forecast_service

router = APIRouter(prefix="/api/forecast", tags=["예측"])

Db = Annotated[Session, Depends(get_db)]


@router.get(
    "/visitors",
    response_model=VisitorsForecast,
    summary="다음 달 입도객 예측 (전체·내국인·외국인)",
    description=(
        "DB의 마지막 달(`base_month`) 다음 달(`target_month`) 입도객을 예측합니다. "
        "전체는 Holt-Winters, 내국인·외국인은 '작년 같은 달 × 최근 3개월 증가율'. "
        "`low`~`high`: 최근 12개월 시험 오차의 80%가 들어가는 범위. "
        "`backtest`: 최근 12개월을 그 전 자료만 보고 예측해 본 결과(실제와 비교). "
        "`backtest_mape_pct`: 그 평균 오차(%)."
    ),
)
def visitors_forecast(db: Db):
    try:
        rows = visitor_repository.list_monthly(db)
    except OperationalError as e:
        raise db_unavailable(e) from e
    try:
        return forecast_service.visitors_forecast(rows)
    except forecast_service.NotEnoughData as e:
        raise HTTPException(status_code=503, detail=str(e)) from e
