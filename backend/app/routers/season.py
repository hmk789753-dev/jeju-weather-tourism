"""계절 분석 API — '누가 오나'·'무엇에 쓰나' 탭용 (담당: 김경철).

계절 구분 (팀 기준, dim_month.season): 봄 3~5월 / 여름 6~8월 / 가을 9~11월 / 겨울 12~2월.
  - 겨울은 12월과 그다음 해 1·2월을 한 덩어리로 묶습니다.
  - 겨울에 붙이는 연도(season_year)는 기상청 방식: 12월이 속한 해 (2024.12~2025.02 = 2024 겨울).
    팀에서 다르게 정하면 season_year() 한 곳만 고치면 됩니다.
  - 응답에 실제 기간(start_month~end_month)을 함께 주므로 화면에서 헷갈리지 않게 표시할 수 있습니다.

계절 지수: 계절 1일 평균 ÷ 기간 전체 1일 평균 × 100 (100 = 평소, 130 = 그 계절에 30% 몰림).
  계절마다 날수가 89~92일로 달라서 합계가 아니라 1일 평균으로 비교합니다.
쏠림 지수(spread): 가장 강한 계절 지수 − 가장 약한 계절 지수.
"""
from collections import defaultdict
from typing import Annotated, Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.common import YEAR_MONTH_PATTERN
from app.db import get_conn

router = APIRouter(tags=["계절 (누가 오나 · 무엇에 쓰나)"])

Conn = Annotated[psycopg.Connection, Depends(get_conn)]

SEASONS = ["봄", "여름", "가을", "겨울"]
SEASON_START_MONTHS = {3, 6, 9, 12}
SEASON_END_MONTHS = {2, 5, 8, 11}

# 기본 분석 기간: 코로나 이후 최근 3년 (2023 봄 ~ 2025 겨울)
DEFAULT_START = "2023-03"
DEFAULT_END = "2026-02"

TOTAL = "관광총소비"
MIN_DAILY_KRW = 10_000_000  # 1일 평균 1천만 원 미만 업종은 지수가 크게 흔들림 → reliable=false

SeasonStart = Annotated[
    str,
    Query(pattern=YEAR_MONTH_PATTERN, description="시작 연월 (계절 첫 달: 3·6·9·12월)", examples=[DEFAULT_START]),
]
SeasonEnd = Annotated[
    str,
    Query(pattern=YEAR_MONTH_PATTERN, description="끝 연월 (계절 끝 달: 2·5·8·11월)", examples=[DEFAULT_END]),
]
AnyStart = Annotated[str | None, Query(pattern=YEAR_MONTH_PATTERN, description="이 연월이 걸친 계절부터 (비우면 데이터 처음부터)")]
AnyEnd = Annotated[str | None, Query(pattern=YEAR_MONTH_PATTERN, description="이 연월이 걸친 계절까지 (비우면 데이터 끝까지)")]


# ---------------------------------------------------------------------------
# 공통 계산
# ---------------------------------------------------------------------------
def _season(month: int) -> str:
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


def check_season_period(start: str, end: str) -> None:
    if start > end:
        raise HTTPException(422, "start 가 end 보다 늦습니다.")
    if int(start[5:]) not in SEASON_START_MONTHS or int(end[5:]) not in SEASON_END_MONTHS:
        raise HTTPException(
            422, "계절이 잘리지 않게 start 는 3·6·9·12월, end 는 2·5·8·11월로 주세요 (예: 2023-03 ~ 2026-02)."
        )


def r1(x: float | None) -> float | None:
    return None if x is None else round(x, 1)


class SeasonValues(BaseModel):
    봄: float | None = None
    여름: float | None = None
    가을: float | None = None
    겨울: float | None = None


def seasonal_index(rows: list[dict], key: str = "k", value: str = "v") -> dict[str, dict]:
    """rows: {k, v, month, days_in_month} → 그룹별 계절 1일 평균·지수.

    기간 전체 1일 평균 = 네 계절 1일 평균의 평균 (계절마다 들어간 해 수가 달라도 공평하게).
    """
    acc: dict[str, dict[str, list[float]]] = defaultdict(lambda: {s: [0.0, 0] for s in SEASONS})
    for r in rows:
        if r[value] is None:
            continue
        a = acc[r[key]][_season(r["month"])]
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


