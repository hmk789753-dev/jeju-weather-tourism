"""다음 달 입도객 예측 서비스 (2026-12-21 홍미경).

리포지토리가 읽어 온 월별 입도객(ORM 객체)을 받아 전체·내국인·외국인 예측을 만듭니다.

방법 (2026-12-21 시험: 2025-11 ~ 2026-10 12개월을 한 달씩 '모르는 척' 예측해 본 평균 오차)
  전체   : Holt-Winters(곱하기 계절) — 4.4%  (작년 같은 달 × 최근 3개월 증가율은 6.8%)
  내국인 : 작년 같은 달 × 최근 3개월 증가율 — 7.7%
  외국인 : 작년 같은 달 × 최근 3개월 증가율 — 7.4% (Holt-Winters는 22.9%: 단체관광 회복처럼 갑자기 바뀌는 흐름을 못 따라감)
- Holt-Winters는 2023-01부터 학습 (2020~2022 코로나 기간을 빼야 계절 모양이 맞음)
"""
from collections.abc import Sequence

from app.models import VisitorIslandMonthly
from app.services.forecast_methods import TEST_MONTHS, forecast, next_month

HW_START = "2023-01"   # Holt-Winters 학습 시작 달 (코로나 뒤)

METHODS = [  # (구분, 모델 속성, 방법)
    ("전체", "total_visitors", "hw"),
    ("내국인", "domestic_visitors", "growth3"),
    ("외국인", "foreign_visitors", "growth3"),
]
METHOD_NAME = {"hw": "Holt-Winters 시계열 모델", "growth3": "작년 같은 달 × 최근 3개월 증가율"}
NOTE = "통계로 계산한 예측값입니다. 실제 자료가 아닙니다. 범위는 10번 중 8번 정도 들어가는 폭입니다."


class NotEnoughData(Exception):
    """예측에 필요한 자료가 부족할 때 (라우터가 503 으로 바꿈)."""


def visitors_forecast(rows: Sequence[VisitorIslandMonthly]) -> dict:
    months = [r.year_month for r in rows]
    if HW_START not in months or len(months) - months.index(HW_START) < 24 + TEST_MONTHS:
        raise NotEnoughData("예측에 필요한 입도객 자료가 부족합니다")
    start = months.index(HW_START)
    target = next_month(months[-1])
    last_year = f"{int(target[:4]) - 1}{target[4:]}"
    last_row = next((r for r in rows if r.year_month == last_year), None)

    items = []
    for name, attr, method in METHODS:
        vals = [float(getattr(r, attr)) for r in rows]
        items.append({
            "visitor_type": name,
            "method": METHOD_NAME[method],
            "last_year_actual": getattr(last_row, attr) if last_row else None,
            **forecast(months, vals, method, start),
        })
    return {"base_month": months[-1], "target_month": target, "items": items, "note": NOTE}
