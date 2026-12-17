"""날씨 × 관광 결합 분석 API (담당: 최글라라). 명세: docs/04_API_명세.md

다른 API의 결과를 이어 붙이지 않고, DB에서 테이블끼리 바로 JOIN 합니다.

비교 방법: "같은 달 평균 대비"
  관광객·매출은 계절 영향이 커서 그대로 날씨와 비교하면 "8월은 덥고 사람이 많다" 같은 계절 효과만 보입니다.
  그래서 각 값을 '조회 기간 안의 같은 월(예: 모든 8월) 평균'과 비교한 차이(편차)로 바꾼 뒤 날씨 편차와 비교합니다.
  일 단위는 '같은 연월·같은 요일의 다른 날 평균'과 비교합니다 (주말 효과 제거).

주의: 2021~2022년은 코로나 영향이 있어 연도별 수준 차이가 남습니다. 공휴일 효과는 빼지 않았습니다.
"""
from datetime import date, timedelta
from typing import Annotated, Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.common import DEFAULT_END, DEFAULT_START, EndMonth, RegionName, StartMonth, check_range
from app.db import get_conn

router = APIRouter(prefix="/api/analysis", tags=["분석 (날씨 × 관광)"])

Conn = Annotated[psycopg.Connection, Depends(get_conn)]

# 제주 전체 날씨 = 관측소 4곳 평균 (/api/weather/jeju/monthly 와 같은 방식)
JEJU_WEATHER_CTE = """
jeju_weather AS (
    SELECT year_month,
           AVG(avg_temp_c)  AS avg_temp_c,
           AVG(rain_mm)     AS rain_mm,
           AVG(rain_days)   AS rain_days,
           AVG(heatwave_days) AS heatwave_days,
           AVG(tropical_night_days) AS tropical_night_days,
           AVG(max_gust_ms) AS max_gust_ms,
           AVG(discomfort_index) AS discomfort_index
    FROM weather_station_monthly
    WHERE year_month BETWEEN %(start)s AND %(end)s
    GROUP BY year_month
)"""


def r1(col: str) -> str:
    return f"ROUND(({col})::numeric, 1)::float"


def pct(col: str) -> str:
    return f"ROUND((100 * ({col}))::numeric, 2)::float"


# ---------------------------------------------------------------------------
# 1. 월별 입도객 × 제주 날씨
# ---------------------------------------------------------------------------
class VisitorsMonthly(BaseModel):
    year_month: str
    avg_temp_c: float | None
    rain_mm: float | None
    rain_days: float | None
    heatwave_days: float | None
    max_gust_ms: float | None
    total_visitors: int
    domestic_visitors: int
    foreign_visitors: int
    daily_avg_visitors: float
    visitors_vs_month_avg_pct: float | None
    rain_vs_month_avg_mm: float | None


@router.get(
    "/visitors/monthly",
    response_model=list[VisitorsMonthly],
    summary="월별 입도객과 제주 날씨",
    description=(
        "입도객(visitor_island_monthly)과 제주 전체 날씨(관측소 4곳 평균)를 `year_month`로 합칩니다. "
        "`visitors_vs_month_avg_pct`: 일평균 입도객이 조회 기간 안 같은 월 평균보다 몇 % 많은지/적은지. "
        "`rain_vs_month_avg_mm`: 강수량이 같은 월 평균보다 몇 mm 많은지. 기간이 1년 이하면 비교 대상이 없어 0이 됩니다."
    ),
)
def visitors_monthly(conn: Conn, start: StartMonth = DEFAULT_START, end: EndMonth = DEFAULT_END):
    check_range(start, end)
    return conn.execute(
        f"""
        WITH {JEJU_WEATHER_CTE},
        j AS (
            SELECT v.year_month, v.month, v.total_visitors, v.domestic_visitors, v.foreign_visitors,
                   v.daily_avg_visitors, w.avg_temp_c, w.rain_mm, w.rain_days, w.heatwave_days, w.max_gust_ms
            FROM visitor_island_monthly v
            JOIN jeju_weather w USING (year_month)
        )
        SELECT year_month,
               {r1("avg_temp_c")} AS avg_temp_c, {r1("rain_mm")} AS rain_mm, {r1("rain_days")} AS rain_days,
               {r1("heatwave_days")} AS heatwave_days, {r1("max_gust_ms")} AS max_gust_ms,
               total_visitors, domestic_visitors, foreign_visitors, daily_avg_visitors::float AS daily_avg_visitors,
               {pct("daily_avg_visitors / AVG(daily_avg_visitors) OVER m - 1")} AS visitors_vs_month_avg_pct,
               {r1("rain_mm - AVG(rain_mm) OVER m")} AS rain_vs_month_avg_mm
        FROM j
        WINDOW m AS (PARTITION BY month)
        ORDER BY year_month
        """,
        {"start": start, "end": end},
    ).fetchall()