def months_per_season(conn: psycopg.Connection, table: str, start: str, end: str) -> dict[str, int]:
    rows = conn.execute(
        f"""SELECT m.season, count(DISTINCT t.year_month) n
            FROM {table} t JOIN dim_month m USING (year_month)
            WHERE t.year_month BETWEEN %s AND %s GROUP BY 1""",
        (start, end),
    ).fetchall()
    got = {r["season"]: r["n"] for r in rows}
    return {s: got.get(s, 0) for s in SEASONS}


def sv(d: dict[str, float | None]) -> SeasonValues:
    return SeasonValues(**{s: r1(d.get(s)) for s in SEASONS})


# ---------------------------------------------------------------------------
# 누가 오나: 집단별 계절 지수
# ---------------------------------------------------------------------------
SEGMENT_SQL = {
    "country": (
        "ijto_foreign_visitor_country_monthly",
        "CASE WHEN country = '기타' THEN '기타(' || region_group || ')' ELSE country END",
        "visitors",
        "외국인 입도객, 11개국 + 기타 2 (2016~)",
    ),
    "purpose": ("ijto_domestic_visitor_purpose_monthly", "purpose", "visitors", "내국인 방문 목적 6종 (2016~)"),
    "travel_type": ("ijto_domestic_visitor_type_monthly", "travel_type", "visitors", "내국인 여행 형태 3종 (2016~)"),
    "age": (
        "ijto_visitor_gender_age_monthly",
        "CASE WHEN age_group >= 70 THEN '70대 이상' ELSE age_group || '대' END",
        "visitors",
        "입도객 연령대 (2019~)",
    ),
    "gender": (
        "ijto_visitor_gender_age_monthly",
        "CASE gender WHEN 'M' THEN '남성' WHEN 'W' THEN '여성' ELSE gender END",
        "visitors",
        "입도객 성별 (2019~)",
    ),
    "visitor_type": (
        "(SELECT year_month, '내국인' g, domestic_visitors v FROM visitor_island_monthly "
        " UNION ALL SELECT year_month, '외국인', foreign_visitors FROM visitor_island_monthly)",
        "g",
        "v",
        "내국인 / 외국인 입도객 (2016~)",
    ),
}


class SegmentItem(BaseModel):
    name: str
    index: SeasonValues
    share_pct: SeasonValues
    daily_avg: SeasonValues
    spread: float | None
    peak_season: str | None
    low_season: str | None


class SegmentsResponse(BaseModel):
    dim: str
    description: str
    start: str
    end: str
    months_per_season: dict[str, int]
    items: list[SegmentItem]


@router.get(
    "/api/visitors/season/segments",
    response_model=SegmentsResponse,
    summary="집단별 계절 지수 (국가·목적·형태·연령·성별·내외국인)",
    description=(
        "집단마다 계절 1일 평균 입도객을 기간 평균(=100)과 비교합니다. "
        "`share_pct`는 그 계절 안에서 집단이 차지하는 몫(%)입니다 (예: 겨울 외국인 중 일본 몫). "
        "items는 쏠림 지수(spread) 큰 순. 2019 비교는 start=2019-03&end=2020-02 처럼 기간을 바꿔 한 번 더 부르면 됩니다."
    ),
)
def visitor_segments(
    conn: Conn,
    dim: Annotated[
        Literal["country", "purpose", "travel_type", "age", "gender", "visitor_type"],
        Query(description="country 국가 / purpose 목적 / travel_type 여행 형태 / age 연령 / gender 성별 / visitor_type 내·외국인"),
    ] = "country",
    start: SeasonStart = DEFAULT_START,
    end: SeasonEnd = DEFAULT_END,
):
    check_season_period(start, end)
    table, label, value, desc = SEGMENT_SQL[dim]
    rows = conn.execute(
        f"""SELECT {label} AS k, sum({value})::float AS v, m.month, m.days_in_month
            FROM {table} t JOIN dim_month m USING (year_month)
            WHERE t.year_month BETWEEN %s AND %s
            GROUP BY 1, t.year_month, m.month, m.days_in_month""",
        (start, end),
    ).fetchall()
    if not rows:
        raise HTTPException(404, f"{start}~{end} 기간에 {desc} 데이터가 없습니다.")
    stats = seasonal_index(rows)
    shares = season_shares(stats)
    items = [
        SegmentItem(
            name=k,
            index=sv(st["index"]),
            share_pct=sv(shares[k]),
            daily_avg=sv({s: (round(v) if v is not None else None) for s, v in st["daily"].items()}),
            spread=r1(st["spread"]),
            peak_season=st["peak"],
            low_season=st["low"],
        )
        for k, st in stats.items()
    ]
    items.sort(key=lambda i: -(i.spread or 0))
    mtable = table if not table.startswith("(") else "visitor_island_monthly"
    return SegmentsResponse(
        dim=dim, description=desc, start=start, end=end,
        months_per_season=months_per_season(conn, mtable, start, end), items=items,
    )


