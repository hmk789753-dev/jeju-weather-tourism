"""예측 방법 (순수 계산, 2026-12-21 홍미경). 숫자 목록만 받고 돌려줍니다 — DB·API와 무관.

- 2월 일수 차이를 없애려고 '하루 평균'으로 계산한 뒤 그 달 일수를 곱합니다.
- 외부 라이브러리 없이 Python 기본 기능만 씁니다.
"""
import calendar
import itertools

TEST_MONTHS = 12   # 정확도 시험에 쓰는 최근 달 수
BAND_Q = 0.8       # 범위: 시험 오차의 80%가 들어가는 폭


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