# ---------------------------------------------------------------------------
# 2. 읍면동별 카드 매출 × 읍면동 날씨
# ---------------------------------------------------------------------------
class RegionSpendingMonthly(BaseModel):
    year_month: str
    region_name: str
    sigungu: str
    avg_temp_c: float | None
    rain_mm: float | None
    rain_days: int | None
    heatwave_days: int | None
    sales_krw: int
    sales_vs_month_avg_pct: float | None


@router.get(
    "/region/spending/monthly",
    response_model=list[RegionSpendingMonthly],
    summary="읍면동별 월 카드 매출과 날씨",
    description=(
        "카드 매출(card_region_industry_sales, 업종 합계)과 읍면동 날씨(weather_region_monthly)를 "
        "`year_month` + `region_name`으로 합칩니다. "
        "`sales_vs_month_avg_pct`: 같은 읍면동의 같은 월 평균보다 매출이 몇 % 많은지/적은지."
    ),
)
def region_spending_monthly(
    conn: Conn,
    start: StartMonth = DEFAULT_START,
    end: EndMonth = DEFAULT_END,
    region_name: RegionName = None,
    consumer_type: Annotated[
        str | None, Query(description="도민 / 내국인 관광객 (비우면 합계)")
    ] = None,
):
    check_range(start, end)
    rows = conn.execute(
        f"""
        WITH s AS (
            SELECT year_month, region_name, SUM(sales_krw)::bigint AS sales_krw
            FROM card_region_industry_sales
            WHERE year_month BETWEEN %(start)s AND %(end)s
              AND (%(region)s::text   IS NULL OR region_name   = %(region)s)
              AND (%(consumer)s::text IS NULL OR consumer_type = %(consumer)s)
            GROUP BY year_month, region_name
        )
        SELECT s.year_month, s.region_name, w.sigungu,
               w.avg_temp_c::float AS avg_temp_c, w.rain_mm::float AS rain_mm,
               w.rain_days, w.heatwave_days, s.sales_krw,
               {pct("s.sales_krw::numeric / AVG(s.sales_krw) OVER (PARTITION BY s.region_name, w.month) - 1")}
                   AS sales_vs_month_avg_pct
        FROM s
        JOIN weather_region_monthly w USING (year_month, region_name)
        ORDER BY s.year_month, w.sigungu, w.adm_cd
        """,
        {"start": start, "end": end, "region": region_name, "consumer": consumer_type},
    ).fetchall()
    if region_name and not rows:
        raise HTTPException(status_code=404, detail=f"읍면동 '{region_name}' 의 데이터가 없습니다.")
    return rows


# ---------------------------------------------------------------------------
# 3. 상관계수: 날씨가 관광 지표와 함께 움직이는 정도
# ---------------------------------------------------------------------------
WeatherMetric = Literal[
    "rain_mm", "rain_days", "avg_temp_c", "heatwave_days", "tropical_night_days", "max_gust_ms", "discomfort_index"
]
TargetMetric = Literal[
    "visitors", "domestic_visitors", "foreign_visitors", "card_sales",
    "night_spending_ratio", "bccard_leisure", "bccard_lodging", "bccard_food", "bccard_resident",
    "tour_spending_domestic", "tour_spending_foreign",
]