# ---------------------------------------------------------------------------
# 계절연도별 추이 (공통 모양)
# ---------------------------------------------------------------------------
class SeasonPoint(BaseModel):
    season_year: int
    season: str
    start_month: str
    end_month: str
    months: int
    is_complete: bool


def group_by_season_year(rows: list[dict], fields: list[str]) -> list[dict]:
    """rows: {year, month, days_in_month, year_month, <fields>} → 계절연도·계절별 합계와 1일 평균."""
    acc: dict[tuple[int, str], dict] = {}
    for r in rows:
        key = (season_year(r["year"], r["month"]), _season(r["month"]))
        a = acc.setdefault(key, {"months": 0, "days": 0, **{f: 0.0 for f in fields}})
        a["months"] += 1
        a["days"] += r["days_in_month"]
        for f in fields:
            a[f] += float(r[f] or 0)
    out = []
    for (sy, s), a in sorted(acc.items(), key=lambda kv: (kv[0][0], SEASONS.index(kv[0][1]))):
        sm, em = season_range(sy, s)
        out.append({"season_year": sy, "season": s, "start_month": sm, "end_month": em,
                    "months": a["months"], "is_complete": a["months"] == 3, "days": a["days"],
                    **{f: a[f] for f in fields}})
    return out


def clip(points: list[dict], start: str | None, end: str | None) -> list[dict]:
    """전년·2019 대비는 전체 데이터로 계산한 뒤, 기간에 걸친 계절만 돌려줌."""
    return [p for p in points if (not start or p["end_month"] >= start) and (not end or p["start_month"] <= end)]


def add_yoy(points: list[dict], field: str, out_field: str) -> None:
    """같은 계절 전년 대비 % (둘 다 완전한 계절일 때만)."""
    prev = {(p["season_year"], p["season"]): p for p in points}
    for p in points:
        q = prev.get((p["season_year"] - 1, p["season"]))
        ok = q and p["is_complete"] and q["is_complete"] and q[field]
        p[out_field] = r1(100 * (p[field] / q[field] - 1)) if ok else None


class VisitorSeasonPoint(SeasonPoint):
    domestic_daily: float
    foreign_daily: float
    total_daily: float
    foreign_ratio_pct: float | None
    total_yoy_pct: float | None
    foreign_ratio_yoy_pp: float | None
    vs_2019_pct: float | None


@router.get(
    "/api/visitors/season/trend",
    response_model=list[VisitorSeasonPoint],
    summary="계절연도별 1일 평균 입도객·외국인 비율",
    description=(
        "계절연도(겨울 = 12월이 속한 해) × 계절마다 내국인·외국인 1일 평균과 외국인 비율. "
        "`is_complete=false`는 석 달이 다 차지 않은 계절(데이터 처음·끝) — 그래프에선 빈 점, 비교에선 빼세요. "
        "`vs_2019_pct`: 2019년 같은 계절 대비 전체 입도객 증감."
    ),
)
def visitor_season_trend(conn: Conn, start: AnyStart = None, end: AnyEnd = None):
    rows = conn.execute(
        """SELECT v.year_month, m.year, m.month, m.days_in_month,
                  v.domestic_visitors::float AS d, v.foreign_visitors::float AS f
           FROM visitor_island_monthly v JOIN dim_month m USING (year_month)
           ORDER BY 1"""
    ).fetchall()
    pts = group_by_season_year(rows, ["d", "f"])
    base2019 = {p["season"]: (p["d"] + p["f"]) / p["days"] for p in pts if p["season_year"] == 2019 and p["is_complete"]}
    for p in pts:
        p["domestic_daily"] = round(p["d"] / p["days"])
        p["foreign_daily"] = round(p["f"] / p["days"])
        p["total_daily"] = p["domestic_daily"] + p["foreign_daily"]
        p["tot"] = p["d"] + p["f"]
        p["foreign_ratio_pct"] = r1(100 * p["f"] / p["tot"]) if p["tot"] else None
        b = base2019.get(p["season"])
        p["vs_2019_pct"] = r1(100 * (p["tot"] / p["days"] / b - 1)) if b and p["is_complete"] else None
    add_yoy(pts, "total_daily", "total_yoy_pct")
    prev = {(p["season_year"], p["season"]): p for p in pts}
    for p in pts:
        q = prev.get((p["season_year"] - 1, p["season"]))
        ok = q and p["is_complete"] and q["is_complete"] and p["foreign_ratio_pct"] is not None and q["foreign_ratio_pct"] is not None
        p["foreign_ratio_yoy_pp"] = r1(p["foreign_ratio_pct"] - q["foreign_ratio_pct"]) if ok else None
    return clip(pts, start, end)


