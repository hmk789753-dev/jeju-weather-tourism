"""어디 감나 계산: 실제로 가는 곳(내비 동선 중심) · 실제로 돈 쓰는 곳(카드 매출) (2026-12-22 최글라라). DB를 모릅니다.

읽기는 repositories/season_trend_repository.py. 검색(관심) 계산은 season_where_service.py.
"""
from collections import defaultdict
from typing import Any

from app.services.season_period import YEARS, Key, Period, covid_season, key_of, pct, pick, recent_label, span_years, use_years
from app.services.season_where_service import Search, ranked

CENTER_NOTE = ("한국관광 데이터랩 지역별 관광 현황 › 중심-연관관광지 (제주특별자치도 전체, 월별 상위 100곳). "
               "내비게이션 목적지 자료에서 다른 관광지와 가장 많이 이어지는 곳 = 여행 동선의 중심. "
               "score = 그 계절 달마다 연결 중심성(centrality)의 평균(100위 밖인 달은 0). 방문객 수가 아님. "
               "공항·항구·여객터미널·선착장(교통 거점)과 숙박은 빼고 관광지만 봄 (rank 도 뺀 뒤 다시 매김)")
CARD_NOTE = ("BC카드 읍면동·업종별 카드 매출(card_region_industry_sales, 2020-01~). 관광객 = '내국인 관광객'(지역 자료에는 외국인 없음). "
             "용담2동에는 제주국제공항이 있어 공항 소비가 섞임(is_airport). 검색 비중은 인기관광지 검색 수를 읍면동으로 합친 관심도")
AIRPORT = {"용담2동"}


# ── /center-spots ──
def center_spots(rows: list[dict], season: str, limit: int, p: Period) -> dict[str, Any]:
    agg: dict[Key, dict[str, float]] = defaultdict(lambda: defaultdict(float))   # (계절연도, 계절) → 장소 → 중심성 합
    months: dict[Key, set] = defaultdict(set)
    info: dict[str, dict] = {}
    for r in rows:
        k = key_of(r["ym"])
        agg[k][r["id"]] += r["centrality"]
        months[k].add(r["ym"])
        info[r["id"]] = {"name": r["name"], "sigungu": r["sigungu"], "kind": r["kind"],
                         "latlon": [float(r["lat"]), float(r["lon"])] if r["lat"] is not None else None}

    def score(k: Key) -> dict[str, float]:   # 달 평균 (100위 밖 달 = 0)
        return {i: v / len(months[k]) for i, v in agg[k].items()}

    def rank_of(k: Key) -> dict[str, int]:
        return {i: n + 1 for n, (i, _) in enumerate(ranked(score(k)))}

    res = {}
    for s in pick(season):
        ys, uy = span_years(months, s, p), use_years(months, s, p)
        avg: dict[str, float] = defaultdict(float)
        for sy in uy:
            for i, v in score((sy, s)).items():
                avg[i] += v / len(uy)
        top = [dict(info[i], score=round(v, 3), rank=n + 1) for n, (i, v) in enumerate(ranked(avg, limit))]
        items = []
        if len(ys) > 1:
            r0, r1 = rank_of((ys[0], s)), rank_of((ys[-1], s))
            items = [dict(info[i], first_rank=r0[i], last_rank=r1[i], rank_change=r0[i] - r1[i]) for i in r1 if i in r0]
        good = [x for x in items if min(x["first_rank"], x["last_rank"]) <= 30]   # 두 해 중 한 번은 30위 안
        first_rank = {}
        for x in items:
            first_rank.setdefault(x["name"], x["first_rank"])
        res[s] = {
            "span": [ys[0], ys[-1]] if ys else ([uy[-1], uy[-1]] if uy else None),
            "top": top,
            "rising": sorted((x for x in good if x["rank_change"] > 0), key=lambda x: -x["rank_change"])[:limit],
            "falling": sorted((x for x in good if x["rank_change"] < 0), key=lambda x: x["rank_change"])[:limit],
            "new_in_top": [x["name"] for x in top if len(ys) > 1 and first_rank.get(x["name"], 999) > limit],
            "yearly": [{"season_year": sy, "months": len(months[(sy, s)]), "is_covid": covid_season(sy, s),
                        "top1": info[max(agg[(sy, s)], key=agg[(sy, s)].get)]["name"]} for sy in YEARS if (sy, s) in agg],
        }
    return {"params": {"season": season, "limit": limit, "recent": recent_label(p)}, "seasons": res, "note": CENTER_NOTE}


