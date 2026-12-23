"""기관 브리핑 추가 계산 (2026-12-23 홍미경) — ④ 외국인 수요 · 안내 언어 ⑤ 요일별 붐빔 ⑥ 야간 관광.

DB 를 직접 읽지 않습니다. 라우터가 리포지토리 함수(읽는 법)를 넘겨 주면 필요한 달만 읽어 계산합니다 → 테스트는 가짜 함수로.
'같은 달' = 평소 기준 해(최근 3년)의 같은 달. 예: 2027-01 → 2023-01 · 2024-01 · 2025-01.
"""
import statistics as st
from collections.abc import Callable, Sequence

from app.models import NightPoiRank, NightSpendingRatioMonthly, NightVisitorMonthly, NightVisitorRegion
from app.services.forecast_methods import days_in

# 나라 → 안내 언어 (팀 DB 국가 목록 기준)
LANG = {"중국": "중국어(간체)", "대만": "중국어(번체)", "홍콩": "중국어(번체)", "일본": "일본어", "미국": "영어",
        "싱가폴": "영어", "말레이시아": "영어", "태국": "태국어", "베트남": "베트남어", "인도네시아": "인도네시아어"}
WEEK = ("월", "화", "수", "목", "금", "토", "일")
TOP_COUNTRIES = 4


def same_months(ym: str, years: Sequence[int]) -> list[str]:
    return [f"{y}-{ym[5:]}" for y in years]


# ── ④ 외국인 ──
def foreign(forecast: dict, years: Sequence[int], countries: Callable[[list[str]], list[dict]]) -> dict:
    """달마다 외국인 예측 + 같은 달 국적 비중 → 안내 언어. countries(연월 목록) = [{country, visitors}]."""
    total = {p["year_month"]: p for p in forecast["items"][0]["months"]}
    fgn = {p["year_month"]: p for p in forecast["items"][2]["months"]}
    lang_sum: dict[str, float] = {}
    months = []
    for ym in forecast["target_months"]:
        f, t = fgn.get(ym), total.get(ym)
        if not f:
            continue
        rows = countries(same_months(ym, years))
        allv = sum(r["visitors"] for r in rows) or 1
        named = [r for r in rows if r["country"] != "기타"]
        top = [{"country": r["country"], "share_pct": round(r["visitors"] / allv * 100, 1), "language": LANG.get(r["country"], "영어")}
               for r in named[:TOP_COUNTRIES]]
        langs: dict[str, float] = {}
        for r in rows:
            lg = LANG.get(r["country"], "영어")   # 기타 나라는 영어로 안내
            langs[lg] = langs.get(lg, 0) + r["visitors"] / allv * 100
        for lg, v in langs.items():
            lang_sum[lg] = lang_sum.get(lg, 0) + v * f["predicted"]
        months.append({"year_month": ym, "predicted": f["predicted"], "daily_avg": round(f["predicted"] / days_in(ym)),
                       "share_of_total_pct": round(f["predicted"] / t["predicted"] * 100, 1) if t else None,
                       "yoy_pct": f["yoy_pct"], "top_countries": top})
    weight = sum(m["predicted"] for m in months) or 1
    languages = sorted(({"language": lg, "share_pct": round(v / weight, 1)} for lg, v in lang_sum.items()),
                       key=lambda x: -x["share_pct"])
    return {"months": months, "languages": languages}


# ── ⑤ 요일 ──
def _week_pct(rows: list[dict]) -> list[dict]:
    """요일별 하루 평균 → 그 기간 하루 평균 대비 %. 월 ~ 일 순서."""
    by = {r["weekday"]: r for r in rows}
    days = sum(r["days"] for r in rows)
    if not days:
        return []
    mean = sum(r["avg"] * r["days"] for r in rows) / days
    return [{"weekday": w, "avg": round(by[w]["avg"]), "pct": round((by[w]["avg"] / mean - 1) * 100, 1), "days": by[w]["days"]}
            for w in WEEK if w in by]


def weekdays(target_months: Sequence[str], years: Sequence[int], reader: Callable[[list[str]], list[dict]]) -> dict:
    """다음 3개월과 같은 달(최근 3년) 전체의 요일 모양 + 달마다 가장 붐비는 · 한산한 요일. reader(연월 목록) = [{weekday, avg, days}]."""
    all_yms = [y for ym in target_months for y in same_months(ym, years)]
    overall = _week_pct(reader(all_yms))
    months = []
    for ym in target_months:
        w = _week_pct(reader(same_months(ym, years)))
        if w:
            hi, lo = max(w, key=lambda x: x["pct"]), min(w, key=lambda x: x["pct"])
            months.append({"year_month": ym, "busiest": hi["weekday"], "busiest_pct": hi["pct"],
                           "quietest": lo["weekday"], "quietest_pct": lo["pct"]})
    weekend = [x["pct"] for x in overall if x["weekday"] in ("금", "토", "일")]
    weekday_ = [x["pct"] for x in overall if x["weekday"] not in ("금", "토", "일")]
    gap = round(st.mean(weekend) - st.mean(weekday_), 1) if weekend and weekday_ else None
    return {"overall": overall, "months": months, "weekend_gap_pct": gap,
            "days": sum(x["days"] for x in overall)}


# ── ⑥ 야간 ──
def night(target_months: Sequence[str], years: Sequence[int], visitors: Sequence[NightVisitorMonthly],
          ratio: Sequence[NightSpendingRatioMonthly], regions: Sequence[NightVisitorRegion], pois: Sequence[NightPoiRank]) -> dict:
    """야간 방문객이 그 달에 1년 평균보다 몇 % 많은지 · 관광객 소비 중 야간 비율 · 야간에 붐비는 동네 · 야간 인기 장소."""
    ys = {str(y) for y in years}
    nv: dict[str, float] = {}
    for r in visitors:
        if r.year_month[:4] in ys and r.night_visitor_cnt is not None:
            nv[r.year_month] = nv.get(r.year_month, 0) + float(r.night_visitor_cnt) / days_in(r.year_month)   # 하루 평균
    nr = {r.year_month: float(r.night_spending_ratio) for r in ratio if r.year_month[:4] in ys and r.night_spending_ratio is not None}
    year_avg = st.mean(nv.values()) if nv else None
    ratio_avg = st.mean(nr.values()) if nr else None
    months = []
    for ym in target_months:
        same = same_months(ym, years)
        v = [nv[x] for x in same if x in nv]
        q = [nr[x] for x in same if x in nr]
        months.append({"year_month": ym,
                       "vs_year_pct": round((st.mean(v) / year_avg - 1) * 100, 1) if v and year_avg else None,
                       "spending_ratio_pct": round(st.mean(q), 1) if q else None})
    reg: dict[str, list[dict]] = {}
    for r in regions:
        reg.setdefault(r.visitor_type, []).append({"region_name": r.region_name, "sigungu_name": r.sigungu_name,
                                                   "night_ratio_pct": float(r.night_visitor_ratio) if r.night_visitor_ratio is not None else None})
    period = f"{regions[0].year_month_start} ~ {regions[0].year_month_end}" if regions else None
    return {"months": months, "spending_ratio_year_pct": round(ratio_avg, 1) if ratio_avg else None,
            "regions": reg, "regions_period": period,
            "places": [{"name": p.poi_name, "category": p.category_mid, "sigungu_name": p.sigungu_name} for p in pois]}
