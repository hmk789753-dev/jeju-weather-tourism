"""3개월 예측에 날씨 붙이기 (2026-12-22 홍미경).

예측하는 달마다
  normal    : 평년 날씨 = DB(weather_station_monthly) 최근 10년 같은 달 평균 (관측소 4곳 평균, 순간풍속은 4곳 중 최대)
  observed  : 이미 시작된 달이면 기상청 ASOS API 로 받은 실제 날씨 (app/kma_client.py)
  outlook   : 기상청 3개월 전망 (API 가 없어 app/kma_outlook.json 에 손으로 적음)
  scenarios : '비 많은 달' 등이 오면 전체 입도객이 몇 % 달라지나 → 예측값에 곱한 숫자
              효과 = 코로나 뒤(2024-01 ~) 달 중 그 날씨였던 달과 아닌 달의 '같은 달 평균 대비 1일 입도객' 차이
              (판정 기준은 services/season_weather_service.py 의 WEATHER_CONDITIONS 그대로, 2026-12-23 #28 병합 뒤 자리 옮김)
              가능성 = 최근 10년 같은 달 중 그 날씨였던 해 수 (절반 넘게 그랬으면 그 달의 보통이라 뺌 — 예: 겨울 강풍)
효과는 1~2% 정도로 작고 달 수가 적어 '참고용 시나리오'입니다. 예측값 자체는 바꾸지 않습니다.
"""
import json
import statistics as st
from collections import defaultdict
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app.models import VisitorIslandMonthly, WeatherStationMonthly
from app.services.season_weather_service import WEATHER_CONDITIONS
from app.services.forecast_methods import days_in

EFFECT_START = "2024-01"          # 코로나(2020-01 ~ 2023-12) 뒤 달로만 효과 계산
NORMAL_YEARS = 10                 # 평년 = 최근 10년 같은 달 평균
MIN_MONTHS = 3                    # 그 날씨였던 달이 3달 미만이면 시나리오에서 뺌 (Q11 과 같은 기준)
MAX_CHANCE = 0.5                  # 10년 중 절반 넘게 그랬던 날씨는 그 달의 '보통'이라 시나리오에서 뺌 (예: 겨울 강풍)
SCENARIOS = ("rainy", "strong_wind", "heat")   # 비 많은 달 · 강풍 달 · 폭염 달
SHORT = {"rainy": "비 온 날 많음", "strong_wind": "강풍", "heat": "폭염"}
OUTLOOK_FILE = Path(__file__).resolve().parents[1] / "kma_outlook.json"
NOTE = ("평년 = 최근 10년 같은 달 평균(관측소 4곳). 시나리오 = 그런 날씨였던 달에 전체 입도객이 평소보다 몇 % 달랐는지(2024년 이후)를 예측값에 곱한 참고값. "
        "효과가 1~2%로 작아 예측 범위 안에 들어갑니다.")


def by_month(rows: Sequence[WeatherStationMonthly]) -> dict[str, dict]:
    """관측소 4곳 → 달 하나 (Q11 과 같은 묶음: 강수일·강수량·폭염일·기온 = 평균, 순간풍속 = 최대)."""
    g: dict[str, list] = defaultdict(list)
    for r in rows:
        g[r.year_month].append(r)
    f = lambda v: float(v or 0)
    return {ym: {"rain_days": st.mean(f(r.rain_days) for r in rs), "rain": st.mean(f(r.rain_mm) for r in rs),
                 "gust_max": max(f(r.max_gust_ms) for r in rs), "heat": st.mean(f(r.heatwave_days) for r in rs),
                 "temp": st.mean(f(r.avg_temp_c) for r in rs)} for ym, rs in g.items()}


def _same_month(wm: dict[str, dict], m: int, upto: str) -> list[str]:
    """upto 보다 앞선, 같은 달(m월)의 최근 NORMAL_YEARS 해."""
    return sorted(ym for ym in wm if int(ym[5:]) == m and ym < upto)[-NORMAL_YEARS:]


def _avg(wm: dict[str, dict], yms: list[str]) -> dict:
    return {k: st.mean(wm[ym][k] for ym in yms) for k in ("rain_days", "rain", "gust_max", "heat", "temp")}


def normal(wm: dict[str, dict], ym: str) -> dict | None:
    """ym 달의 평년 날씨 (그 달 전 같은 달 최근 10년 평균). 자료가 없으면 None. — 기관 브리핑(briefing_service)도 씀"""
    yms = _same_month(wm, int(ym[5:]), ym)
    return _avg(wm, yms) if yms else None