# 소비 지표 (제주 전체, 월별, 담당: 김경철) → 서브쿼리 t(year_month, y)
# 금액은 달마다 날짜 수가 달라(2월 윤년 등) 하루 평균으로 바꿔 비교합니다. 비율은 그대로 씁니다.
_PER_DAY = "/ EXTRACT(DAY FROM (to_date(year_month, 'YYYY-MM') + INTERVAL '1 month - 1 day'))"
_BCCARD = (
    "SELECT year_month, SUM(spending_krw)::numeric {per_day} AS y "
    "FROM bccard_industry_spending_monthly WHERE consumer_type = '{consumer}' {industry} "
    "GROUP BY year_month"
)
SPENDING_TARGET_SQL = {
    "night_spending_ratio": (
        "SELECT year_month, night_spending_ratio::numeric AS y "
        "FROM datalab_night_spending_ratio_monthly WHERE visitor_type = '내국인'"
    ),
    "bccard_leisure": _BCCARD.format(per_day=_PER_DAY, consumer="내국인 관광객",
                                     industry="AND industry_name = '예술스포츠여가업'"),
    "bccard_lodging": _BCCARD.format(per_day=_PER_DAY, consumer="내국인 관광객",
                                     industry="AND industry_name = '숙박업'"),
    "bccard_food": _BCCARD.format(per_day=_PER_DAY, consumer="내국인 관광객",
                                  industry="AND industry_name = '음식점업'"),
    "bccard_resident": _BCCARD.format(per_day=_PER_DAY, consumer="도민", industry=""),
    # 데이터랩 관광 총소비 (신용카드 기반, 하루 평균)
    "tour_spending_domestic": (
        f"SELECT year_month, spending_krw::numeric {_PER_DAY} AS y FROM datalab_tour_spending_monthly "
        "WHERE visitor_type = '내국인' AND category = '관광총소비'"
    ),
    "tour_spending_foreign": (
        f"SELECT year_month, spending_krw::numeric {_PER_DAY} AS y FROM datalab_tour_spending_monthly "
        "WHERE visitor_type = '외국인' AND category = '관광총소비'"
    ),
}

# 날씨 지표: (이름, "평소보다 ___수록")
WEATHER_LABEL = {
    "rain_mm": ("강수량", "많을"), "rain_days": ("강수일수", "많을"), "avg_temp_c": ("평균기온", "높을"),
    "heatwave_days": ("폭염일수", "많을"), "tropical_night_days": ("열대야일수", "많을"),
    "max_gust_ms": ("최대 순간풍속", "강할"), "discomfort_index": ("불쾌지수", "높을"),
}
TARGET_LABEL = {
    "visitors": "입도객", "domestic_visitors": "내국인 입도객", "foreign_visitors": "외국인 입도객",
    "card_sales": "카드 매출",
    "night_spending_ratio": "내국인 야간 소비 비율",
    "bccard_leisure": "내국인 관광객 여가업(예술·스포츠) 소비",
    "bccard_lodging": "내국인 관광객 숙박업 소비",
    "bccard_food": "내국인 관광객 음식점업 소비",
    "bccard_resident": "도민 소비",
    "tour_spending_domestic": "내국인 관광 소비",
    "tour_spending_foreign": "외국인 관광 소비",
}


class Correlation(BaseModel):
    weather: str
    target: str
    region_name: str | None
    start: str
    end: str
    n: int
    r_raw: float | None
    r_seasonal_adjusted: float | None
    interpretation: str


def josa(word: str, with_batchim: str, without: str) -> str:
    """한글 받침에 따라 조사 고르기 (예: 강수량이 / 불쾌지수가)."""
    last = word[-1]
    has = "가" <= last <= "힣" and (ord(last) - 0xAC00) % 28 != 0
    return word + (with_batchim if has else without)


def describe(r: float | None, weather: str, target: str) -> str:
    if r is None:
        return "계산할 수 없습니다 (데이터 부족)."
    w_name, w_more = WEATHER_LABEL[weather]
    t_name = TARGET_LABEL[target]
    size = abs(r)
    if size < 0.1:
        return f"{josa(w_name, '과', '와')} {t_name} 사이에 뚜렷한 관계가 없습니다 (r={r:.2f})."
    level = "약하게" if size < 0.3 else "어느 정도" if size < 0.5 else "뚜렷하게"
    move = "늘어나는" if r > 0 else "줄어드는"
    return (
        f"계절 효과를 빼고 보면, {josa(w_name, '이', '가')} 평소보다 {w_more}수록 {josa(t_name, '이', '가')} {level} {move} 경향입니다 "
        f"(r={r:.2f}). 함께 움직인다는 뜻이지 원인이라는 뜻은 아닙니다."
    )


