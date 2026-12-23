"""계절 분석 API — '누가 오나'·'무엇에 쓰나' 탭용 (담당: 김경철).

계절 구분 (팀 기준, dim_month.season): 봄 3~5월 / 여름 6~8월 / 가을 9~11월 / 겨울 12~2월.
  - 겨울은 12월과 그다음 해 1·2월을 한 덩어리로 묶습니다.
  - 겨울에 붙이는 연도(season_year)는 기상청 방식: 12월이 속한 해 (2024.12~2025.02 = 2024 겨울).
    팀에서 다르게 정하면 season_year() 한 곳만 고치면 됩니다.
  - 응답에 실제 기간(start_month~end_month)을 함께 주므로 화면에서 헷갈리지 않게 표시할 수 있습니다.

계절 지수: 계절 1일 평균 ÷ 기간 전체 1일 평균 × 100 (100 = 평소, 130 = 그 계절에 30% 몰림).
  계절마다 날수가 89~92일로 달라서 합계가 아니라 1일 평균으로 비교합니다.
쏠림 지수(spread): 가장 강한 계절 지수 − 가장 약한 계절 지수.

층 구조 (김경철 ORM 전환 — 1단계 2026-12-21 방문객 API, 2단계 2026-12-22 소비 API, 본보기 routers/forecast.py)
  라우터(여기)  : URL · 입력 검사 · 404/503만          → routers/season.py
  서비스        : 계절 지수 · 추이 계산                → services/visitor_season_service.py, services/spending_season_service.py,
                                                          services/season_calc.py(공통)
  리포지토리    : DB 읽기 (ORM select)                 → repositories/visitor_season_repository.py, repositories/spending_season_repository.py
  모델          : 테이블 = 클래스                       → models/visitor_segment.py, models/spending.py, models/month.py, models/visitor.py
  스키마        : 응답 모양(Pydantic)                   → schemas/season.py
- 크루즈 API는 아직 psycopg(conn) — 3단계에서 옮깁니다.
"""
import re
from typing import Annotated, Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.common import YEAR_MONTH_PATTERN
from app.data_range import check_month_range
from app.database import get_db
from app.db import get_conn
from app.models import BccardIndustrySpendingMonthly as Bccard
from app.models import DatalabTourSpendingIndustryMonthly as Datalab
from app.models import IjtoForeignSpendingCountryMonthly as ForeignCard
from app.repositories import spending_season_repository as spend_repo
from app.repositories import visitor_season_repository as visitor_repo
from app.schemas.season import (
    AgeSpendResponse, ConsumerResponse, CountryShareResponse, CountrySpendResponse, DecomposeResponse, FlowResponse, IndustryAgeResponse, IndustrySeasonResponse, NationalResponse, PerVisitorResponse, SeasonAnalysisResponse,
    SeasonPoint, SegmentsResponse, SpendingSeasonPoint, VisitorSeasonPoint,
)
from app.services import season_analysis_service as analysis_svc
from app.services import spending_season_service as spend_svc
from app.services import visitor_season_service as visitor_svc
from app.services.season_calc import COVID, DATA_END, DATA_START, SEASONS, group_by_season_year, r1

router = APIRouter(tags=["계절 (누가 오나 · 무엇에 쓰나)"])

Conn = Annotated[psycopg.Connection, Depends(get_conn)]
Db = Annotated[Session, Depends(get_db)]

# 기본 분석 기간: 코로나 이후 최근 3년 (2023 봄 ~ 2025 겨울)
DEFAULT_START = "2023-03"
DEFAULT_END = "2026-02"

SeasonStart = Annotated[
    str,
    Query(pattern=YEAR_MONTH_PATTERN, description="시작 연월 (2020-01 ~ 2026-10, 아무 달이나)", examples=[DEFAULT_START]),
]
SeasonEnd = Annotated[
    str,
    Query(pattern=YEAR_MONTH_PATTERN, description="끝 연월 (2020-01 ~ 2026-10, 아무 달이나)", examples=[DEFAULT_END]),
]
AnyStart = Annotated[str | None, Query(pattern=YEAR_MONTH_PATTERN, description="이 연월이 걸친 계절부터 (비우면 데이터 처음부터)")]
AnyEnd = Annotated[str | None, Query(pattern=YEAR_MONTH_PATTERN, description="이 연월이 걸친 계절까지 (비우면 데이터 끝까지)")]


# ---------------------------------------------------------------------------
# 공통 (계산은 services/season_calc.py)
# ---------------------------------------------------------------------------
def check_season_period(start: str, end: str) -> None:
    """2026-12-21 (최글라라, 팀 규칙): 고른 달 그대로 — 아무 달이나 받되 자료 기간(2020-01 ~ 2026-10) 안만.
    기간에 걸친 계절은 그 안의 달로만 계산 (예: 2024-07 ~ 2024-09 → 여름은 7·8월, 가을은 9월)."""
    check_month_range(start, end)


# ---------------------------------------------------------------------------
# 누가 오나: 집단별 계절 지수 · 계절연도별 추이 (ORM)
# ---------------------------------------------------------------------------
@router.get(
    "/api/visitors/season/segments",
    response_model=SegmentsResponse,
    summary="집단별 계절 지수 (국가·목적·형태·연령·성별·내외국인·출발 권역)",
    description=(
        "집단마다 계절 1일 평균 입도객을 기간 평균(=100)과 비교합니다. "
        "`share_pct`는 그 계절 안에서 집단이 차지하는 몫(%)입니다 (예: 겨울 외국인 중 일본 몫). "
        "items는 쏠림 지수(spread) 큰 순. 기간은 2020-01 ~ 2026-10 안에서 아무 달이나 (고른 달만 계산)."
    ),
)
def visitor_segments(
    db: Db,
    dim: Annotated[
        Literal["country", "purpose", "travel_type", "age", "gender", "visitor_type", "origin"],
        Query(description="country 국가 / purpose 목적 / travel_type 여행 형태 / age 연령 / gender 성별 / visitor_type 내·외국인 / origin 내국인 출발 권역"),
    ] = "country",
    start: SeasonStart = DEFAULT_START,
    end: SeasonEnd = DEFAULT_END,
):
    check_season_period(start, end)
    rows = visitor_repo.segment_rows(db, dim, start, end)
    if not rows:
        raise HTTPException(404, f"{start}~{end} 기간에 {visitor_svc.SEGMENT_DESC[dim]} 데이터가 없습니다.")
    months = visitor_repo.months_per_season(db, dim, start, end)
    return visitor_svc.segments(dim, start, end, rows, months)


@router.get(
    "/api/visitors/season/trend",
    response_model=list[VisitorSeasonPoint],
    summary="계절연도별 1일 평균 입도객·외국인 비율",
    description=(
        "계절연도(겨울 = 12월이 속한 해) × 계절마다 내국인·외국인 1일 평균과 외국인 비율. "
        "`is_complete=false`는 석 달이 다 차지 않은 계절(데이터 처음·끝) — 그래프에선 빈 점, 비교에선 빼세요. "
        "`share_pct`(전체)·`domestic_share_pct`·`foreign_share_pct`: 그 계절연도 입도객 중 이 계절 몫(%), 네 계절이 다 찬 해만."
    ),
)
def visitor_season_trend(db: Db, start: AnyStart = None, end: AnyEnd = None):
    rows = visitor_repo.island_monthly(db)
    return visitor_svc.trend(rows, start, end)


