"""다음 3개월 입도객 예측 서비스 (2026-12-21 홍미경).

리포지토리가 읽어 온 월별 입도객(ORM 객체)을 받아 전체·내국인·외국인의 1~3개월 뒤 예측을 만듭니다.
정확도(%) = 100 − 그 거리(1·2·3개월 뒤) 예측을 최근 12개월에 시험해 본 평균 오차(%).

방법 (2026-12-22 정확도 높이기 — 24개월(2024-11 ~ 2026-10)을 1·2·3개월 전 시점에서 '모르는 척' 예측해 본 평균 오차)
  전체   : Holt-Winters 와 '작년 같은 달 × 지난달 증가율' 의 평균 — 7.6% → 6.9% (Holt-Winters 하나만 쓸 때보다)
  내국인 : 작년 같은 달 × 지난달 증가율 — 8.5% → 7.2% (최근 3개월 증가율보다 최근 흐름을 빨리 따라감)
  외국인 : 세 방법(Holt-Winters · 지난달 증가율 · 최근 3개월 증가율) 중 가운데 값 — 18.1% → 16.9%
           (지난달 증가율은 24개월 평균 14.7%로 더 낮지만, 2024~25 단체관광 급회복 덕이고 최근 12개월은 8.7%로 가운데 값 7.3%보다 틀려서 뺌)
- 시험해 보고 뺀 것: 설·추석 연휴가 다른 달로 옮겨 가는 효과 보정 — 해마다 효과가 달라(2025년 10월 긴 추석 등) 오히려 오차가 커짐
- 전체 = 내국인 예측 + 외국인 예측으로 더해 보기도 했지만 전체를 따로 예측하는 쪽이 더 정확해서 따로 예측
- Holt-Winters는 2023-01부터 학습 (2020~2022 코로나 기간을 빼야 계절 모양이 맞음)
"""
from collections.abc import Sequence

from app.models import VisitorIslandMonthly
from app.services.forecast_methods import MAX_AHEAD, TEST_MONTHS, forecast

HW_START = "2023-01"   # Holt-Winters 학습 시작 달 (코로나 뒤)

METHODS = [  # (구분, 모델 속성, 방법)
    ("전체", "total_visitors", "hw_g1"),
    ("내국인", "domestic_visitors", "growth1"),
    ("외국인", "foreign_visitors", "median3"),
]
METHOD_NAME = {"hw": "Holt-Winters 시계열 모델", "growth3": "작년 같은 달 × 최근 3개월 증가율",
               "growth1": "작년 같은 달 × 지난달 증가율",
               "hw_g1": "Holt-Winters 시계열 모델 + 지난달 증가율 평균",
               "median3": "세 방법(Holt-Winters · 지난달 증가율 · 최근 3개월 증가율) 중 가운데 값"}
NOTE = ("통계로 계산한 예측값입니다. 실제 자료가 아닙니다. 정확도는 최근 12개월을 같은 방법으로 예측해 본 결과(100 − 평균 오차)이고, "
        "범위는 10번 중 8번 정도 들어가는 폭(80%)입니다. 멀리 볼수록 정확도가 떨어집니다.")
SEASON = {3: "봄", 4: "봄", 5: "봄", 6: "여름", 7: "여름", 8: "여름", 9: "가을", 10: "가을", 11: "가을", 12: "겨울", 1: "겨울", 2: "겨울"}


class NotEnoughData(Exception):
    """예측에 필요한 자료가 부족할 때 (라우터가 503 으로 바꿈)."""


def visitors_forecast(rows: Sequence[VisitorIslandMonthly], ahead: int = MAX_AHEAD) -> dict:
    months = [r.year_month for r in rows]
    if HW_START not in months or len(months) - months.index(HW_START) < 24 + TEST_MONTHS + MAX_AHEAD:
        raise NotEnoughData("예측에 필요한 입도객 자료가 부족합니다")
    start = months.index(HW_START)
    by_month = {r.year_month: r for r in rows}

    items = []
    for name, attr, method in METHODS:
        vals = [float(getattr(r, attr)) for r in rows]
        preds = forecast(months, vals, method, start, ahead)
        for p in preds:
            ly = by_month.get(f"{int(p['year_month'][:4]) - 1}{p['year_month'][4:]}")
            p["season"] = SEASON[int(p["year_month"][5:])]
            p["last_year_actual"] = getattr(ly, attr) if ly else None
            p["yoy_pct"] = round((p["predicted"] / p["last_year_actual"] - 1) * 100, 1) if p["last_year_actual"] else None
        items.append({"visitor_type": name, "method": METHOD_NAME[method], "months": preds})
    return {"base_month": months[-1], "target_months": [p["year_month"] for p in items[0]["months"]],
            "items": items, "note": NOTE}