@router.get(
    "/correlation",
    response_model=Correlation,
    summary="날씨와 관광 지표의 상관계수",
    description=(
        "`r_raw`: 값을 그대로 비교한 상관계수 (계절 효과가 섞임). "
        "`r_seasonal_adjusted`: 둘 다 '같은 월 평균 대비 편차'로 바꾼 뒤의 상관계수 (날씨 영향 판단에 이 값을 씀). "
        "-1~1이고 0에 가까울수록 관계가 약합니다. 기간은 24개월 이상이어야 합니다. "
        "연도별 수준 차이(예: 2021~2022 코로나 회복세)는 빠지지 않으니, 그 시기와 겹치는 지표(폭염 등)는 해석에 주의하세요. "
        "`target=card_sales`일 때 `region_name`을 주면 그 읍면동, 안 주면 43곳 전체(읍면동×월)로 계산합니다. "
        "소비 지표(`night_spending_ratio`: 내국인 야간 소비 비율, `bccard_leisure`·`bccard_lodging`·`bccard_food`: "
        "내국인 관광객 BC카드 여가·숙박·음식점업 소비, `bccard_resident`: 도민 BC카드 소비, "
        "`tour_spending_domestic`·`tour_spending_foreign`: 데이터랩 내국인·외국인 관광 총소비)는 제주 전체 날씨와 비교합니다."
    ),
)
def correlation(
    conn: Conn,
    weather: Annotated[WeatherMetric, Query(description="날씨 지표")] = "rain_days",
    target: Annotated[TargetMetric, Query(description="관광 지표")] = "visitors",
    start: StartMonth = DEFAULT_START,
    end: EndMonth = DEFAULT_END,
    region_name: RegionName = None,
):
    check_range(start, end)
    y1, m1 = map(int, start.split("-"))
    y2, m2 = map(int, end.split("-"))
    if (y2 - y1) * 12 + (m2 - m1) + 1 < 24:
        raise HTTPException(status_code=422, detail="같은 월끼리 비교하려면 기간이 24개월 이상이어야 합니다.")
    if region_name and target != "card_sales":
        raise HTTPException(status_code=422, detail="region_name 은 target=card_sales 일 때만 쓸 수 있습니다.")

    params = {"start": start, "end": end, "region": region_name}
    # weather·target 은 Literal 로 검사한 고정 목록이라 SQL에 넣어도 안전
    if target == "card_sales":
        sql = f"""
        WITH s AS (
            SELECT year_month, region_name, SUM(sales_krw)::numeric AS y
            FROM card_region_industry_sales
            WHERE year_month BETWEEN %(start)s AND %(end)s
              AND (%(region)s::text IS NULL OR region_name = %(region)s)
            GROUP BY year_month, region_name
        ),
        j AS (
            SELECT s.y, w.{weather}::numeric AS x, w.month, s.region_name
            FROM s JOIN weather_region_monthly w USING (year_month, region_name)
        ),
        a AS (
            SELECT x, y,
                   y / NULLIF(AVG(y) OVER g, 0) - 1 AS y_dev,
                   x - AVG(x) OVER g AS x_dev
            FROM j WINDOW g AS (PARTITION BY region_name, month)
        )
        SELECT COUNT(*)::int AS n, corr(x, y) AS r_raw, corr(x_dev, y_dev) AS r_adj FROM a
        """
    elif target in SPENDING_TARGET_SQL:
        sql = f"""
        WITH {JEJU_WEATHER_CTE},
        t AS ({SPENDING_TARGET_SQL[target]}),
        j AS (
            SELECT t.y, w.{weather}::numeric AS x, right(t.year_month, 2) AS month
            FROM t JOIN jeju_weather w USING (year_month)
        ),
        a AS (
            SELECT x, y,
                   y / NULLIF(AVG(y) OVER g, 0) - 1 AS y_dev,
                   x - AVG(x) OVER g AS x_dev
            FROM j WINDOW g AS (PARTITION BY month)
        )
        SELECT COUNT(*)::int AS n, corr(x, y) AS r_raw, corr(x_dev, y_dev) AS r_adj FROM a
        """
    else:
        y_col = {
            "visitors": "v.daily_avg_visitors",
            "domestic_visitors": "v.domestic_visitors::numeric / v.days_in_month",
            "foreign_visitors": "v.foreign_visitors::numeric / v.days_in_month",
        }[target]
        sql = f"""
        WITH {JEJU_WEATHER_CTE},
        j AS (
            SELECT {y_col} AS y, w.{weather}::numeric AS x, v.month
            FROM visitor_island_monthly v JOIN jeju_weather w USING (year_month)
        ),
        a AS (
            SELECT x, y,
                   y / NULLIF(AVG(y) OVER g, 0) - 1 AS y_dev,
                   x - AVG(x) OVER g AS x_dev
            FROM j WINDOW g AS (PARTITION BY month)
        )
        SELECT COUNT(*)::int AS n, corr(x, y) AS r_raw, corr(x_dev, y_dev) AS r_adj FROM a
        """
    row = conn.execute(sql, params).fetchone()
    r_raw = None if row["r_raw"] is None else round(float(row["r_raw"]), 3)
    r_adj = None if row["r_adj"] is None else round(float(row["r_adj"]), 3)
    return {
        "weather": weather, "target": target, "region_name": region_name, "start": start, "end": end,
        "n": row["n"], "r_raw": r_raw, "r_seasonal_adjusted": r_adj,
        "interpretation": describe(r_adj, weather, target),
    }


