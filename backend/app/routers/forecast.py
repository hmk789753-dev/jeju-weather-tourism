"""다음 달 입도객 예측 API (담당: 홍미경). 명세: docs/04_API_명세.md

DB에 있는 마지막 달의 "다음 달"을 예측합니다. 부를 때마다 DB의 최신 자료로 다시 계산하므로,
매달 새 자료가 적재되면 예측도 자동으로 한 달 앞으로 넘어갑니다 (API 키·외부 호출 없음).

방법 (2026-12-21 시험 결과로 고름: 2025-11 ~ 2026-10 12개월을 한 달씩 '모르는 척' 예측해 본 평균 오차)
  전체   : Holt-Winters(곱하기 계절) — 오차 4.4%  (작년 같은 달 × 최근 3개월 증가율은 6.8%)
  내국인 : 작년 같은 달 × 최근 3개월 증가율 — 오차 7.7%
  외국인 : 작년 같은 달 × 최근 3개월 증가율 — 오차 7.4% (Holt-Winters는 22.9%: 중국 단체관광 회복처럼
           갑자기 바뀌는 흐름을 못 따라감)
- 2월 일수 차이를 없애려고 '하루 평균'으로 계산한 뒤 그 달 일수를 곱합니다.
- Holt-Winters는 2023-01부터 학습합니다 (2020~2022 코로나 기간을 빼야 계절 모양이 맞음).
- 범위(low~high) = 최근 12개월 시험 오차의 80%가 들어가는 폭. "10번 중 8번은 이 안"이라는 뜻.
- 외부 라이브러리 없이 Python 기본 기능만 씁니다.
"""
import calendar
import itertools
from typing import Annotated

import psycopg
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.db import get_conn

router = APIRouter(prefix="/api/forecast", tags=["예측"])

Conn = Annotated[psycopg.Connection, Depends(get_conn)]

HW_START = "2023-01"   # Holt-Winters 학습 시작 달 (코로나 뒤)
TEST_MONTHS = 12       # 정확도 시험에 쓰는 최근 달 수
BAND_Q = 0.8           # 범위: 시험 오차의 80%


# ---------------------------------------------------------------------------
# 계산 (DB 없이도 시험할 수 있게 순수 함수로)
# ---------------------------------------------------------------------------
def days_in(ym: str) -> int:
    return calendar.monthrange(int(ym[:4]), int(ym[5:7]))[1]


def next_month(ym: str) -> str:
    y, m = int(ym[:4]), int(ym[5:7]) + 1
    return f"{y + 1}-01" if m > 12 else f"{y}-{m:02d}"


def growth3(h: list[float], t: int) -> float:
    """작년 같은 달 × 최근 3개월(전년 같은 달 대비) 증가율 평균."""
    g = sum(h[t - i] / h[t - i - 12] for i in range(1, 4)) / 3
    return h[t - 12] * g


def _hw(y: list[float], a: float, b: float, g: float) -> float | None:
    """Holt-Winters 곱하기 계절: y 다음 한 칸 예측. 처음 두 해로 시작값을 잡음."""
    if len(y) < 24:
        return None
    level = sum(y[:12]) / 12
    trend = (sum(y[12:24]) - sum(y[:12])) / 144
    season = [y[i] / level for i in range(12)]
    for i in range(12, len(y)):
        s, prev = season[i % 12], level
        level = a * y[i] / s + (1 - a) * (level + trend)
        trend = b * (level - prev) + (1 - b) * trend
        season[i % 12] = g * y[i] / level + (1 - g) * s
    return (level + trend) * season[len(y) % 12]


_GRID = list(itertools.product((0.2, 0.4, 0.6), (0, 0.05, 0.1), (0.1, 0.3, 0.5)))


def holt_winters(h: list[float], t: int, start: int) -> float:
    """h[start:t]로 학습해 h[t]를 예측. 매개변수는 그 직전 12개월 한 칸 예측 오차가 가장 작은 것(미래 값은 안 씀)."""
    best = None
    for a, b, g in _GRID:
        errs = [abs(p - h[u]) / h[u] for u in range(t - 12, t) if (p := _hw(h[start:u], a, b, g))]
        if errs:
            e = sum(errs) / len(errs)
            if best is None or e < best[0]:
                best = (e, a, b, g)
    p = _hw(h[start:t], *best[1:]) if best else None
    return p if p is not None else growth3(h, t)


def forecast(months: list[str], values: list[float], method: str, hw_start: int) -> dict:
    """months/values = 월별 실제 값(오래된 순). 다음 달 예측 + 최근 TEST_MONTHS 달 시험 결과."""
    daily = [v / days_in(m) for m, v in zip(months, values)]
    f = (lambda h, t: holt_winters(h, t, hw_start)) if method == "hw" else growth3
    n = len(months)
    test = []
    for t in range(n - TEST_MONTHS, n):
        p = f(daily, t) * days_in(months[t])
        test.append({"year_month": months[t], "actual": round(values[t]), "predicted": round(p),
                     "error_pct": round((p - values[t]) / values[t] * 100, 1)})
    target = next_month(months[-1])
    pred = f(daily + [0.0], n) * days_in(target)
    errs = sorted(abs(x["error_pct"]) for x in test)
    band = errs[max(0, int(len(errs) * BAND_Q) - 1)]
    return {
        "predicted": round(pred),
        "low": round(pred * (1 - band / 100)),
        "high": round(pred * (1 + band / 100)),
        "band_pct": band,
        "backtest_mape_pct": round(sum(errs) / len(errs), 1),
        "backtest": test,
    }


# ---------------------------------------------------------------------------
# API
# ---------------------------------------------------------------------------
class BacktestRow(BaseModel):
    year_month: str
    actual: int
    predicted: int
    error_pct: float


class ForecastItem(BaseModel):
    visitor_type: str
    method: str
    predicted: int
    low: int
    high: int
    band_pct: float
    backtest_mape_pct: float
    last_year_actual: int | None
    backtest: list[BacktestRow]


class VisitorsForecast(BaseModel):
    base_month: str
    target_month: str
    items: list[ForecastItem]
    note: str


METHODS = [  # (구분, DB 칸, 방법)
    ("전체", "total_visitors", "hw"),
    ("내국인", "domestic_visitors", "growth3"),
    ("외국인", "foreign_visitors", "growth3"),
]
METHOD_NAME = {"hw": "Holt-Winters 시계열 모델", "growth3": "작년 같은 달 × 최근 3개월 증가율"}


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
def visitors_forecast(conn: Conn):
    rows = conn.execute(
        "SELECT year_month, total_visitors, domestic_visitors, foreign_visitors "
        "FROM visitor_island_monthly ORDER BY year_month"
    ).fetchall()
    months = [r["year_month"] for r in rows]
    if HW_START not in months or len(months) - months.index(HW_START) < 24 + TEST_MONTHS:
        raise HTTPException(status_code=503, detail="예측에 필요한 입도객 자료가 부족합니다")
    start = months.index(HW_START)
    target = next_month(months[-1])
    last_year = f"{int(target[:4]) - 1}{target[4:]}"
    items = []
    for name, col, method in METHODS:
        vals = [float(r[col]) for r in rows]
        res = forecast(months, vals, method, start)
        items.append({"visitor_type": name, "method": METHOD_NAME[method],
                      "last_year_actual": next((int(r[col]) for r in rows if r["year_month"] == last_year), None), **res})
    return {
        "base_month": months[-1],
        "target_month": target,
        "items": items,
        "note": "통계로 계산한 예측값입니다. 실제 자료가 아닙니다. 범위는 10번 중 8번 정도 들어가는 폭입니다.",
    }
