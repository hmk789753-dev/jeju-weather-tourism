"""소비 관련 API (담당: 김경철). 명세: docs/04_API_명세.md

월별 테이블 (start·end 로 조회, 날씨와 year_month 로 연결)
  card_region_industry_sales           읍면동·업종 카드 매출. 같은 조합이 여러 행이라 항상 SUM
  bccard_industry_spending_monthly     업종(5개)별 소비, 구분: 내국인 관광객·도민·외국인 관광객
  datalab_tour_spending_monthly        관광 총소비, 구분: 내국인·외국인·외지인·현지인
  datalab_tour_spending_industry_monthly  관광 업종(대·중분류) 소비, industry_large='전체'는 합계 행
  datalab_night_visitor_monthly        야간 방문자 수 (내국인·외국인)
  datalab_night_spending_ratio_monthly 야간 소비 비율 % (4개 구분)

연 단위 집계 테이블 (year 로 조회, 2026은 1~10월)
  datalab_night_spending_region / datalab_night_visitor_region  읍면동 야간 비율 순위
  datalab_night_poi_rank / datalab_night_poi_category_rank       야간 인기 관광지 순위
  datalab_tour_spending_industry_share / datalab_tour_spending_sigungu_share  소비 비중
"""
from typing import Annotated, Literal

import psycopg
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.common import (
    DEFAULT_END,
    DEFAULT_START,
    EndMonth,
    RegionName,
    StartMonth,
    YearMonth,
    check_range,
)
from app.db import get_conn

router = APIRouter(prefix="/api/spending", tags=["소비"])

Conn = Annotated[psycopg.Connection, Depends(get_conn)]
ConsumerType = Annotated[
    str | None, Query(description="소비자 구분 (값은 DB 기준, 비우면 전체 합계)")
]


class RegionMonthlySales(BaseModel):
    year_month: str
    region_name: str
    sales_krw: int


class IndustrySales(BaseModel):
    industry_name: str
    sales_krw: int
    share_pct: float


@router.get(
    "/region/monthly",
    response_model=list[RegionMonthlySales],
    summary="읍면동별 월간 카드 매출 합계",
)
def region_monthly(
    conn: Conn,
    start: StartMonth = DEFAULT_START,
    end: EndMonth = DEFAULT_END,
    region_name: RegionName = None,
    consumer_type: ConsumerType = None,
    industry_name: Annotated[str | None, Query(description="업종 (비우면 전체 업종 합계)")] = None,
):
    check_range(start, end)
    rows = conn.execute(
        """
        SELECT year_month, region_name, SUM(sales_krw)::bigint AS sales_krw
        FROM card_region_industry_sales
        WHERE year_month BETWEEN %(start)s AND %(end)s
          AND (%(region)s::text   IS NULL OR region_name   = %(region)s)
          AND (%(consumer)s::text IS NULL OR consumer_type = %(consumer)s)
          AND (%(industry)s::text IS NULL OR industry_name = %(industry)s)
        GROUP BY year_month, region_name
        ORDER BY year_month, region_name
        """,
        {
            "start": start,
            "end": end,
            "region": region_name,
            "consumer": consumer_type,
            "industry": industry_name,
        },
    ).fetchall()
    return rows


@router.get(
    "/region/industry",
    response_model=list[IndustrySales],
    summary="한 달·한 읍면동의 업종별 매출 순위",
)
def region_industry(
    conn: Conn,
    year_month: YearMonth,
    region_name: Annotated[str, Query(description="읍면동 이름", examples=["노형동"])],
    consumer_type: ConsumerType = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
):
    rows = conn.execute(
        """
        WITH s AS (
            SELECT industry_name, SUM(sales_krw)::bigint AS sales_krw
            FROM card_region_industry_sales
            WHERE year_month = %(ym)s
              AND region_name = %(region)s
              AND (%(consumer)s::text IS NULL OR consumer_type = %(consumer)s)
            GROUP BY industry_name
        )
        SELECT industry_name,
               sales_krw,
               ROUND(100.0 * sales_krw / NULLIF(SUM(sales_krw) OVER (), 0), 2)::float AS share_pct
        FROM s
        ORDER BY sales_krw DESC
        LIMIT %(limit)s
        """,
        {"ym": year_month, "region": region_name, "consumer": consumer_type, "limit": limit},
    ).fetchall()
    return rows


