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
import json
import re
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
    # 시도 이름이 바뀌어도(전라북도→전북특별자치도 2024, 광주+전남→전남광주통합특별시 2026-07) 흔들리지 않게 6개 권역으로 묶음
    "origin": (
        "ijto_visitor_origin_sigungu_monthly",
        "CASE WHEN origin_sido IN ('서울특별시', '경기도', '인천광역시') THEN '수도권'"
        " WHEN origin_sido IN ('대전광역시', '세종특별자치시', '충청남도', '충청북도') THEN '충청권'"
        " WHEN origin_sido IN ('광주광역시', '전라남도', '전라북도', '전북특별자치도', '전남광주통합특별시') THEN '호남권'"
        " WHEN origin_sido IN ('대구광역시', '경상북도') THEN '대구·경북'"
        " WHEN origin_sido IN ('부산광역시', '울산광역시', '경상남도') THEN '부산·울산·경남'"
        " WHEN origin_sido LIKE '강원%%' THEN '강원' ELSE '기타' END",
        "visitors",
        "내국인 관광객 거주 권역 6개 (2019~, 통신 기반 방문 건수라 사람 수가 아님 → 비중·지수로만)",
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
    summary="집단별 계절 지수 (국가·목적·형태·연령·성별·내외국인·출발 권역)",
    description=(
        "집단마다 계절 1일 평균 입도객을 기간 평균(=100)과 비교합니다. "
        "`share_pct`는 그 계절 안에서 집단이 차지하는 몫(%)입니다 (예: 겨울 외국인 중 일본 몫). "
        "items는 쏠림 지수(spread) 큰 순. 2019 비교는 start=2019-03&end=2020-02 처럼 기간을 바꿔 한 번 더 부르면 됩니다."
    ),
)
def visitor_segments(
    conn: Conn,
    dim: Annotated[
        Literal["country", "purpose", "travel_type", "age", "gender", "visitor_type", "origin"],
        Query(description="country 국가 / purpose 목적 / travel_type 여행 형태 / age 연령 / gender 성별 / visitor_type 내·외국인 / origin 내국인 출발 권역"),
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
    total_visitors: int
    share_pct: float | None
    domestic_share_pct: float | None
    foreign_share_pct: float | None


def add_shares(pts: list[dict], fields: dict[str, str]) -> None:
    """계절연도 안에서 각 계절이 차지하는 몫(%). 네 계절이 모두 완전한 해만 채움. fields: {원본 합계 키: 출력 키}"""
    by_year: dict[int, list[dict]] = defaultdict(list)
    for p in pts:
        by_year[p["season_year"]].append(p)
    for ps in by_year.values():
        full = len(ps) == 4 and all(p["is_complete"] for p in ps)
        for src, out in fields.items():
            tot = sum(p[src] for p in ps)
            for p in ps:
                p[out] = r1(100 * p[src] / tot) if full and tot else None


@router.get(
    "/api/visitors/season/trend",
    response_model=list[VisitorSeasonPoint],
    summary="계절연도별 1일 평균 입도객·외국인 비율",
    description=(
        "계절연도(겨울 = 12월이 속한 해) × 계절마다 내국인·외국인 1일 평균과 외국인 비율. "
        "`is_complete=false`는 석 달이 다 차지 않은 계절(데이터 처음·끝) — 그래프에선 빈 점, 비교에선 빼세요. "
        "`vs_2019_pct`: 2019년 같은 계절 대비 전체 입도객 증감. "
        "`share_pct`(전체)·`domestic_share_pct`·`foreign_share_pct`: 그 계절연도 입도객 중 이 계절 몫(%), 네 계절이 다 찬 해만."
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
        p["total_visitors"] = round(p["tot"])
    add_shares(pts, {"tot": "share_pct", "d": "domestic_share_pct", "f": "foreign_share_pct"})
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


class CountrySpendItem(BaseModel):
    country: str
    spending_krw: SeasonValues
    daily_avg_krw: SeasonValues
    share_pct: SeasonValues
    per_use_krw: SeasonValues
    industry_share_pct: dict[str, SeasonValues]


class CountrySpendResponse(BaseModel):
    start: str
    end: str
    industries: list[str]
    months_per_season: dict[str, int]
    items: list[CountrySpendItem]


@router.get(
    "/api/spending/season/country",
    response_model=CountrySpendResponse,
    summary="외국인 카드 소비: 카드 발급 국가별 비중·업종 구성·1회 평균 결제액 (계절별)",
    description=(
        "제주관광공사 외국인 카드 소비(2020년부터)를 카드 발급 국가 × 계절로 합칩니다. "
        "`share_pct` = 외국인 카드 소비 중 그 나라 비중, `per_use_krw` = 결제 1건 평균 금액, "
        "`industry_share_pct` = 그 나라 소비 중 업종 비중. '기타'는 '그 외 나라'로 이름을 바꿉니다. "
        "국가는 국적이 아니라 카드 발급 국가이고 간편결제(알리페이 등)는 빠져 있어, 입도객으로 나눈 1인당 소비로 쓰지 않습니다."
    ),
)
def spending_season_country(conn: Conn, start: SeasonStart = DEFAULT_START, end: SeasonEnd = DEFAULT_END):
    check_season_period(start, end)
    rows = conn.execute(
        """SELECT CASE WHEN country = '기타' THEN '그 외 나라' ELSE country END AS c, industry AS ind, m.season,
                  sum(spending_krw)::float AS v, sum(use_count)::float AS n
           FROM ijto_foreign_spending_country_monthly t JOIN dim_month m USING (year_month)
           WHERE t.year_month BETWEEN %s AND %s
           GROUP BY 1, 2, 3""",
        (start, end),
    ).fetchall()
    if not rows:
        raise HTTPException(404, f"{start}~{end} 기간에 외국인 카드 소비 데이터가 없습니다 (2020년부터).")
    mps = months_per_season(conn, "ijto_foreign_spending_country_monthly", start, end)
    days = {r["season"]: r["d"] for r in conn.execute(
        """SELECT m.season, sum(m.days_in_month) d FROM dim_month m
           WHERE m.year_month BETWEEN %s AND %s
             AND m.year_month IN (SELECT DISTINCT year_month FROM ijto_foreign_spending_country_monthly)
           GROUP BY 1""",
        (start, end),
    ).fetchall()}
    inds = sorted({r["ind"] for r in rows})
    agg: dict[str, dict] = defaultdict(lambda: {"v": defaultdict(float), "n": defaultdict(float), "i": defaultdict(lambda: defaultdict(float))})
    tot: dict[str, float] = defaultdict(float)
    for r in rows:
        a = agg[r["c"]]
        a["v"][r["season"]] += r["v"]; a["n"][r["season"]] += r["n"]; a["i"][r["season"]][r["ind"]] += r["v"]  # noqa: E702
        tot[r["season"]] += r["v"]
    items = []
    for c, a in agg.items():
        v = a["v"]
        items.append(CountrySpendItem(
            country=c,
            spending_krw=SeasonValues(**{s: round(v[s]) if s in v else None for s in SEASONS}),
            daily_avg_krw=SeasonValues(**{s: round(v[s] / days[s]) if s in v and days.get(s) else None for s in SEASONS}),
            share_pct=sv({s: 100 * v[s] / tot[s] if s in v and tot[s] else None for s in SEASONS}),
            per_use_krw=SeasonValues(**{s: round(v[s] / a["n"][s]) if a["n"].get(s) else None for s in SEASONS}),
            industry_share_pct={i: sv({s: 100 * a["i"][s][i] / v[s] if v.get(s) else None for s in SEASONS}) for i in inds},
        ))
    items.sort(key=lambda i: -sum(getattr(i.spending_krw, s) or 0 for s in SEASONS))
    return CountrySpendResponse(start=start, end=end, industries=inds, months_per_season=mps, items=items)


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


# ---------------------------------------------------------------------------
# 데이터를 엮은 분석: 소비 변화 분해, 크루즈
# ---------------------------------------------------------------------------
class DecomposeItem(BaseModel):
    season: str
    visitor_type: str
    base_range: str
    target_range: str
    spending_change_pct: float
    visitors_change_pct: float
    per_capita_change_pct: float
    price_change_pct: float | None
    real_per_capita_change_pct: float | None
    real_spending_change_pct: float | None
    base_per_capita_krw: int
    target_per_capita_krw: int


class DecomposeResponse(BaseModel):
    base_year: int
    target_year: int
    price_note: str
    items: list[DecomposeItem]


def _season_year_totals(conn: psycopg.Connection) -> dict[tuple[int, str], dict]:
    rows = conn.execute(
        """SELECT v.year_month, m.year, m.month, m.days_in_month,
                  v.domestic_visitors::float AS dv, v.foreign_visitors::float AS fv,
                  sum(s.spending_krw) FILTER (WHERE s.visitor_type = '내국인')::float AS ds,
                  sum(s.spending_krw) FILTER (WHERE s.visitor_type = '외국인')::float AS fs,
                  (SELECT avg(price_krw) FROM ijto_dining_price_monthly d WHERE d.year_month = v.year_month)::float AS price,
                  (SELECT count(*) FROM ijto_dining_price_monthly d WHERE d.year_month = v.year_month) AS price_n
           FROM visitor_island_monthly v
           JOIN dim_month m USING (year_month)
           JOIN datalab_tour_spending_industry_monthly s ON s.year_month = v.year_month AND s.industry_large = '전체'
           GROUP BY 1, 2, 3, 4, 5, 6 ORDER BY 1"""
    ).fetchall()
    for r in rows:
        r["price_months"] = 1 if r["price_n"] else 0
        r["price"] = r["price"] or 0.0
    return {(p["season_year"], p["season"]): p for p in group_by_season_year(rows, ["dv", "fv", "ds", "fs", "price", "price_months"])}


def pct(a: float, b: float) -> float:
    return round(100 * (b / a - 1), 1)


@router.get(
    "/api/spending/season/decompose",
    response_model=DecomposeResponse,
    summary="관광 소비 변화 분해: 사람 수 × 1인당 소비 × 물가 (계절별)",
    description=(
        "기준 계절연도와 비교 계절연도의 같은 계절끼리, 관광 소비(데이터랩 카드) 변화를 "
        "입도객 수 변화와 1인당 소비 변화로 나눕니다 ((1+소비) = (1+사람) × (1+1인당)). "
        "물가는 제주 외식 메뉴 8개 평균 가격(제주관광공사)으로, 실질 1인당 = 1인당 ÷ 물가. "
        "외식 물가는 전체 물가의 근사치입니다."
    ),
)
def spending_decompose(
    conn: Conn,
    base_year: Annotated[int, Query(ge=2018, le=2026, description="기준 계절연도 (기본 2019, 코로나 전)")] = 2019,
    target_year: Annotated[int, Query(ge=2018, le=2026, description="비교 계절연도 (기본 2025 = 2025.03~2026.02)")] = 2025,
):
    if base_year >= target_year:
        raise HTTPException(422, "base_year 는 target_year 보다 앞서야 합니다.")
    t = _season_year_totals(conn)
    items = []
    for s in SEASONS:
        a, b = t.get((base_year, s)), t.get((target_year, s))
        if not a or not b or not a["is_complete"] or not b["is_complete"]:
            continue
        price_ok = a["price_months"] == 3 and b["price_months"] == 3
        price_chg = pct(a["price"], b["price"]) if price_ok else None
        for vt, v, sp in (("내국인", "dv", "ds"), ("외국인", "fv", "fs")):
            pa, pb = a[sp] / a[v], b[sp] / b[v]
            items.append(DecomposeItem(
                season=s, visitor_type=vt,
                base_range=f"{a['start_month']}~{a['end_month']}", target_range=f"{b['start_month']}~{b['end_month']}",
                spending_change_pct=pct(a[sp], b[sp]), visitors_change_pct=pct(a[v], b[v]),
                per_capita_change_pct=pct(pa, pb), price_change_pct=price_chg,
                real_per_capita_change_pct=pct(pa, pb / (b["price"] / a["price"])) if price_ok else None,
                real_spending_change_pct=pct(a[sp], b[sp] / (b["price"] / a["price"])) if price_ok else None,
                base_per_capita_krw=round(pa), target_per_capita_krw=round(pb),
            ))
    if not items:
        raise HTTPException(404, f"{base_year}·{target_year} 계절연도에 네 계절이 다 찬 데이터가 없습니다.")
    return DecomposeResponse(base_year=base_year, target_year=target_year,
                             price_note="제주 외식 메뉴 8개 평균 가격 기준 (전체 물가 근사치)", items=items)


CRUISE_START = "2024-01"  # 크루즈 국가별 승객은 2024-01 부터 값이 있음 (그 전은 0으로 적재돼 있어 제외)


class CruisePoint(SeasonPoint):
    foreign_visitors: int
    cruise_passengers: int
    cruise_share_pct: float | None
    foreign_per_capita_krw: int | None


@router.get(
    "/api/visitors/season/cruise",
    response_model=list[CruisePoint],
    summary="외국인 입도객 중 크루즈 승객 몫과 외국인 1인당 관광 소비 (2024~)",
    description=(
        "계절연도 × 계절별 외국인 입도객, 크루즈 외국인 승객, 크루즈 몫(%), 외국인 1인당 카드 관광 소비. "
        "크루즈 국가별 승객 데이터는 2024-01 부터라 그 전 계절은 나오지 않습니다 (2023 겨울은 2달만 → is_complete=false)."
    ),
)
def visitor_cruise(conn: Conn):
    rows = conn.execute(
        """SELECT v.year_month, m.year, m.month, m.days_in_month, v.foreign_visitors::float AS fv,
                  coalesce((SELECT sum(passengers) FROM ijto_cruise_foreign_country_monthly c WHERE c.year_month = v.year_month), 0)::float AS cr,
                  (SELECT sum(spending_krw) FROM datalab_tour_spending_industry_monthly s
                    WHERE s.year_month = v.year_month AND s.industry_large = '전체' AND s.visitor_type = '외국인')::float AS fs
           FROM visitor_island_monthly v JOIN dim_month m USING (year_month)
           WHERE v.year_month >= %s ORDER BY 1""",
        (CRUISE_START,),
    ).fetchall()
    out = []
    for p in group_by_season_year(rows, ["fv", "cr", "fs"]):
        out.append(CruisePoint(
            **{k: p[k] for k in ("season_year", "season", "start_month", "end_month", "months", "is_complete")},
            foreign_visitors=round(p["fv"]), cruise_passengers=round(p["cr"]),
            cruise_share_pct=r1(100 * p["cr"] / p["fv"]) if p["fv"] else None,
            foreign_per_capita_krw=round(p["fs"] / p["fv"]) if p["fv"] and p["fs"] else None,
        ))
    return out


# 이름이 바뀐 같은 배 (대문자·공백 제거한 이름 → 묶을 이름)
SHIP_ALIAS = {
    "MEDITERRANEA": "ADORAMEDITERRANEA",   # 2024 MEDITERRANEA → 2025~ Adora Mediterranea (같은 선사 배, 이름 변경으로 봄)
    "MILLENNIUM": "CELEBRITYMILLENNIUM",   # 2024 Millennium → 2025~ Celebrity Millennium
}


class CruiseMonth(BaseModel):
    year_month: str
    foreign_visitors: int
    cruise_passengers: int


class CruiseCountry(BaseModel):
    country: str
    cruise_passengers: int
    foreign_visitors: int
    cruise_share_pct: float | None


class CruiseShip(BaseModel):
    ship_name: str
    passengers: int
    foreign_passengers: int
    months: int
    share_pct: float


class CruiseDetailResponse(BaseModel):
    start: str
    end: str
    data_start: str
    data_end: str
    months: list[CruiseMonth]
    all_months: list[CruiseMonth]
    countries: list[CruiseCountry]
    ship_count: int
    ship_passengers: int
    top_ships: list[CruiseShip]


@router.get(
    "/api/visitors/season/cruise/detail",
    response_model=CruiseDetailResponse,
    summary="고른 기간의 크루즈: 월별 항공·크루즈 외국인, 나라별 크루즈 비중, 승객 상위 5척 (2024~)",
    description=(
        "고른 기간 중 크루즈 자료(2024-01~)와 입도객 자료가 둘 다 있는 달만 씁니다. "
        "`months` = 월별 외국인 입도객·크루즈 외국인 승객, `all_months` = 기간과 상관없이 크루즈 자료 전체(2024-01~)의 같은 값, `countries` = 나라별 입도객 중 크루즈 비중('기타'는 '그 외 나라'), "
        "`top_ships` = 승객(내·외국인 합계) 상위 5척과 전체 크루즈 승객 중 비중. "
        "크루즈 승객은 입도객에 포함된 것으로 보고 비중을 계산합니다(나라·달 368칸 중 366칸에서 크루즈 ≤ 입도객). "
        "둘 다 들어온 횟수(연인원)이며, 크루즈는 입항한 달 기준입니다."
    ),
)
def visitor_cruise_detail(conn: Conn, start: SeasonStart = DEFAULT_START, end: SeasonEnd = DEFAULT_END):
    check_season_period(start, end)
    rng = conn.execute(
        """SELECT min(year_month) a, max(year_month) b FROM visitor_island_monthly
           WHERE year_month BETWEEN greatest(%s, %s) AND %s
             AND year_month IN (SELECT year_month FROM ijto_cruise_foreign_country_monthly)""",
        (start, CRUISE_START, end),
    ).fetchone()
    if not rng or not rng["a"]:
        raise HTTPException(404, f"{start}~{end} 기간에 크루즈 자료가 없습니다 ({CRUISE_START}부터).")
    a, b = rng["a"], rng["b"]
    # 화면 그래프는 기간과 상관없이 2024-01~ 전체를 그리고 고른 계절만 강조 → 전체를 한 번에 읽고 기간 안만 잘라 씀
    all_months = conn.execute(
        """SELECT v.year_month, v.foreign_visitors,
                  coalesce((SELECT sum(passengers) FROM ijto_cruise_foreign_country_monthly c WHERE c.year_month = v.year_month), 0) AS cr
           FROM visitor_island_monthly v
           WHERE v.year_month >= %s AND v.year_month IN (SELECT year_month FROM ijto_cruise_foreign_country_monthly) ORDER BY 1""",
        (CRUISE_START,),
    ).fetchall()
    months = [r for r in all_months if a <= r["year_month"] <= b]
    countries = conn.execute(
        """WITH c AS (SELECT CASE WHEN country = '기타' THEN '그 외 나라' ELSE country END AS k, sum(passengers)::float AS cr
                      FROM ijto_cruise_foreign_country_monthly WHERE year_month BETWEEN %s AND %s GROUP BY 1),
                v AS (SELECT CASE WHEN country = '기타' THEN '그 외 나라' ELSE country END AS k, sum(visitors)::float AS vis
                      FROM ijto_foreign_visitor_country_monthly WHERE year_month BETWEEN %s AND %s GROUP BY 1)
           SELECT c.k, c.cr, v.vis FROM c JOIN v USING (k) ORDER BY c.cr DESC""",
        (a, b, a, b),
    ).fetchall()
    # 원본 선박 이름은 해마다 대소문자·띄어쓰기가 달라(ADORA MAGIC CITY / Adora Magic City, ASUKA2 / Asuka 2) 대문자·공백 제거로 묶고,
    # 이름이 바뀐 배는 SHIP_ALIAS 로 합침 · 화면 이름은 가장 최근 달의 표기
    ships = conn.execute(
        """WITH t AS (SELECT year_month, ship_name, total_passengers, foreign_passengers,
                             coalesce((SELECT a.k FROM unnest(%s::text[], %s::text[]) AS a(f, k) WHERE a.f = upper(replace(ship_name, ' ', ''))),
                                      upper(replace(ship_name, ' ', ''))) AS k
                      FROM ijto_cruise_ship_monthly WHERE year_month BETWEEN %s AND %s)
           SELECT (array_agg(ship_name ORDER BY year_month DESC))[1] AS ship_name, sum(total_passengers)::float AS p,
                  sum(foreign_passengers)::float AS f, count(DISTINCT year_month) AS n
           FROM t GROUP BY k ORDER BY 2 DESC""",
        (list(SHIP_ALIAS), list(SHIP_ALIAS.values()), a, b),
    ).fetchall()
    tot = sum(r["p"] for r in ships) or 1
    return CruiseDetailResponse(
        start=start, end=end, data_start=a, data_end=b,
        months=[CruiseMonth(year_month=r["year_month"], foreign_visitors=r["foreign_visitors"], cruise_passengers=r["cr"]) for r in months],
        all_months=[CruiseMonth(year_month=r["year_month"], foreign_visitors=r["foreign_visitors"], cruise_passengers=r["cr"]) for r in all_months],
        countries=[CruiseCountry(country=r["k"], cruise_passengers=round(r["cr"]), foreign_visitors=round(r["vis"]),
                                 cruise_share_pct=r1(100 * r["cr"] / r["vis"]) if r["vis"] else None) for r in countries],
        ship_count=len(ships), ship_passengers=round(sum(r["p"] for r in ships)),
        top_ships=[CruiseShip(ship_name=r["ship_name"], passengers=round(r["p"]), foreign_passengers=round(r["f"]), months=r["n"],
                              share_pct=r1(100 * r["p"] / tot)) for r in ships[:5]],
    )


# ---------------------------------------------------------------------------
# AI 인사이트: 화면에 쓰는 집계값만 숫자 요약으로 만들어 교육용 AI 서버에 보냄
# ---------------------------------------------------------------------------
JUMP_MONTH = "2026-03"  # 데이터랩 외국인 소비가 이 달부터 약 1.8배로 뜀 (입도객은 1.2배) → 집계 변화 의심
INSIGHT_ROLE = (
    "너는 제주 관광 정책 분석가야. 지자체·관광공사 담당자가 계절별 관광 수요와 소비의 변화를 보고 "
    "정책·마케팅을 정할 수 있게, 아래 근거 숫자만으로 핵심을 짚어 설명해."
)
INSIGHT_CAUTION = (
    "주의: 숫자는 함께 나타난 현상일 뿐 원인을 단정하지 마. 계절 차이를 설명할 때는 날씨 하나로 돌리지 말고 "
    "축제·방학·연휴, 2020~2022년 코로나, 항공편 공급, 환율 같은 다른 요인도 가능성으로 함께 언급해. "
    "계절 지수 100 = 그 집단의 1년 평균. "
    "'물가 반영'은 제주 외식 메뉴 8개 가격으로 나눈 근사치다. 2019 겨울(2019.12~2020.02)에는 코로나 초기 영향이 섞여 있다. "
    "출발 권역은 통신 기반 방문 건수라 사람 수가 아니므로 비중으로만 말해. "
    "외국인 카드 소비의 국가는 국적이 아니라 카드 발급 국가이고 간편결제가 빠져 있으니 1인당 소비로 바꿔 말하지 마. "
    "데이터랩 외국인 소비는 2026.3부터 집계 기준 변화가 의심돼 비교에서 뺐다. "
    "아래 숫자에 없는 내용은 지어내지 마."
)
# 누게 오맨 화면과 같은 기준으로만 말하게 (화면과 AI 설명의 숫자가 어긋나지 않게)
FOREIGN_JUMP = "2026-03"  # 데이터랩 외국인 소비가 이 달부터 약 1.6~1.9배로 계단식 상승 (집계 기준 변화 의심)
WHAT_BASIS = (
    " 화면과 같은 기준으로만 말해: 증감은 고른 기간의 처음 계절 → 마지막 계절(근거에 적힌 비교 기준) 대비, 업종은 소비 비중 %. "
    "근거에 없는 연도와의 비교는 만들지 마. 근거에 '코로나 기간 포함'이 있으면 증감이 코로나 영향으로 크게 튄 것일 수 있다고 꼭 밝혀."
)
WHO_BASIS = (
    " 화면과 같은 기준으로만 말해: 증감·국적 변화는 고른 기간의 처음 계절 → 마지막 계절(근거에 적힌 비교 기준) 대비, 집단은 비중 %. "
    "근거에 없는 연도와의 비교는 만들지 마. 근거에 '코로나 기간 포함'이 있으면 증감이 코로나 영향으로 크게 튄 것일 수 있다고 꼭 밝혀."
)
SEG_DIMS = {"purpose": "방문 목적", "travel_type": "여행 형태", "age": "연령"}
COVID = ("2020-01", "2022-12")  # 화면 선그래프의 코로나 띠와 같은 기간


def _plain(x):
    from fastapi.encoders import jsonable_encoder

    return jsonable_encoder(x)


# 계절 AI 인사이트 전용 답 형식 — AI 서버가 약 900자에서 답을 잘라 보내서(2026-12-21 확인) 짧게 받음.
# 화면 가운데 칸은 AI의 '주의할 점' 대신 근거 숫자(facts)를 보여 주므로 risks 는 받지 않음.
SEASON_OUTPUT_RULE = (
    "반드시 JSON 한 개로만 답해. 다른 글은 쓰지 마. 전체 답은 500자 이내.\n"
    '{"basis": [해설에 쓴 근거 데이터 번호 2~4개], "summary": "핵심 해설 2~3문장, 200자 이내", "actions": ["지자체·관광공사가 할 일 한 문장(50자 이내)", "두 번째 할 일"]}\n'
    "basis 는 위 [근거 데이터]의 [번호] 중 해설과 제안에 실제로 쓴 것. actions 는 2개. "
    "문장 안에는 영어 단어·키 이름·코드·기호(JSON, summary 등)와 [번호]를 쓰지 말고 한국어로만 써."
)


def _cmp_meta(lp: dict | None, prev: dict | None, cl: str) -> dict:
    """화면 근거 칸 머리에 쓰는 비교 정보: 비교 기준 → 마지막 계절 (+ 코로나 문구)."""
    return {"base": prev["season_year"] if prev else None, "now": lp["season_year"] if lp else None, "label": cl}


# 근거 문장 → 화면의 어느 그래프인지 (문장 머리말로 구분) · bars = 작은 막대로 그릴 data 열쇠
#   chart: 화면 타일의 data-ev 값 · opt: 그 그래프를 열 때 고를 버튼(분류·전체/내국인/외국인)
_EV_RULES = {
    "who": [
        ("외국인 국적 비중", "map", "어디서 제주로 오나 · 지도", None, ("country", "name")),
        ("출발 권역 비중", "map", "어디서 제주로 오나 · 지도", None, ("origin", "name")),
        ("하루 평균 입도객", "kpi", "숫자 카드", None, None),
        ("방문 목적별", "dim", "누가 오나 · 원그래프", {"dim": "purpose"}, ("segments.purpose", "name")),
        ("여행 형태별", "dim", "누가 오나 · 원그래프", {"dim": "travel_type"}, ("segments.travel_type", "name")),
        ("연령별", "dim", "누가 오나 · 원그래프", {"dim": "age"}, ("segments.age", "name")),
        ("", "monthly", "달마다 방문객 · 막대", None, None),
    ],
    "what": [
        ("하루 평균 관광 소비", "kpi", "숫자 카드", None, None),
        ("내국인 업종 중분류", "ind", "어디에 쓰나 · 트리맵", {"vt": "dom"}, None),
        ("외국인 업종 중분류", "ind", "어디에 쓰나 · 트리맵", {"vt": "fo"}, None),
        ("내국인 업종별", "ind", "어디에 쓰나 · 트리맵", {"vt": "dom"}, ("industries.내국인", "industry")),
        ("외국인 업종별", "ind", "어디에 쓰나 · 트리맵", {"vt": "fo"}, ("industries.외국인", "industry")),
        ("국가별 비중", "cty", "나라별 원그래프", None, ("country", "country")),
        ("③", "wf", "실제로 늘었나 · 폭포", None, None),
        ("", "monthly", "달마다 관광 소비 · 막대", None, None),
    ],
}


def _evidence(tab: str, facts: list[str], data: dict) -> list[dict]:
    """근거 문장마다 번호·화면 그래프·작은 막대 자료를 붙임 (첫 줄 '선택 계절' 안내는 번호 없음)."""
    out = []
    for n, f in enumerate(facts[1:], 1):
        key, chart, label, opt, bars = next((r for r in _EV_RULES[tab] if r[0] in f), _EV_RULES[tab][-1])
        rows = None
        if bars:
            src = data
            for k in bars[0].split("."):
                src = (src or {}).get(k) if isinstance(src, dict) else None
            rows = [{"name": r[bars[1]], "v": r["share"]} for r in (src or []) if r.get("share") is not None][:6] or None
        unit = "share"
        if chart == "wf":   # 소비 변화 분해: 입도객·1인당·결제액·물가 뺀 증감률 (+/− 막대)
            vt = "외국인" if "외국인" in f[:8] else "내국인"
            d = next((i for i in data.get("decompose") or [] if i["visitor_type"] == vt), None)
            if d:
                rows = [{"name": k, "v": d[x]} for k, x in (("입도객", "visitors_change_pct"), ("1인당", "per_capita_change_pct"),
                                                          ("결제액", "spending_change_pct"), ("물가 뺀", "real_spending_change_pct")) if d[x] is not None]
                unit = "chg"
        out.append({"n": n, "text": f, "chart": chart, "label": label, "opt": opt, "bars": rows, "unit": unit})
    return out


def _basis(text: str) -> list[int]:
    """AI 답의 "basis": [1, 3] → [1, 3] (답이 잘려도 앞쪽에 있어 대개 남음)."""
    m = re.search(r'"basis"\s*:\s*\[([\d,\s]*)', text or "")
    return [int(x) for x in re.findall(r"\d+", m.group(1))][:6] if m else []


def _salvage(result: dict | None) -> dict | None:
    """AI 답이 중간에 잘려 JSON 으로 못 읽었을 때(parsed=false): 다 끝난 summary·actions 문장만 건져 냄.
    화면에 '{"summary": ...' 같은 원문이 그대로 나오지 않게 함."""
    if not result or result.get("parsed"):
        return result
    text = result.get("summary") or ""
    if '"summary"' not in text:
        return result
    q = r'"((?:[^"\\]|\\.)*)"'   # 닫힌 문자열 하나
    m = re.search(r'"summary"\s*:\s*' + q, text)
    if m:
        summary = json.loads(f'"{m.group(1)}"')
    else:   # summary 문장도 잘림 → 따옴표 뒤 끝까지
        summary = re.sub(r'^.*?"summary"\s*:\s*"', "", text, flags=re.S).rstrip() + "…"
    a = re.search(r'"actions"\s*:\s*\[(.*)', text, re.S)
    actions = [json.loads(f'"{x}"') for x in re.findall(q, a.group(1))] if a else []
    return {"summary": summary, "risks": [], "actions": actions, "parsed": False, "cut": True}


def _plab(start: str, end: str) -> str:
    """AI 근거 문장에 쓰는 기간 이름: 기본이면 '최근 3년', 아니면 '2018.03~2020.02'."""
    return "최근 3년" if (start, end) == (DEFAULT_START, DEFAULT_END) else f"{start.replace('-', '.')}~{end.replace('-', '.')}"


def _pair(trend: list[dict], s: str, start: str, end: str) -> tuple[dict | None, dict | None, str]:
    """화면과 같은 비교 짝: 고른 기간 안 석 달이 다 찬 이 계절 중 처음 → 끝.
    기간 안에 하나뿐이면 그 전년(기간 밖)과 비교. trend = 완료 계절만, 전체 기간."""
    inside = [p for p in trend if p["season"] == s and start <= p["start_month"] and p["end_month"] <= end]
    if not inside:
        return None, None, ""
    lp = inside[-1]
    if len(inside) >= 2:
        return lp, inside[0], "span"
    prev = next((p for p in trend if p["season"] == s and p["season_year"] == lp["season_year"] - 1), None)
    return lp, prev, "prev"


def _cmp_lab(base: dict | None, mode: str, s: str, lp: dict | None = None) -> str:
    """비교 기준 이름: '2019 가을' / '전년(2021) 가을, 기간 밖' (+ 비교하는 두 계절 중 코로나 기간에 든 해 표시)."""
    if not base:
        return ""
    y = base["season_year"]
    cy = [p["season_year"] for p in (base, lp) if p and p["start_month"] <= COVID[1] and p["end_month"] >= COVID[0]]
    cov = f", 코로나 기간 포함({'·'.join(map(str, cy))}) — 증감이 크게 튈 수 있음" if cy else ""
    return (f"{y} {s}" if mode == "span" else f"전년({y}) {s}, 기간 밖") + cov


def _cagr(a: float, b: float, n: int) -> str:
    """두 해 이상 떨어지면 연평균 증감률도 붙임."""
    return f", 연평균 {100 * ((b / a) ** (1 / n) - 1):+.1f}%" if n > 1 and a and b and a > 0 and b > 0 else ""


def _month_facts(conn: psycopg.Connection, start: str = DEFAULT_START, end: str = DEFAULT_END) -> list[str]:
    """화면 선그래프(고른 기간의 월별 내국인·외국인 방문 수)를 말로 옮긴 사실 문장. 기본 = 최근 3년."""
    rows = conn.execute(
        "SELECT year_month, domestic_visitors AS dom, foreign_visitors AS fo FROM visitor_island_monthly "
        "WHERE year_month BETWEEN %(s)s AND %(e)s ORDER BY year_month",
        {"s": start, "e": end},
    ).fetchall()
    if not rows:
        return []
    man = lambda v: f"{v / 1e4:.1f}만"  # noqa: E731
    last = rows[-1]
    out = []
    # 기간의 마지막 달 vs 기간 안에서 가장 이른 같은 달
    base = next((r for r in rows if r is not last and r["year_month"][5:] == last["year_month"][5:]), None)
    if base:
        y0 = base["year_month"][:4]
        out.append(
            f"월별 방문 수({start}~{end}) 마지막 달 {last['year_month']}: 내국인 {man(last['dom'])}명({y0}년 같은 달 {man(base['dom'])}명), "
            f"외국인 {man(last['fo'])}명({y0}년 같은 달 {man(base['fo'])}명)"
        )
    hi_d, lo_d = max(rows, key=lambda r: r["dom"]), min(rows, key=lambda r: r["dom"])
    hi_f, lo_f = max(rows, key=lambda r: r["fo"]), min(rows, key=lambda r: r["fo"])
    out.append(
        f"기간 안 월 최고·최저: 내국인 {hi_d['year_month']} {man(hi_d['dom'])}명 · {lo_d['year_month']} {man(lo_d['dom'])}명, "
        f"외국인 {hi_f['year_month']} {man(hi_f['fo'])}명 · {lo_f['year_month']} {man(lo_f['fo'])}명"
    )
    if start <= COVID[1] and end >= COVID[0]:
        out.append(f"이 기간에는 코로나 기간({COVID[0]}~{COVID[1]})이 들어 있음")
    return out


def _who_facts(conn: psycopg.Connection, s: str, start: str = DEFAULT_START, end: str = DEFAULT_END) -> tuple[list[str], dict]:
    """누게 오맨 화면과 같은 기준의 숫자: 전년 대비 · 2018년 이후 월별 추이 · 집단 비중 % · 국적 2024→2025 · 출발 권역 비중."""
    # 화면과 같게 고른 기간(start~end, 기본 최근 3년) 안에서 가장 최근 완료 계절
    trend = [p for p in _plain(visitor_season_trend(conn, None, None)) if p["is_complete"]]
    lp, prev, mode = _pair(trend, s, start, end)   # 화면과 같은 비교 짝: 기간 처음 → 끝 (하나뿐이면 전년)
    cl = _cmp_lab(prev, mode, s, lp)
    facts = [f"선택 계절: {s} (계절연도, 겨울 = 12월 + 다음 해 1·2월)"]
    data: dict = {"latest": lp, "segments": {}, "compare": _cmp_meta(lp, prev, cl)}
    # ① 어디서 오나: 외국인 국적 — 화면과 같게 기간 마지막 계절 vs 비교 기준 계절
    cy = lp["season_year"] if lp else None
    c0 = {i["name"]: i for i in _plain(visitor_segments(conn, "country", prev["start_month"], prev["end_month"]))["items"]} if prev else {}
    c1 = sorted(_plain(visitor_segments(conn, "country", lp["start_month"], lp["end_month"]))["items"], key=lambda i: -(i["share_pct"][s] or 0)) if lp else []
    cf = []
    for i in [i for i in c1 if not i["name"].startswith("기타")][:5]:  # 화면처럼 실제 나라만 (기타는 '그 외 나라')
        b = c0.get(i["name"])
        chg = f"({prev['season_year']} {b['share_pct'][s]}%, {i['share_pct'][s] - b['share_pct'][s]:+.1f}%p)" if b and b["share_pct"][s] is not None else ""
        cf.append(f"{i['name']} {i['share_pct'][s]}%{chg}")
    facts.append(f"① {s} 외국인 국적 비중({cy} {s}, 큰 순" + (f", 괄호 = 비교 기준 {cl}" if prev else "") + "): " + ", ".join(cf))
    data["country"] = [{"name": i["name"], "share": i["share_pct"][s]} for i in c1]
    # ① 내국인 출발 권역: 통신 기반 방문 건수라 비중만
    org = sorted(_plain(visitor_segments(conn, "origin", start, end))["items"], key=lambda i: -(i["share_pct"][s] or 0))
    facts.append(
        f"① {s} 내국인 관광객 출발 권역 비중({_plab(start, end)}): "
        + (", ".join(f"{i['name']} {i['share_pct'][s]}%" for i in org if i["share_pct"][s] is not None) or "해당 기간의 데이터는 없습니다(2019.3부터)")
    )
    data["origin"] = [{"name": i["name"], "share": i["share_pct"][s]} for i in org]
    # ② 얼마나 오나: 비교 기준 계절(기간 처음) 대비 + 월별 추이
    if lp:
        n = lp["season_year"] - prev["season_year"] if prev else 0
        facts.append(
            f"② 기간 마지막 {s}({lp['start_month']}~{lp['end_month']}) 하루 평균 입도객 {lp['total_daily']:,.0f}명"
            + (f", {cl} 대비 {100 * (lp['total_daily'] / prev['total_daily'] - 1):+.1f}%{_cagr(prev['total_daily'], lp['total_daily'], n)}" if prev and prev["total_daily"] else "")
            + f", 외국인 비율 {lp['foreign_ratio_pct']}%"
            + (f"({prev['season_year']} {prev['foreign_ratio_pct']}%)" if prev else "")
        )
    facts += ["② " + f for f in _month_facts(conn, start, end)]
    # ③ 누가 오나: 분류별 이 계절 비중 % + 4계절 평균보다 특히 높은·낮은 항목
    for dim, label in SEG_DIMS.items():
        rec = [i for i in _plain(visitor_segments(conn, dim, start, end))["items"] if i["share_pct"].get(s) is not None]
        avg = {i["name"]: sum(i["share_pct"].get(x) or 0 for x in SEASONS) / 4 for i in rec}
        rows = sorted(rec, key=lambda i: -i["share_pct"][s])
        line = f"③ {label}별 {s} 비중({_plab(start, end)}, 큰 순): " + ", ".join(f"{i['name']} {i['share_pct'][s]}%" for i in rows)
        rel = sorted((i for i in rec if avg[i["name"]] > 0), key=lambda i: i["share_pct"][s] / avg[i["name"]])
        if len(rel) >= 2:
            hi, lo = rel[-1], rel[0]
            line += (
                f" / 4계절 평균보다 특히 높은 항목 {hi['name']}({s} {hi['share_pct'][s]}%, 평균 {avg[hi['name']]:.1f}%), "
                f"특히 낮은 항목 {lo['name']}({s} {lo['share_pct'][s]}%, 평균 {avg[lo['name']]:.1f}%)"
            )
        facts.append(line)
        data["segments"][dim] = [{"name": i["name"], "share": i["share_pct"][s], "avg": round(avg[i["name"]], 1)} for i in rows]
    return facts, data


def _spend_month_facts(conn: psycopg.Connection, start: str = DEFAULT_START, end: str = DEFAULT_END) -> list[str]:
    """화면 선그래프(고른 기간의 월별 내국인·외국인 관광 소비)를 말로 옮긴 사실 문장. 기본 = 최근 3년."""
    rows = conn.execute(
        """SELECT year_month,
                  sum(spending_krw) FILTER (WHERE visitor_type = '내국인')::float AS dom,
                  sum(spending_krw) FILTER (WHERE visitor_type = '외국인')::float AS fo
           FROM datalab_tour_spending_industry_monthly
           WHERE industry_large = '전체' AND year_month BETWEEN %(s)s AND %(e)s
           GROUP BY 1 ORDER BY 1""",
        {"s": start, "e": end},
    ).fetchall()
    if not rows:
        return []
    eok = lambda v: f"{v / 1e8:,.0f}억"  # noqa: E731
    last = rows[-1]
    out = []
    base = next((r for r in rows if r is not last and r["year_month"][5:] == last["year_month"][5:]), None)
    if base:
        y0 = base["year_month"][:4]
        out.append(
            f"월별 관광 소비({start}~{end}) 마지막 달 {last['year_month']}: 내국인 {eok(last['dom'])} 원({y0}년 같은 달 {eok(base['dom'])}), "
            f"외국인 {eok(last['fo'])} 원({y0}년 같은 달 {eok(base['fo'])})"
        )
    hi, lo = max(rows, key=lambda r: r["dom"]), min(rows, key=lambda r: r["dom"])
    out.append(f"기간 안 내국인 월 소비 최고 {hi['year_month']} {eok(hi['dom'])} 원, 최저 {lo['year_month']} {eok(lo['dom'])} 원")
    if start <= COVID[1] and end >= COVID[0]:
        out.append(f"이 기간에는 코로나 기간({COVID[0]}~{COVID[1]})이 들어 있음")
    if end >= FOREIGN_JUMP:
        out.append(f"외국인 소비는 {FOREIGN_JUMP}부터 집계 기준 변화가 의심돼 그 뒤 외국인 수치는 비교에 쓰지 말 것")
    return out


def _what_facts(conn: psycopg.Connection, s: str, start: str = DEFAULT_START, end: str = DEFAULT_END) -> tuple[list[str], dict]:
    """뭐에 쓰젠 화면과 같은 기준의 숫자: 전년 같은 계절 대비 · 월별 추이 · 업종 비중 % · 나라별 외국인 소비 · 소비 변화 분해."""
    # 화면과 같게 고른 기간(start~end, 기본 최근 3년) 안에서 가장 최근 완료 계절
    tr = [p for p in _plain(spending_season_trend(conn, "전체", None, None, None, None)) if p["is_complete"]]
    lp, prev, mode = _pair(tr, s, start, end)   # 화면과 같은 비교 짝: 기간 처음 → 끝 (하나뿐이면 전년)
    cl = _cmp_lab(prev, mode, s, lp)
    facts = [f"선택 계절: {s} (계절연도, 겨울 = 12월 + 다음 해 1·2월), 금액은 카드 결제 명목값"]
    data: dict = {"latest": lp, "industries": {}, "compare": _cmp_meta(lp, prev, cl)}
    # ① 얼마나 쓰나: 비교 기준 계절(기간 처음) 대비 + 월별 추이
    if lp:
        n = lp["season_year"] - prev["season_year"] if prev else 0
        facts.append(
            f"① 기간 마지막 {s}({lp['start_month']}~{lp['end_month']}) 하루 평균 관광 소비 {lp['daily_avg_krw'] / 1e8:.1f}억 원"
            + (f", {cl} 대비 {100 * (lp['daily_avg_krw'] / prev['daily_avg_krw'] - 1):+.1f}%{_cagr(prev['daily_avg_krw'], lp['daily_avg_krw'], n)}" if prev and prev["daily_avg_krw"] else "")
        )
    facts += ["① " + f for f in _spend_month_facts(conn, start, end)]
    # ② 어디에 쓰나: 업종별 비중 % (기간 합계, 내국인·외국인)
    for vt in ["내국인", "외국인"]:
        items = _plain(spending_season(conn, vt, "large", None, start, end))["items"]
        tot = sum(i["daily_avg_krw"].get(s) or 0 for i in items) or 1
        rows = sorted(((i["industry_large"], 100 * (i["daily_avg_krw"].get(s) or 0) / tot) for i in items), key=lambda x: -x[1])
        facts.append(f"② {vt} 업종별 {s} 소비 비중({_plab(start, end)}, 큰 순): " + ", ".join(f"{n} {v:.1f}%" for n, v in rows))
        data["industries"][vt] = [{"industry": n, "share": round(v, 1)} for n, v in rows]
        # 중분류 상위 5개 (면세점·골프장·렌터카 등) — 업종 전체 소비 중 비중
        mids = _plain(spending_season(conn, vt, "mid", None, start, end))["items"]
        mt = sum(i["daily_avg_krw"].get(s) or 0 for i in mids) or 1
        mr = sorted(mids, key=lambda i: -(i["daily_avg_krw"].get(s) or 0))[:5]
        facts.append(f"② {vt} 업종 중분류 {s} 상위 5개(관광 소비 중 비중): " + ", ".join(f"{i['industry_mid']} {100 * (i['daily_avg_krw'][s] or 0) / mt:.1f}%" for i in mr))
    # ② 외국인 카드 소비: 카드 발급 국가별 비중·결제 1건 평균 — 화면과 같게 고른 기간의 이 계절 평균(기간 합계 기준)
    try:
        cn = _plain(spending_season_country(conn, start, end))["items"]
    except HTTPException:
        cn = []
    top = sorted((i for i in cn if i["share_pct"][s] is not None and i["country"] != "그 외 나라"), key=lambda i: -i["share_pct"][s])[:6]
    if top:
        facts.append(
            f"② 외국인 카드 소비 국가별 비중({_plab(start, end)} {s} 평균, 카드 발급 국가 기준, 괄호 = 결제 1건 평균): "
            + ", ".join(f"{i['country']} {i['share_pct'][s]}%({(i['per_use_krw'][s] or 0) / 1e4:.1f}만 원)" for i in top)
        )
        data["country"] = [{"country": i["country"], "share": i["share_pct"][s], "per_use_krw": i["per_use_krw"][s]} for i in top]
    # ③ 실제로 늘었나: 비교 기준 계절(기간 처음) → 마지막 계절 소비 변화 = 사람 수 × 1인당 ÷ 물가
    ds = []
    if lp and prev:
        try:
            ds = [i for i in _plain(spending_decompose(conn, prev["season_year"], lp["season_year"]))["items"] if i["season"] == s]
        except HTTPException:
            ds = []
    for i in ds:
        real = f", 외식 물가 {i['price_change_pct']:+.1f}%를 빼면 실질 {i['real_spending_change_pct']:+.1f}%" if i["real_spending_change_pct"] is not None else ""
        facts.append(
            f"③ {i['visitor_type']} {s} {prev['season_year']}→{lp['season_year']}({cl} 기준): 소비 {i['spending_change_pct']:+.1f}% = "
            f"입도객 {i['visitors_change_pct']:+.1f}% × 1인당 {i['per_capita_change_pct']:+.1f}%"
            f"(1인당 {i['base_per_capita_krw'] / 1e4:.1f}만 → {i['target_per_capita_krw'] / 1e4:.1f}만 원){real}"
        )
    data["decompose"] = ds
    return facts, data


@router.get(
    "/api/insights/season",
    summary="계절 AI 인사이트 ('누가 오나' / '무엇에 쓰나' 탭)",
    description=(
        "선택한 계절의 집계값(누가 오나: 기간 처음→끝 대비·월별 추이·집단 비중·국적·출발 권역 / 무엇에 쓰나: 계절 지수·소비 분해)을 숫자 요약으로 만들어 교육용 AI 서버에 해설을 요청합니다. "
        "원본 행은 보내지 않습니다. question 을 주면 그 질문에 답하게 합니다. preview=true 면 AI 없이 근거 숫자와 프롬프트만 돌려줍니다."
    ),
)
def season_insight(
    conn: Conn,
    tab: Annotated[Literal["who", "what"], Query(description="who 누가 오나 / what 무엇에 쓰나")] = "who",
    season: Annotated[Literal["봄", "여름", "가을", "겨울"], Query(description="계절")] = "겨울",
    question: Annotated[str | None, Query(max_length=200, description="담당자 질문 (선택, 200자 이내)")] = None,
    preview: Annotated[bool, Query(description="true 면 AI를 부르지 않고 근거 숫자와 프롬프트만")] = False,
    start: SeasonStart = DEFAULT_START,
    end: SeasonEnd = DEFAULT_END,
):
    from app import ai_client
    from app.routers.insights import answer

    check_season_period(start, end)
    facts, data = (_who_facts if tab == "who" else _what_facts)(conn, season, start, end)
    if not data.get("latest"):
        raise HTTPException(404, "해당 기간의 데이터는 없습니다.")
    q = (question or "").strip()
    task = q or (
        f"{season}에 제주를 찾는 사람을 화면 순서대로 ① 어디서 오나(외국인 국적·내국인 출발 권역) ② 얼마나 오나(기간 처음 계절 → 마지막 계절 대비·월별 추이) "
        f"③ 누가 오나(방문 목적·여행 형태·연령 비중) 짚고, 지자체·관광공사가 할 일 1~2개를 제안해."
        if tab == "who"
        else f"{season} 관광 소비를 화면 순서대로 ① 얼마나 쓰나(기간 처음 → 마지막 계절 대비·월별 추이) ② 어디에 쓰나(업종 비중) "
        f"③ 실제로 늘었나(사람 수·1인당·물가로 나눈 기간 처음 → 마지막 변화) 짚고, 지자체·관광공사가 할 일 1~2개를 제안해."
    )
    caution = INSIGHT_CAUTION + (WHO_BASIS if tab == "who" else WHAT_BASIS)
    # 근거 문장에 [번호]를 붙여 보냄 → AI가 어느 근거를 썼는지 basis 로 돌려받아 화면에 함께 보여 줌
    lines = [f"- {facts[0]}"] + [f"- [{n}] {f}" for n, f in enumerate(facts[1:], 1)]
    prompt = "\n".join([INSIGHT_ROLE, "", f"[할 일] {task}", "", "[근거 데이터: 집계값]", *lines, "", caution, "", SEASON_OUTPUT_RULE])
    params = {"tab": tab, "season": season, "question": q or None, "start": start, "end": end}
    if preview:
        out = answer(f"season-{tab}", params, data, prompt, True)
    else:   # 공통 answer() 와 같은 모양 · 원문에서 basis 를 따로 읽으려고 직접 부름
        text = ai_client.generate(prompt)
        out = {"topic": f"season-{tab}", "params": params, "data": data, "prompt": prompt,
               "result": _salvage(ai_client.parse_ai_result(text)), "is_mock": text.startswith("[MOCK]")}
        ev_n = len(facts) - 1
        out["result"]["basis"] = [n for n in _basis(text) if 1 <= n <= ev_n]
    out["facts"] = facts
    out["evidence"] = _evidence(tab, facts, data)
    out["period"] = {"start": start, "end": end, "label": _plab(start, end), "compare": data.get("compare")}
    return out
