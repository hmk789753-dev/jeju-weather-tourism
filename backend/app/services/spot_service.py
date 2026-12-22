"""관광지 창 · 지역 창 보강 계산 (2026-12-22 최글라라). DB를 모릅니다 — 읽기는 repositories/spot_repository.py.

- spot_info: 지도에서 누른 관광지 — 계절·연령대·해마다 검색 순위, 동선 중심 순위, 달마다 검색 × 날씨
- region_extra: 지역 창 보강 — 내비 도착 순위(읍면동 43곳 모두), 그 동네 동선 중심 관광지
- 기간 안 계절연도(years_of)·관광지 유형 규칙(kind_of)은 아직 routers/season_trend.py 에 있어 라우터가 넘겨줍니다
  (season_trend.py 를 층으로 나누는 PR 에서 서비스로 옮길 예정).
"""
import re
from collections import defaultdict
from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

from app.repositories import spot_repository as repo
from app.services.season_calc import SEASONS, season_of, season_year

# 관광지 순위에서 뺄 곳: 공항·항구·부두·여객터미널·선착장, 대형마트, 면세점 (관심 비중 계산에는 그대로 둠)
NOT_SPOT = "공항|항$|항/|항제|부두|터미널|여객|선착장|마트|홈플러스|면세점"
AGES = ("20대", "30대", "40대", "50대", "60대이상")

Period = tuple[str, str]
YearsOf = Callable[[str], list[int]]   # 계절 → 기간 안 계절연도


def norm_name(n: str | None) -> str:
    """'아쿠아플라넷/제주' = '아쿠아플라넷제주' (검색 자료와 동선 자료의 이름 표기가 달라서)."""
    return re.sub(r"[\s/]", "", n or "")


def month_codes(months: list[int]) -> list[str]:
    return [f"{m:02d}" for m in months]


# ── 좌표 → 읍면동 ─────────────────────────────────────────────
_POINTS: list[tuple[float, float, str]] = []


def region_of_point(db: Session, la: float, lo: float) -> str | None:
    """비짓제주 장소(경계 안에 든 3천여 곳) 중 가장 가까운 곳의 읍면동 (동선 중심 관광지 표에는 읍면동이 없어서). 처음 한 번만 읽음."""
    if not _POINTS:
        _POINTS.extend(repo.place_points(db))
    if not _POINTS:
        return None
    k = 0.835   # 경도 1도 = 위도 1도 × cos 33.4°
    return min(_POINTS, key=lambda q: (q[0] - la) ** 2 + ((q[1] - lo) * k) ** 2)[2]


