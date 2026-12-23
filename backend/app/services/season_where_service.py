"""어디 감나 계산: 검색(관심) 순위 · 뜨는 곳 · 지역 비중 (2026-12-22 최글라라). DB를 모릅니다 — 읽기는 repositories/season_trend_repository.py.

검색 수는 관심도이며 방문객 수가 아닙니다. 실제 동선·소비는 season_place_service.py.
"""
import re
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from app.services.season_calc import SEASONS, season_of, season_year
from app.services.season_period import Key, NoData, Period, pick, recent_label, recent_years, span_years

AGES = ["20대", "30대", "40대", "50대", "60대이상"]
KINDS = ["해변·바다", "오름·산", "숲·정원·자연", "테마·실내", "골프", "기타"]
# 관광지 유형: 원본에 없어서 이름으로 나눔 (위에서부터 먼저 맞는 것, 임시 분류)
KIND_RULES = [
    ("골프", r"GC|CC|골프|컨트리클럽|아난티클럽|라온프라이빗"),
    ("기타", r"항$|항제|부두|운진항|모슬포항|오조포구|노형수퍼마켙|시네마|CGV|경기장|렛츠런파크"),
    ("해변·바다", r"해수욕장|해변|해안|포구|비치|논짓물|방파제|섭지|해안길|우뭇개|황우지|서핑"),
    ("오름·산", r"오름|일출봉|산굼부리|송악산$|산방산$|서우봉|도두봉|송악산둘레길"),
    ("테마·실내", r"뮤지엄|박물관|미술관|아쿠아|월드|랜드|파크|테마|벙커|서커스|키즈|카트|레일바이크|체험|갤러리|지브리|하리보|빌리지|브릭|루나폴|미로|메이즈|사격|런닝맨|센터|클랭블루|온천|리솜|해피|동물원|신화|프렌즈"),
    ("숲·정원·자연", r"숲|림$|휴양림|수목원|식물원|공원|폭포|계곡|굴$|힐|동백|수국|목장|농장|밭$|허브|벚꽃|상효원|노리매|휴애리|엉덩물|생태|돌문화|비자림|캠퍼스"),
]
# 관광지 순위에서 뺄 곳: 공항·항구·부두·여객터미널·선착장, 대형마트, 면세점 (관심 비중 계산에는 그대로 둠). spot_service 도 같이 씀
NOT_SPOT = "공항|항$|항/|항제|부두|터미널|여객|선착장|마트|홈플러스|면세점"
# 2023년 4~8월 원본 검색 자료에는 협재·곽지·이호테우 등 11곳이 없음 (인기가 떨어진 것이 아니라 자료가 빈 것). 원본이 채워지면 이 줄들과 아래 두 함수를 지우면 됨
GAP = ("2023-04", "2023-08")
GAP_NOTE = "자료 주의: 2023년 4~8월 검색 자료에는 협재·곽지·이호테우 등 11곳이 빠져 있어, 그때와의 비교는 참고만 할 것"
SEARCH_NOTE = "인기관광지 검색 수(월별 연령대별 Top 30) 기준 관심도이며 실제 방문객 수가 아님"


def kind_of(name: str) -> str:
    return next((k for k, p in KIND_RULES if re.search(p, name)), "기타")


def has_gap(p: Period) -> bool:
    """고른 기간에 검색 자료가 빈 달(GAP)이 들어 있는지"""
    return p[0] <= GAP[1] and p[1] >= GAP[0]


def gap_compare(s: str, years: list[int]) -> bool:
    """첫해 → 마지막 해 비교의 한쪽이 자료가 빈 2023년 봄·여름인지 (화면 where.js 의 gapCmp 와 같은 기준)"""
    return s in ("봄", "여름") and len(years) > 1 and 2023 in (years[0], years[-1])


def ranked(d: dict[str, float], limit: int | None = None) -> list[tuple[str, float]]:
    """값이 큰 순 (이름, 값)"""
    return sorted(d.items(), key=lambda x: -x[1])[:limit]