# ---------------------------------------------------------------------------
# 4. 날씨 조건별 일 입도객 비교
# ---------------------------------------------------------------------------
CONDITIONS = {
    # 이름: (설명, SQL 조건) — 고정 목록이라 SQL에 넣어도 안전
    "rain": ("비 온 날 (강수 1mm 이상)", "w.rain_mm >= 1"),
    "heavy_rain": ("많은 비 (강수 30mm 이상)", "w.rain_mm >= 30"),
    "strong_wind": ("강풍 (최대 순간풍속 20m/s 이상)", "w.max_gust_ms >= 20"),
    "heat": ("폭염 (최고기온 33℃ 이상)", "w.max_temp_c >= 33"),
}


def compare_condition(conn: psycopg.Connection, day_sql: str, params: dict) -> list[dict]:
    """day_sql: (year_month, dow, y, hit) 를 하루 한 행씩 돌려주는 SELECT.

    그날 값(y)을 '같은 연월·같은 요일의 다른 날 평균'(기대값)과 비교하고,
    조건에 해당하는 날(hit)과 아닌 날로 나눠 평균 차이(%)를 냅니다.
    """
    return conn.execute(
        f"""
        WITH d AS ({day_sql}),
        b AS (
            SELECT *, (SUM(y) OVER x - y) / NULLIF(COUNT(*) OVER x - 1, 0) AS expected
            FROM d WINDOW x AS (PARTITION BY year_month, dow)
        )
        SELECT CASE WHEN hit THEN '해당' ELSE '해당 안 됨' END AS "group",
               COUNT(*)::int AS day_count,
               ROUND(AVG(y))::bigint AS avg_value,
               {pct("AVG(y / NULLIF(expected, 0) - 1)")} AS vs_expected_pct
        FROM b
        WHERE expected IS NOT NULL AND expected > 0
        GROUP BY hit
        ORDER BY hit DESC
        """,
        params,
    ).fetchall()


def difference(rows: list[dict]) -> float | None:
    by = {r["group"]: r["vs_expected_pct"] for r in rows}
    return round(by["해당"] - by["해당 안 됨"], 2) if len(by) == 2 else None


def check_period(start_date: date, end_date: date) -> None:
    if start_date > end_date:
        raise HTTPException(status_code=422, detail="start_date 가 end_date 보다 늦습니다.")
    if end_date - start_date < timedelta(days=27):
        raise HTTPException(status_code=422, detail="기간은 28일 이상이어야 합니다.")


ConditionName = Annotated[Literal["rain", "heavy_rain", "strong_wind", "heat"], Query(description="날씨 조건")]
StationId = Annotated[int, Query(description="날씨 관측소 (184 제주시 / 185 고산 / 188 성산 / 189 서귀포)")]


class ConditionGroup(BaseModel):
    group: Literal["해당", "해당 안 됨"]
    day_count: int
    avg_visitors: int
    vs_expected_pct: float


class ConditionEffect(BaseModel):
    condition: str
    description: str
    station_id: int
    start_date: date
    end_date: date
    groups: list[ConditionGroup]
    difference_pct: float | None


