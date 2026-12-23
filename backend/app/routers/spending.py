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

층: URL·검사는 여기, 읽기는 repositories/spending_repository.py, 응답 모양은 schemas/spending.py (2026-12-23 ORM 전환). 계산이 거의 없어 서비스는 없음.
"""
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.common import (
    DEFAULT_END,
    DEFAULT_START,
    EndMonth,
    RegionName,
    StartMonth,
    YearMonth,
    check_range,
)
from app.database import get_db
from app.repositories import spending_repository as repo
from app.schemas.spending import (
    IndustryMonthly, IndustrySales, NightMonthly, NightPoi, NightRegion, RegionMonthlySales,
    TourIndustryMonthly, TourIndustryShare, TourMonthly, TourSigunguShare,
)

router = APIRouter(prefix="/api/spending", tags=["소비"])

Db = Annotated[Session, Depends(get_db)]
ConsumerType = Annotated[
    str | None, Query(description="소비자 구분 (값은 DB 기준, 비우면 전체 합계)")
]


@router.get(
    "/region/monthly",
    response_model=list[RegionMonthlySales],
    summary="읍면동별 월간 카드 매출 합계",
)
def region_monthly(
    db: Db,
    start: StartMonth = DEFAULT_START,
    end: EndMonth = DEFAULT_END,
    region_name: RegionName = None,
    consumer_type: ConsumerType = None,
    industry_name: Annotated[str | None, Query(description="업종 (비우면 전체 업종 합계)")] = None,
):
    check_range(start, end)
    return repo.card_region_monthly(db, start, end, region_name, consumer_type, industry_name)


@router.get(
    "/region/industry",
    response_model=list[IndustrySales],
    summary="한 달·한 읍면동의 업종별 매출 순위",
)
def region_industry(
    db: Db,
    year_month: YearMonth,
    region_name: Annotated[str, Query(description="읍면동 이름", examples=["노형동"])],
    consumer_type: ConsumerType = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
):
    return repo.card_region_industry(db, year_month, region_name, consumer_type, limit)


# ---------------------------------------------------------------------------
# 업종별 월간 소비 (BC카드)
# ---------------------------------------------------------------------------


@router.get(
    "/industry/monthly",
    response_model=list[IndustryMonthly],
    summary="업종별 월간 소비 (BC카드)",
)
def industry_monthly(
    db: Db,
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
    return repo.bccard_monthly(db, start, end, consumer_type, industry_name)


# ---------------------------------------------------------------------------
# 관광 소비 (데이터랩)
# ---------------------------------------------------------------------------
VisitorType4 = Annotated[
    str | None, Query(description="내국인 / 외국인 / 외지인 / 현지인 (비우면 전부)")
]
VisitorType2 = Annotated[str | None, Query(description="내국인 / 외국인 (비우면 전부)")]


@router.get(
    "/tour/monthly",
    response_model=list[TourMonthly],
    summary="월간 관광 총소비 (데이터랩)",
)
def tour_monthly(
    db: Db,
    start: StartMonth = DEFAULT_START,
    end: EndMonth = DEFAULT_END,
    visitor_type: VisitorType4 = None,
):
    check_range(start, end)
    return repo.tour_monthly(db, start, end, visitor_type)


@router.get(
    "/tour/industry/monthly",
    response_model=list[TourIndustryMonthly],
    summary="월간 관광 업종별 소비 (데이터랩, 대·중분류)",
    description="`industry_large='전체'`(관광총소비) 합계 행은 `industry_large=전체`로 요청할 때만 나옵니다.",
)
def tour_industry_monthly(
    db: Db,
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
    return repo.tour_industry_monthly(db, start, end, visitor_type, industry_large, industry_mid)


# ---------------------------------------------------------------------------
# 야간관광 (데이터랩)
# ---------------------------------------------------------------------------


@router.get(
    "/night/monthly",
    response_model=list[NightMonthly],
    summary="월간 야간 방문자 수·야간 소비 비율",
    description="방문자 수는 내국인·외국인만 있고, 외지인·현지인은 소비 비율만 있어 방문자 수가 `null`입니다.",
)
def night_monthly(
    db: Db,
    start: StartMonth = DEFAULT_START,
    end: EndMonth = DEFAULT_END,
    visitor_type: VisitorType4 = None,
):
    check_range(start, end)
    return repo.night_monthly(db, start, end, visitor_type)


Year = Annotated[int, Query(ge=2018, le=2026, description="집계 연도 (2026은 1~10월)", examples=[2025])]


def year_start(year: int) -> str:
    return f"{year}-01"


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
    db: Db,
    year: Year,
    metric: Literal["spending", "visitor"] = "spending",
    visitor_type: VisitorType4 = None,
    region_name: RegionName = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 43,
):
    return repo.night_region(db, year_start(year), metric, visitor_type, region_name, limit)


@router.get(
    "/night/poi",
    response_model=list[NightPoi],
    summary="야간 인기 관광지 순위 (연 단위, 내비게이션 검색 기반)",
    description="`category_mid`를 주면 카테고리별 순위 표를, 안 주면 전체 순위 표를 씁니다.",
)
def night_poi(
    db: Db,
    year: Year,
    sigungu_name: Annotated[str | None, Query(description="제주시 / 서귀포시")] = None,
    category_mid: Annotated[
        str | None,
        Query(description="기타관광 / 레저스포츠 / 문화관광 / 쇼핑 / 숙박 / 역사관광 / 음식 / 자연관광 / 체험관광"),
    ] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 20,
):
    return repo.night_poi(db, year_start(year), sigungu_name, category_mid, limit)


# ---------------------------------------------------------------------------
# 관광 소비 비중 (데이터랩, 연 단위)
# ---------------------------------------------------------------------------


@router.get(
    "/tour/industry/share",
    response_model=list[TourIndustryShare],
    summary="관광 업종별 소비 비중 (연 단위)",
    description="`large_share_pct`는 전체 중 대분류 비중, `mid_share_pct`는 대분류 안에서 중분류 비중입니다.",
)
def tour_industry_share(db: Db, year: Year, visitor_type: VisitorType2 = None):
    return repo.tour_industry_share(db, year_start(year), visitor_type)


@router.get(
    "/tour/sigungu/share",
    response_model=list[TourSigunguShare],
    summary="시군구별 관광 소비 비중 (연 단위, 제주시·서귀포시)",
)
def tour_sigungu_share(db: Db, year: Year, visitor_type: VisitorType2 = None):
    return repo.tour_sigungu_share(db, year_start(year), visitor_type)