# ---------------------------------------------------------------------------
# 무엇에 쓰나: 업종별 계절 지수
# ---------------------------------------------------------------------------
VisitorType = Annotated[Literal["내국인", "외국인"], Query(description="내국인 / 외국인")]


class IndustrySeasonItem(BaseModel):
    industry_large: str
    industry_mid: str | None
    index: SeasonValues
    daily_avg_krw: SeasonValues
    avg_daily_krw: int
    spread: float | None
    peak_season: str | None
    low_season: str | None
    reliable: bool


class IndustrySeasonResponse(BaseModel):
    visitor_type: str
    by: str
    start: str
    end: str
    months_per_season: dict[str, int]
    total: IndustrySeasonItem
    items: list[IndustrySeasonItem]


def industry_item(large: str, mid: str | None, st: dict) -> IndustrySeasonItem:
    base = st["base"] or 0
    return IndustrySeasonItem(
        industry_large=large, industry_mid=mid,
        index=sv(st["index"]), daily_avg_krw=sv(st["daily"]), avg_daily_krw=round(base),
        spread=r1(st["spread"]), peak_season=st["peak"], low_season=st["low"],
        reliable=base >= MIN_DAILY_KRW,
    )


@router.get(
    "/api/spending/season",
    response_model=IndustrySeasonResponse,
    summary="업종별 관광 소비 계절 지수 (데이터랩, 대·중분류)",
    description=(
        "업종마다 계절 1일 평균 소비를 기간 평균(=100)과 비교합니다. items는 쏠림 지수(spread) 큰 순. "
        "`reliable=false`: 1일 평균 1천만 원 미만이라 지수가 크게 흔들릴 수 있는 업종. 금액은 명목(물가 미반영) 카드 소비."
    ),
)
def spending_season(
    conn: Conn,
    visitor_type: VisitorType = "내국인",
    by: Annotated[Literal["large", "mid"], Query(description="large 대분류 7개 / mid 중분류 22개")] = "large",
    industry_large: Annotated[str | None, Query(description="by=mid 일 때 이 대분류만 (예: 여가서비스업)")] = None,
    start: SeasonStart = DEFAULT_START,
    end: SeasonEnd = DEFAULT_END,
):
    check_season_period(start, end)
    rows = conn.execute(
        """SELECT industry_large AS l, industry_mid AS mid, t.year_month, m.month, m.days_in_month,
                  spending_krw::float AS v
           FROM datalab_tour_spending_industry_monthly t JOIN dim_month m USING (year_month)
           WHERE t.year_month BETWEEN %s AND %s AND visitor_type = %s""",
        (start, end, visitor_type),
    ).fetchall()
    if not rows:
        raise HTTPException(404, f"{start}~{end} 기간에 데이터가 없습니다.")
    if industry_large and industry_large not in {r["l"] for r in rows}:
        raise HTTPException(404, f"대분류 '{industry_large}' 이(가) 없습니다.")
    total_rows = [dict(r, k=TOTAL) for r in rows if r["l"] == "전체"]
    body = [r for r in rows if r["l"] != "전체" and (not industry_large or r["l"] == industry_large)]
    if by == "large":
        agg: dict[tuple, dict] = {}
        for r in body:
            a = agg.setdefault((r["l"], r["year_month"]), dict(r, k=r["l"], v=0.0))
            a["v"] += r["v"]
        stats = seasonal_index(list(agg.values()))
        items = [industry_item(k, None, st) for k, st in stats.items()]
    else:
        names = {r["mid"]: r["l"] for r in body}
        stats = seasonal_index([dict(r, k=r["mid"]) for r in body])
        items = [industry_item(names[k], k, st) for k, st in stats.items()]
    items.sort(key=lambda i: (not i.reliable, -(i.spread or 0)))
    return IndustrySeasonResponse(
        visitor_type=visitor_type, by=by, start=start, end=end,
        months_per_season=months_per_season(conn, "datalab_tour_spending_industry_monthly", start, end),
        total=industry_item("전체", TOTAL, seasonal_index(total_rows)[TOTAL]),
        items=items,
    )