@router.get(
    "/visitors/daily-condition",
    response_model=ConditionEffect,
    summary="날씨 조건별 일 입도객 비교 (비·폭우·강풍·폭염)",
    description=(
        "그날 입도객을 '같은 연월·같은 요일의 다른 날 평균'(기대값)과 비교해서, 조건에 해당하는 날과 아닌 날의 "
        "평균 차이(%)를 보여 줍니다. 주말·계절 효과는 빠지고, 공휴일 효과는 남아 있습니다. "
        "원본이 빈칸이라 채운 날(is_interpolated)은 뺍니다. 날씨는 `station_id` 관측소 기준(기본 184 제주시, 공항 근처)."
    ),
)
def visitors_daily_condition(
    conn: Conn,
    condition: ConditionName = "rain",
    start_date: Annotated[date, Query(description="시작 날짜")] = date(2021, 1, 1),
    end_date: Annotated[date, Query(description="끝 날짜")] = date(2025, 12, 31),
    station_id: StationId = 184,
):
    check_period(start_date, end_date)
    desc, cond_sql = CONDITIONS[condition]
    rows = compare_condition(
        conn,
        f"""
        SELECT v.year_month, v.weekday AS dow, v.total_visitors::numeric AS y,
               COALESCE({cond_sql}, false) AS hit
        FROM visitor_island_daily v
        JOIN weather_station_daily w ON w.obs_date = v.visit_date AND w.station_id = %(station)s
        WHERE v.visit_date BETWEEN %(s)s AND %(e)s AND NOT v.is_interpolated
        """,
        {"station": station_id, "s": start_date, "e": end_date},
    )
    if not rows:
        raise HTTPException(status_code=404, detail="해당 기간·관측소의 데이터가 없습니다.")
    groups = [{**r, "avg_visitors": r["avg_value"]} for r in rows]
    return {
        "condition": condition, "description": desc, "station_id": station_id,
        "start_date": start_date, "end_date": end_date, "groups": groups, "difference_pct": difference(rows),
    }


# ---------------------------------------------------------------------------
# 5·6. 일별 관광 소비 (데이터랩, 2018-01-01 ~ 2026-10-31) × 날씨 × 입도객
# ---------------------------------------------------------------------------
# 원본이 기간별로 두 테이블에 나뉘어 있어 읽을 때만 이어 붙입니다 (테이블은 합치지 않음).
#   2018~2023: datalab_tour_spending_industry_daily (김경철, 빈 날을 0으로 채운 행 is_filled 는 뺌)
#   2024~2026: datalab_tour_spending_daily_2024_2026 (최글라라)
DAILY_SPENDING_SQL = """
SELECT base_date AS d, spending_krw::numeric AS y
FROM datalab_tour_spending_industry_daily
WHERE visitor_type = %(visitor)s AND industry_mid = %(category)s AND NOT is_filled
  AND base_date < DATE '2024-01-01' AND base_date BETWEEN %(s)s AND %(e)s
UNION ALL
SELECT spend_date, spending_krw::numeric
FROM datalab_tour_spending_daily_2024_2026
WHERE visitor_type = %(visitor)s AND category = %(category)s AND spend_date BETWEEN %(s)s AND %(e)s
"""
WEEKDAY_SQL = "(ARRAY['월','화','수','목','금','토','일'])[EXTRACT(ISODOW FROM {col})::int]"

VisitorType = Annotated[Literal["내국인", "외국인"], Query(description="방문자 구분")]
Category = Annotated[
    str,
    Query(description="'관광총소비'(하루 합계) 또는 업종 중분류 (예: 일반외식업, 호텔, 렌터카, 면세점, 골프장)"),
]


class SpendingDaily(BaseModel):
    date: date
    weekday: str
    spending_krw: int
    spending_vs_expected_pct: float | None
    total_visitors: int | None
    avg_temp_c: float | None
    max_temp_c: float | None
    rain_mm: float | None
    max_gust_ms: float | None