# ---------------------------------------------------------------------------
# 업종별 월간 소비 (BC카드)
# ---------------------------------------------------------------------------
class IndustryMonthly(BaseModel):
    year_month: str
    consumer_type: str
    industry_name: str
    spending_krw: int


@router.get(
    "/industry/monthly",
    response_model=list[IndustryMonthly],
    summary="업종별 월간 소비 (BC카드)",
)
def industry_monthly(
    conn: Conn,
    start: StartMonth = DEFAULT_START,
    end: EndMonth = DEFAULT_END,
    consumer_type: Annotated[
        str | None, Query(description="내국인 관광객 / 도민 / 외국인 관광객 (비우면 전부)")
    ] = None,
    industry_name: Annotated[
        str | None,
        Query(description="기타서비스업 / 소매업 / 숙박업 / 예술스포츠여가업 / 음식점업"),
    ] = None,
):
    check_range(start, end)
    return conn.execute(
        """
        SELECT year_month, consumer_type, industry_name, spending_krw
        FROM bccard_industry_spending_monthly
        WHERE year_month BETWEEN %(start)s AND %(end)s
          AND (%(consumer)s::text IS NULL OR consumer_type = %(consumer)s)
          AND (%(industry)s::text IS NULL OR industry_name = %(industry)s)
        ORDER BY year_month, consumer_type, industry_name
        """,
        {"start": start, "end": end, "consumer": consumer_type, "industry": industry_name},
    ).fetchall()


# ---------------------------------------------------------------------------
# 관광 소비 (데이터랩)
# ---------------------------------------------------------------------------
VisitorType4 = Annotated[
    str | None, Query(description="내국인 / 외국인 / 외지인 / 현지인 (비우면 전부)")
]
VisitorType2 = Annotated[str | None, Query(description="내국인 / 외국인 (비우면 전부)")]


class TourMonthly(BaseModel):
    year_month: str
    visitor_type: str
    spending_krw: int


@router.get(
    "/tour/monthly",
    response_model=list[TourMonthly],
    summary="월간 관광 총소비 (데이터랩)",
)
def tour_monthly(
    conn: Conn,
    start: StartMonth = DEFAULT_START,
    end: EndMonth = DEFAULT_END,
    visitor_type: VisitorType4 = None,
):
    check_range(start, end)
    return conn.execute(
        """
        SELECT year_month, visitor_type, spending_krw
        FROM datalab_tour_spending_monthly
        WHERE year_month BETWEEN %(start)s AND %(end)s
          AND (%(visitor)s::text IS NULL OR visitor_type = %(visitor)s)
        ORDER BY year_month, visitor_type
        """,
        {"start": start, "end": end, "visitor": visitor_type},
    ).fetchall()


class TourIndustryMonthly(BaseModel):
    year_month: str
    visitor_type: str
    industry_large: str
    industry_mid: str
    spending_krw: int


@router.get(
    "/tour/industry/monthly",
    response_model=list[TourIndustryMonthly],
    summary="월간 관광 업종별 소비 (데이터랩, 대·중분류)",
    description="`industry_large='전체'`(관광총소비) 합계 행은 `industry_large=전체`로 요청할 때만 나옵니다.",
)
def tour_industry_monthly(
    conn: Conn,
    start: StartMonth = DEFAULT_START,
    end: EndMonth = DEFAULT_END,
    visitor_type: VisitorType2 = None,
    industry_large: Annotated[
        str | None,
        Query(description="쇼핑업 / 숙박업 / 식음료업 / 여가서비스업 / 여행업 / 운송업 / 의료웰니스업 / 전체"),
    ] = None,
    industry_mid: Annotated[str | None, Query(description="중분류 (예: 호텔, 골프장)")] = None,
):
    check_range(start, end)
    return conn.execute(
        """
        SELECT year_month, visitor_type, industry_large, industry_mid, spending_krw
        FROM datalab_tour_spending_industry_monthly
        WHERE year_month BETWEEN %(start)s AND %(end)s
          AND (%(visitor)s::text IS NULL OR visitor_type = %(visitor)s)
          AND (CASE WHEN %(large)s::text IS NULL THEN industry_large <> '전체'
                    ELSE industry_large = %(large)s END)
          AND (%(mid)s::text IS NULL OR industry_mid = %(mid)s)
        ORDER BY year_month, visitor_type, industry_large, industry_mid
        """,
        {
            "start": start,
            "end": end,
            "visitor": visitor_type,
            "large": industry_large,
            "mid": industry_mid,
        },
    ).fetchall()


