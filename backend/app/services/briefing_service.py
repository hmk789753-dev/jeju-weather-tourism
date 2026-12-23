"""기관 브리핑 계산 (2026-12-23 홍미경) — 제주관광공사 · 도 관광 부서가 '다음 3개월 언제 무엇을 홍보 · 분산할지' 판단하도록.
(기획서 주 사용자의 일: 비수기 대책 · 홍보 시기와 소재 · 지역 분산 · 기상 악화 대응)

① 홍보 시기       : 다음 3개월 예측 입도객이 평소(최근 3년 하루 평균)보다 얼마나 붐비는지 + 그 달 평년 날씨 위험
   한산한 달 = 비수기 홍보 집중, 붐비는 달 = 분산 안내
   붐빔은 '하루 평균'으로 비교 (2월처럼 날수가 적은 달이 한산하게 보이지 않게)
② 축제 · 행사 적기 : 1년 12달을 '관광객이 적은가(분산 효과)'와 '야외 행사에 날씨가 괜찮은가'로 나눠 추천
③ 준비 시점       : 3개월 뒤 처음 오는 성수기 달 → 분산 안내(덜 붐비는 곳 · 평일 상품)를 언제까지 준비할지
계산만 합니다. DB 읽기는 리포지토리, URL 은 routers/briefing.py.
"""
import statistics as st
from collections.abc import Sequence

from app.models import VisitorIslandMonthly, WeatherStationMonthly
from app.services import forecast_weather
from app.services.forecast_methods import days_in, next_month

RECENT_YEARS = 3          # 평소 = 자료가 12달 다 있는 최근 3년 (메인 '최근 3년'과 같은 기간)
BUSY_PCT = 5.0            # 평소 하루 평균보다 +5% 이상 → 붐빔, -5% 이하 → 한산
PEAK_PCT = 3.0            # 준비 시점: 연평균보다 +3% 이상인 첫 달을 성수기 시작으로 봄
PREP_LEAD = 2             # 성수기 2개월 전까지 분산 안내 준비
LOOK_AHEAD = 6            # 성수기를 찾는 범위 (예측 마지막 달 뒤 6개월)

# 야외 행사에 괜찮은 날씨 (최근 3년 같은 달 평균, 관측소 4곳)
OUTDOOR_RAIN_DAYS = 11.5  # 비 온 날(0.1mm 이상)이 이보다 적고
OUTDOOR_TEMP = (10.0, 25.0)   # 평균기온이 이 사이이고
OUTDOOR_HEAT_DAYS = 1.0   # 폭염일이 이보다 적은 달

# 날씨 위험 (평년 = 최근 10년 같은 달, forecast_weather 와 같은 값)
RISK_RULES = (  # (종류, 조건, 글자)
    ("wind", lambda w: w["gust_max"] >= 30, lambda w: f"강풍 (평년 최대 순간풍속 {w['gust_max']:.1f} m/s)"),
    ("rain", lambda w: w["rain_days"] >= 12, lambda w: f"비 잦음 (평년 {w['rain_days']:.1f}일)"),
    ("heat", lambda w: w["heat"] >= 2, lambda w: f"폭염 (평년 {w['heat']:.1f}일)"),
    ("cold", lambda w: w["temp"] <= 8, lambda w: f"추위 (평년 평균기온 {w['temp']:.1f}℃)"),
)

NOTE = ("평소 = 최근 3년(12달이 다 있는 해) 하루 평균 입도객. 붐빔 % = 예측 하루 평균 ÷ 평소 − 1. "
        "행사 적기 = 관광객이 연평균보다 적은 달(분산 효과) 가운데 비 온 날 11.5일 미만 · 평균기온 10~25℃ · 폭염 1일 미만이면 야외, 아니면 실내 · 야간. "
        "한산한 달은 비수기 홍보, 붐비는 달은 분산 안내를 정하는 근거입니다.")


def recent_years(rows: Sequence[VisitorIslandMonthly], n: int = RECENT_YEARS) -> list[int]:
    """12달이 다 있는 해 가운데 최근 n개 (오래된 해부터)."""
    count: dict[int, int] = {}
    for r in rows:
        y = int(r.year_month[:4])
        count[y] = count.get(y, 0) + 1
    full = sorted(y for y, c in count.items() if c == 12)
    return full[-n:]


def month_profile(rows: Sequence[VisitorIslandMonthly], weather: Sequence[WeatherStationMonthly],
                  years: list[int]) -> list[dict]:
    """1~12월 각각: 하루 평균 관광객이 1년 하루 평균보다 몇 % 많은지 + 같은 해들의 날씨 평균."""
    vis = {r.year_month: float(r.total_visitors) / days_in(r.year_month) for r in rows if int(r.year_month[:4]) in years}
    if len(vis) < 12 * len(years) or not years:
        return []
    avg = st.mean(vis.values())
    wm = forecast_weather.by_month(weather)
    out = []
    for m in range(1, 13):
        yms = [f"{y}-{m:02d}" for y in years]
        w = [wm[ym] for ym in yms if ym in wm]
        crowd = round((st.mean(vis[ym] for ym in yms) / avg - 1) * 100, 1)
        p = {"month": m, "crowd_pct": crowd,
             "rain_days": round(st.mean(x["rain_days"] for x in w), 1) if w else None,
             "temp_c": round(st.mean(x["temp"] for x in w), 1) if w else None,
             "heatwave_days": round(st.mean(x["heat"] for x in w), 1) if w else None}
        p.update(festival_kind(p))
        out.append(p)
    return out


