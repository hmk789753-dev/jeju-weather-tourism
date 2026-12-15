"""공통 로깅과 예외 처리.

- 모든 요청을 한 줄씩 기록합니다: 메서드, 주소, 상태 코드, 걸린 시간(ms)
- 처리하지 못한 오류는 전체 traceback 을 로그에 남기고, 사용자에게는 500 과 짧은 메시지만 돌려줍니다.
- 로그는 콘솔과 backend/logs/app.log (1MB × 5개 순환)에 함께 씁니다. logs/ 는 GitHub에 올리지 않습니다.
"""
import logging
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path

import psycopg
from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

LOG_DIR = Path(__file__).resolve().parents[1] / "logs"
logger = logging.getLogger("jeju_api")


def setup_logging() -> None:
    if logger.handlers:  # 서버 재시작(--reload) 때 핸들러가 두 번 붙지 않게
        return
    LOG_DIR.mkdir(exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    file_handler = RotatingFileHandler(LOG_DIR / "app.log", maxBytes=1_000_000, backupCount=5, encoding="utf-8")
    file_handler.setFormatter(fmt)
    console = logging.StreamHandler()
    console.setFormatter(fmt)
    logger.addHandler(file_handler)
    logger.addHandler(console)
    logger.setLevel(logging.INFO)


def install(app: FastAPI) -> None:
    setup_logging()

    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            ms = (time.perf_counter() - started) * 1000
            logger.exception("%s %s -> 500 (%.0fms)", request.method, request.url.path, ms)
            return JSONResponse(status_code=500, content={"detail": "서버 내부 오류입니다. 로그를 확인해 주세요."})
        ms = (time.perf_counter() - started) * 1000
        level = logging.WARNING if response.status_code >= 400 else logging.INFO
        query = f"?{request.url.query}" if request.url.query else ""
        logger.log(level, "%s %s%s -> %s (%.0fms)", request.method, request.url.path, query, response.status_code, ms)
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        # 기본 422 응답은 그대로 두고, 무엇이 틀렸는지만 로그에 남김
        logger.warning("입력값 오류 %s: %s", request.url.path, exc.errors())
        return await request_validation_exception_handler(request, exc)

    @app.exception_handler(psycopg.Error)
    async def db_error(request: Request, exc: psycopg.Error):
        # SQL 오류(컬럼 이름 변경, 테이블 삭제 등). 사용자에게 SQL 원문은 보여 주지 않음
        logger.error("DB 오류 %s: %s", request.url.path, exc)
        return JSONResponse(status_code=500, content={"detail": "DB 조회 중 오류가 발생했습니다. 로그를 확인해 주세요."})
