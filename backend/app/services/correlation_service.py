"""날씨와 입도객의 상관계수 계산 — 계절마다 그 계절 달만으로 (2026-12-22 최글라라). 화면: 언제 왐서.

겨울 탭이면 기간 안의 겨울 달(12·1·2월)만 짝지어 r 을 냄 → 계절마다 값이 다름. 입도객은 전체(내국인+외국인).
- raw        그 계절 달마다 입도객과 날씨를 짝지은 상관계수 (-1 ~ +1)
- same_month 같은 달(다른 해) 평균과의 차이끼리 비교한 값 → "1월이라 춥고 1월이라 적게 온" 영향을 뺀 관계
요청한 기간 안의 달만 씀. r 은 같이 움직이는 정도일 뿐 원인을 뜻하지 않음.
"""
from math import sqrt

from sqlalchemy.orm import Session

from app.repositories import correlation_repository as repo
from app.services.season_calc import SEASONS, season_of

MIN_N = 6   # 이보다 짝이 적으면 r 을 내지 않음
ALL = "전체"   # 종합: 기간 안의 모든 달 (4계절 공통 날씨만)
Monthly = dict[str, float]

# (키, 이름, 단위, 보는 계절) — 4계절 공통 7가지 + 그 계절에만 뜻이 있는 날씨
# 한파일(최저 -12℃ 이하)은 2016년부터 제주 관측소 4곳에 하루도 없고 한파특보도 겨울 18달 중 5일뿐이라, 겨울 추위는 '영하인 날'·'체감 영하인 날'로 봄
WEATHER = [
    ("avg_temp_c", "평균기온", "℃", SEASONS), ("rain_mm", "강수량", "mm", SEASONS), ("rain_days", "비 온 날", "일", SEASONS),
    ("avg_wind_ms", "평균 풍속", "m/s", SEASONS), ("max_gust_ms", "최대 순간풍속", "m/s", SEASONS), ("avg_humidity_pct", "습도", "%", SEASONS),
    ("sunshine_hr", "일조시간", "시간", SEASONS),
    ("heatwave_days", "폭염일", "일", ["여름"]), ("tropical_night_days", "열대야", "일", ["여름"]), ("monsoon_days", "장마 일수", "일", ["여름"]),
    ("freezing_days", "영하인 날", "일", ["겨울"]), ("chill_days", "체감 영하인 날", "일", ["겨울"]), ("min_temp_c", "가장 추운 날 기온", "℃", ["겨울"]),
    ("temp_range_c", "일교차", "℃", ["봄", "가을"]),
]


def pearson(a: list[float], b: list[float]) -> float | None:
    n = len(a)
    if n < MIN_N:
        return None
    ma, mb = sum(a) / n, sum(b) / n
    saa, sbb = sum((x - ma) ** 2 for x in a), sum((y - mb) ** 2 for y in b)
    if not saa or not sbb:
        return None
    return round(sum((x - ma) * (y - mb) for x, y in zip(a, b)) / sqrt(saa * sbb), 2)


def _same_month_gap(v: Monthly, yms: list[str]) -> list[float]:
    """같은 달(다른 해) 평균과의 차이"""
    by: dict[str, list[float]] = {}
    for k in yms:
        by.setdefault(k[5:], []).append(v[k])
    return [v[k] - sum(by[k[5:]]) / len(by[k[5:]]) for k in yms]


def correlate(visitor: Monthly, factor: Monthly, season: str) -> dict:
    """한 계절 달만으로 (season='전체' 면 기간 안 모든 달로) 입도객 × 날씨 하나"""
    yms = sorted(k for k in visitor.keys() & factor.keys() if season in (ALL, season_of(int(k[5:]))))
    two = [k for k in yms if sum(x[5:] == k[5:] for x in yms) > 1]   # 같은 달이 두 해 이상 있는 달만
    return {
        "n": len(yms),
        "raw": pearson([visitor[k] for k in yms], [factor[k] for k in yms]),
        "same_month": pearson(_same_month_gap(visitor, two), _same_month_gap(factor, two)),
        # 이 값보다 0 에 가까우면 우연히도 나올 수 있는 크기 (95% 기준 어림값 1.96 ÷ √달 수)
        "chance": round(1.96 / sqrt(len(yms)), 2) if len(yms) >= MIN_N else None,
    }


def weather_correlation(db: Session, period: tuple[str, str]) -> dict:
    s, e = period
    visitor = repo.visitors(db, s, e)
    months = sorted(visitor)
    weather = repo.weather(db, [key for key, *_ in WEATHER], s, e)
    factors = []
    for key, label, unit, seasons in WEATHER:
        v = weather[key]
        if v is None:   # 팀 DB 에 표가 아직 없음
            continue
        factors.append({"key": key, "label": label, "unit": unit,
                        "values": [round(v[m], 2) if m in v else None for m in months],
                        "by_season": {x: correlate(visitor, v, x) for x in ([*seasons, ALL] if seasons == SEASONS else seasons)}})
    return {"period": [s, e], "months": months, "visitors": [visitor[m] for m in months], "factors": factors}
