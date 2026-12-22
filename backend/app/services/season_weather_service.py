"""날씨와의 관계 계산: 날씨가 나쁜 달 입도객 · 날씨별 관광지 유형 · 입도객 × 날씨 상관 (2026-12-22 최글라라). DB를 모릅니다.

코로나 달(2020-01 ~ 2023-12)은 나쁜 달 비교와 유형 계산에서 뺍니다.
"""
import statistics as st
from collections import defaultdict
from typing import Any

from app.services.season_calc import season_of
from app.services.season_period import NoData, Period, is_covid, pick
from app.services.season_when_service import visitors_of
from app.services.season_where_service import KINDS, SEARCH_NOTE, kind_of

WEATHER_CONDITIONS = {
    # 이름: (설명, 판정) — 월별 날씨(관측소 4곳 평균, 순간풍속은 4곳 중 최대)를 같은 달(다른 해) 평균과 비교
    "rainy": ("비 온 날이 많은 달 (같은 달 평균보다 3일 이상 많음)", lambda w, a: w["rain_days"] >= a["rain_days"] + 3),
    "heavy_rain": ("비가 많은 달 (월 강수량이 같은 달 평균의 1.5배 이상)", lambda w, a: w["rain"] >= 1.5 * a["rain"]),
    "strong_wind": ("강풍 달 (최대 순간풍속 25m/s 이상)", lambda w, a: w["gust_max"] >= 25),
    "heat": ("폭염 달 (폭염일 3일 이상)", lambda w, a: w["heat"] >= 3),
}
CONDITION_KEYS = ("rain_days", "rain", "gust_max", "heat")
# 날씨 지표: (이름, 단위, 한 단계, 조회 열)
WEATHER_KIND_METRIC = {"avg_temp_c": ("평균기온", "℃", 5, "temp"), "rain_mm": ("월 강수량", "mm", 100, "rain"), "max_gust_ms": ("최대 순간풍속", "m/s", 5, "gust_avg")}


def pearson(a: list[float], b: list[float]) -> float | None:
    n = len(a)
    if n < 3:
        return None
    ma, mb = sum(a) / n, sum(b) / n
    sa = sum((x - ma) ** 2 for x in a) ** 0.5; sb = sum((y - mb) ** 2 for y in b) ** 0.5
    return round(sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (sa * sb), 2) if sa and sb else None


def detrend(v: list[float]) -> list[float]:
    """해마다 늘거나 주는 흐름(직선)을 뺌"""
    n = len(v); mt, mv = (n - 1) / 2, sum(v) / n
    k = sum((t - mt) * (x - mv) for t, x in enumerate(v)) / sum((t - mt) ** 2 for t in range(n))
    return [x - (mv + k * (t - mt)) for t, x in enumerate(v)]


def weather_impact(rows: list[dict], wx: dict[str, dict], season: str, visitor_type: str, p: Period) -> dict[str, Any]:
    """날씨가 나쁜 달의 1일 평균 입도객이 '같은 달(다른 해) 평균'보다 얼마나 적은지"""
    wd = {ym: {k: float(w[k] or 0) for k in CONDITION_KEYS} for ym, w in wx.items()}
    per_day = {r["year_month"]: visitors_of(r, visitor_type) / r["days_in_month"] for r in rows if not is_covid(r["year_month"]) and r["year_month"] in wd}
    by_m: dict[int, list[str]] = defaultdict(list)
    for ym in per_day:
        by_m[int(ym[5:])].append(ym)
    ok = [ym for yms in by_m.values() if len(yms) >= 2 for ym in yms]   # 같은 달이 두 해 이상 있어야 비교
    avg_v = {m: st.mean(per_day[ym] for ym in yms) for m, yms in by_m.items()}
    avg_w = {m: {k: st.mean(wd[ym][k] for ym in yms) for k in CONDITION_KEYS} for m, yms in by_m.items()}
    ss = pick(season)
    sel = [ym for ym in ok if season_of(int(ym[5:])) in ss]
    out = []
    for name, (label, hit_fn) in WEATHER_CONDITIONS.items():
        hit, miss = [], []
        for ym in sel:
            m = int(ym[5:])
            (hit if hit_fn(wd[ym], avg_w[m]) else miss).append(100 * (per_day[ym] / avg_v[m] - 1))
        out.append({
            "condition": name, "label": label, "months": len(hit),
            "vs_expected_pct": round(st.mean(hit), 1) if hit else None,
            "others_vs_expected_pct": round(st.mean(miss), 1) if miss else None,
            "difference_pct": round(st.mean(hit) - st.mean(miss), 1) if hit and miss else None,
        })
    return {"params": {"season": season, "visitor_type": visitor_type, "start": p[0], "end": p[1]}, "total_months": len(sel), "conditions": out,
            "note": "같은 달(다른 해) 평균 대비 %. 월 단위라 달 수가 적음(3달 미만은 참고만). 코로나 구간 제외"}


