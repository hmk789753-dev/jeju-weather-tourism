"""언제 왐서 계산: 계절 요약 · 월별 입도객과 날씨 · 비수기 깊이 (2026-12-22 최글라라). DB를 모릅니다 — 읽기는 repositories/season_trend_repository.py.

rows = 달마다 입도객, wx = {연월: 제주 날씨}. 둘 다 고른 기간 안의 달만 받습니다.
"""
import statistics as st
from collections import defaultdict
from typing import Any

from app.services.season_calc import SEASONS, season_of
from app.services.season_period import Key, Period, covid_season, key_of, pct, pick, recent_label


def visitors_of(r: dict, visitor_type: str = "전체") -> int:
    d, f = r["domestic_visitors"], r["foreign_visitors"]
    return d if visitor_type == "내국인" else f if visitor_type == "외국인" else d + f


def season_agg(rows: list[dict]) -> dict[Key, dict]:
    """(계절연도, 계절) → {v: 입도객, f: 외국인, d: 날 수, n: 달 수}"""
    agg: dict[Key, dict] = {}
    for r in rows:
        o = agg.setdefault(key_of(r["year_month"]), {"v": 0, "f": 0, "d": 0, "n": 0})
        o["v"] += visitors_of(r); o["f"] += r["foreign_visitors"]; o["d"] += r["days_in_month"]; o["n"] += 1
    return agg


def season_summary(rows: list[dict]) -> list[dict]:
    """계절연도 × 계절 요약. is_partial = 기간 안에 석 달이 다 없음"""
    agg = season_agg(rows)
    full_years = {sy for sy, _ in agg if all(agg.get((sy, s), {}).get("n") == 3 for s in SEASONS)}
    out = []
    for (sy, s), o in sorted(agg.items(), key=lambda x: (x[0][0], SEASONS.index(x[0][1]))):
        per_day = o["v"] / o["d"]
        prev = agg.get((sy - 1, s))
        year_total = sum(agg[(sy, x)]["v"] for x in SEASONS) if sy in full_years else None
        out.append({
            "season_year": sy, "season": s, "per_day": round(per_day),
            "foreign_pct": round(100 * o["f"] / o["v"], 1),
            "share_pct": round(100 * o["v"] / year_total, 1) if year_total else None,
            "vs_prev_pct": pct(per_day, prev["v"] / prev["d"]) if prev and prev["n"] == 3 and o["n"] == 3 else None,
            "is_partial": o["n"] < 3,
            "is_covid": covid_season(sy, s),
        })
    return out


def season_weather(wx: dict[str, dict]) -> dict[str, dict]:
    """계절 평균 날씨"""
    by: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for ym, w in wx.items():
        for k in ("temp", "rain", "rain_days"):
            by[season_of(int(ym[5:]))][k].append(float(w[k]))
    return {s: {"temp": round(st.mean(d["temp"]), 1), "rain": round(st.mean(d["rain"])), "rain_days": round(st.mean(d["rain_days"]), 1)} for s, d in by.items()}


def _num(v, digits: int = 1) -> float | None:
    return round(float(v), digits) if v is not None else None


def when(rows: list[dict], wx: dict[str, dict], season: str, p: Period) -> dict[str, Any]:
    """'언제 왐서' 화면 데이터"""
    ss = pick(season)
    by_season = season_weather(wx)
    monthly = []
    for r in rows:
        w = wx.get(r["year_month"]) or {}
        monthly.append({"ym": r["year_month"], "dom": r["domestic_visitors"], "fgn": r["foreign_visitors"], "days": r["days_in_month"],
                        "temp": _num(w.get("temp")), "rain": _num(w.get("rain"), 0), "rain_days": _num(w.get("rain_days"))})
    return {
        "season": season, "period": list(p),
        "summary": [r for r in season_summary(rows) if r["season"] in ss],
        "monthly": monthly,
        "weather": {s: by_season[s] for s in ss if s in by_season},
        "recent": recent_label(p),
    }


def offpeak(rows: list[dict], visitor_type: str, start_year: int, end_year: int) -> dict[str, Any]:
    """달력 연도마다 가장 붐비는 달 ÷ 가장 한산한 달 (1일 평균)"""
    years = []
    for y in range(start_year, end_year + 1):
        yr = [r for r in rows if r["year_month"][:4] == str(y)]
        if not yr:
            continue
        total = {int(r["year_month"][5:]): visitors_of(r, visitor_type) for r in yr}
        per_day = {int(r["year_month"][5:]): visitors_of(r, visitor_type) / r["days_in_month"] for r in yr}
        hi, lo = max(per_day, key=per_day.get), min(per_day, key=per_day.get)
        tot = sum(total.values()) if len(total) == 12 else None
        years.append({
            "year": y, "peak_month": hi, "peak_per_day": round(per_day[hi]), "low_month": lo, "low_per_day": round(per_day[lo]),
            "peak_low_ratio": round(per_day[hi] / per_day[lo], 2),
            "winter_share_pct": round(100 * (total[1] + total[2] + total[12]) / tot, 1) if tot else None,
            "is_partial": len(per_day) < 12,
        })
    full = [x for x in years if not x["is_partial"]]
    base, latest = (full[0], full[-1]) if len(full) > 1 else (None, full[-1] if full else None)
    return {
        "params": {"visitor_type": visitor_type, "start_year": start_year, "end_year": end_year},
        "years": years, "base": base, "latest": latest,
        "ratio_change": round(latest["peak_low_ratio"] - base["peak_low_ratio"], 2) if base and latest else None,
        "note": "달력 연도 기준(1~12월), 월 1일 평균 입도객. 2020~2023은 코로나 구간",
    }