# ── 관광지 창 ─────────────────────────────────────────────────
def _search_agg(rows: list[dict]) -> dict[tuple, dict[str, float]]:
    """(계절연도, 계절, 연령) → 관광지 → 검색 수."""
    agg: dict[tuple, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for r in rows:
        agg[(season_year(r["y"], r["m"]), season_of(r["m"]), r["age"])][r["name"]] += r["n"]
    return agg


def _order(t: dict[str, float], name: str) -> list[str]:
    """검색 수 순 관광지 (공항·항구 등은 빼되, 지금 보는 관광지 자신은 남김)."""
    return [n for n, v in sorted(t.items(), key=lambda x: -x[1]) if v > 0 and (n == name or not re.search(NOT_SPOT, n))]


def spot_info(db: Session, spot_name: str, season: str, ss: list[str], p: Period, years_of: YearsOf, kind_of: Callable[[str], str]) -> dict[str, Any] | None:
    """관광지 하나의 정보. 검색 Top 30 에도 동선 중심 Top 100 에도 없는 이름이면 None."""
    key = norm_name(spot_name)
    ps = next((r for r in repo.popular_spots(db) if norm_name(r["spot_name"]) == key), None)
    cn = next((n for n in repo.center_names(db) if norm_name(n) == key), None)
    if ps is None and cn is None:
        return None
    name = ps["spot_name"] if ps else cn
    mm = month_codes([m for m in range(1, 13) if season_of(m) in ss])
    out: dict[str, Any] = {"name": name, "season": season, "kind": kind_of(name)}
    region_name, sigungu = (ps["region_name"], ps["sigungu"]) if ps else (None, None)

    if ps:   # 검색 순위
        agg = _search_agg(repo.search_rows(db, *p))

        def ranked(sl: list[str], age: str) -> tuple[int, int | None, int]:   # (검색 수, 순위, 관광지 수)
            t: dict[str, float] = defaultdict(float)
            for s in sl:
                for sy in years_of(s):
                    for n, v in agg[(sy, s, age)].items():
                        t[n] += v
            order = _order(t, name)
            return round(t.get(name, 0)), (order.index(name) + 1 if name in order else None), len(order)

        out["search"], out["rank"], out["spot_count"] = ranked(ss, "전체")
        out["by_season"] = {s: dict(zip(("search", "rank", "count"), ranked([s], "전체"))) for s in SEASONS}
        out["by_age"] = [dict(zip(("age", "search", "rank", "count"), (a, *ranked(ss, a)))) for a in AGES]
        yl = []
        for s in ss:
            for sy in years_of(s):
                order = _order(agg[(sy, s, "전체")], name)
                if order:
                    yl.append({"year": sy, "season": s, "rank": order.index(name) + 1 if name in order else None})
        out["yearly"] = yl

    cm: dict[str, int] = {}
    if cn:   # 동선 중심 순위
        rows = repo.center_rows(db, cn, *p)
        cm = {r["ym"]: r["rank"] for r in rows}
        in_s = [r for r in rows if r["ym"][5:] in mm]
        out["center"] = {"name": cn, "avg_rank": round(sum(r["rank"] for r in in_s) / len(in_s), 1) if in_s else None,
                         "best_rank": min((r["rank"] for r in in_s), default=None), "months": len(in_s),
                         "of_months": repo.center_month_count(db, *p, mm), "kind": rows[0]["category_mid"] if rows else None}
        if region_name is None and rows and rows[0]["lat"] is not None:
            region_name = region_of_point(db, float(rows[0]["lat"]), float(rows[0]["lon"]))
    if region_name and sigungu is None:
        sigungu = repo.region_sigungu(db, region_name)
    out["region_name"], out["sigungu"] = region_name, sigungu
    if out["kind"] == "기타" and out.get("center") and out["center"].get("kind"):
        out["kind"] = out["center"]["kind"]   # 이름으로 유형을 못 가리면 동선 중심 자료의 분류(쇼핑 등)

    # 달마다 검색 수 · 동선 순위 · 그 지역 날씨
    srch = repo.spot_search_monthly(db, name, *p) if ps else {}
    wx = repo.region_weather_monthly(db, region_name, *p) if region_name else {}
    ml = []
    for ym in sorted(set(srch) | set(cm)):
        if ym[5:] not in mm:
            continue
        w = wx.get(ym) or {}
        ml.append({"ym": ym, "search": round(srch[ym]) if ym in srch else None, "center_rank": cm.get(ym),
                   "temp": round(float(w["t"]), 1) if w.get("t") is not None else None,
                   "rain": round(float(w["rn"])) if w.get("rn") is not None else None})
    out["monthly"] = ml
    return out


# ── 지역 창 보강 ──────────────────────────────────────────────
def region_extra(db: Session, region_name: str, months: list[int], p: Period) -> dict[str, Any]:
    """내비 도착 순위(43곳 모두) · 그 동네 동선 중심 관광지 (그 계절 달에 없으면 기간 전체 달에서)."""
    mm = month_codes(months)
    tot = repo.nav_by_region(db, *p, mm)
    order = [r for r, s in sorted(tot.items(), key=lambda x: -x[1]) if s]
    all_ = sum(tot.values())
    arrivals = {"total": round(tot.get(region_name, 0)), "rank": order.index(region_name) + 1 if region_name in order else None,
                "count": len(order), "share_pct": round(100 * tot.get(region_name, 0) / all_, 1) if all_ else None}

    def center_in(m: list[str] | None) -> list[dict]:
        ms = repo.center_month_count(db, *p, m) or 1
        out = [{"name": r["name"], "kind": r["kind"] or "", "avg_rank": round(float(r["ar"]), 1), "months": r["n"], "of_months": ms}
               for r in repo.center_spot_agg(db, *p, m, NOT_SPOT)
               if r["la"] is not None and region_of_point(db, float(r["la"]), float(r["lo"])) == region_name]
        out.sort(key=lambda x: (x["avg_rank"] + 100 * (1 - x["months"] / ms)))   # 자주 들고 순위가 높을수록 위
        return out

    center, scope = center_in(mm), "season"
    if not center:
        center = center_in(None)
        scope = "period" if center else None
    return {"arrivals": arrivals, "center_spots": center[:8], "center_scope": scope}