class ConsumerItem(BaseModel):
    consumer_type: str
    index: SeasonValues
    daily_avg_krw: SeasonValues
    spread: float | None
    peak_season: str | None
    low_season: str | None


class ConsumerResponse(BaseModel):
    industry_name: str | None
    start: str
    end: str
    months_per_season: dict[str, int]
    items: list[ConsumerItem]


@router.get(
    "/api/spending/season/consumer",
    response_model=ConsumerResponse,
    summary="관광객 vs 도민 소비 계절 지수 (BC카드)",
    description=(
        "BC카드 소비를 내국인 관광객·외국인 관광객·도민으로 나눠 계절 지수를 비교합니다. "
        "도민 곡선은 거의 평평 → '계절을 만드는 건 관광객'을 보여 주는 용도. BC카드는 2020년부터라 2019 비교는 안 됩니다."
    ),
)
def spending_season_consumer(
    conn: Conn,
    industry_name: Annotated[
        str | None, Query(description="음식점업 / 소매업 / 숙박업 / 예술스포츠여가업 / 기타서비스업 (비우면 합계)")
    ] = None,
    start: SeasonStart = DEFAULT_START,
    end: SeasonEnd = DEFAULT_END,
):
    check_season_period(start, end)
    rows = conn.execute(
        """SELECT consumer_type AS k, t.year_month, m.month, m.days_in_month, sum(spending_krw)::float AS v
           FROM bccard_industry_spending_monthly t JOIN dim_month m USING (year_month)
           WHERE t.year_month BETWEEN %(s)s AND %(e)s
             AND (%(ind)s::text IS NULL OR industry_name = %(ind)s)
           GROUP BY 1, 2, 3, 4""",
        {"s": start, "e": end, "ind": industry_name},
    ).fetchall()
    if not rows:
        raise HTTPException(404, f"{start}~{end} 기간에 데이터가 없습니다 (업종: {industry_name or '전체'}).")
    stats = seasonal_index(rows)
    items = [
        ConsumerItem(consumer_type=k, index=sv(st["index"]), daily_avg_krw=sv(st["daily"]),
                     spread=r1(st["spread"]), peak_season=st["peak"], low_season=st["low"])
        for k, st in stats.items()
    ]
    items.sort(key=lambda i: -(i.spread or 0))
    return ConsumerResponse(
        industry_name=industry_name, start=start, end=end,
        months_per_season=months_per_season(conn, "bccard_industry_spending_monthly", start, end), items=items,
    )


class PerVisitorSeason(BaseModel):
    season: str
    domestic_krw: int
    foreign_krw: int


class PerVisitorPoint(SeasonPoint):
    domestic_krw: int | None
    foreign_krw: int | None


class PerVisitorResponse(BaseModel):
    start: str
    end: str
    seasons: list[PerVisitorSeason]
    trend: list[PerVisitorPoint]


