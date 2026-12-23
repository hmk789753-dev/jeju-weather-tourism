"""기관 브리핑 추가 계산 (2026-12-23 홍미경) — ④ 외국인 수요 · 안내 언어 ⑤ 요일별 붐빔 ⑥ 야간 관광 · 몰릴 곳(관광지 집중률).

DB 를 직접 읽지 않습니다. 라우터가 리포지토리 함수(읽는 법)를 넘겨 주면 필요한 달만 읽어 계산합니다 → 테스트는 가짜 함수로.
'같은 달' = 평소 기준 해(최근 3년)의 같은 달. 예: 2027-01 → 2023-01 · 2024-01 · 2025-01.
"""
import re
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


# ── 몰릴 곳: 관광지 집중률 예측(앞으로 30일) × 인기관광지 ──
# 집중률은 관광지마다 '가장 붐빌 때 = 100' 인 상대값 → 작은 오름도 100 이 될 수 있어서, 관광객이 많이 찾는 곳(인기관광지)만 봅니다.
BUSY_RATE = 80.0     # 이 이상이면 '붐비는 날'
TOP_SPOTS = 6
TOP_PER_MONTH = 3


def _norm(name: str) -> str:
    """이름 비교용: [유네스코 …] · (제주도 국가지질공원) 같은 덧붙임과 띄어쓰기 빼기."""
    return re.sub(r"\[.*?\]|\(.*?\)|\s", "", name)


def match_names(popular: Sequence[str], api_names: Sequence[str]) -> dict[str, str]:
    """인기관광지 이름 → 집중률 API 이름. 같으면 그대로, 아니면 API 이름이 인기 이름을 품은 것 중 가장 짧은 것.
    예) 성산일출봉 → 성산일출봉 [유네스코 세계자연유산], 오설록티뮤지엄 → 오설록 티뮤지엄. 없으면 뺌 (호텔 · 공항 등)."""
    by_norm = {}
    for n in api_names:
        by_norm.setdefault(_norm(n), n)
    out = {}
    for p in popular:
        q = _norm(p)
        if q in by_norm:
            out[p] = by_norm[q]
            continue
        cand = sorted((k for k in by_norm if q and q in k), key=len)
        if cand:
            out[p] = by_norm[cand[0]]
    return out


def crowd(rows: Sequence[dict] | None, popular: Sequence[str], target_months: Sequence[str]) -> dict | None:
    """rows = 집중률 [{name, city, date, rate}] (tour_client). 인기관광지 중 앞으로 30일 붐빌 곳 + 다음 3개월 중 겹치는 달의 몰릴 곳."""
    if not rows:
        return None
    rates: dict[str, dict[str, float]] = {}
    city: dict[str, str] = {}
    for r in rows:
        rates.setdefault(r["name"], {})[r["date"]] = r["rate"]
        city[r["name"]] = r["city"]
    dates = sorted({r["date"] for r in rows})
    names = match_names(popular, list(rates))
    spots, seen = [], set()
    for shown, api in names.items():
        if api in seen:
            continue
        seen.add(api)
        d = rates[api]
        peak = max(d, key=lambda k: d[k])
        spots.append({"name": shown, "api_name": api, "city": city[api], "avg_rate": round(st.mean(d.values()), 1),
                      "peak_date": peak, "peak_rate": round(d[peak], 1), "busy_days": sum(1 for v in d.values() if v >= BUSY_RATE),
                      "rates": [round(d[k], 1) if k in d else None for k in dates]})
    if not spots:
        return None
    spots.sort(key=lambda s: -s["avg_rate"])
    months = []
    for ym in target_months:
        idx = [i for i, k in enumerate(dates) if k.startswith(ym)]
        if not idx:
            continue
        def avg(s, idx=idx):
            v = [s["rates"][i] for i in idx if s["rates"][i] is not None]
            return st.mean(v) if v else 0.0
        top = sorted(spots, key=lambda s: -avg(s))[:TOP_PER_MONTH]
        months.append({"year_month": ym, "days": len(idx), "until": dates[idx[-1]],
                       "top": [{"name": s["name"], "avg_rate": round(avg(s), 1)} for s in top]})
    return {"start": dates[0], "end": dates[-1], "dates": dates, "matched": len(spots), "spots": spots[:TOP_SPOTS], "months": months,
            "note": "한국관광공사 관광지 집중률 예측 (관광지마다 가장 붐빌 때 = 100) · 관광객 검색이 많은 인기관광지만"}


