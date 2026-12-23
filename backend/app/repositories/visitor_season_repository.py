"""누게 오맨(계절 방문객) 조회 (2026-12-21 김경철). SQL 문장 대신 ORM(select)으로 읽습니다. 계산은 services/visitor_season_service.py."""
from sqlalchemy import Float, Text, case, cast, distinct, func, literal, select, union_all
from sqlalchemy.orm import Session

from app.models import DatalabDemandIndexMonthly as Demand
from app.models import DimMonth
from app.models import DomesticVisitorPurposeMonthly as Purpose
from app.models import DomesticVisitorTypeMonthly as TravelType
from app.models import ForeignVisitorCountryMonthly as Country
from app.models import VisitorGenderAgeMonthly as GenderAge
from app.models import VisitorIslandMonthly as Island
from app.models import VisitorOriginSigunguMonthly as Origin
from app.data_range import DATA_END, DATA_START   # 자료 범위 (강사 피드백 4-5: 리포지토리는 위층 services 에서 가져오지 않음)

# 시도 이름이 바뀌어도(전라북도→전북특별자치도 2024, 광주+전남→전남광주통합특별시 2026-07) 흔들리지 않게 6개 권역으로 묶음
ORIGIN_REGIONS = [
    ("수도권", ["서울특별시", "경기도", "인천광역시"]),
    ("충청권", ["대전광역시", "세종특별자치시", "충청남도", "충청북도"]),
    ("호남권", ["광주광역시", "전라남도", "전라북도", "전북특별자치도", "전남광주통합특별시"]),
    ("대구·경북", ["대구광역시", "경상북도"]),
    ("부산·울산·경남", ["부산광역시", "울산광역시", "경상남도"]),
]


def _segment_source(dim: str):
    """집단(dim)마다 (year_month, k = 집단 이름, v = 입도객) 세 열짜리 조회문과, 달 수를 셀 연월 열."""
    if dim == "country":
        k = case((Country.country == "기타", "기타(" + Country.region_group + ")"), else_=Country.country)
        return select(Country.year_month, k.label("k"), Country.visitors.label("v")), Country.year_month
    if dim == "purpose":
        return select(Purpose.year_month, Purpose.purpose.label("k"), Purpose.visitors.label("v")), Purpose.year_month
    if dim == "travel_type":
        return select(TravelType.year_month, TravelType.travel_type.label("k"), TravelType.visitors.label("v")), TravelType.year_month
    if dim == "age":
        k = case((GenderAge.age_group >= 70, "70대 이상"), else_=cast(GenderAge.age_group, Text) + "대")
        return select(GenderAge.year_month, k.label("k"), GenderAge.visitors.label("v")), GenderAge.year_month
    if dim == "gender":
        k = case((GenderAge.gender == "M", "남성"), (GenderAge.gender == "W", "여성"), else_=GenderAge.gender)
        return select(GenderAge.year_month, k.label("k"), GenderAge.visitors.label("v")), GenderAge.year_month
    if dim == "visitor_type":
        both = union_all(
            select(Island.year_month, literal("내국인", Text).label("k"), Island.domestic_visitors.label("v")),
            select(Island.year_month, literal("외국인", Text).label("k"), Island.foreign_visitors.label("v")),
        )
        return select(both.subquery()), Island.year_month
    if dim == "origin":
        k = case(
            *[(Origin.origin_sido.in_(sidos), name) for name, sidos in ORIGIN_REGIONS],
            (Origin.origin_sido.like("강원%"), "강원"),
            else_="기타",
        )
        return select(Origin.year_month, k.label("k"), Origin.visitors.label("v")), Origin.year_month
    raise ValueError(dim)


def segment_rows(db: Session, dim: str, start: str, end: str) -> list[dict]:
    """기간 안 달마다 집단별 입도객 합계 → {k, v, month, days_in_month} (계절 지수 계산용)."""
    src = _segment_source(dim)[0].subquery()
    stmt = (
        select(src.c.k, cast(func.sum(src.c.v), Float).label("v"), DimMonth.month, DimMonth.days_in_month)
        .join(DimMonth, DimMonth.year_month == src.c.year_month)
        .where(src.c.year_month.between(start, end))
        .group_by(src.c.k, src.c.year_month, DimMonth.month, DimMonth.days_in_month)
    )
    return [dict(r) for r in db.execute(stmt).mappings()]


def months_per_season(db: Session, dim: str, start: str, end: str) -> dict[str, int]:
    """그 집단 표에 기간 안 자료가 있는 달 수 (계절마다)."""
    ym = _segment_source(dim)[1]
    stmt = (
        select(DimMonth.season, func.count(distinct(ym)).label("n"))
        .select_from(ym.table)
        .join(DimMonth, DimMonth.year_month == ym)
        .where(ym.between(start, end))
        .group_by(DimMonth.season)
    )
    return {r.season: r.n for r in db.execute(stmt)}


def island_monthly(db: Session) -> list[dict]:
    """월별 내국인(d)·외국인(f) 입도객 (자료 범위 2020-01 ~ 2026-10) + 연·월·날수 (계절연도별 추이용)."""
    stmt = (
        select(
            Island.year_month, DimMonth.year, DimMonth.month, DimMonth.days_in_month,
            cast(Island.domestic_visitors, Float).label("d"), cast(Island.foreign_visitors, Float).label("f"),
        )
        .join(DimMonth, DimMonth.year_month == Island.year_month)
        .where(Island.year_month.between(DATA_START, DATA_END))
        .order_by(Island.year_month)
    )
    return [dict(r) for r in db.execute(stmt).mappings()]


def demand_index_rows(db: Session, categories: list[str], start: str, end: str) -> list[dict]:
    """월별 관광수요 지수 대분류의 제주 값(jeju)과 전국평균(national) {k, year_month, year, month, days_in_month}."""
    stmt = (
        select(
            Demand.category_large.label("k"), Demand.year_month, DimMonth.year, DimMonth.month, DimMonth.days_in_month,
            cast(Demand.index_value, Float).label("jeju"), cast(Demand.national_avg, Float).label("national"),
        )
        .join(DimMonth, DimMonth.year_month == Demand.year_month)
        .where(Demand.category_large.in_(categories), Demand.year_month.between(start, end), Demand.national_avg.is_not(None))
        .order_by(Demand.year_month)
    )
    return [dict(r) for r in db.execute(stmt).mappings()]


def island_monthly_between(db: Session, start: str, end: str) -> list[dict]:
    """기간 안 월별 내국인(dom)·외국인(fo) 입도객 (AI 근거 문장용)."""
    stmt = (
        select(Island.year_month, Island.domestic_visitors.label("dom"), Island.foreign_visitors.label("fo"))
        .where(Island.year_month.between(start, end))
        .order_by(Island.year_month)
    )
    return [dict(r) for r in db.execute(stmt).mappings()]