@router.get(
    "/api/spending/season/per-visitor",
    response_model=PerVisitorResponse,
    summary="1인당 관광 소비 (계절별, 내국인·외국인)",
    description=(
        "관광 총소비(데이터랩 카드) ÷ 입도객. `seasons`는 기간 합산 4계절, `trend`는 계절연도별. "
        "현금·해외 카드 일부는 빠진 카드 소비 기준이라 실제 1인당 지출보다 작습니다 (계절 간 비교용)."
    ),
)
def spending_per_visitor(conn: Conn, start: SeasonStart = DEFAULT_START, end: SeasonEnd = DEFAULT_END):
    check_season_period(start, end)
    rows = conn.execute(
        """SELECT v.year_month, m.year, m.month, m.days_in_month,
                  v.domestic_visitors::float AS dv, v.foreign_visitors::float AS fv,
                  sum(s.spending_krw) FILTER (WHERE s.visitor_type = '내국인')::float AS ds,
                  sum(s.spending_krw) FILTER (WHERE s.visitor_type = '외국인')::float AS fs
           FROM visitor_island_monthly v
           JOIN dim_month m USING (year_month)
           JOIN datalab_tour_spending_industry_monthly s
             ON s.year_month = v.year_month AND s.industry_large = '전체'
           WHERE v.year_month BETWEEN %s AND %s
           GROUP BY 1, 2, 3, 4, 5, 6 ORDER BY 1""",
        (start, end),
    ).fetchall()
    if not rows:
        raise HTTPException(404, f"{start}~{end} 기간에 데이터가 없습니다.")
    pooled = {s: [0.0, 0.0, 0.0, 0.0] for s in SEASONS}
    for r in rows:
        p = pooled[_season(r["month"])]
        p[0] += r["ds"] or 0; p[1] += r["dv"] or 0; p[2] += r["fs"] or 0; p[3] += r["fv"] or 0  # noqa: E702
    seasons = [
        PerVisitorSeason(season=s, domestic_krw=round(p[0] / p[1]) if p[1] else 0,
                         foreign_krw=round(p[2] / p[3]) if p[3] else 0)
        for s, p in pooled.items()
    ]
    trend = []
    for p in group_by_season_year(rows, ["ds", "dv", "fs", "fv"]):
        trend.append(PerVisitorPoint(
            **{k: p[k] for k in ("season_year", "season", "start_month", "end_month", "months", "is_complete")},
            domestic_krw=round(p["ds"] / p["dv"]) if p["dv"] else None,
            foreign_krw=round(p["fs"] / p["fv"]) if p["fv"] else None,
        ))
    return PerVisitorResponse(start=start, end=end, seasons=seasons, trend=trend)


class SpendingSeasonPoint(SeasonPoint):
    spending_krw: int
    daily_avg_krw: int
    share_pct: float | None
    yoy_pct: float | None
    vs_2019_pct: float | None


@router.get(
    "/api/spending/season/trend",
    response_model=list[SpendingSeasonPoint],
    summary="계절연도별 관광 소비와 계절 비중 (업종 선택)",
    description=(
        "계절연도 × 계절마다 소비 합계·1일 평균·그해 안의 계절 비중(%). "
        "`share_pct`는 네 계절이 모두 완전한 계절연도에만 채웁니다. `yoy_pct`는 전년 같은 계절 대비, "
        "`vs_2019_pct`는 2019년 같은 계절 대비 1일 평균 증감 (명목 금액)."
    ),
)
def spending_season_trend(
    conn: Conn,
    visitor_type: Annotated[Literal["내국인", "외국인", "전체"], Query(description="내국인 / 외국인 / 전체(합)")] = "전체",
    industry_large: Annotated[str | None, Query(description="대분류 (비우면 관광총소비)")] = None,
    industry_mid: Annotated[str | None, Query(description="중분류 (예: 골프장). 주면 대분류보다 우선")] = None,
    start: AnyStart = None,
    end: AnyEnd = None,
):
    if industry_mid:
        cond, arg = "industry_mid = %(x)s", industry_mid
    elif industry_large:
        cond, arg = "industry_large = %(x)s", industry_large
    else:
        cond, arg = "industry_large = '전체'", None
    rows = conn.execute(
        f"""SELECT t.year_month, m.year, m.month, m.days_in_month, sum(spending_krw)::float AS v
            FROM datalab_tour_spending_industry_monthly t JOIN dim_month m USING (year_month)
            WHERE {cond}
              AND (%(vt)s = '전체' OR visitor_type = %(vt)s)
            GROUP BY 1, 2, 3, 4 ORDER BY 1""",
        {"x": arg, "vt": visitor_type},
    ).fetchall()
    if not rows:
        raise HTTPException(404, f"업종 '{industry_mid or industry_large}' 데이터가 없습니다.")
    pts = group_by_season_year(rows, ["v"])
    by_year: dict[int, list[dict]] = defaultdict(list)
    for p in pts:
        p["spending_krw"] = round(p["v"])
        p["daily_avg_krw"] = round(p["v"] / p["days"])
        by_year[p["season_year"]].append(p)
    for ps in by_year.values():
        full = len(ps) == 4 and all(p["is_complete"] for p in ps)
        tot = sum(p["v"] for p in ps)
        for p in ps:
            p["share_pct"] = r1(100 * p["v"] / tot) if full and tot else None
    add_yoy(pts, "daily_avg_krw", "yoy_pct")
    base = {p["season"]: p["daily_avg_krw"] for p in pts if p["season_year"] == 2019 and p["is_complete"]}
    for p in pts:
        b = base.get(p["season"])
        p["vs_2019_pct"] = r1(100 * (p["daily_avg_krw"] / b - 1)) if b and p["is_complete"] else None
    return clip(pts, start, end)