def weather_kind(search: list[dict], wx: dict[str, dict], weather: str, age_group: str, p: Period) -> dict[str, Any]:
    """날씨에 따라 찾는 관광지 유형. search 는 그 연령대의 검색 행만. 1~12월이 한 번씩 없으면 NoData"""
    label, unit, step, col = WEATHER_KIND_METRIC[weather]
    wm = {ym: float(w[col]) for ym, w in wx.items() if w[col] is not None}
    ks: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for r in search:
        ks[r["ym"]][kind_of(r["name"])] += r["n"]
    yms = sorted(ym for ym in ks if ym in wm and not is_covid(ym))
    if {int(ym[5:]) for ym in yms} != set(range(1, 13)):
        raise NoData("자료 없음: 고른 기간에 코로나(2020~2023) 뒤 1~12월 자료가 모두 있어야 계산할 수 있어요.")
    share = {ym: {k: 100 * ks[ym][k] / sum(ks[ym].values()) for k in KINDS} for ym in yms}

    def by_month(v: dict[str, float]) -> list[float]:   # 1~12월 평균
        return [st.mean(v[ym] for ym in yms if int(ym[5:]) == m) for m in range(1, 13)]

    def dev(v: dict[str, float]) -> list[float]:   # 같은 달 평균과의 차이 (해마다의 흐름도 뺌)
        mm = by_month(v)
        return detrend([v[ym] - mm[int(ym[5:]) - 1] for ym in yms])

    wprof, wdev = by_month(wm), dev(wm)
    res = []
    for k in KINDS[:4]:
        v = {ym: share[ym][k] for ym in yms}
        kp = by_month(v)
        mw, mk = st.mean(wprof), st.mean(kp)
        slope = sum((x - mw) * (y - mk) for x, y in zip(wprof, kp)) / sum((x - mw) ** 2 for x in wprof)
        res.append({"kind": k, "r_season": pearson(wprof, kp), "r_dev": pearson(wdev, dev(v)),
                    "per_step_pp": round(slope * step, 1), "monthly_share_pct": [round(x, 1) for x in kp]})
    top = max(res, key=lambda x: abs(x["per_step_pp"]))
    same_way = top["r_dev"] is not None and abs(top["r_dev"]) >= 0.2 and (top["r_dev"] > 0) == (top["per_step_pp"] > 0)
    return {
        "params": {"weather": weather, "age_group": age_group, "start": p[0], "end": p[1]}, "label": label, "unit": unit, "step": step,
        "months": list(range(1, 13)), "monthly_weather": [round(v, 1) for v in wprof], "n_months": len(yms), "kinds": res,
        "summary": f"{label}이 {step}{unit} 오를 때 {top['kind']} 검색 비중 {top['per_step_pp']:+.1f}%p (12개월 평균 기준)"
                   + ("" if same_way else " · 다만 계절 효과를 빼면 관계가 약하거나 반대라, 날씨보다 계절(휴가철)이 겹친 결과로 봐야 함"),
        "note": "r_season 은 계절이 함께 움직인 결과가 섞여 있음. r_dev 가 0에 가까우면 날씨 자체보다 계절(방학·휴가) 영향일 수 있음. " + SEARCH_NOTE,
    }


def visitor_corr(rows: list[dict], wx: dict[str, dict]) -> dict | None:
    """달마다 입도객 × 날씨 상관 r: {날씨: (그대로, 같은 달(다른 해) 평균을 뺀 뒤), n: 달 수} (화면 '입도객과 날씨' 칸과 같은 계산)"""
    out: dict[str, Any] = {}
    for k in ("temp", "rain", "rain_days"):
        q = [(r["year_month"], visitors_of(r), float(wx[r["year_month"]][k])) for r in rows if r["year_month"] in wx and wx[r["year_month"]][k] is not None]
        if len(q) < 4:
            continue
        by: dict[str, list] = defaultdict(list)
        for ym, v, w in q:
            by[ym[5:]].append((v, w))
        dv, dw = [], []
        for xs in by.values():
            if len(xs) > 1:
                mv, mw = sum(v for v, _ in xs) / len(xs), sum(w for _, w in xs) / len(xs)
                dv += [v - mv for v, _ in xs]; dw += [w - mw for _, w in xs]
        out[k] = (pearson([v for _, v, _ in q], [w for _, _, w in q]), pearson(dv, dw) if len(dv) >= 6 else None)
        out["n"] = len(q)
    return out if any(v[0] is not None for k, v in out.items() if k != "n") else None
