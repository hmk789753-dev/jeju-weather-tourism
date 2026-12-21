"""다음 3개월 입도객 예측 API (담당: 홍미경). 명세: docs/04_API_명세.md

층 구조 (2026-12-21 ORM 전환 · 팀 본보기)
  라우터(여기)  : URL · 요청/응답만      → routers/forecast.py
  서비스        : 계산 · 판단            → services/forecast_service.py, services/forecast_methods.py
  리포지토리    : DB 읽기 (ORM select)   → repositories/visitor_repository.py
  모델 · 세션   : 테이블 = 클래스         → models/visitor.py, database.py
  스키마        : 응답 모양(Pydantic)     → schemas/forecast.py

DB 마지막 달 뒤 1~3개월을 예측합니다. 부를 때마다 최신 자료로 다시 계산하므로
매달 새 자료가 적재되면 예측도 자동으로 한 달 앞으로 넘어갑니다 (API 키·외부 호출 없음).
"""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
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
    summary="다음 3개월 입도객 예측 (전체·내국인·외국인, 달별 · 정확도 %)",
    description=(
        "DB의 마지막 달(`base_month`) 뒤 1~`ahead`개월(`target_months`) 입도객을 달별로 예측합니다. "
        "전체는 Holt-Winters, 내국인·외국인은 '작년 같은 달 × 최근 3개월 증가율'. "
        "달마다 `accuracy_pct`(정확도 %) = 100 − 최근 12개월을 같은 거리(1·2·3개월 앞)에서 예측해 본 평균 오차. "
        "`low`~`high`: 그 시험 오차의 80%가 들어가는 범위. `yoy_pct`: 작년 같은 달 대비. "
        "`backtest`: 시험 결과(실제와 비교)."
    ),
)
def visitors_forecast(db: Db, ahead: Annotated[int, Query(ge=1, le=3, description="몇 개월 뒤까지 (1~3)")] = 3):
    try:
        rows = visitor_repository.list_monthly(db)
    except OperationalError as e:
        raise db_unavailable(e) from e
    try:
        return forecast_service.visitors_forecast(rows, ahead)
    except forecast_service.NotEnoughData as e:
        raise HTTPException(status_code=503, detail=str(e)) from e