@router.get(
    "/spending/daily",
    response_model=list[SpendingDaily],
    summary="일별 관광 소비와 날씨·입도객",
    description=(
        "데이터랩 일별 관광 소비(2018-01-01 ~ 2026-10-31)에 그날 날씨(`station_id` 관측소)와 입도객을 날짜로 붙입니다. "
        "`spending_vs_expected_pct`: 같은 연월·같은 요일의 다른 날 평균보다 소비가 몇 % 많은지/적은지 "
        "(주말·계절 효과를 뺀 값, 공휴일 효과는 남음). 한 번에 최대 366일."
    ),
)
def spending_daily(
    conn: Conn,
    start_date: Annotated[date, Query(description="시작 날짜")] = date(2025, 1, 1),
    end_date: Annotated[date, Query(description="끝 날짜")] = date(2025, 12, 31),
    visitor_type: VisitorType = "외국인",
    category: Category = "관광총소비",
    station_id: StationId = 184,
):
    if start_date > end_date:
        raise HTTPException(status_code=422, detail="start_date 가 end_date 보다 늦습니다.")
    if end_date - start_date > timedelta(days=365):
        raise HTTPException(status_code=422, detail="기간은 366일 이하여야 합니다.")
    rows = conn.execute(
        f"""
        WITH sp AS ({DAILY_SPENDING_SQL}),
        b AS (
            SELECT d, y, to_char(d, 'YYYY-MM') AS ym, EXTRACT(ISODOW FROM d) AS dow,
                   (SUM(y) OVER x - y) / NULLIF(COUNT(*) OVER x - 1, 0) AS expected
            FROM sp WINDOW x AS (PARTITION BY to_char(d, 'YYYY-MM'), EXTRACT(ISODOW FROM d))
        )
        SELECT b.d AS date, {WEEKDAY_SQL.format(col="b.d")} AS weekday, b.y::bigint AS spending_krw,
               {pct("b.y / NULLIF(b.expected, 0) - 1")} AS spending_vs_expected_pct,
               v.total_visitors,
               w.avg_temp_c::float AS avg_temp_c, w.max_temp_c::float AS max_temp_c,
               w.rain_mm::float AS rain_mm, w.max_gust_ms::float AS max_gust_ms
        FROM b
        LEFT JOIN visitor_island_daily v ON v.visit_date = b.d
        LEFT JOIN weather_station_daily w ON w.obs_date = b.d AND w.station_id = %(station)s
        ORDER BY b.d
        """,
        {"visitor": visitor_type, "category": category, "s": start_date, "e": end_date, "station": station_id},
    ).fetchall()
    if not rows:
        raise HTTPException(status_code=404, detail=f"'{visitor_type} / {category}' 의 해당 기간 소비 데이터가 없습니다.")
    return rows


class SpendingConditionGroup(BaseModel):
    group: Literal["해당", "해당 안 됨"]
    day_count: int
    avg_spending_krw: int
    vs_expected_pct: float


class SpendingConditionEffect(BaseModel):
    condition: str
    description: str
    visitor_type: str
    category: str
    station_id: int
    start_date: date
    end_date: date
    groups: list[SpendingConditionGroup]
    difference_pct: float | None


@router.get(
    "/spending/category-condition",  # 김경철 /spending/daily-condition(업종별, analysis_spending.py)과 주소가 겹치지 않게
    response_model=SpendingConditionEffect,
    summary="날씨 조건별 일 관광 소비 비교 — 소비 분류(category) 하나 (비·폭우·강풍·폭염)",
    description=(
        "그날 관광 소비를 '같은 연월·같은 요일의 다른 날 평균'(기대값)과 비교해서, 조건에 해당하는 날과 아닌 날의 "
        "평균 차이(%)를 보여 줍니다. 입도객 비교(`/visitors/daily-condition`)와 같은 방법입니다. "
        "업종(`category`)별로 보면 '비 오는 날 외국인 면세점 소비' 같은 질문에 답할 수 있습니다."
    ),
)
def spending_daily_condition(
    conn: Conn,
    condition: ConditionName = "rain",
    visitor_type: VisitorType = "외국인",
    category: Category = "관광총소비",
    start_date: Annotated[date, Query(description="시작 날짜")] = date(2021, 1, 1),
    end_date: Annotated[date, Query(description="끝 날짜")] = date(2025, 12, 31),
    station_id: StationId = 184,
):
    check_period(start_date, end_date)
    desc, cond_sql = CONDITIONS[condition]
    rows = compare_condition(
        conn,
        f"""
        SELECT to_char(sp.d, 'YYYY-MM') AS year_month, EXTRACT(ISODOW FROM sp.d) AS dow, sp.y,
               COALESCE({cond_sql}, false) AS hit
        FROM ({DAILY_SPENDING_SQL}) sp
        JOIN weather_station_daily w ON w.obs_date = sp.d AND w.station_id = %(station)s
        """,
        {"visitor": visitor_type, "category": category, "s": start_date, "e": end_date, "station": station_id},
    )
    if not rows:
        raise HTTPException(status_code=404, detail=f"'{visitor_type} / {category}' 의 해당 기간 소비 데이터가 없습니다.")
    groups = [{**r, "avg_spending_krw": r["avg_value"]} for r in rows]
    return {
        "condition": condition, "description": desc, "visitor_type": visitor_type, "category": category,
        "station_id": station_id, "start_date": start_date, "end_date": end_date,
        "groups": groups, "difference_pct": difference(rows),
    }
