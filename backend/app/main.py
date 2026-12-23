"""제주 날씨·관광 API 서버.

실행 (backend/ 폴더에서): uvicorn app.main:app --reload
문서: http://127.0.0.1:8000/docs
"""
from typing import Annotated

import psycopg
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import logging_setup
from app.routers import season_trend  # 계절별 관광 추이 (최글라라). 김경철 season.py 와 다른 파일
from app.db import get_conn
from app.routers import forecast  # 다음 달 입도객 예측 (홍미경)
from app.routers import briefing  # 기관 브리핑: 다음 3개월 준비 (홍미경)
from app.routers import analysis, analysis_spending, insights, region, season, spending, visitors, weather

app = FastAPI(
    title="제주 날씨·관광 API",
    description="날씨에 따라 제주 관광(입도객·관광지·소비)이 어떻게 달라지는지 조회합니다.",
    version="0.2.0",
)

# 공통: 요청 로그(backend/logs/app.log), 처리 못 한 오류 → 500 + 로그
logging_setup.install(app)

# 대시보드(다른 포트의 프론트엔드)에서 API를 부를 수 있게 허용. 조회(GET)만 있으므로 읽기 전용
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"], allow_headers=["*"])

# 기능별 라우터: 각자 routers/ 에 파일을 만들고 여기에 한 줄씩 추가합니다.
app.include_router(spending.router)
app.include_router(weather.router)
app.include_router(analysis.router)
app.include_router(analysis_spending.router)
app.include_router(season.router)
app.include_router(visitors.router)
app.include_router(region.router)
app.include_router(insights.router)
app.include_router(season_trend.router)
app.include_router(forecast.router)
app.include_router(briefing.router)


@app.get("/health", tags=["공통"], summary="서버·DB 연결 확인")
def health(conn: Annotated[psycopg.Connection, Depends(get_conn)]) -> dict:
    row = conn.execute("SELECT current_database() AS db, now() AS server_time").fetchone()
    return {"status": "ok", **row}
