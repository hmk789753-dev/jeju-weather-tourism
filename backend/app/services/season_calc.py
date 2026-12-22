"""계절 공통 계산 (2026-12-21 김경철, routers/season.py 에서 옮김). DB를 모릅니다 — 받은 행으로 계산만.

계절 구분 (팀 기준, dim_month.season): 봄 3~5월 / 여름 6~8월 / 가을 9~11월 / 겨울 12~2월.
  - 겨울에 붙이는 연도(season_year)는 기상청 방식: 12월이 속한 해 (2024.12~2025.02 = 2024 겨울).
계절 지수: 계절 1일 평균 ÷ 기간 전체 1일 평균 × 100 (100 = 평소, 130 = 그 계절에 30% 몰림).
쏠림 지수(spread): 가장 강한 계절 지수 − 가장 약한 계절 지수.
"""
from collections import defaultdict

from app.schemas.season import SeasonValues

SEASONS = ["봄", "여름", "가을", "겨울"]
from app.data_range import DATA_END, DATA_START, check_month_range   # 자료 범위 2020-01 ~ 2026-10 (팀 공통, 최글라라)
COVID = ("2020-01", "2023-12")                # 코로나 기간 (2026-12-21 팀 결정, 화면 표시·비교 문구 모두 같은 기준)


def season_of(month: int) -> str:
    if month in (3, 4, 5):
        return "봄"
    if month in (6, 7, 8):
        return "여름"
    if month in (9, 10, 11):
        return "가을"
    return "겨울"


def season_year(year: int, month: int) -> int:
    """겨울 1·2월은 앞 해(12월이 속한 해)의 겨울로 셈 — 기상청 방식."""
    return year - 1 if month in (1, 2) else year


def season_range(sy: int, season: str) -> tuple[str, str]:
    first = {"봄": 3, "여름": 6, "가을": 9, "겨울": 12}[season]
    end_y, end_m = (sy + 1, 2) if season == "겨울" else (sy, first + 2)
    return f"{sy}-{first:02d}", f"{end_y}-{end_m:02d}"


def r1(x: float | None) -> float | None:
    return None if x is None else round(x, 1)


def sv(d: dict[str, float | None]) -> SeasonValues:
    return SeasonValues(**{s: r1(d.get(s)) for s in SEASONS})


def seasonal_index(rows: list[dict], key: str = "k", value: str = "v") -> dict[str, dict]:
    """rows: {k, v, month, days_in_month} → 그룹별 계절 1일 평균·지수.

    기간 전체 1일 평균 = 네 계절 1일 평균의 평균 (계절마다 들어간 해 수가 달라도 공평하게).
    """
    acc: dict[str, dict[str, list[float]]] = defaultdict(lambda: {s: [0.0, 0] for s in SEASONS})
    for r in rows:
        if r[value] is None:
            continue
        a = acc[r[key]][season_of(r["month"])]
        a[0] += float(r[value])
        a[1] += r["days_in_month"]
    out = {}
    for k, by in acc.items():
        daily = {s: (v / d if d else None) for s, (v, d) in by.items()}
        vals = [x for x in daily.values() if x is not None]
        base = sum(vals) / len(vals) if vals else None
        idx = {s: (100 * x / base if x is not None and base else None) for s, x in daily.items()}
        got = [v for v in idx.values() if v is not None]
        out[k] = {
            "daily": daily,
            "base": base,
            "index": idx,
            "spread": (max(got) - min(got)) if len(got) == 4 else None,
            "peak": max(idx, key=lambda s: idx[s] if idx[s] is not None else -1) if got else None,
            "low": min(idx, key=lambda s: idx[s] if idx[s] is not None else 1e18) if got else None,
        }
    return out


def season_shares(stats: dict[str, dict]) -> dict[str, dict[str, float | None]]:
    """각 계절 안에서 그룹이 차지하는 몫(%). 예: 겨울 외국인 입도객 중 일본 몫."""
    tot = {s: sum(st["daily"][s] or 0 for st in stats.values()) for s in SEASONS}
    return {k: {s: (100 * (st["daily"][s] or 0) / tot[s] if tot[s] else None) for s in SEASONS} for k, st in stats.items()}


def in_months(rows: list[dict], start: str | None, end: str | None) -> list[dict]:
    """월별 행을 고른 기간(비우면 자료 전체 2020-01 ~ 2026-10) 안으로만 자름 — 기간 밖 달로 계산하지 않게 (2026-12-21 팀 규칙)."""
    lo, hi = start or DATA_START, end or DATA_END
    if start or end:
        check_month_range(lo, hi)
    return [r for r in rows if lo <= r["year_month"] <= hi]


def group_by_season_year(rows: list[dict], fields: list[str]) -> list[dict]:
    """rows: {year, month, days_in_month, year_month, <fields>} → 계절연도·계절별 합계와 1일 평균."""
    acc: dict[tuple[int, str], dict] = {}
    for r in rows:
        key = (season_year(r["year"], r["month"]), season_of(r["month"]))
        a = acc.setdefault(key, {"months": 0, "days": 0, "lo": r["year_month"], "hi": r["year_month"], **{f: 0.0 for f in fields}})
        a["lo"], a["hi"] = min(a["lo"], r["year_month"]), max(a["hi"], r["year_month"])
        a["months"] += 1
        a["days"] += r["days_in_month"]
        for f in fields:
            a[f] += float(r[f] or 0)
    out = []
    for (sy, s), a in sorted(acc.items(), key=lambda kv: (kv[0][0], SEASONS.index(kv[0][1]))):
        # 기간에 걸쳐 잘린 계절은 실제 들어간 달로 (예: 2024-07 ~ 2024-08 여름) — 기간 밖 달을 가리키지 않게
        sm, em = (season_range(sy, s) if a["months"] == 3 else (a["lo"], a["hi"]))
        out.append({"season_year": sy, "season": s, "start_month": sm, "end_month": em,
                    "months": a["months"], "is_complete": a["months"] == 3, "days": a["days"],
                    **{f: a[f] for f in fields}})
    return out


def clip(points: list[dict], start: str | None, end: str | None) -> list[dict]:
    """기간에 걸친 계절만 돌려줌 (값은 in_months 로 고른 기간 안 달로만 계산한 것)."""
    return [p for p in points if (not start or p["end_month"] >= start) and (not end or p["start_month"] <= end)]


def add_yoy(points: list[dict], field: str, out_field: str) -> None:
    """같은 계절 전년 대비 % (둘 다 완전한 계절일 때만)."""
    prev = {(p["season_year"], p["season"]): p for p in points}
    for p in points:
        q = prev.get((p["season_year"] - 1, p["season"]))
        ok = q and p["is_complete"] and q["is_complete"] and q[field]
        p[out_field] = r1(100 * (p[field] / q[field] - 1)) if ok else None


def add_shares(pts: list[dict], fields: dict[str, str]) -> None:
    """계절연도 안에서 각 계절이 차지하는 몫(%). 네 계절이 모두 완전한 해만 채움. fields: {원본 합계 키: 출력 키}"""
    by_year: dict[int, list[dict]] = defaultdict(list)
    for p in pts:
        by_year[p["season_year"]].append(p)
    for ps in by_year.values():
        full = len(ps) == 4 and all(p["is_complete"] for p in ps)
        for src, out in fields.items():
            tot = sum(p[src] for p in ps)
            for p in ps:
                p[out] = r1(100 * p[src] / tot) if full and tot else None
