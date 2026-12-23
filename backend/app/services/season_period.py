"""언제 왐서 · 어디 감나가 함께 쓰는 기간 · 계절 도우미 (2026-12-22 최글라라, routers/season_trend.py 에서 옮김). DB를 모릅니다.

- 기간 p = (시작 연월, 끝 연월). 계산에는 그 안의 달만 씁니다.
- 계절 구분(season_of, season_year)은 season_calc.py 것 하나만 씁니다.
"""
from app.services.season_calc import COVID, SEASONS, season_of, season_year

DEFAULT_P = ("2023-03", "2026-02")   # 기간을 안 주면 최근 3년
YEARS = range(2019, 2027)            # 볼 수 있는 계절연도 (2020-01·02 는 2019 겨울)
Period = tuple[str, str]
Key = tuple[int, str]                # (계절연도, 계절)


class NoData(Exception):
    """고른 기간에 계산할 자료가 없음 → 라우터가 404 로 바꿈"""


def pct(a: float | None, b: float | None) -> float | None:
    """b 에 견준 a 의 증감률(%)"""
    return round(100 * (a / b - 1), 1) if a is not None and b else None


def pick(season: str) -> list[str]:
    return SEASONS if season == "전체" else [season]


def key_of(ym: str) -> Key:
    """'2025-01' → (2024, '겨울')"""
    y, m = int(ym[:4]), int(ym[5:])
    return season_year(y, m), season_of(m)


def is_covid(ym: str) -> bool:
    """코로나 = 2020-01 ~ 2023-12 (2026-12-21 팀 결정). 화면 표시와 계산에서 빼는 달 모두 이 기준"""
    return COVID[0] <= ym <= COVID[1]


def season_months(sy: int, s: str) -> list[str]:
    first = {"봄": 3, "여름": 6, "가을": 9, "겨울": 12}[s]
    return [f"{sy + (first + i - 1) // 12}-{(first + i - 1) % 12 + 1:02d}" for i in range(3)]


def months_in(season: str, p: Period) -> list[str]:
    """기간 안에 든 그 계절의 달 ('전체'면 기간 안 모든 달)"""
    return [m for sy in YEARS for s in pick(season) for m in season_months(sy, s) if p[0] <= m <= p[1]]


def covid_season(sy: int, s: str) -> bool:
    """석 달 중 하나라도 코로나 달이면 코로나 계절"""
    return any(is_covid(m) for m in season_months(sy, s))


def recent_years(s: str, p: Period) -> list[int]:
    """기간 안에 한 달이라도 든 그 계절의 계절연도"""
    return [sy for sy in YEARS if any(p[0] <= m <= p[1] for m in season_months(sy, s))]


def recent_label(p: Period) -> list[int]:
    """응답의 recent: [시작 계절연도, 끝 계절연도]"""
    return [key_of(ym)[0] for ym in p]


def span_years(months: dict[Key, set], s: str, p: Period) -> list[int]:
    """석 달이 다 있는 그 계절의 계절연도 ('기간 첫해 → 마지막 해' 비교용). months = (계절연도, 계절) → 자료가 있는 달"""
    return [sy for sy in recent_years(s, p) if len(months.get((sy, s), ())) == 3]


def compare_years(rows: list[dict]) -> list[dict]:
    """해끼리 비교할 계절: 석 달이 다 있는 첫 해부터 (없으면 마지막 해만). rows = 한 계절의 season_summary 줄(오래된 해부터)

    기간이 1월에 시작하면 그 1~2월은 12월이 없는 겨울 → '2019 겨울'처럼 기간 밖 해로 나오지 않게 뺌. 화면(season_kit.js seasonYears)과 같은 기준
    """
    i = next((i for i, r in enumerate(rows) if not r["is_partial"]), len(rows) - 1)
    return rows[max(i, 0):]


def use_years(months: dict[Key, set], s: str, p: Period) -> list[int]:
    """평균·Top 에 쓸 계절연도: 석 달이 다 있는 해, 없으면(짧은 기간) 자료가 있는 해"""
    return span_years(months, s, p) or [sy for sy in recent_years(s, p) if months.get((sy, s))]
