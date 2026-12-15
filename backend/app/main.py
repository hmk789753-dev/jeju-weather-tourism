"""제주 날씨·관광 API 서버.

실행 (backend/ 폴더에서): uvicorn app.main:app --reload
문서: http://127.0.0.1:8000/docs
"""
from typing import Annotated

import psycopg
from fastapi import Depends, FastAPI

from app.db import get_conn
from app.routers import analysis, spending, weather

app = FastAPI(
    title="제주 날씨·관광 API",
    description="날씨에 따라 제주 관광(입도객·관광지·소비)이 어떻게 달라지는지 조회합니다.",
    version="0.1.0",
)

# 기능별 라우터: 각자 routers/ 에 파일을 만들고 여기에 한 줄씩 추가합니다.
app.include_router(spending.router)
app.include_router(weather.router)
app.include_router(analysis.router)


@app.get("/health", tags=["공통"], summary="서버·DB 연결 확인")
def health(conn: Annotated[psycopg.Connection, Depends(get_conn)]) -> dict:
    row = conn.execute("SELECT current_database() AS db, now() AS server_time").fetchone()
    return {"status": "ok", **row}