@router.get(
    "/api/visitors/season/national",
    response_model=NationalResponse,
    summary="전국과 비교한 제주 (관광수요 지수: 이동거리·다양성·자원수요)",
    description=(
        "계절마다 제주 지수와 전국평균, 그 차이(`diff` = 제주 − 전국평균). `trend`는 계절연도별 값입니다. "
        "한국관광 데이터랩이 여러 자료를 합쳐 만든 지수라 사람 수·금액·km가 아닙니다. "
        "'관광 수요 강도'는 숙박 자료가 2023-07~2024-03에 끊겨 넣지 않습니다."
    ),
)
def visitor_season_national(db: Db, start: SeasonStart = DEFAULT_START, end: SeasonEnd = DEFAULT_END):
    check_season_period(start, end)
    rows = visitor_repo.demand_index_rows(db, visitor_svc.DEMAND_CATEGORIES, start, end)
    if not rows:
        raise HTTPException(404, f"{start}~{end} 기간에 관광수요 지수 데이터가 없습니다.")
    return visitor_svc.national(start, end, rows)

# ---------------------------------------------------------------------------
# 무엇에 쓰나: 업종별 계절 지수 (ORM, 2026-12-22 2단계)
# ---------------------------------------------------------------------------
VisitorType = Annotated[Literal["내국인", "외국인"], Query(description="내국인 / 외국인")]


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
    db: Db,
    visitor_type: VisitorType = "내국인",
    by: Annotated[Literal["large", "mid"], Query(description="large 대분류 7개 / mid 중분류 22개")] = "large",
    industry_large: Annotated[str | None, Query(description="by=mid 일 때 이 대분류만 (예: 여가서비스업)")] = None,
    start: SeasonStart = DEFAULT_START,
    end: SeasonEnd = DEFAULT_END,
):
    check_season_period(start, end)
    rows = spend_repo.industry_rows(db, visitor_type, start, end)
    if not rows:
        raise HTTPException(404, f"{start}~{end} 기간에 데이터가 없습니다.")
    if industry_large and industry_large not in {r["l"] for r in rows}:
        raise HTTPException(404, f"대분류 '{industry_large}' 이(가) 없습니다.")
    months = spend_repo.months_per_season(db, Datalab, start, end)
    return spend_svc.industry_season(visitor_type, by, industry_large, start, end, rows, months)


@router.get(
    "/api/spending/season/consumer",
    response_model=ConsumerResponse,
    summary="관광객 vs 도민 소비 계절 지수 (BC카드)",
    description=(
        "BC카드 소비를 내국인 관광객·외국인 관광객·도민으로 나눠 계절 지수를 비교합니다. "
        "도민 곡선은 거의 평평 → '계절을 만드는 건 관광객'을 보여 주는 용도."
    ),
)
def spending_season_consumer(
    db: Db,
    industry_name: Annotated[
        str | None, Query(description="음식점업 / 소매업 / 숙박업 / 예술스포츠여가업 / 기타서비스업 (비우면 합계)")
    ] = None,
    start: SeasonStart = DEFAULT_START,
    end: SeasonEnd = DEFAULT_END,
):
    check_season_period(start, end)
    rows = spend_repo.consumer_rows(db, industry_name, start, end)
    if not rows:
        raise HTTPException(404, f"{start}~{end} 기간에 데이터가 없습니다 (업종: {industry_name or '전체'}).")
    months = spend_repo.months_per_season(db, Bccard, start, end)
    return spend_svc.consumer(industry_name, start, end, rows, months)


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
def spending_season_country(db: Db, start: SeasonStart = DEFAULT_START, end: SeasonEnd = DEFAULT_END):
    check_season_period(start, end)
    rows = spend_repo.country_rows(db, start, end)
    if not rows:
        raise HTTPException(404, f"{start}~{end} 기간에 외국인 카드 소비 데이터가 없습니다 (2020년부터).")
    months = spend_repo.months_per_season(db, ForeignCard, start, end)
    days = spend_repo.country_days(db, start, end)
    return spend_svc.country(start, end, rows, months, days)


@router.get(
    "/api/spending/season/country-share",
    response_model=CountryShareResponse,
    summary="외국인 관광 소비: 나라별 비중 (계절별, 30여 개 나라)",
    description=(
        "한국관광 데이터랩의 외국인 관광 소비 나라별 비율(%)을 고른 기간의 계절마다 돌려줍니다. '어디에 쓰나' 업종 비중과 같은 출처입니다. "
        "월별 비율을 그 달 외국인 소비 금액으로 가중 평균합니다. 업종으로는 나눌 수 없습니다."
    ),
)
def spending_season_country_share(db: Db, start: SeasonStart = DEFAULT_START, end: SeasonEnd = DEFAULT_END):
    check_season_period(start, end)
    rows = spend_repo.country_share_rows(db, start, end)
    if not rows:
        raise HTTPException(404, f"{start}~{end} 기간에 외국인 소비 나라별 비율이 없습니다.")
    return spend_svc.country_share(start, end, rows)


@router.get(
    "/api/spending/season/age",
    response_model=AgeSpendResponse,
    summary="연령별 관광 소비 비중 (계절별, 데이터랩 읍면동 구성비)",
    description=(
        "계절마다 관광 소비 중 연령대(20대 이하·30대·40대·50대·60대 이상) 몫(%)과 자료 있는 계절 평균보다 몇 %p 많고 적은지. "
        "읍면동마다 받은 비율을 그 달 내국인 관광객 카드 매출로 가중해 제주 전체(또는 `sigungu` 로 고른 시)로 합칩니다. "
        "내국인 카드 결제 기준(외국인은 연령 정보 없음)이고 현지인(도민) 관광소비가 약 5% 섞여 있습니다. 금액이 아닌 비율입니다."
    ),
)
def spending_season_age(
    db: Db,
    start: SeasonStart = DEFAULT_START,
    end: SeasonEnd = DEFAULT_END,
    sigungu: Annotated[Literal["제주시", "서귀포시"] | None, Query(description="시를 고르면 그 시의 읍면동만 (비우면 제주 전체)")] = None,
):
    check_season_period(start, end)
    rows = spend_repo.age_spending_rows(db, start, end, sigungu)
    if not rows:
        raise HTTPException(404, f"{start}~{end} 기간에 연령별 관광 소비 데이터가 없습니다.")
    return spend_svc.age_spending(start, end, rows)


@router.get(
    "/api/spending/season/industry-age",
    response_model=IndustryAgeResponse,
    summary="업종마다 누가 쓰나 (제주시·서귀포시 업종별 연령대 몫)",
    description=(
        "업종 8개마다 그 업종 관광소비 중 연령대(20대 이하·30대·40대·50대·60대 이상) 몫(%)과, 그 시의 관광소비 전체에서 같은 연령대 몫보다 몇 %p 많고 적은지. "
        "고른 기간 월별 비율의 평균입니다(계절로 나누지 않음). 내국인·외국인 구분이 없고, 금액이 아닌 비율이라 한 연령대가 어느 업종에 돈을 가장 많이 쓰는지는 알 수 없습니다."
    ),
)
def spending_season_industry_age(db: Db, start: SeasonStart = DEFAULT_START, end: SeasonEnd = DEFAULT_END):
    check_season_period(start, end)
    rows = spend_repo.industry_age_rows(db, [*spend_svc.AGE_INDUSTRIES, spend_svc.TOTAL], start, end)
    if not rows:
        raise HTTPException(404, f"{start}~{end} 기간에 업종별 연령 구성비 데이터가 없습니다.")
    return spend_svc.industry_age(start, end, rows)