def festival_kind(p: dict) -> dict:
    """한 달의 행사 적합도: outdoor(야외 추천) · indoor(실내 · 야간 추천) · busy(이미 붐빔 — 분산 효과 작음)."""
    if p["crowd_pct"] >= 0:
        return {"kind": "busy", "label": "이미 붐빔"}
    ok = (p["rain_days"] is not None and p["rain_days"] < OUTDOOR_RAIN_DAYS
          and OUTDOOR_TEMP[0] <= p["temp_c"] <= OUTDOOR_TEMP[1] and p["heatwave_days"] < OUTDOOR_HEAT_DAYS)
    return {"kind": "outdoor", "label": "야외 행사 추천"} if ok else {"kind": "indoor", "label": "실내 · 야간 행사 추천"}


def _level(pct: float) -> str:
    return "붐빔" if pct >= BUSY_PCT else "한산" if pct <= -BUSY_PCT else "보통"


def _risks(w: dict | None) -> list[dict]:
    if not w:
        return []
    return [{"kind": k, "label": text(w)} for k, cond, text in RISK_RULES if cond(w)]


def build(rows: Sequence[VisitorIslandMonthly], weather: Sequence[WeatherStationMonthly], forecast: dict) -> dict:
    """예측 결과(forecast_service.visitors_forecast)와 월별 자료로 브리핑을 만듦."""
    years = recent_years(rows)
    prof = month_profile(rows, weather, years)
    sel = [r for r in rows if int(r.year_month[:4]) in years]
    # 평소 하루 평균 = 최근 3년 입도객 합 ÷ 날수 합
    usual = sum(float(r.total_visitors) for r in sel) / sum(days_in(r.year_month) for r in sel) if sel else None
    wm = forecast_weather.by_month(weather)
    total = forecast["items"][0]["months"]          # 전체 입도객
    targets = set(forecast["target_months"])

    months = []
    for p in total:
        if p["year_month"] not in targets:
            continue
        ym, m = p["year_month"], int(p["year_month"][5:])
        w = forecast_weather.normal(wm, ym)
        daily = p["predicted"] / days_in(ym)
        pct = round((daily / usual - 1) * 100, 1) if usual else None
        fest = prof[m - 1] if prof else None
        months.append({
            "year_month": ym, "season": p["season"], "predicted": p["predicted"], "low": p["low"], "high": p["high"],
            "daily_avg": round(daily), "yoy_pct": p["yoy_pct"], "accuracy_pct": p["accuracy_pct"],
            "vs_usual_pct": pct, "level": _level(pct) if pct is not None else None,
            "risks": _risks(w),
            "festival": {"kind": fest["kind"], "label": fest["label"]} if fest else None,
        })

    # 다음 3개월 중 행사 추천: 야외 추천 > 실내 · 야간 추천, 같은 종류면 관광객이 적은 달
    rank = {"outdoor": 0, "indoor": 1}
    cand = [(rank[prof[int(x["year_month"][5:]) - 1]["kind"]], prof[int(x["year_month"][5:]) - 1]["crowd_pct"], x["year_month"])
            for x in months if prof and prof[int(x["year_month"][5:]) - 1]["kind"] in rank]
    pick = None
    if cand:
        _, _, ym = min(cand)
        p = prof[int(ym[5:]) - 1]
        pick = {"year_month": ym, **p}

    # 준비 시점: 예측 마지막 달 다음부터 6개월 안에서 처음 오는 성수기 달
    peak = None
    if prof and months:
        ym = months[-1]["year_month"]
        for _ in range(LOOK_AHEAD):
            ym = next_month(ym)
            p = prof[int(ym[5:]) - 1]
            if p["crowd_pct"] >= PEAK_PCT:
                prep = ym
                for _ in range(PREP_LEAD):
                    prep = _prev_month(prep)
                peak = {"year_month": ym, "crowd_pct": p["crowd_pct"], "prepare_by": prep}
                break

    return {
        "today": forecast["today"], "base_month": forecast["base_month"],
        "usual_years": f"{years[0]}–{years[-1]}" if years else None,
        "usual_daily": round(usual) if usual else None,
        "months": months, "festival_pick": pick, "festival_calendar": prof, "peak": peak, "note": NOTE,
    }


def _prev_month(ym: str) -> str:
    y, m = int(ym[:4]), int(ym[5:])
    return f"{y - 1}-12" if m == 1 else f"{y}-{m - 1:02d}"
