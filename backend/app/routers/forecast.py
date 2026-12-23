"""다음 3개월 입도객 예측 API (담당: 홍미경). 명세: docs/04_API_명세.md

층 구조 (2026-12-21 ORM 전환 · 팀 본보기)
  라우터(여기)  : URL · 요청/응답만      → routers/forecast.py
  서비스        : 계산 · 판단            → services/forecast_service.py, services/forecast_methods.py
  리포지토리    : DB 읽기 (ORM select)   → repositories/visitor_repository.py
  모델 · 세션   : 테이블 = 클래스         → models/visitor.py, database.py
  스키마        : 응답 모양(Pydantic)     → schemas/forecast.py

오늘 기준 다음 달부터 3개월을 예측합니다 (DB 마지막 달 ~ 이번 달은 통계 발표 전이라 pending 예측값). 부를 때마다 최신 자료로 다시 계산하므로
매달 새 자료가 적재되면 예측도 자동으로 한 달 앞으로 넘어갑니다.
날씨(2026-12-22): 평년(DB) · 이미 시작된 달의 실제 날씨(기상청 ASOS API, 키 DATA_GO_KR_KEY) · 기상청 3개월 전망(kma_outlook.json) ·
날씨 시나리오 → services/forecast_weather.py. 날씨 쪽이 실패해도 예측은 그대로 나옵니다.
"""
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app import kma_client
from app.database import get_db
from app.repositories import visitor_repository, weather_repository
from app.schemas.forecast import VisitorsForecast
from app.services import forecast_service, forecast_weather

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/forecast", tags=["예측"])

Db = Annotated[Session, Depends(get_db)]


@router.get(
    "/visitors",
    response_model=VisitorsForecast,
    summary="다음 3개월 입도객 예측 (전체·내국인·외국인, 달별 · 정확도 %)",
    description=(
        "**오늘 기준 다음 달부터** `ahead`개월(`target_months`) 입도객을 달별로 예측합니다. "
        "입도객 통계가 늦게 나와 DB 마지막 달(`base_month`)과 이번 달 사이는 `pending_months`(통계 발표 전, 예측값). "
        "전체는 Holt-Winters와 '작년 같은 달 × 지난달 증가율'의 평균, 내국인은 '작년 같은 달 × 지난달 증가율', 외국인은 세 방법 중 가운데 값. "
        "달마다 `accuracy_pct`(정확도 %) = 100 − 최근 12개월을 같은 거리(1·2·3개월 앞)에서 예측해 본 평균 오차. "
        "`low`~`high`: 예상 범위 — 최근 12번 시험 중 9번이 들어간 폭. `yoy_pct`: 작년 같은 달 대비. "
        "`backtest`: 시험 결과(실제와 비교). "
        "`weather`: 달별 평년 날씨 · 이미 시작된 달의 실제 날씨(기상청 ASOS) · 기상청 3개월 전망 · 날씨 시나리오(참고)."
    ),
)
def visitors_forecast(db: Db, ahead: Annotated[int, Query(ge=1, le=3, description="오늘 기준 몇 개월 뒤까지 (1~3)")] = 3):
    rows = visitor_repository.list_monthly(db)   # DB 오류는 logging_setup 이 503/500 으로
    try:
        result = forecast_service.visitors_forecast(rows, ahead)
    except forecast_service.NotEnoughData as e:
        # 자료 부족은 '자료 없음'(422). 503 은 DB 꺼짐에만 씀 — 화면 api.js 가 503 을 받으면 30초 동안 모든 메뉴를 예시값으로 바꾸기 때문 (12-23)
        raise HTTPException(status_code=422, detail=str(e)) from e
    try:
        return forecast_weather.attach(result, rows, weather_repository.list_monthly(db), observe=kma_client.month_weather)
    except Exception as e:   # 날씨는 덤 — 실패해도 예측은 보여 줌
        log.warning("예측 날씨 붙이기 실패: %s", e)
        return result