@router.get(
    "/api/spending/season/flow",
    response_model=FlowResponse,
    summary="늘고 있나 줄고 있나 (연령대별 소비·외지인 소비 비중, 관광수요 지수)",
    description=(
        "고른 기간 동안 계절마다 20~70대 소비와 '전체 소비 중 외지인(관광객) 소비 비중'이 늘고 있는지 줄고 있는지 한 마디(`flow`)와 해마다 값(`trend`). "
        "한국관광 데이터랩 관광수요 지수 세부지표라 금액·%가 아니며, 제주 전체 값만 있습니다(시별 없음). 물가가 오른 몫이 들어 있습니다."
    ),
)
def spending_season_flow(db: Db, start: SeasonStart = DEFAULT_START, end: SeasonEnd = DEFAULT_END):
    check_season_period(start, end)
    rows = spend_repo.indicator_rows(db, [k for k, _ in spend_svc.FLOW_INDICATORS.values()], start, end)
    if not rows:
        raise HTTPException(404, f"{start}~{end} 기간에 관광수요 지수 세부지표 데이터가 없습니다.")
    return spend_svc.flows(start, end, rows)


@router.get(
    "/api/spending/season/per-visitor",
    response_model=PerVisitorResponse,
    summary="1인당 관광 소비 (계절별, 내국인·외국인)",
    description=(
        "관광 소비(데이터랩 카드, 항공운송 제외) ÷ 입도객. `seasons`는 기간 합산 4계절, `trend`는 계절연도별. "
        "현금·해외 카드 일부는 빠진 카드 소비 기준이라 실제 1인당 지출보다 작습니다 (계절 간 비교용)."
    ),
)
def spending_per_visitor(db: Db, start: SeasonStart = DEFAULT_START, end: SeasonEnd = DEFAULT_END):
    check_season_period(start, end)
    rows = spend_repo.visitor_spending_monthly(db, start, end)
    if not rows:
        raise HTTPException(404, f"{start}~{end} 기간에 데이터가 없습니다.")
    return spend_svc.per_visitor(start, end, rows)


@router.get(
    "/api/spending/season/trend",
    response_model=list[SpendingSeasonPoint],
    summary="계절연도별 관광 소비와 계절 비중 (업종 선택)",
    description=(
        "계절연도 × 계절마다 소비 합계·1일 평균·그해 안의 계절 비중(%). "
        "`share_pct`는 네 계절이 모두 완전한 계절연도에만 채웁니다. `yoy_pct`는 전년 같은 계절 대비 1일 평균 증감 (명목 금액). "
        "업종을 비우면 항공운송(항공권 결제)을 뺀 관광 소비입니다 — 해마다 잡히는 금액이 크게 달라 추세를 흐림. "
        "자료 범위 2020-01 ~ 2026-10, 모든 값은 고른 기간 안 달로만 계산."
    ),
)
def spending_season_trend(
    db: Db,
    visitor_type: Annotated[Literal["내국인", "외국인", "전체"], Query(description="내국인 / 외국인 / 전체(합)")] = "전체",
    industry_large: Annotated[str | None, Query(description="대분류 (비우면 항공운송을 뺀 전체)")] = None,
    industry_mid: Annotated[str | None, Query(description="중분류 (예: 골프장). 주면 대분류보다 우선")] = None,
    start: AnyStart = None,
    end: AnyEnd = None,
):
    rows = spend_repo.industry_monthly(db, visitor_type, industry_large, industry_mid)
    if not rows:
        raise HTTPException(404, f"업종 '{industry_mid or industry_large}' 데이터가 없습니다.")
    return spend_svc.trend(rows, start, end)


# ---------------------------------------------------------------------------
# 데이터를 엮은 분석: 소비 변화 분해, 크루즈
# ---------------------------------------------------------------------------
@router.get(
    "/api/spending/season/decompose",
    response_model=DecomposeResponse,
    summary="관광 소비 변화 분해: 사람 수 × 1인당 소비 × 물가 (계절별)",
    description=(
        "기준 계절연도와 비교 계절연도의 같은 계절끼리, 관광 소비(데이터랩 카드, 항공운송 제외) 변화를 "
        "입도객 수 변화와 1인당 소비 변화로 나눕니다 ((1+소비) = (1+사람) × (1+1인당)). "
        "물가는 제주 외식 메뉴 8개 평균 가격(제주관광공사)으로, 실질 1인당 = 1인당 ÷ 물가. "
        "외식 물가는 전체 물가의 근사치입니다."
    ),
)
def spending_decompose(
    db: Db,
    base_year: Annotated[int, Query(ge=2020, le=2026, description="기준 계절연도 (기간 안 처음 해, 자료 2020~)")] = 2023,
    target_year: Annotated[int, Query(ge=2020, le=2026, description="비교 계절연도 (기본 2025 = 2025.03~2026.02)")] = 2025,
):
    if base_year >= target_year:
        raise HTTPException(422, "base_year 는 target_year 보다 앞서야 합니다.")
    rows = spend_repo.visitor_spending_monthly(db, DATA_START, DATA_END, with_price=True)
    out = spend_svc.decompose(base_year, target_year, rows)
    if not out.items:
        raise HTTPException(404, f"{base_year}·{target_year} 계절연도에 네 계절이 다 찬 데이터가 없습니다.")
    return out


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
                    WHERE s.year_month = v.year_month AND s.industry_large <> '전체' AND s.industry_mid <> '항공운송' AND s.visitor_type = '외국인')::float AS fs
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
    "축제·방학·연휴, 2020~2023년 코로나, 항공편 공급, 환율 같은 다른 요인도 가능성으로 함께 언급해. "
    "계절 지수 100 = 그 집단의 1년 평균. "
    "'물가 반영'은 제주 외식 메뉴 8개 가격으로 나눈 근사치다. "
    "출발 권역은 통신 기반 방문 건수라 사람 수가 아니므로 비중으로만 말해. "
    "외국인 카드 소비의 국가는 국적이 아니라 카드 발급 국가이고 간편결제가 빠져 있으니 1인당 소비로 바꿔 말하지 마. "
    "데이터랩 외국인 소비는 2026.3부터 집계 기준 변화가 의심돼 비교에서 뺐다. "
    "아래 숫자에 없는 내용은 지어내지 마."
)
# 누게 오맨 화면과 같은 기준으로만 말하게 (화면과 AI 설명의 숫자가 어긋나지 않게)
FOREIGN_JUMP = "2026-03"  # 데이터랩 외국인 소비가 이 달부터 약 1.6~1.9배로 계단식 상승 (집계 기준 변화 의심)
WHAT_BASIS = (
    " 관광 소비 총액·1인당·증감은 항공운송(항공권 결제)을 뺀 값이고, 업종 비중에만 항공운송이 들어 있어. 화면과 같은 기준으로만 말해: 증감은 고른 기간의 처음 계절 → 마지막 계절(근거에 적힌 비교 기준) 대비, 업종은 소비 비중 %와 평소(그 업종의 네 계절 평균) 대비 %. "
    "평소 대비 %는 계절끼리의 차이이니 해가 지나며 늘거나 줄었다고 말하지 마. "
    "관광지·맛집 찾는 정도는 지수 점수이니 %·금액·사람 수로 바꿔 말하지 말고 전국평균과의 차이(점)로만 말해. "
    "연령대별 소비 흐름과 관광객 소비가 차지하는 정도도 지수이니 %·금액으로 바꾸지 말고 늘고 있는지 줄고 있는지, 어느 계절이 높은지로만 말해. "
    "근거에 없는 연도와의 비교는 만들지 마. 근거에 '코로나 기간 포함'이 있으면 증감이 코로나 영향으로 크게 튄 것일 수 있다고 꼭 밝혀."
)
WHO_BASIS = (
    " 화면과 같은 기준으로만 말해: 증감·국적 변화는 고른 기간의 처음 계절 → 마지막 계절(근거에 적힌 비교 기준) 대비, 집단은 비중 %. "
    "근거에 없는 연도와의 비교는 만들지 마. 근거에 '코로나 기간 포함'이 있으면 증감이 코로나 영향으로 크게 튄 것일 수 있다고 꼭 밝혀."
)
SEG_DIMS = {"purpose": "방문 목적", "travel_type": "여행 형태", "age": "연령"}