# ---------------------------------------------------------------------------
# 야간관광 (데이터랩)
# ---------------------------------------------------------------------------
class NightMonthly(BaseModel):
    year_month: str
    visitor_type: str
    night_visitor_cnt: int | None
    night_spending_ratio: float | None


@router.get(
    "/night/monthly",
    response_model=list[NightMonthly],
    summary="월간 야간 방문자 수·야간 소비 비율",
    description="방문자 수는 내국인·외국인만 있고, 외지인·현지인은 소비 비율만 있어 방문자 수가 `null`입니다.",
)
def night_monthly(
    conn: Conn,
    start: StartMonth = DEFAULT_START,
    end: EndMonth = DEFAULT_END,
    visitor_type: VisitorType4 = None,
):
    check_range(start, end)
    return conn.execute(
        """
        SELECT COALESCE(v.year_month, r.year_month)::text AS year_month,
               COALESCE(v.visitor_type, r.visitor_type)    AS visitor_type,
               v.night_visitor_cnt,
               r.night_spending_ratio::float               AS night_spending_ratio
        FROM datalab_night_visitor_monthly v
        FULL JOIN datalab_night_spending_ratio_monthly r
          ON r.year_month = v.year_month AND r.visitor_type = v.visitor_type
        WHERE COALESCE(v.year_month, r.year_month) BETWEEN %(start)s AND %(end)s
          AND (%(visitor)s::text IS NULL
               OR COALESCE(v.visitor_type, r.visitor_type) = %(visitor)s)
        ORDER BY 1, 2
        """,
        {"start": start, "end": end, "visitor": visitor_type},
    ).fetchall()


Year = Annotated[int, Query(ge=2018, le=2026, description="집계 연도 (2026은 1~10월)", examples=[2025])]


def year_start(year: int) -> str:
    return f"{year}-01"


class NightRegion(BaseModel):
    year_month_start: str
    year_month_end: str
    rank: int
    sigungu_name: str
    region_name: str
    visitor_type: str
    ratio_pct: float


@router.get(
    "/night/region",
    response_model=list[NightRegion],
    summary="읍면동별 야간 비율 순위 (연 단위)",
    description=(
        "`metric=spending`: 야간 소비 비율(4개 구분), "
        "`metric=visitor`: 야간 방문자 비율(내국인·외국인)."
    ),
)
def night_region(
    conn: Conn,
    year: Year,
    metric: Literal["spending", "visitor"] = "spending",
    visitor_type: VisitorType4 = None,
    region_name: RegionName = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 43,
):
    table, col = {
        "spending": ("datalab_night_spending_region", "night_spending_ratio"),
        "visitor": ("datalab_night_visitor_region", "night_visitor_ratio"),
    }[metric]  # 사용자 입력이 아니라 고정 목록에서 고르므로 SQL에 넣어도 안전
    return conn.execute(
        f"""
        SELECT year_month_start, year_month_end, rank, sigungu_name, region_name,
               visitor_type, {col}::float AS ratio_pct
        FROM {table}
        WHERE year_month_start = %(ys)s
          AND (%(visitor)s::text IS NULL OR visitor_type = %(visitor)s)
          AND (%(region)s::text  IS NULL OR region_name  = %(region)s)
        ORDER BY visitor_type, rank
        LIMIT %(limit)s
        """,
        {"ys": year_start(year), "visitor": visitor_type, "region": region_name, "limit": limit},
    ).fetchall()