# ── /card-region ──
def _eok(v: float) -> float:
    return round(v / 1e8, 1)   # 억 원


def card_region(rows: list[dict], sr: Search, season: str, consumer_type: str, limit: int) -> dict[str, Any]:
    """계절별 읍면동 카드 매출 · 검색(관심) 순위와 비교 · 첫해 → 마지막 해"""
    sales: dict[Key, dict[str, float]] = defaultdict(lambda: defaultdict(float))        # (계절연도, 계절) → 읍면동 → 원
    by_ind: dict[tuple, dict[str, float]] = defaultdict(lambda: defaultdict(float))     # (계절연도, 계절, 읍면동) → 업종 → 원
    months: dict[Key, set] = defaultdict(set)
    for r in rows:
        k = key_of(r["ym"])
        sales[k][r["region"]] += r["krw"]
        by_ind[(*k, r["region"])][r["industry"]] += r["krw"]
        months[k].add(r["ym"])
    return {"params": {"season": season, "consumer_type": consumer_type, "limit": limit, "recent": recent_label(sr.p)},
            "seasons": {s: _card_season(s, sales, by_ind, months, sr, limit) for s in pick(season)}, "note": CARD_NOTE}


def _card_season(s: str, sales, by_ind, months, sr: Search, limit: int) -> dict[str, Any]:
    ys = use_years(months, s, sr.p)   # 석 달이 다 있는 해, 없으면 기간 안 일부 달
    avg: dict[str, float] = defaultdict(float)
    iavg: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for sy in ys:
        for rg, v in sales[(sy, s)].items():
            avg[rg] += v / len(ys)
            for i, iv in by_ind[(sy, s, rg)].items():
                iavg[rg][i] += iv / len(ys)
    srch = {rg: v for rg, v in sr.region_total([(sy, s) for sy in ys]).items() if rg != "-"}
    tot, stot = sum(avg.values()), sum(srch.values())
    srank = {rg: i + 1 for i, (rg, _) in enumerate(ranked(srch))}
    regions = []
    for i, (rg, v) in enumerate(ranked(avg)):
        ind, ind_v = max(iavg[rg].items(), key=lambda x: x[1]) if iavg[rg] else (None, 0)
        regions.append({"region_name": rg, "rank": i + 1, "sales_eok": _eok(v), "share_pct": round(100 * v / tot, 1) if tot else None,
                        "main_industry": ind, "main_industry_pct": round(100 * ind_v / v, 1) if v else None,
                        "search_rank": srank.get(rg), "search_share_pct": round(100 * srch[rg] / stot, 1) if stot and rg in srch else None,
                        "gap": (srank[rg] - (i + 1)) if rg in srank else None, "is_airport": rg in AIRPORT})
    # 첫해 → 마지막 해 (두 해의 달 수가 같을 때만)
    can = len(ys) > 1 and len(months[(ys[0], s)]) == len(months[(ys[-1], s)])
    a, b = (sales[(ys[0], s)], sales[(ys[-1], s)]) if can else ({}, {})
    chg = [{"region_name": rg, "first_eok": _eok(a[rg]), "last_eok": _eok(b[rg]), "change_pct": pct(b[rg], a[rg]), "is_airport": rg in AIRPORT} for rg in b if a.get(rg)]
    big = [x for x in chg if x["first_eok"] >= 10]   # 첫해 계절 매출 10억 원 이상만 (작은 동네의 큰 % 방지)
    itot: dict[str, float] = defaultdict(float)
    for d in iavg.values():
        for i, v in d.items():
            itot[i] += v
    return {
        "span": [ys[0], ys[-1]] if ys else None,
        "total_eok": _eok(tot),
        "top": regions[:limit],
        "regions": regions,
        "rising": sorted(big, key=lambda x: -(x["change_pct"] or 0))[:limit],
        "falling": sorted(big, key=lambda x: x["change_pct"] or 0)[:limit],
        "total_change_pct": pct(sum(b.values()), sum(a.values())) if can else None,
        "industries": [{"industry": i, "share_pct": round(100 * v / tot, 1)} for i, v in ranked(itot)] if tot else [],
        "yearly": [{"season_year": sy, "sales_eok": _eok(sum(sales[(sy, s)].values())), "months": len(months[(sy, s)]),
                    "is_covid": covid_season(sy, s)} for sy in YEARS if (sy, s) in sales],
    }