# ── ② 선택한 달 살펴보기 (/api/briefing/months, 2026-12-23) ──
# 관광공사 업무에 맞춘 세 가지: 누가 오나(홍보 대상) · 뜨는 관광지(홍보 소재) · 날씨 달력(행사 날짜 · 기상 대응)
# 모두 '최근 3년 같은 달' 합계를 그 3년 전체(12달)와 비교 → 그 달에 특히 많은 것이 보이게. 날씨만 최근 10년.
SIDO_SHORT = {"서울특별시": "서울", "부산광역시": "부산", "대구광역시": "대구", "인천광역시": "인천", "광주광역시": "광주",
              "대전광역시": "대전", "울산광역시": "울산", "세종특별자치시": "세종", "경기도": "경기", "강원도": "강원",
              "강원특별자치도": "강원", "충청북도": "충북", "충청남도": "충남", "전라북도": "전북", "전북특별자치도": "전북",
              "전라남도": "전남", "경상북도": "경북", "경상남도": "경남", "제주특별자치도": "제주"}
PARTS = {1: "상순 (1~10일)", 2: "중순 (11~20일)", 3: "하순 (21일~)"}
SPOTS_PER_MONTH = 10


def _mm(r: dict) -> int:
    return int(r["mm"])


def _shares(rows: Sequence[dict], key: str, month: int, limit: int | None = None) -> list[dict]:
    """그 달 비중(%)과 1년(12달 합) 비중과의 차이(%p). 그 달 많은 순."""
    year: dict = {}
    mon: dict = {}
    for r in rows:
        year[r[key]] = year.get(r[key], 0) + (r["v"] or 0)
        if _mm(r) == month:
            mon[r[key]] = mon.get(r[key], 0) + (r["v"] or 0)
    ty, tm = sum(year.values()) or 1, sum(mon.values()) or 1
    out = [{"name": k, "share_pct": round(v / tm * 100, 1), "vs_year_pp": round(v / tm * 100 - year[k] / ty * 100, 1)}
           for k, v in sorted(mon.items(), key=lambda x: -x[1])]
    return out[:limit] if limit else out


def _countries(rows: Sequence[dict], base: Sequence[dict], month: int, years: int, limit: int = 5) -> list[dict]:
    """그 달 국적 상위 + 코로나 전(2019 같은 달) 대비 회복률 % (최근 해 평균 ÷ 2019)."""
    mon: dict = {}
    for r in rows:
        if _mm(r) == month:
            mon[r["country"]] = mon.get(r["country"], 0) + (r["v"] or 0)
    b19 = {}
    for r in base:
        if _mm(r) == month:
            b19[r["country"]] = b19.get(r["country"], 0) + (r["v"] or 0)
    tm = sum(mon.values()) or 1
    named = [(k, v) for k, v in sorted(mon.items(), key=lambda x: -x[1]) if k != "기타"]
    return [{"name": k, "share_pct": round(v / tm * 100, 1),
             "vs_2019_pct": round(v / years / b19[k] * 100) if b19.get(k) else None} for k, v in named[:limit]]