class NightPoi(BaseModel):
    year_month_start: str
    year_month_end: str
    rank: int
    sigungu_name: str
    poi_name: str
    road_address: str | None
    category_mid: str | None
    category_sub: str | None


@router.get(
    "/night/poi",
    response_model=list[NightPoi],
    summary="야간 인기 관광지 순위 (연 단위, 내비게이션 검색 기반)",
    description="`category_mid`를 주면 카테고리별 순위 표를, 안 주면 전체 순위 표를 씁니다.",
)
def night_poi(
    conn: Conn,
    year: Year,
    sigungu_name: Annotated[str | None, Query(description="제주시 / 서귀포시")] = None,
    category_mid: Annotated[
        str | None,
        Query(description="기타관광 / 레저스포츠 / 문화관광 / 쇼핑 / 숙박 / 역사관광 / 음식 / 자연관광 / 체험관광"),
    ] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 20,
):
    table = "datalab_night_poi_category_rank" if category_mid else "datalab_night_poi_rank"
    return conn.execute(
        f"""
        SELECT year_month_start, year_month_end, rank, sigungu_name, poi_name,
               road_address, category_mid, category_sub
        FROM {table}
        WHERE year_month_start = %(ys)s
          AND (%(sigungu)s::text  IS NULL OR sigungu_name = %(sigungu)s)
          AND (%(category)s::text IS NULL OR category_mid = %(category)s)
        ORDER BY rank, poi_name
        LIMIT %(limit)s
        """,
        {"ys": year_start(year), "sigungu": sigungu_name, "category": category_mid, "limit": limit},
    ).fetchall()


# ---------------------------------------------------------------------------
# 관광 소비 비중 (데이터랩, 연 단위)
# ---------------------------------------------------------------------------
class TourIndustryShare(BaseModel):
    year_month_start: str
    year_month_end: str
    visitor_type: str
    industry_large: str
    industry_mid: str
    large_share_pct: float
    mid_share_pct: float


@router.get(
    "/tour/industry/share",
    response_model=list[TourIndustryShare],
    summary="관광 업종별 소비 비중 (연 단위)",
    description="`large_share_pct`는 전체 중 대분류 비중, `mid_share_pct`는 대분류 안에서 중분류 비중입니다.",
)
def tour_industry_share(conn: Conn, year: Year, visitor_type: VisitorType2 = None):
    return conn.execute(
        """
        SELECT year_month_start, year_month_end, visitor_type, industry_large, industry_mid,
               large_share_pct::float AS large_share_pct, mid_share_pct::float AS mid_share_pct
        FROM datalab_tour_spending_industry_share
        WHERE year_month_start = %(ys)s
          AND (%(visitor)s::text IS NULL OR visitor_type = %(visitor)s)
        ORDER BY visitor_type, large_share_pct DESC, mid_share_pct DESC
        """,
        {"ys": year_start(year), "visitor": visitor_type},
    ).fetchall()


class TourSigunguShare(BaseModel):
    year_month_start: str
    year_month_end: str
    visitor_type: str
    sigungu_name: str
    share_pct: float


@router.get(
    "/tour/sigungu/share",
    response_model=list[TourSigunguShare],
    summary="시군구별 관광 소비 비중 (연 단위, 제주시·서귀포시)",
)
def tour_sigungu_share(conn: Conn, year: Year, visitor_type: VisitorType2 = None):
    return conn.execute(
        """
        SELECT year_month_start, year_month_end, visitor_type, sigungu_name,
               share_pct::float AS share_pct
        FROM datalab_tour_spending_sigungu_share
        WHERE year_month_start = %(ys)s
          AND (%(visitor)s::text IS NULL OR visitor_type = %(visitor)s)
        ORDER BY visitor_type, sigungu_name
        """,
        {"ys": year_start(year), "visitor": visitor_type},
    ).fetchall()