def effects(visitors: Sequence[VisitorIslandMonthly], wm: dict[str, dict], attr: str = "total_visitors") -> dict[str, dict]:
    """날씨 조건마다 입도객 효과(%p): 그 날씨였던 달 − 아닌 달 (각각 같은 달 평균 대비 1일 입도객 %)."""
    pdv = {r.year_month: float(getattr(r, attr)) / days_in(r.year_month) for r in visitors
           if r.year_month >= EFFECT_START and r.year_month in wm}
    by_m: dict[int, list[str]] = defaultdict(list)
    for ym in pdv:
        by_m[int(ym[5:])].append(ym)
    out = {}
    for name in SCENARIOS:
        hit_fn: Callable = WEATHER_CONDITIONS[name][1]
        hit, miss = [], []
        for m, yms in by_m.items():
            if len(yms) < 2:   # 같은 달이 두 해 이상 있어야 비교
                continue
            av, aw = st.mean(pdv[y] for y in yms), _avg(wm, yms)
            for y in yms:
                (hit if hit_fn(wm[y], aw) else miss).append(100 * (pdv[y] / av - 1))
        out[name] = {"months": len(hit), "effect_pct": round(st.mean(hit) - st.mean(miss), 1) if hit and miss else None}
    return out


def load_outlook(path: Path = OUTLOOK_FILE) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _outlook_month(o: dict | None) -> dict | None:
    """{"temp": {"낮음":20,"비슷":50,"높음":30}, ...} → 가장 큰 확률 칸."""
    if not o:
        return None
    out = {}
    for k in ("temp", "rain"):
        p = o.get(k)
        if isinstance(p, dict) and p:
            top = max(p, key=p.get)
            out[k] = top
            out[k + "_prob"] = {a: int(b) for a, b in p.items()}
    return out or None


def attach(result: dict, visitors: Sequence[VisitorIslandMonthly], weather: Sequence[WeatherStationMonthly],
           observe: Callable[[str], dict | None] | None = None, outlook: dict | None = None) -> dict:
    """예측 결과(result)에 result['weather'] 를 붙여 돌려줌. observe(ym) = 실제 날씨 (없으면 None)."""
    wm = by_month(weather)
    if not wm:
        return result
    eff = effects(visitors, wm)
    outlook = outlook if outlook is not None else load_outlook()
    total = result["items"][0]["months"]          # 전체
    # 실제 날씨는 달마다 차례로 부르지 않고 한꺼번에 (기상청이 느려도 기다림이 달 수만큼 늘지 않게)
    yms_all = [p["year_month"] for p in total]
    if observe and yms_all:
        with ThreadPoolExecutor(len(yms_all)) as ex:
            observed = dict(zip(yms_all, ex.map(observe, yms_all)))
    else:
        observed = {}
    months = []
    for p in total:
        ym, m = p["year_month"], int(p["year_month"][5:])
        yms = _same_month(wm, m, ym)
        if not yms:
            continue
        nw = _avg(wm, yms)
        normal = {"temp_c": round(nw["temp"], 1), "rain_mm": round(nw["rain"]), "rain_days": round(nw["rain_days"], 1),
                  "max_gust_ms": round(nw["gust_max"], 1), "heatwave_days": round(nw["heat"], 1),
                  "years": f"{yms[0][:4]}–{yms[-1][:4]}"}
        scen = []
        for name in SCENARIOS:
            e = eff[name]
            hit_fn = WEATHER_CONDITIONS[name][1]
            k = sum(1 for y in yms if hit_fn(wm[y], nw))
            if e["effect_pct"] is None or e["months"] < MIN_MONTHS or k == 0 or k / len(yms) > MAX_CHANCE:
                continue
            scen.append({"condition": name, "label": WEATHER_CONDITIONS[name][0], "short": SHORT[name],
                         "effect_pct": e["effect_pct"], "effect_months": e["months"],
                         "chance": f"{len(yms)}년 중 {k}번", "chance_pct": round(100 * k / len(yms)),
                         "predicted": round(p["predicted"] * (1 + e["effect_pct"] / 100))})
        obs = observed.get(ym)
        happened = adjusted = None
        if obs and obs.get("complete"):
            w = {"rain_days": obs["rain_days"], "rain": obs["rain_mm"], "gust_max": obs["max_gust_ms"], "heat": obs["heatwave_days"]}
            happened = [n for n in SCENARIOS if WEATHER_CONDITIONS[n][1](w, nw)]
            f = 1.0
            for s in scen:
                if s["condition"] in happened:
                    f *= 1 + s["effect_pct"] / 100
            adjusted = round(p["predicted"] * f)
        months.append({"year_month": ym, "normal": normal, "observed": obs,
                       "outlook": _outlook_month((outlook.get("months") or {}).get(ym)),
                       "scenarios": scen, "happened": happened, "adjusted": adjusted})
    eff_months = sorted(r.year_month for r in visitors if r.year_month >= EFFECT_START and r.year_month in wm)
    result["weather"] = {
        "months": months,
        "effect_basis": f"{eff_months[0]} ~ {eff_months[-1]} ({len(eff_months)}개월, 코로나 뒤)" if eff_months else None,
        "outlook_issued": outlook.get("issued"),
        "note": NOTE,
    }
    return result