def _plain(x):
    from fastapi.encoders import jsonable_encoder

    return jsonable_encoder(x)


# 계절 AI 인사이트 전용 답 형식 — AI 서버가 약 900자에서 답을 잘라 보내서(2026-12-21 확인) 짧게 받음.
# 그래도 잘리면 공통 ai_client.parse_ai_result 가 끝난 문장·항목만 살림(truncated=true, #13).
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
        ("④", "kpi", "숫자 카드", None, None),
        ("평소와 다른 달", "monthly", "달마다 방문객 · 막대", None, None),
        ("추세(", "monthly", "달마다 방문객 · 막대", None, None),
        ("전국과 비교", "nat", "전국과 비교한 제주", None, None),
        ("외국인 국적 비중", "map", "어디서 제주로 오나 · 지도", None, ("country", "name")),
        ("출발 권역 비중", "map", "어디서 제주로 오나 · 지도", None, ("origin", "name")),
        ("하루 평균 입도객", "kpi", "숫자 카드", None, None),
        ("방문 목적별", "dim", "누가 오나 · 원그래프", {"dim": "purpose"}, ("segments.purpose", "name")),
        ("여행 형태별", "dim", "누가 오나 · 원그래프", {"dim": "travel_type"}, ("segments.travel_type", "name")),
        ("연령별", "dim", "누가 오나 · 원그래프", {"dim": "age"}, ("segments.age", "name")),
        ("", "monthly", "달마다 방문객 · 막대", None, None),
    ],
    "what": [
        ("④", "kpi", "숫자 카드", None, None),
        ("평소와 다른 달", "monthly", "달마다 관광 소비 · 막대", {"trView": "month"}, None),
        ("내국인 업종별 추세(", "ind", "어디에 쓰나 · 원그래프", {"vt": "dom"}, None),
        ("외국인 업종별 추세(", "ind", "어디에 쓰나 · 원그래프", {"vt": "fo"}, None),
        ("추세(", "wf", "늘고 있나 줄고 있나 · 막대", {"trView": "year"}, None),
        ("업종마다 많이 쓰는 연령대", "who", "연령대 지도 · 칸을 누르면 나오는 창", None, None),
        ("하루 평균 관광 소비", "kpi", "숫자 카드", None, None),
        ("내국인 업종 계절 차이", "ind", "어디에 쓰나 · 원그래프", {"vt": "dom"}, ("standouts.내국인", "industry")),
        ("외국인 업종 계절 차이", "ind", "어디에 쓰나 · 원그래프", {"vt": "fo"}, ("standouts.외국인", "industry")),
        ("내국인 업종 중분류", "ind", "어디에 쓰나 · 원그래프", {"vt": "dom"}, None),
        ("외국인 업종 중분류", "ind", "어디에 쓰나 · 원그래프", {"vt": "fo"}, None),
        ("내국인 업종별", "ind", "어디에 쓰나 · 원그래프", {"vt": "dom"}, ("industries.내국인", "industry")),
        ("외국인 업종별", "ind", "어디에 쓰나 · 원그래프", {"vt": "fo"}, ("industries.외국인", "industry")),
        ("관광지·맛집 찾는 정도", "sum", "한눈에 · 요약", None, None),
        ("연령대별 소비 흐름", "who", "연령대 지도 · 칸을 누르면 나오는 창", None, None),
        ("관광객 소비가 차지하는 정도", "sum", "한눈에 · 요약", None, None),
        ("국가별 비중의 계절 차이", "ind", "어디에 쓰나 · 나라별 국기 카드", {"vt": "fo"}, None),
        ("국가별 비중", "ind", "어디에 쓰나 · 나라별 국기 카드", {"vt": "fo"}, ("country", "country")),
        ("나라마다 더 쓰는 업종", "ind", "어디에 쓰나 · 국기를 누르면 나오는 창", {"vt": "fo"}, None),
        ("③", "wf", "늘고 있나 줄고 있나 · 막대", None, None),
        ("", "monthly", "달마다 관광 소비 · 막대", {"trView": "month"}, None),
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
        unit = "chg" if bars and bars[0].startswith("standouts") else "share"   # 평소 대비 % 는 +/− 막대
        if chart == "wf" and "추세(" not in f:   # 소비 변화 분해: 입도객·1인당·결제액·물가 뺀 증감률 (+/− 막대)
            vt = "외국인" if "외국인" in f[:8] else "내국인"
            opt = {"trView": "year"}
            d = next((i for i in data.get("decompose") or [] if i["visitor_type"] == vt), None)
            if d:
                rows = [{"name": k, "v": d[x]} for k, x in (("입도객", "visitors_change_pct"), ("1인당", "per_capita_change_pct"),
                                                          ("결제액", "spending_change_pct"), ("물가 뺀", "real_spending_change_pct")) if d[x] is not None]
                unit = "chg"
        out.append({"n": n, "text": f, "chart": chart, "label": label, "opt": opt, "bars": rows, "unit": unit})
    return out


def _whole_sentences(s: str) -> str:
    """잘린 답이 '하루 평균 방문객은 3.' 처럼 소수점에서 끝났으면 그 앞의 끝난 문장까지만."""
    if not re.search(r"\d\.$", s.strip()):
        return s
    m = re.match(r"(.*[^\d\s][.!?])\s", s, re.DOTALL)
    return m.group(1) if m else s


def _basis(text: str) -> list[int]:
    """AI 답의 "basis": [1, 3] → [1, 3] (답이 잘려도 앞쪽에 있어 대개 남음)."""
    m = re.search(r'"basis"\s*:\s*\[([\d,\s]*)', text or "")
    return [int(x) for x in re.findall(r"\d+", m.group(1))][:6] if m else []


def _plab(start: str, end: str) -> str:
    """AI 근거 문장에 쓰는 기간 이름: 기본이면 '최근 3년', 아니면 '2020.03~2022.02'."""
    return "최근 3년" if (start, end) == (DEFAULT_START, DEFAULT_END) else f"{start.replace('-', '.')}~{end.replace('-', '.')}"


def _pair(trend: list[dict], s: str, start: str, end: str) -> tuple[dict | None, dict | None, str]:
    """화면과 같은 비교 짝: 고른 기간 안 이 계절 중 처음 → 끝. 기간 안에 하나뿐이면 비교 없음
    (2026-12-21: 기간 밖 전년과 비교하지 않음). trend = 고른 기간으로 자른 계절."""
    inside = [p for p in trend if p["season"] == s and p["end_month"] >= start and p["start_month"] <= end]
    if not inside:
        return None, None, ""
    lp = inside[-1]
    return (lp, inside[0], "span") if len(inside) >= 2 else (lp, None, "")


def _cmp_lab(base: dict | None, mode: str, s: str, lp: dict | None = None) -> str:
    """비교 기준 이름: '2021 가을' / '전년(2021) 가을, 기간 밖' (+ 비교하는 두 계절 중 코로나 기간에 든 해 표시)."""
    if not base:
        return ""
    y = base["season_year"]
    cy = [p["season_year"] for p in (base, lp) if p and p["start_month"] <= COVID[1] and p["end_month"] >= COVID[0]]
    cov = f", 코로나 기간 포함({'·'.join(map(str, cy))}) — 증감이 크게 튈 수 있음" if cy else ""
    return (f"{y} {s}" if mode == "span" else f"전년({y}) {s}, 기간 밖") + cov


def _cagr(a: float, b: float, n: int) -> str:
    """두 해 이상 떨어지면 연평균 증감률도 붙임."""
    return f", 연평균 {100 * ((b / a) ** (1 / n) - 1):+.1f}%" if n > 1 and a and b and a > 0 and b > 0 else ""


def _month_facts(db: Session, start: str = DEFAULT_START, end: str = DEFAULT_END) -> list[str]:
    """화면 선그래프(고른 기간의 월별 내국인·외국인 방문 수)를 말로 옮긴 사실 문장. 기본 = 최근 3년."""
    rows = visitor_repo.island_monthly_between(db, start, end)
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


def _who_facts(db: Session, s: str, start: str = DEFAULT_START, end: str = DEFAULT_END) -> tuple[list[str], dict]:
    """누게 오맨 화면과 같은 기준의 숫자: 기간 처음 → 끝 대비 · 월별 추이 · 집단 비중 % · 국적 비중(기간 평균, 괄호 = 처음 → 끝) · 출발 권역 비중."""
    # 화면과 같게 고른 기간(start~end, 기본 최근 3년) 안에서 가장 최근 완료 계절
    trend = [p for p in _plain(visitor_season_trend(db, start, end)) if p["is_complete"]]
    lp, prev, mode = _pair(trend, s, start, end)   # 화면과 같은 비교 짝: 기간 처음 → 끝 (하나뿐이면 비교 없음)
    cl = _cmp_lab(prev, mode, s, lp)
    facts = [f"선택 계절: {s} (계절연도, 겨울 = 12월 + 다음 해 1·2월)"]
    data: dict = {"latest": lp, "segments": {}, "compare": _cmp_meta(lp, prev, cl)}
    # ① 어디서 오나: 외국인 국적 — 화면 지도와 같게 고른 기간 전체의 이 계절 비중 + 괄호 = 기간 처음 → 끝 계절 변화 (2026-12-22)
    seg = lambda a, b: {i["name"]: i for i in _plain(visitor_segments(db, "country", a, b))["items"] if i["share_pct"][s] is not None}
    try:
        cp = seg(start, end)
    except HTTPException:
        cp = {}
    c0 = seg(prev["start_month"], prev["end_month"]) if prev and lp else {}
    c1 = seg(lp["start_month"], lp["end_month"]) if prev and lp else {}
    real = sorted((i for n, i in cp.items() if not n.startswith("기타")), key=lambda i: -i["share_pct"][s])   # 실제 나라만 (기타는 '그 외 나라')
    cf = []
    for i in real[:5]:
        a, b = c0.get(i["name"]), c1.get(i["name"])
        chg = f"({prev['season_year']} {a['share_pct'][s]}% → {lp['season_year']} {b['share_pct'][s]}%, {b['share_pct'][s] - a['share_pct'][s]:+.1f}%p)" if a and b else ""
        cf.append(f"{i['name']} {i['share_pct'][s]}%{chg}")
    head = f"① {s} 외국인 국적 비중({_plab(start, end)} {s} 평균, 큰 순" + (f", 괄호 = {prev['season_year']} {s} → {lp['season_year']} {s} 변화" if c0 and c1 else "") + "): "
    facts.append(head + (", ".join(cf) or "해당 기간의 데이터는 없습니다"))
    rest = sum(i["share_pct"][s] for n, i in cp.items() if n.startswith("기타")) + sum(i["share_pct"][s] for i in real[7:])
    data["country"] = [{"name": i["name"], "share": i["share_pct"][s]} for i in real[:7]] + ([{"name": "그 외 나라", "share": round(rest, 1)}] if cp else [])
    # ① 내국인 출발 권역: 통신 기반 방문 건수라 비중만
    org = sorted(_plain(visitor_segments(db, "origin", start, end))["items"], key=lambda i: -(i["share_pct"][s] or 0))
    facts.append(
        f"① {s} 내국인 관광객 출발 권역 비중({_plab(start, end)}): "
        + (", ".join(f"{i['name']} {i['share_pct'][s]}%" for i in org if i["share_pct"][s] is not None) or "해당 기간의 데이터는 없습니다")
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
    facts += ["② " + f for f in _month_facts(db, start, end)]
    # ③ 누가 오나: 분류별 이 계절 비중 % + 4계절 평균보다 특히 높은·낮은 항목
    for dim, label in SEG_DIMS.items():
        rec = [i for i in _plain(visitor_segments(db, dim, start, end))["items"] if i["share_pct"].get(s) is not None]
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
    # ③ 전국과 비교 (화면 '전국과 비교한 제주' 타일과 같은 값, 2026-12-23)
    try:
        nat = [i for i in _plain(visitor_season_national(db, start, end))["items"] if i["name"] != "관광자원수요" and i["diff"][s] is not None]
    except HTTPException:
        nat = []
    if nat:
        facts.append(f"③ 전국과 비교({_plab(start, end)} {s} 평균, 여러 자료를 합친 지수라 사람 수·km 가 아님): "
                     + ", ".join(f"{i['name']} 제주 {i['jeju'][s]:.1f}·전국평균 {i['national'][s]:.1f}(차이 {i['diff'][s] + 0.0:+.1f}점)" for i in nat))
    return facts, data


def _spend_month_facts(db: Session, start: str = DEFAULT_START, end: str = DEFAULT_END) -> list[str]:
    """화면 선그래프(고른 기간의 월별 내국인·외국인 관광 소비)를 말로 옮긴 사실 문장. 기본 = 최근 3년."""
    rows = spend_repo.total_monthly_between(db, start, end)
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


def _what_facts(db: Session, s: str, start: str = DEFAULT_START, end: str = DEFAULT_END) -> tuple[list[str], dict]:
    """뭐에 쓰젠 화면과 같은 기준의 숫자: 전년 같은 계절 대비 · 월별 추이 · 업종 비중 % · 나라별 외국인 소비 · 소비 변화 분해."""
    # 화면과 같게 고른 기간(start~end, 기본 최근 3년) 안에서 가장 최근 완료 계절
    tr = [p for p in _plain(spending_season_trend(db, "전체", None, None, start, end)) if p["is_complete"]]
    lp, prev, mode = _pair(tr, s, start, end)   # 화면과 같은 비교 짝: 기간 처음 → 끝 (하나뿐이면 비교 없음)
    cl = _cmp_lab(prev, mode, s, lp)
    facts = [f"선택 계절: {s} (계절연도, 겨울 = 12월 + 다음 해 1·2월), 금액은 카드 결제 명목값, 총액은 항공운송(항공권) 제외"]
    data: dict = {"latest": lp, "industries": {}, "standouts": {}, "compare": _cmp_meta(lp, prev, cl)}
    # ① 얼마나 쓰나: 비교 기준 계절(기간 처음) 대비 + 월별 추이
    if lp:
        n = lp["season_year"] - prev["season_year"] if prev else 0
        facts.append(
            f"① 기간 마지막 {s}({lp['start_month']}~{lp['end_month']}) 하루 평균 관광 소비 {lp['daily_avg_krw'] / 1e8:.1f}억 원"
            + (f", {cl} 대비 {100 * (lp['daily_avg_krw'] / prev['daily_avg_krw'] - 1):+.1f}%{_cagr(prev['daily_avg_krw'], lp['daily_avg_krw'], n)}" if prev and prev["daily_avg_krw"] else "")
        )
    facts += ["① " + f for f in _spend_month_facts(db, start, end)]
    # ② 어디에 쓰나: 업종별 비중 % (기간 합계, 내국인·외국인)
    for vt in ["내국인", "외국인"]:
        items = _plain(spending_season(db, vt, "large", None, start, end))["items"]
        tot = sum(i["daily_avg_krw"].get(s) or 0 for i in items) or 1
        rows = sorted(((i["industry_large"], 100 * (i["daily_avg_krw"].get(s) or 0) / tot) for i in items), key=lambda x: -x[1])
        facts.append(f"② {vt} 업종별 {s} 소비 비중({_plab(start, end)}, 큰 순): " + ", ".join(f"{n} {v:.1f}%" for n, v in rows) + " (운송업에 항공운송 포함)")
        data["industries"][vt] = [{"industry": n, "share": round(v, 1)} for n, v in rows]
        # 중분류 상위 5개 (면세점·골프장·렌터카 등) — 업종 전체 소비 중 비중
        season_mid = spending_season(db, vt, "mid", None, start, end)
        mids = _plain(season_mid)["items"]
        mt = sum(i["daily_avg_krw"].get(s) or 0 for i in mids) or 1
        mr = sorted(mids, key=lambda i: -(i["daily_avg_krw"].get(s) or 0))[:5]
        facts.append(f"② {vt} 업종 중분류 {s} 상위 5개(관광 소비 중 비중): " + ", ".join(f"{i['industry_mid']} {100 * (i['daily_avg_krw'][s] or 0) / mt:.1f}%" for i in mr))
        # 이 계절에 평소보다 많이·적게 쓰는 업종 (2026-12-22). 외국인은 집계 기준이 바뀐 달이 들어가면 계절 차이로 볼 수 없어 뺌
        if vt == "외국인" and end >= FOREIGN_JUMP:
            continue
        more, less = spend_svc.season_standouts(season_mid.items, s)
        if more or less:
            say = lambda xs: ", ".join(f"{n} {v:+.1f}%" for n, v in xs) or "없음"  # noqa: E731
            facts.append(f"② {vt} 업종 계절 차이({_plab(start, end)} {s}, 평소 = 그 업종의 네 계절 하루 평균): 평소보다 많이 쓰는 업종 {say(more)} / 적게 쓰는 업종 {say(less)}")
            data["standouts"][vt] = [{"industry": n, "share": v} for n, v in more + less]
    # ② 관광지·맛집을 얼마나 찾나: 관광자원수요 지수의 전국 비교 — 화면 '한눈에' 줄과 같은 값 (2026-12-23)
    try:
        demand = next((i for i in _plain(visitor_season_national(db, start, end))["items"] if i["name"] == "관광자원수요"), None)
    except HTTPException:
        demand = None
    if demand and demand["diff"][s] is not None:
        by = {t["season_year"]: t["diff"] + 0.0 for t in demand["trend"] if t["season"] == s and t["is_complete"]}
        ends = [p["season_year"] for p in (prev, lp) if p and p["season_year"] in by]
        facts.append(
            f"② 관광지·맛집 찾는 정도({_plab(start, end)} {s} 평균, 내비 검색·SNS·업종 소비를 합친 지수): 제주 {demand['jeju'][s]:.1f}, "
            f"전국평균 {demand['national'][s]:.1f}, 차이 {demand['diff'][s]:+.1f}점"
            + (f" (전국과의 차이 {ends[0]} {s} {by[ends[0]]:+.1f}점 → {ends[1]} {s} {by[ends[1]]:+.1f}점)" if len(ends) == 2 else "")
        )
        data["demand"] = {"jeju": demand["jeju"][s], "national": demand["national"][s], "diff": demand["diff"][s]}
    # ② 연령대별 소비·관광객 소비 비중이 늘고 있나 줄고 있나 — 화면(연령대 지도 창 · '한눈에')과 같은 말 (2026-12-23)
    try:
        fl = {i["name"]: i for i in _plain(spending_season_flow(db, start, end))["items"]}
    except HTTPException:
        fl = {}
    share = fl.pop(spend_svc.TOURIST_SHARE, None)
    span = lambda w: f"{w['base_year']}→{w['target_year']} {s}"  # noqa: E731
    ages = {n.removesuffix(" 소비"): i["flow"][s] for n, i in fl.items() if i["flow"][s]}
    if ages:
        facts.append(f"② 연령대별 소비 흐름({span(next(iter(ages.values())))}, 제주 전체, 물가 상승 포함 지수): " + ", ".join(f"{a} {w['text']}" for a, w in ages.items()))
        data["age_flow"] = {a: w["text"] for a, w in ages.items()}
    # ② 업종마다 어느 연령대가 많이 쓰나 (화면 연령대 지도 창과 같은 값, 제주시·서귀포시)
    try:
        regions = _plain(spending_season_industry_age(db, start, end))["regions"]
    except HTTPException:
        regions = []
    for g in regions:
        top = [(i["industry_mid"], *max(i["share_pct"].items(), key=lambda x: x[1])) for i in g["items"]]
        facts.append(f"② {g['sigungu_name']} 업종마다 많이 쓰는 연령대({_plab(start, end)} 전체, 계절 구분 없음, 그 업종 소비 중 몫): "
                     + ", ".join(f"{n} {a} {v:.1f}%" for n, a, v in top))
    if share and share["avg"][s] is not None:
        w = share["flow"][s]
        facts.append(
            f"② 관광객 소비가 차지하는 정도({_plab(start, end)} {s} 평균, 제주 전체 소비 중 외지인 소비 비중 지수): "
            + " / ".join(f"{k} {v:.1f}" for k, v in share["avg"].items() if v is not None) + (f", {span(w)} {w['text']}" if w else "")
        )
        data["tourist_share"] = share["avg"]
    # ② 외국인 소비 나라별 비중 (데이터랩) — 화면 국기 카드와 같은 계절·기간
    try:
        cs = spending_season_country_share(db, start, end)
    except HTTPException:
        cs = None
    top = [(i.country, v) for i in (cs.items if cs else []) if i.country != "그 외 나라" and (v := getattr(i.share_pct, s))]
    top = sorted(top, key=lambda x: -x[1])[:6]
    if top:
        facts.append(f"② 외국인 소비 국가별 비중({_plab(start, end)} {s}): " + ", ".join(f"{c} {v}%" for c, v in top))
        data["country"] = [{"country": c, "share": v} for c, v in top]
    gaps = spend_svc.country_season_gaps(cs, s) if cs else []
    if gaps:
        n = "네 계절" if gaps[0]["seasons"] == 4 else f"{gaps[0]['seasons']}개 계절"
        facts.append(f"② 외국인 소비 국가별 비중의 계절 차이({_plab(start, end)} {s}, 금액이 아닌 비중, {n} 평균과 3%p 이상 다른 나라): "
                     + ", ".join(f"{x['country']} {x['share']}%({n} 평균 {x['avg']}%보다 {x['diff']:+.1f}%p)" for x in gaps))
    # ② 나라마다 외국인 평균보다 비중이 큰 업종 (제주관광공사 카드 자료 안에서만 비교, 화면 나라 창과 같은 값)
    try:
        so = spend_svc.country_standouts(spending_season_country(db, start, end), s)
    except HTTPException:
        so = []
    if so:
        facts.append(f"② 나라마다 더 쓰는 업종({_plab(start, end)} {s}, 카드 발급 국가 기준, 그 업종 비중이 외국인 평균의 몇 배인지): "
                     + ", ".join(f"{x['country']} {x['industry']} {x['times']}배" for x in so))
    # ③ 실제로 늘었나: 비교 기준 계절(기간 처음) → 마지막 계절 소비 변화 = 사람 수 × 1인당 ÷ 물가
    ds = []
    if lp and prev:
        try:
            ds = [i for i in _plain(spending_decompose(db, prev["season_year"], lp["season_year"]))["items"] if i["season"] == s]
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


# ---------------------------------------------------------------------------
# 데이터 분석: 추세 · 평소와 다른 달 · 두 해 비교 (AI 없이 계산, 2026-12-23)
# ---------------------------------------------------------------------------
Tab = Annotated[Literal["who", "what"], Query(description="who 누가 오나 / what 무엇에 쓰나")]
SeasonKo = Annotated[Literal["봄", "여름", "가을", "겨울"], Query(description="계절")]
CmpYear = Annotated[int | None, Query(ge=2020, le=2026, description="두 해 비교의 계절연도 (비우면 고른 기간의 처음 / 마지막 해)")]


def _analysis(db: Session, tab: str, season: str, start: str, end: str, base: int | None, target: int | None) -> SeasonAnalysisResponse:
    check_season_period(start, end)
    if base and target and base >= target:
        raise HTTPException(422, "base 는 target 보다 앞선 해여야 합니다.")
    out = analysis_svc.analyze(db, tab, season, start, end, base, target)
    if out is None:
        raise HTTPException(404, "해당 기간의 데이터는 없습니다.")
    if (base or target) and out.compare is None:
        raise HTTPException(404, "고른 두 해에 석 달이 다 찬 이 계절 자료가 없습니다.")
    return out


@router.get(
    "/api/insights/season/analysis",
    response_model=SeasonAnalysisResponse,
    summary="계절 데이터 분석 (추세 · 평소와 다른 달 · 두 해 비교, AI 없음)",
    description=(
        "AI를 부르지 않고 계산만 합니다. `trend` 해마다 하루 평균과 흐름 한 마디, `industries` 처음 해보다 하루 소비가 많이 늘고 줄어든 업종(what 만), `unusual` 그 해 수준과 계절 높낮이로 예상한 값과 10% 넘게 다른 달과 "
        "그 달에 함께 나타난 것(명절·항공편·크루즈·비 온 날·국적·업종 — 원인이 아님), `compare` 같은 계절 두 해 비교, `headlines` 자동 요약 문장. "
        "같은 달이 기간 안에 3번 이상 있어야 '평소와 다른 달'을 판단합니다."
    ),
)
def season_analysis(
    db: Db, tab: Tab = "who", season: SeasonKo = "겨울", start: SeasonStart = DEFAULT_START, end: SeasonEnd = DEFAULT_END,
    base: CmpYear = None, target: CmpYear = None,
):
    return _analysis(db, tab, season, start, end, base, target)


_NOUN = {"who": "방문객", "what": "관광 소비"}
_MODE_TASK = {
    "trend": "{s} {n}이(가) 고른 기간 동안 늘고 있는지 줄고 있는지 추세를 해설해. 중간에 방향이 바뀌었는지, 내국인과 외국인이 어떻게 다른지 짚고, 추세에 맞춰 지자체·관광공사가 할 일 2개를 제안해.",
    "industry": "{s} 관광 소비가 달라진 것이 어떤 업종 때문인지 해설해. 금액이 가장 많이 늘어난 업종과 줄어든 업종을 내국인·외국인으로 나누어 말하고, 왜 그 업종이 달라졌는지는 근거에 없으니 지어내지 마. "
                "전체가 늘었는지 줄었는지는 화면에 따로 있으니 짧게만 말해. 줄어든 업종을 되살리거나 늘어난 업종을 키우도록 지자체·관광공사가 할 일 2개를 제안해.",
    "anomaly": "{s} {n}에서 평소와 다른 달을 설명해. 어느 달이 예상보다 얼마나 많거나 적었는지 말하고, 이유는 '함께 나타난 것'에 적힌 것만 가능성으로 말해('~와 함께 나타났습니다', '~의 영향일 수 있습니다'). "
               "적힌 것이 없으면 이유를 알 수 없다고 말해. 다음에 같은 일이 생길 때 지자체·관광공사가 할 일 2개를 제안해.",
    "compare": "{s} {n}을(를) 근거의 두 해끼리 비교해. 가장 크게 달라진 것과 거의 그대로인 것을 나누어 말하고, 지자체·관광공사가 할 일 2개를 제안해.",
}


def _mode_facts(mode: str, facts: list[str], a: SeasonAnalysisResponse, n: str) -> list[str]:
    """분석 종류마다 필요한 근거만 (짧을수록 AI가 핵심을 놓치지 않음). n = 그 탭에서 '얼마나'를 뜻하는 번호(①/②)."""
    if mode == "trend" and a.industries:   # 뭐에 쓰젠: 전체 추세는 첫 타일에 있어 업종별로 (2026-12-23)
        return [facts[0], *[f"{n} {x}" for x in analysis_svc.industry_facts(a) + analysis_svc.trend_facts(a)]]
    if mode == "trend":
        keep = [f for f in facts[1:] if f.startswith(n) and ("월별" in f or "월 최고" in f or "집계 기준" in f or "하루 평균" in f)]
        return [facts[0], *[f"{n} {x}" for x in analysis_svc.trend_facts(a)], *keep]
    if mode == "anomaly":
        return [facts[0], *[f"{n} {x}" for x in analysis_svc.unusual_facts(a)], *[f"{n} {x}" for x in analysis_svc.trend_facts(a)]]
    return [facts[0], *[f"④ {x}" for x in analysis_svc.compare_facts(a)]]


def _question_months(q: str) -> list[str]:
    """질문에 나온 달: '2025년 2월', '2025-02', '2025.2' → ['2025-02'] (최대 2개)."""
    got = [f"{y}-{int(m):02d}" for y, m in re.findall(r"(20\d\d)\s*[년.\-/]\s*(\d{1,2})(?!\d)", q) if 1 <= int(m) <= 12]
    return list(dict.fromkeys(got))[:2]


@router.get(
    "/api/insights/season",
    summary="계절 AI 인사이트 ('누가 오나' / '무엇에 쓰나' 탭)",
    description=(
        "선택한 계절의 집계값(누가 오나: 기간 처음→끝 대비·월별 추이·집단 비중·국적·출발 권역 / 무엇에 쓰나: 계절 지수·소비 분해)을 숫자 요약으로 만들어 교육용 AI 서버에 해설을 요청합니다. "
        "원본 행은 보내지 않습니다. question 을 주면 그 질문에 답하게 합니다(다른 계절·질문에 나온 달의 숫자도 함께 보냄). "
        "mode: summary 요약 / trend 추세 해설(what 은 업종별 추세) / anomaly 평소와 다른 달 설명 / compare 두 해 비교(base·target). preview=true 면 AI 없이 근거 숫자와 프롬프트만 돌려줍니다."
    ),
)
def season_insight(
    db: Db,
    tab: Annotated[Literal["who", "what"], Query(description="who 누가 오나 / what 무엇에 쓰나")] = "who",
    season: Annotated[Literal["봄", "여름", "가을", "겨울"], Query(description="계절")] = "겨울",
    question: Annotated[str | None, Query(max_length=200, description="담당자 질문 (선택, 200자 이내)")] = None,
    preview: Annotated[bool, Query(description="true 면 AI를 부르지 않고 근거 숫자와 프롬프트만")] = False,
    start: SeasonStart = DEFAULT_START,
    end: SeasonEnd = DEFAULT_END,
    mode: Annotated[Literal["summary", "trend", "anomaly", "compare"], Query(description="분석 종류 (question 이 있으면 무시)")] = "summary",
    base: CmpYear = None,
    target: CmpYear = None,
):
    from app import ai_client
    from app.routers.insights import answer

    check_season_period(start, end)
    facts, data = _who_facts(db, season, start, end) if tab == "who" else _what_facts(db, season, start, end)
    if not data.get("latest"):
        raise HTTPException(404, "해당 기간의 데이터는 없습니다.")
    q = (question or "").strip()
    mode = "summary" if q else mode
    analysis = _analysis(db, tab, season, start, end, base, target)
    n = "②" if tab == "who" else "①"   # 그 탭에서 '얼마나 오나 / 얼마나 쓰나'
    if mode == "compare" and not analysis.compare:
        raise HTTPException(404, f"고른 기간에 {season}이 하나뿐이라 두 해를 비교할 수 없습니다.")
    if mode != "summary":
        facts = _mode_facts(mode, facts, analysis, n)
    else:   # 추세 · 평소와 다른 달을 '얼마나' 번호의 마지막 줄 뒤에 (①②③ 화면 순서 유지)
        at = max((i for i, f in enumerate(facts) if f.startswith(n)), default=0) if tab == "who" else next((i for i, f in enumerate(facts) if f.startswith("②")), len(facts)) - 1
        facts[at + 1:at + 1] = [f"{n} {x}" for x in analysis_svc.trend_facts(analysis) + analysis_svc.unusual_facts(analysis)[:4 if q else 2]]
    if q:   # 담당자 질문: 다른 계절·두 해 비교·질문에 나온 달까지 답할 수 있게
        facts += [f"④ {x}" for x in [analysis_svc.season_table_fact(db, start, end), *analysis_svc.compare_facts(analysis),
                                     *[analysis_svc.month_fact(db, start, end, ym) for ym in _question_months(q)]]]
    data["analysis"] = _plain(analysis)
    task = (
        q + " (근거 데이터로 답할 수 없는 질문이면 지어내지 말고 '이 자료로는 알 수 없습니다'라고 말한 뒤, 근거로 말할 수 있는 가까운 내용을 알려 줘.)" if q
        else _MODE_TASK["industry" if mode == "trend" and analysis.industries else mode].format(s=season, n=_NOUN[tab]) if mode != "summary" else ""
    ) or (
        f"{season}에 제주를 찾는 사람을 화면 순서대로 ① 어디서 오나(외국인 국적·내국인 출발 권역) ② 얼마나 오나(기간 처음 계절 → 마지막 계절 대비·월별 추이) "
        f"③ 누가 오나(방문 목적·여행 형태·연령 비중) 짚고, 지자체·관광공사가 할 일 1~2개를 제안해."
        if tab == "who"
        else f"{season} 관광 소비를 화면 순서대로 ① 얼마나 쓰나(기간 처음 → 마지막 계절 대비·월별 추이) ② 어디에 쓰나(업종 비중, 이 계절에 평소보다 많이·적게 쓰는 업종) "
        f"③ 실제로 늘었나(사람 수·1인당·물가로 나눈 기간 처음 → 마지막 변화) 짚고, 지자체·관광공사가 할 일 1~2개를 제안해."
        + (" 핵심(summary)에는 관광지·맛집 찾는 정도가 전국평균보다 높은지 낮은지, 그 차이가 어떻게 바뀌었는지를 꼭 한 문장 넣어." if data.get("demand") else "")
    )
    if mode == "summary" and not q:
        task += " 추세(늘고 있는지 줄고 있는지)를 핵심에 꼭 넣고, 평소와 다른 달이 있으면 가장 큰 것 하나를 함께 나타난 것과 같이 짧게 짚어."
    caution = INSIGHT_CAUTION + " '평소와 다른 달'의 '함께 나타난 것'은 가능성으로만 말해." + (WHO_BASIS if tab == "who" else WHAT_BASIS)
    # 근거 문장에 [번호]를 붙여 보냄 → AI가 어느 근거를 썼는지 basis 로 돌려받아 화면에 함께 보여 줌
    lines = [f"- {facts[0]}"] + [f"- [{n}] {f}" for n, f in enumerate(facts[1:], 1)]
    prompt = "\n".join([INSIGHT_ROLE, "", f"[할 일] {task}", "", "[근거 데이터: 집계값]", *lines, "", caution, "", SEASON_OUTPUT_RULE])
    params = {"tab": tab, "season": season, "question": q or None, "start": start, "end": end, "mode": mode}
    if preview:
        out = answer(f"season-{tab}", params, data, prompt, True)
    else:   # 공통 answer() 와 같은 모양 · 원문에서 basis 를 따로 읽으려고 직접 부름
        db.close()   # 숫자는 다 모았으니 AI를 기다리는 동안 DB 연결을 잡고 있지 않게 먼저 돌려줌 (2026-12-22 강사 피드백 4-3)
        text = ai_client.generate(prompt)
        out = {"topic": f"season-{tab}", "params": params, "data": data, "prompt": prompt,
               "result": ai_client.parse_ai_result(text), "is_mock": text.startswith("[MOCK]")}
        if out["result"]["truncated"]:
            out["result"]["summary"] = _whole_sentences(out["result"]["summary"])
        ev_n = len(facts) - 1
        out["result"]["basis"] = [n for n in _basis(text) if 1 <= n <= ev_n]
        out["result"]["unverified"] = ai_client.unverified(out["result"], facts)
    out["facts"] = facts
    out["evidence"] = _evidence(tab, facts, data)
    out["period"] = {"start": start, "end": end, "label": _plab(start, end), "compare": data.get("compare")}
    return out