def _spots(rows: Sequence[dict], month: int, limit: int = SPOTS_PER_MONTH) -> list[dict]:
    """그 달 관광객 검색 상위 + 1년 평균보다 그 달에 얼마나 더 찾나(%). 예: +40 = 그 달 비중이 1년 비중의 1.4배."""
    year: dict = {}
    mon: dict = {}
    cat: dict = {}
    for r in rows:
        n = r["spot_name"]
        year[n] = year.get(n, 0) + (r["v"] or 0)
        cat.setdefault(n, r.get("category"))
        if _mm(r) == month:
            mon[n] = mon.get(n, 0) + (r["v"] or 0)
    ty, tm = sum(year.values()) or 1, sum(mon.values()) or 1
    out = []
    for n, v in sorted(mon.items(), key=lambda x: -x[1])[:limit]:
        lift = (v / tm) / (year[n] / ty) if year[n] else None
        out.append({"name": n, "category": cat.get(n), "share_pct": round(v / tm * 100, 1),
                    "vs_year_pct": round((lift - 1) * 100) if lift else None})
    return out


def _weather(rows: Sequence[dict], month: int) -> list[dict]:
    """상순 · 중순 · 하순별 비 온 날 · 강풍 날 · 폭염 날 비율(%)과 평균기온."""
    out = []
    for r in sorted((r for r in rows if _mm(r) == month), key=lambda r: r["part"]):
        n = r["days"] or 1
        out.append({"part": PARTS[r["part"]], "days": r["days"], "rain_pct": round(r["rain_days"] / n * 100),
                    "wind_pct": round(r["wind_days"] / n * 100), "heat_pct": round(r["heat_days"] / n * 100),
                    "temp_c": round(r["temp"], 1) if r["temp"] is not None else None})
    return out


def best_part(parts: Sequence[dict]) -> str | None:
    """행사하기 가장 나은 순: 비 + 강풍 + 폭염 비율 합이 가장 낮은 때."""
    if not parts:
        return None
    return min(parts, key=lambda p: p["rain_pct"] + p["wind_pct"] + p["heat_pct"])["part"]


def month_details(years: Sequence[int], weather_years: tuple[int, int], purposes: Sequence[dict], types: Sequence[dict],
                  ages: Sequence[dict], origins: Sequence[dict], countries: Sequence[dict], countries_2019: Sequence[dict],
                  spots: Sequence[dict], weather: Sequence[dict]) -> dict:
    """1~12월 각각: 누가 오나 · 뜨는 관광지 · 날씨 달력. 인자는 briefing_repository 의 *_by_month 결과."""
    origin_short = [{**r, "origin_sido": SIDO_SHORT.get(r["origin_sido"], r["origin_sido"])} for r in origins]
    age_named = [{**r, "age_group": f"{r['age_group']}대" + ("+" if r["age_group"] >= 70 else "")} for r in ages]
    months = []
    for m in range(1, 13):
        wx = _weather(weather, m)
        months.append({
            "month": m,
            "who": {"purposes": _shares(purposes, "purpose", m, 5),
                    "types": _shares(types, "travel_type", m),
                    "ages": sorted(_shares(age_named, "age_group", m), key=lambda a: int(re.match(r"\d+", a["name"]).group())),
                    "origins": _shares(origin_short, "origin_sido", m, 5),
                    "countries": _countries(countries, countries_2019, m, len(years) or 1)},
            "spots": _spots(spots, m),
            "weather": wx, "weather_best": best_part(wx),
        })
    return {"years": f"{years[0]}–{years[-1]}" if years else None, "weather_years": f"{weather_years[0]}–{weather_years[1]}",
            "months": months,
            "note": "최근 3년 같은 달 합계를 그 3년 전체와 비교 (%p = 그 달 비중 − 1년 비중). 회복률 = 최근 해 평균 ÷ 2019 같은 달. "
                    "관광지는 관광객(외지인) 내비 검색 수. 날씨는 최근 10년 관측소 4곳: 비 0.1mm 이상 · 강풍 순간풍속 20m/s 이상 · 폭염 최고 33℃ 이상."}
