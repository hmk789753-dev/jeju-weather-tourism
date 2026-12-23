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

오늘 기준 (2026-12-22): 카드는 '오늘 기준 다음 달부터 3개월'. 입도객 통계가 2개월쯤 늦게 나와서
DB 마지막 달과 이번 달 사이(예: 오늘 12-22, 자료 10월까지 → 11·12월)는 pending(통계 발표 전, 예측값)으로 따로 둡니다.
그래서 카드 달은 마지막 자료에서 3~5개월 뒤 — 24개월 시험(3~5개월 앞 평균 오차)에서도 방법 순위가 같아 방법은 그대로:
  전체 hw_g1 9.7% (growth1 10.9 · hw 10.1) / 내국인 growth1 10.5% (hw_g1 10.3 · median3 10.4, 0.2%p 차이라 유지)
  외국인 median3: 24개월은 growth1 23.9% < median3 28.7% 지만 최근 12개월은 median3 8.6% < growth1 9.1% (1~3개월 때와 같은 이유로 유지)
"""
from collections.abc import Sequence
from datetime import date

from app.models import VisitorIslandMonthly
from app.services.forecast_methods import MAX_AHEAD, TEST_MONTHS, forecast

MAX_HORIZON = 6        # 마지막 자료에서 최대 6개월 뒤까지 (자료가 그보다 오래되면 예측하지 않음)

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
NOTE = ("통계로 계산한 예측값입니다. 실제 자료가 아닙니다. 오늘 기준 다음 달부터 3개월이며, 입도객 통계가 늦게 나와 그 사이 달(pending)도 예측값입니다. 정확도는 최근 12개월을 같은 방법으로 예측해 본 결과(100 − 평균 오차)이고, "
        "예상 범위는 최근 12번 시험 중 9번이 들어간 폭입니다. 멀리 볼수록 정확도가 떨어집니다.")
SEASON = {3: "봄", 4: "봄", 5: "봄", 6: "여름", 7: "여름", 8: "여름", 9: "가을", 10: "가을", 11: "가을", 12: "겨울", 1: "겨울", 2: "겨울"}


class NotEnoughData(Exception):
    """예측에 필요한 자료가 부족할 때 (라우터가 503 으로 바꿈)."""


def month_diff(a: str, b: str) -> int:
    """a 에서 b 까지 몇 개월 (b 가 앞이면 음수)."""
    return (int(b[:4]) - int(a[:4])) * 12 + int(b[5:7]) - int(a[5:7])


def visitors_forecast(rows: Sequence[VisitorIslandMonthly], ahead: int = MAX_AHEAD, today: date | None = None) -> dict:
    """오늘 기준 다음 달부터 ahead 개월(카드) + 그 사이 통계 발표 전 달(pending)."""
    months = [r.year_month for r in rows]
    today = today or date.today()
    cur = f"{today.year}-{today.month:02d}"
    gap = max(0, month_diff(months[-1], cur))          # 마지막 자료 뒤 ~ 이번 달 (통계 발표 전)
    horizon = gap + ahead
    if horizon > MAX_HORIZON:
        raise NotEnoughData(f"입도객 자료가 {months[-1]}까지라 오늘 기준 예측을 하기엔 너무 오래됐습니다 (새 자료를 적재해 주세요)")
    if HW_START not in months or len(months) - months.index(HW_START) < 24 + TEST_MONTHS + horizon:
        raise NotEnoughData("예측에 필요한 입도객 자료가 부족합니다")
    start = months.index(HW_START)
    by_month = {r.year_month: r for r in rows}

    items = []
    for name, attr, method in METHODS:
        vals = [float(getattr(r, attr)) for r in rows]
        preds = forecast(months, vals, method, start, horizon)
        for p in preds:
            p["months_from_now"] = month_diff(cur, p["year_month"])   # 1 = 다음 달, 0 = 이번 달, 음수 = 지난 달
            p["pending"] = p["months_from_now"] <= 0
            ly = by_month.get(f"{int(p['year_month'][:4]) - 1}{p['year_month'][4:]}")
            p["season"] = SEASON[int(p["year_month"][5:])]
            p["last_year_actual"] = getattr(ly, attr) if ly else None
            p["yoy_pct"] = round((p["predicted"] / p["last_year_actual"] - 1) * 100, 1) if p["last_year_actual"] else None
        items.append({"visitor_type": name, "method": METHOD_NAME[method], "months": preds})
    return {"base_month": months[-1], "today": today.isoformat(),
            "target_months": [p["year_month"] for p in items[0]["months"] if not p["pending"]],
            "pending_months": [p["year_month"] for p in items[0]["months"] if p["pending"]],
            "items": items, "note": NOTE}
