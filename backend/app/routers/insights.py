"""AI 인사이트 API (담당: 최글라라). 명세: docs/04_API_명세.md

흐름: DB 조회 → 집계값(요약 숫자) 계산 → 프롬프트 → 교육용 AI 서버 → JSON 정리 → 응답
- 원본 행은 AI에게 보내지 않고, 분석 API(app/routers/analysis.py)가 계산한 집계값만 넣습니다.
- preview=true 면 AI를 부르지 않고 집계값과 프롬프트만 돌려줍니다 (프롬프트 점검, AI 서버가 꺼져 있을 때).

층 구조 (2026-12-21 최글라라 ORM 전환, 본보기: routers/forecast.py)
  라우터(여기)  : URL · 요청/응답 · 404만      → routers/insights.py
  서비스        : 집계값 · 근거 문장 · 프롬프트 · AI 부르기 → services/insight_service.py
  리포지토리    : DB 읽기 (ORM select)          → repositories/insight_repository.py (카드 매출 · 읍면동 정보)
  모델          : 테이블 = 클래스                → models/card.py, models/region.py
  스키마        : 응답 모양(Pydantic)            → schemas/insight.py
- 날씨×입도객 분석(analysis.py)은 아직 psycopg 라 그 부분만 conn 을 함께 씁니다 (analysis.py 를 옮기면 db 하나로).
- season.py · season_trend.py 가 쓰는 answer · Insight 는 예전처럼 여기서도 가져갈 수 있게 둡니다.
"""
import os
from typing import Annotated

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app import ai_client
from app.common import DEFAULT_END, DEFAULT_START, EndMonth, StartMonth, YearMonth
from app.data_range import DATA_END, DATA_START, check_month_range
from app.database import db_unavailable, get_db
from app.db import get_conn
from app.repositories import insight_repository
from app.routers import analysis
from app.schemas.insight import Insight, InsightResult  # noqa: F401  (다른 라우터가 여기서 가져감)
from app.services import insight_service as svc
from app.services.insight_service import answer, build_prompt  # noqa: F401  (다른 라우터가 여기서 가져감)

router = APIRouter(prefix="/api/insights", tags=["AI 인사이트"])
Conn = Annotated[psycopg.Connection, Depends(get_conn)]
Db = Annotated[Session, Depends(get_db)]
Preview = Annotated[bool, Query(description="true 면 AI를 부르지 않고 집계값과 프롬프트만 돌려줌")]


@router.get("/ai-health", summary="AI 서버 연결·토큰 설정 확인")
def ai_health() -> dict:
    return {
        "ai_server": ai_client.AI_BASE_URL,
        "reachable": ai_client.health(),
        "token_set": bool(os.getenv("AI_TEAM_TOKEN", "").strip()),
    }


# 1. 기간 전체: 날씨가 입도객에 주는 영향
@router.get(
    "/weather-visitors",
    response_model=Insight,
    summary="날씨가 입도객에 주는 영향 해설 (기간 전체, 월 단위)",
    description="월 날씨와 월 입도객의 상관계수(계절 효과 제거)를 AI에게 해설시킵니다. 월별 자료만(2020-01 ~ 2026-10), 기간 24개월 이상.",
)
def weather_visitors(conn: Conn, start: StartMonth = DEFAULT_START, end: EndMonth = DEFAULT_END, preview: Preview = False):
    check_month_range(start, end)
    corrs = [corr(conn, w, "visitors", start, end, None) for w in svc.CORR_METRICS]
    data, prompt = svc.weather_visitors(start, end, corrs)
    return svc.answer("weather-visitors", {"start": start, "end": end}, data, prompt, preview)


# 2. 한 달 해설: 그달 날씨와 입도객이 평년(같은 월 평균)과 얼마나 달랐나
@router.get(
    "/month",
    response_model=Insight,
    summary="한 달 해설 (그달 날씨·입도객·카드 매출이 같은 월 평균과 얼마나 달랐나)",
)
def month(conn: Conn, db: Db, year_month: YearMonth, preview: Preview = False):
    if not DATA_START <= year_month <= DATA_END:
        raise HTTPException(status_code=404, detail=f"{year_month} 은(는) 자료 범위({DATA_START} ~ {DATA_END}) 밖입니다.")
    start = min(DEFAULT_START, year_month)
    end = max(DEFAULT_END, year_month)
    rows = analysis.visitors_monthly(conn, start=start, end=end)
    try:
        sales = insight_repository.card_sales_same_month(db, start, end, year_month)
    except OperationalError as e:
        raise db_unavailable(e) from e
    out = svc.month(year_month, start, end, rows, sales)
    if out is None:
        raise HTTPException(status_code=404, detail=f"{year_month} 의 입도객·날씨 데이터가 없습니다.")
    data, prompt = out
    return svc.answer("month", {"year_month": year_month}, data, prompt, preview)


# 3. 읍면동 해설: 날씨에 따른 그 지역 카드 매출
@router.get(
    "/region",
    response_model=Insight,
    summary="읍면동 해설 (날씨에 따른 카드 매출 변화)",
)
def region(
    conn: Conn,
    db: Db,
    region_name: Annotated[str, Query(description="읍면동 이름", examples=["애월읍"])],
    start: StartMonth = DEFAULT_START,
    end: EndMonth = DEFAULT_END,
    preview: Preview = False,
):
    check_month_range(start, end)
    rows = analysis.region_spending_monthly(conn, start=start, end=end, region_name=region_name, consumer_type=None)
    try:
        info = insight_repository.region_info(db, region_name)
    except OperationalError as e:
        raise db_unavailable(e) from e
    if info is None:
        raise HTTPException(status_code=404, detail=f"읍면동 '{region_name}' 을(를) 찾을 수 없습니다.")
    corrs = [corr(conn, w, "card_sales", start, end, region_name) for w in svc.REGION_CORR_METRICS]
    data, prompt = svc.region(region_name, start, end, rows, info, corrs)
    return svc.answer("region", {"region_name": region_name, "start": start, "end": end}, data, prompt, preview)


def corr(conn, weather: str, target: str, start: str, end: str, region_name: str | None) -> dict:
    """analysis.correlation 결과에서 해설에 쓸 값만."""
    r = analysis.correlation(conn, weather=weather, target=target, start=start, end=end, region_name=region_name)
    return {"weather": analysis.WEATHER_LABEL[weather][0], "r_seasonal_adjusted": r["r_seasonal_adjusted"], "n": r["n"]}