@dataclass
class Search:
    """기간 안 검색 자료를 계절로 묶은 것"""
    p: Period
    agg: dict[tuple, dict[str, float]]   # (계절연도, 계절, 연령) → 관광지 → 검색 수
    months: dict[Key, set]               # (계절연도, 계절) → 자료가 있는 달
    region: dict[str, str]               # 관광지 → 읍면동 ('-' = 모름)

    def of(self, sy: int, s: str, age: str = "전체") -> dict[str, float]:
        return self.agg.get((sy, s, age), {})

    def total(self, seasons: list[str], age: str = "전체") -> dict[str, float]:
        """기간 안 그 계절들의 관광지별 검색 수 합"""
        t: dict[str, float] = defaultdict(float)
        for s in seasons:
            for sy in recent_years(s, self.p):
                for n, v in self.of(sy, s, age).items():
                    t[n] += v
        return t

    def region_total(self, keys: list[Key]) -> dict[str, float]:
        """(계절연도, 계절) 목록의 읍면동별 검색 수 합 ('-' 포함)"""
        t: dict[str, float] = defaultdict(float)
        for sy, s in keys:
            for n, v in self.of(sy, s).items():
                t[self.region[n]] += v
        return t

    def span(self, s: str) -> list[int]:
        return span_years(self.months, s, self.p)


