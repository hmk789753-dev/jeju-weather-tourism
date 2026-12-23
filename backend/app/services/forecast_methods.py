"""예측 방법 (순수 계산, 2026-12-21 홍미경). 숫자 목록만 받고 돌려줍니다 — DB·API와 무관.

- 2월 일수 차이를 없애려고 '하루 평균'으로 계산한 뒤 그 달 일수를 곱합니다.
- 외부 라이브러리 없이 Python 기본 기능만 씁니다.
- 1~3개월 뒤를 예측합니다. 'k개월 뒤' 예측의 정확도는 최근 12개월을 k개월 전 시점에서
  '모르는 척' 예측해 본 결과로 따로 잽니다 (멀리 볼수록 정확도가 떨어지는 것이 보이게).
"""
import calendar
import itertools

TEST_MONTHS = 12   # 정확도 시험에 쓰는 최근 달 수
BAND_Q = 0.8       # 범위: 작은 쪽부터 int(12 × 0.8) = 9번째 오차 → 최근 12번 시험 중 9번(75%)이 이 범위 안. 화면은 '예상 범위'로 씀 (2026-12-23 강사 피드백)
MAX_AHEAD = 3      # 최대 몇 개월 뒤까지


def days_in(ym: str) -> int:
    return calendar.monthrange(int(ym[:4]), int(ym[5:7]))[1]


def next_month(ym: str) -> str:
    y, m = int(ym[:4]), int(ym[5:7]) + 1
    return f"{y + 1}-01" if m > 12 else f"{y}-{m:02d}"


def growth3(h: list[float], t: int, k: int = 1) -> float:
    """h[:t]만 알 때 h[t+k-1] 예측: 작년 같은 달 × 최근 3개월(전년 같은 달 대비) 증가율 평균."""
    g = sum(h[t - i] / h[t - i - 12] for i in range(1, 4)) / 3
    return h[t + k - 1 - 12] * g


def _hw(y: list[float], a: float, b: float, g: float, k: int = 1) -> float | None:
    """Holt-Winters 곱하기 계절: y 다음 k칸째 예측. 처음 두 해로 시작값을 잡음."""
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
    return (level + k * trend) * season[(len(y) + k - 1) % 12]


_GRID = list(itertools.product((0.2, 0.4, 0.6), (0, 0.05, 0.1), (0.1, 0.3, 0.5)))


def holt_winters(h: list[float], t: int, start: int, k: int = 1) -> float:
    """h[start:t]로 학습해 h[t+k-1]을 예측. 매개변수는 그 직전 12개월 한 칸 예측 오차가 가장 작은 것(미래 값은 안 씀)."""
    best = None
    for a, b, g in _GRID:
        errs = [abs(p - h[u]) / h[u] for u in range(t - 12, t) if (p := _hw(h[start:u], a, b, g))]
        if errs:
            e = sum(errs) / len(errs)
            if best is None or e < best[0]:
                best = (e, a, b, g)
    p = _hw(h[start:t], *best[1:], k=k) if best else None
    return p if p is not None else growth3(h, t, k)


def growth1(h: list[float], t: int, k: int = 1) -> float:
    """작년 같은 달 × 지난달(전년 같은 달 대비) 증가율 — 가장 최근 흐름을 바로 반영."""
    return h[t + k - 1 - 12] * h[t - 1] / h[t - 13]


def method_fn(method: str, hw_start: int):
    """방법 이름 → 예측 함수 f(h, t, k).
    2026-12-22 정확도 높이기: 한 방법만 쓰면 어떤 해엔 잘 맞고 어떤 해엔 크게 틀림 → 여러 방법을 섞음
      hw_g1   : Holt-Winters 와 '지난달 증가율' 의 평균 (전체)
      growth1 : 작년 같은 달 × 지난달 증가율 (내국인)
      median3 : Holt-Winters · 지난달 증가율 · 최근 3개월 증가율 세 예측 중 가운데 값 (외국인, 하나가 크게 틀려도 버팀)"""
    hw = lambda h, t, k: holt_winters(h, t, hw_start, k)   # noqa: E731
    if method == "hw":
        return hw
    if method == "growth1":
        return growth1
    if method == "hw_g1":
        return lambda h, t, k: (hw(h, t, k) + growth1(h, t, k)) / 2
    if method == "median3":
        return lambda h, t, k: sorted([hw(h, t, k), growth1(h, t, k), growth3(h, t, k)])[1]
    return growth3


def forecast(months: list[str], values: list[float], method: str, hw_start: int, ahead: int = MAX_AHEAD) -> list[dict]:
    """months/values = 월별 실제 값(오래된 순). 1 ~ ahead 개월 뒤 예측 + 각각의 시험 결과."""
    daily = [v / days_in(m) for m, v in zip(months, values)]
    f = method_fn(method, hw_start)
    n = len(months)
    out, target = [], months[-1]
    for k in range(1, ahead + 1):
        # 시험: 최근 12개월의 각 달 T를, T보다 k개월 앞 시점까지의 자료만으로 예측
        test = []
        for t in range(n - TEST_MONTHS, n):
            p = f(daily, t - k + 1, k) * days_in(months[t])
            test.append({"year_month": months[t], "actual": round(values[t]), "predicted": round(p),
                         "error_pct": round((p - values[t]) / values[t] * 100, 1)})
        target = next_month(target)
        pred = f(daily + [0.0] * k, n, k) * days_in(target)
        errs = sorted(abs(x["error_pct"]) for x in test)
        band = errs[max(0, int(len(errs) * BAND_Q) - 1)]
        mape = round(sum(errs) / len(errs), 1)
        out.append({
            "year_month": target,
            "months_ahead": k,
            "predicted": round(pred),
            "low": round(pred * (1 - band / 100)),
            "high": round(pred * (1 + band / 100)),
            "band_pct": band,
            "backtest_mape_pct": mape,
            "accuracy_pct": round(100 - mape, 1),
            "backtest": test,
        })
    return out