def group_search(rows: list[dict], regions: dict[str, str], p: Period) -> Search:
    agg: dict[tuple, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    months: dict[Key, set] = defaultdict(set)
    for r in rows:
        k = (season_year(r["y"], r["m"]), season_of(r["m"]))
        agg[(*k, r["age"])][r["name"]] += r["n"]
        months[k].add(r["ym"])
    return Search(p, dict(agg), dict(months), defaultdict(lambda: "-", regions))


def _shares(t: dict[str, float], digits: int | None = None) -> dict[str, float]:
    tot = sum(t.values())
    return {k: 100 * v / tot if digits is None else round(100 * v / tot, digits) for k, v in t.items()} if tot else {}


# ── /where ──
def where_data(sr: Search, seasons: list[str]) -> dict[str, Any]:
    """'어디 감나' 화면 데이터 (지도 좌표는 map_points)"""
    W: dict[str, Any] = {"kinds": KINDS}
    total = {s: sr.total([s]) for s in SEASONS}
    W["top"] = {s: [{"name": n, "n": round(v), "region": sr.region[n], "kind": kind_of(n)} for n, v in ranked(total[s], 10)] for s in seasons}
    W["lift"] = _where_lift(sr, total, seasons)
    W["by_age"] = {s: {a: [n for n, _ in ranked(sr.total([s], a), 3)] for a in AGES} for s in seasons}
    W["kind_share"] = _kind_share(sr, seasons)
    W["rank_hist"] = {s: _rank_history(sr, s, [x["name"] for x in W["top"][s]]) for s in seasons}
    W["region"] = {s: {"recent": _shares(sr.region_total([(sy, s) for sy in recent_years(s, sr.p)]), 1)} for s in seasons}
    # '기간 첫해 → 마지막 해' 비교 (span = 기간 안에 석 달이 다 있는 계절연도)
    W["span"] = {s: sr.span(s) for s in SEASONS}
    for s in seasons:
        ys = W["span"][s]
        if ys:
            W["region"][s]["first"], W["region"][s]["last"] = (_shares(sr.region_total([(y, s)]), 1) for y in (ys[0], ys[-1]))
    W["rank_first"] = {s: {n: rank for n, h in W["rank_hist"][s].items() if (rank := h.get(str(W["span"][s][0])))} for s in seasons if W["span"][s]}
    return W


def hot_spots(W: dict[str, Any], s: str) -> list[dict]:
    """그 계절에 1년 평균보다 많이 찾는 곳. 기간에 계절이 하나뿐이면 모두 1배라 빈 목록 → '이 계절에만 뜬다'고 말하지 않음"""
    return [x for x in W["lift"][s] if x["lift"] > 1]


def _where_lift(sr: Search, total: dict[str, dict[str, float]], seasons: list[str]) -> dict[str, list[dict]]:
    """그 계절에만 뜨는 곳: 그 계절 검색 비중 ÷ 4계절 비중 (4계절 합계 상위 60곳 안에서)"""
    allt: dict[str, float] = defaultdict(float)
    for s in SEASONS:
        for n, v in total[s].items():
            allt[n] += v
    top60 = [n for n, _ in ranked(allt, 60)]
    tot_all = sum(allt[n] for n in top60)
    year = {n: 100 * allt[n] / tot_all for n in top60}   # 1년 검색 중 비중 (%)
    ts = {s: sum(total[s].get(n, 0) for n in top60) for s in SEASONS}
    share = {s: {n: 100 * total[s].get(n, 0) / ts[s] for n in top60} for s in SEASONS if ts[s]}   # 그 계절 검색 중 비중 (%)
    out = {}
    for s in seasons:
        # 배수가 같으면 검색이 많은 곳 먼저 (서버를 다시 켜도 순서가 같게). 항구·공항 등은 순위에서만 뺌
        names = sorted((n for n in top60 if share.get(s, {}).get(n) and not re.search(NOT_SPOT, n)), key=lambda n: (-round(share[s][n] / year[n], 2), -total[s][n], n))[:6]
        # share·base·by = 화면 '근거 보기' 팝업에 보여 줄 계산 재료 (2026-12-23)
        out[s] = [{"name": n, "lift": round(share[s][n] / year[n], 2), "region": sr.region[n], "kind": kind_of(n), "n": round(total[s][n]),
                   "share": round(share[s][n], 2), "base": round(year[n], 2), "by": {q: round(share[q][n], 2) for q in share}} for n in names]
    return out


def _kind_share(sr: Search, seasons: list[str]) -> list[dict]:
    """계절마다 관광지 유형별 검색 비중"""
    out = []
    for (sy, s, age), d in sr.agg.items():
        if age != "전체" or s not in seasons:
            continue
        tot = sum(d.values()); sh: dict[str, float] = defaultdict(float)
        for n, v in d.items():
            sh[kind_of(n)] += v
        out.append({"sy": sy, "season": s, "months": len(sr.months[(sy, s)]), **{k: round(100 * sh[k] / tot, 1) for k in KINDS}})
    return out


def _rank_history(sr: Search, s: str, names: list[str]) -> dict[str, dict[str, int | None]]:
    """관광지 → 석 달이 다 있는 계절연도마다 순위"""
    hist = {sy: {n: i + 1 for i, (n, _) in enumerate(ranked(sr.of(sy, s)))} for sy in sr.span(s) if sr.of(sy, s)}
    return {n: {str(sy): h.get(n) for sy, h in hist.items()} for n in names}


def map_points(spots: list[tuple], towns: list[tuple], regions: list[tuple]) -> dict[str, Any]:
    """지도 좌표: 관광지 · 읍면 이름 자리(섬 가운데 쪽으로 조금 당김) · 읍면동 43곳"""
    return {
        "spot_xy": {n: [round(float(la), 5), round(float(lo), 5)] for n, la, lo in spots},
        "towns": {n: [round(la + (33.37 - la) * 0.12, 4), round(lo + (126.55 - lo) * 0.08, 4)] for n, la, lo in ((n, float(a), float(o)) for n, a, o in towns)},
        "region_xy": {n: [round(float(la), 4), round(float(lo), 4)] for n, la, lo in regions},
    }


# ── /region ──
def region(sr: Search, region_name: str, info: dict, season: str, weather: dict, monthly: list[dict], not_spots: set[str]) -> dict[str, Any]:
    """지도에서 고른 읍면동: 그 계절 인기 관광지 · 유형 · 날씨.
    not_spots = 관광지 순위에서 뺄 교통시설 등 (항구·부두) — 관심(검색) 비중 계산에는 그대로 둠 (2026-12-22)"""
    rec_all = sr.total(pick(season))
    whole, mine = sum(rec_all.values()), sum(v for n, v in rec_all.items() if sr.region[n] == region_name)
    places = ranked({n: v for n, v in rec_all.items() if n not in not_spots})
    rank_all = {n: i + 1 for i, (n, _) in enumerate(places)}
    spots = [(n, v) for n, v in places if sr.region[n] == region_name]
    by_reg: dict[str, float] = defaultdict(float)
    for n, v in rec_all.items():
        if sr.region[n] != "-":
            by_reg[sr.region[n]] += v
    reg_order = [r for r, v in ranked(by_reg) if v > 0]
    ks: dict[str, float] = defaultdict(float)
    for n, v in spots:
        ks[kind_of(n)] += v
    return {
        "region_name": region_name, "sigungu": info["sigungu"], "coastal_type": info["coastal_type"], "season": season,
        "search_share_pct": round(100 * mine / whole, 1) if whole else None,
        "search_rank": reg_order.index(region_name) + 1 if region_name in reg_order else None, "region_count": len(reg_order),
        "spots": [{"name": n, "kind": kind_of(n), "search": round(v), "rank_in_region": i + 1, "rank_all": rank_all.get(n)} for i, (n, v) in enumerate(spots[:8])],
        "kind_share": _shares(ks, 1),
        "weather": {"avg_temp_c": _round(weather["temp"], 1), "rain_mm": _round(weather["rain"])},
        "monthly": monthly,
    }


def _round(v, digits: int | None = None) -> float | None:
    return round(float(v), digits) if v is not None else None


def region_monthly(search: list[dict], nav: dict[str, int], wx: dict[str, dict], months: list[int]) -> list[dict]:
    """달마다 이 읍면동 검색 비중(제주 전체 검색 중 몫) · 내비 도착 수 + 그달 이 지역 기온·강수량 (관심 × 날씨 그래프)"""
    sh = {r["ym"]: r for r in search}
    out = []
    for ym in sorted(set(sh) | set(nav)):   # 검색 자료(2023-03~)가 없는 달도 내비 도착은 있게
        if int(ym[5:]) not in months:
            continue
        r, w = sh.get(ym), wx.get(ym) or {}
        out.append({"ym": ym, "share": round(100 * float(r["reg"]) / float(r["tot"]), 2) if r and r["tot"] else None,
                    "arrivals": int(nav[ym]) if nav.get(ym) is not None else None,
                    "temp": _round(w.get("temp"), 1), "rain": _round(w.get("rain"))})
    return out


# ── /region-change ──
def region_change(sr: Search, season: str, limit: int) -> dict[str, Any]:
    """읍면동 검색 비중: 기간 첫해 → 마지막 해. 견줄 해가 둘 이상 없으면 NoData"""
    span = {s: sr.span(s) for s in pick(season)}
    if not all(len(v) > 1 for v in span.values()):
        raise NoData("기간 안에 석 달이 다 있는 같은 계절이 두 해 이상 없어 비교할 수 없습니다.")

    def share(i: int) -> dict[str, float]:   # i = 0 첫해, -1 마지막 해
        return _shares({k: v for k, v in sr.region_total([(ys[i], s) for s, ys in span.items()]).items() if k != "-"})

    b, r = share(0), share(-1)
    # 변화 폭이 같으면 지금 비중이 큰 동네 먼저, 그다음 이름 순 (서버를 다시 켜도 순서가 같게)
    items = sorted(({"region_name": k, "share_pct": round(r.get(k, 0), 1), "base_share_pct": round(b.get(k, 0), 1),
                     "change_pp": round(r.get(k, 0) - b.get(k, 0), 1)} for k in set(b) | set(r)), key=lambda x: (-x["change_pp"], -x["share_pct"], x["region_name"]))
    top3 = lambda d: round(sum(sorted(d.values(), reverse=True)[:3]), 1)  # noqa: E731
    return {
        "params": {"season": season, "recent": recent_label(sr.p), "limit": limit},
        "span": {s: [ys[0], ys[-1]] for s, ys in span.items()},
        "top3_share_pct": {"base": top3(b), "recent": top3(r)},
        "rising": [x for x in items if x["change_pp"] > 0][:limit],
        "falling": sorted([x for x in items if x["change_pp"] < 0], key=lambda x: x["change_pp"])[:limit],
        "regions": sorted(items, key=lambda x: -x["share_pct"]),
        "note": SEARCH_NOTE,
    }


# ── /spots ──
def spots(sr: Search, season: str, age_group: str, limit: int) -> dict[str, Any]:
    """계절마다 검색 Top 과 뜨는 관광지 (연령대별)"""
    allt = sr.total(SEASONS, age_group)
    top60 = set(sorted(allt, key=lambda n: -allt[n])[:60])
    tot_all = sum(allt[n] for n in top60)
    res = {}
    for s in pick(season):
        rs = sr.total([s], age_group)
        ts = sum(rs.get(n, 0) for n in top60)
        ys = sr.span(s)
        r0 = {n: i + 1 for i, (n, _) in enumerate(ranked(sr.of(ys[0], s, age_group)))} if len(ys) > 1 else None   # 기간 첫해 순위 (비교할 해가 둘 이상일 때만)

        def row(n, v):
            lift = round((rs.get(n, 0) / ts) / (allt[n] / tot_all), 2) if n in top60 and ts else None
            return {"name": n, "region_name": sr.region[n], "kind": kind_of(n), "search": round(v), "lift": lift,
                    "rank_first": r0.get(n) if r0 else None, "is_new": (r0.get(n) is None or r0[n] > limit) if r0 else None}

        res[s] = {"top": [row(n, v) for n, v in ranked(rs, limit)],
                  "seasonal": sorted((row(n, rs[n]) for n in top60 if rs.get(n, 0) > 0 and not re.search(NOT_SPOT, n)), key=lambda x: (-(x["lift"] or 0), -x["search"], x["name"]))[:6],
                  "first_year": ys[0] if len(ys) > 1 else None}
    return {"params": {"season": season, "age_group": age_group, "limit": limit, "recent": recent_label(sr.p)},
            "seasons": res, "note": SEARCH_NOTE + ". 관광지 유형(kind)은 이름으로 나눈 임시 분류"}
