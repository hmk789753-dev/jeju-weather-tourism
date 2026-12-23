"""뭐에 쓰젠(계절 소비) 조회 (2026-12-22 김경철). SQL 문장 대신 ORM(select)으로 읽습니다. 계산은 services/spending_season_service.py."""
from sqlalchemy import Float, and_, case, cast, distinct, func, select
from sqlalchemy.orm import Session

from app.models import BccardIndustrySpendingMonthly as Bc
from app.models import CardRegionIndustrySales as Card
from app.models import DatalabDemandIndicatorMonthly as Indicator
from app.models import DatalabForeignSpendingCountryShareMonthly as CtyShare
from app.models import DatalabIndustryGenderAgeSpendingShare as IndAge
from app.models import DatalabRegionGenderAgeSpendingShare as AgeShare
from app.models import DatalabTourSpendingIndustryMonthly as Dl
from app.models import DimMonth
from app.models import IjtoDiningPriceMonthly as Price
from app.models import IjtoForeignSpendingCountryMonthly as Fc
from app.models import VisitorIslandMonthly as Island
from app.services.season_calc import DATA_END, DATA_START, SEASONS

# 관광 소비 총액 = 업종 합계에서 항공운송을 뺀 값 (2026-12-23 결정). 원본·DB 값은 그대로 두고 총액·1인당·추세·비교에서만 뺌.
#   이유: 항공권 결제는 일부만 잡히는 것으로 보이고 해마다 크게 다름 (내국인 한 달 2018년 517~869억, 2021년 3~13억, 2024년 170~411억 원)
AIRLINE = "항공운송"
NET_TOTAL = and_(Dl.industry_large != "전체", Dl.industry_mid != AIRLINE)
# 내국인·외국인 소비 합계 (FILTER 집계, 위 NET_TOTAL 행에 씀)
_DOM = cast(func.sum(Dl.spending_krw).filter(Dl.visitor_type == "내국인"), Float)
_FO = cast(func.sum(Dl.spending_krw).filter(Dl.visitor_type == "외국인"), Float)


def _rows(db: Session, stmt) -> list[dict]:
    return [dict(r) for r in db.execute(stmt).mappings()]


def months_per_season(db: Session, table, start: str, end: str) -> dict[str, int]:
    """그 표에 기간 안 자료가 있는 달 수 (계절마다, 없으면 0). table: Dl / Bc / Fc 모델."""
    stmt = (
        select(DimMonth.season, func.count(distinct(table.year_month)).label("n"))
        .select_from(table)
        .join(DimMonth, DimMonth.year_month == table.year_month)
        .where(table.year_month.between(start, end))
        .group_by(DimMonth.season)
    )
    got = {r.season: r.n for r in db.execute(stmt)}
    return {s: got.get(s, 0) for s in SEASONS}


def indicator_rows(db: Session, names: list[str], start: str, end: str) -> list[dict]:
    """관광수요 지수 세부지표의 월별 값 {k, year_month, year, month, days_in_month, v}."""
    stmt = (
        select(Indicator.indicator_name.label("k"), Indicator.year_month, DimMonth.year, DimMonth.month, DimMonth.days_in_month,
               cast(Indicator.index_value, Float).label("v"))
        .join(DimMonth, DimMonth.year_month == Indicator.year_month)
        .where(Indicator.indicator_name.in_(names), Indicator.year_month.between(start, end))
        .order_by(Indicator.year_month)
    )
    return _rows(db, stmt)


def industry_rows(db: Session, visitor_type: str, start: str, end: str) -> list[dict]:
    """데이터랩 업종별 월 소비 {l 대분류, mid 중분류, year_month, month, days_in_month, v} — '전체' 총합 행 포함."""
    stmt = (
        select(
            Dl.industry_large.label("l"), Dl.industry_mid.label("mid"), Dl.year_month, DimMonth.month,
            DimMonth.days_in_month, cast(Dl.spending_krw, Float).label("v"),
        )
        .join(DimMonth, DimMonth.year_month == Dl.year_month)
        .where(Dl.year_month.between(start, end), Dl.visitor_type == visitor_type)
    )
    return _rows(db, stmt)


def consumer_rows(db: Session, industry_name: str | None, start: str, end: str) -> list[dict]:
    """BC카드 소비주체(k)별 월 소비 합계 {k, year_month, month, days_in_month, v}. industry_name 비우면 모든 업종 합."""
    stmt = (
        select(
            Bc.consumer_type.label("k"), Bc.year_month, DimMonth.month, DimMonth.days_in_month,
            cast(func.sum(Bc.spending_krw), Float).label("v"),
        )
        .join(DimMonth, DimMonth.year_month == Bc.year_month)
        .where(Bc.year_month.between(start, end))
        .group_by(Bc.consumer_type, Bc.year_month, DimMonth.month, DimMonth.days_in_month)
    )
    if industry_name is not None:
        stmt = stmt.where(Bc.industry_name == industry_name)
    return _rows(db, stmt)


def country_rows(db: Session, start: str, end: str) -> list[dict]:
    """외국인 카드 소비 국가(c)·업종(ind)·계절별 합계 {c, ind, season, v 금액, n 건수}. '기타' → '그 외 나라'."""
    c = case((Fc.country == "기타", "그 외 나라"), else_=Fc.country)
    stmt = (
        select(
            c.label("c"), Fc.industry.label("ind"), DimMonth.season,
            cast(func.sum(Fc.spending_krw), Float).label("v"), cast(func.sum(Fc.use_count), Float).label("n"),
        )
        .join(DimMonth, DimMonth.year_month == Fc.year_month)
        .where(Fc.year_month.between(start, end))
        .group_by(c, Fc.industry, DimMonth.season)
    )
    return _rows(db, stmt)


def country_share_rows(db: Session, start: str, end: str) -> list[dict]:
    """외국인 소비 나라별 비율 월별 {year_month, season, c 나라, p %, w 그 달 외국인 소비(원, 가중치)} (데이터랩)."""
    stmt = (
        select(CtyShare.year_month, DimMonth.season, CtyShare.country.label("c"),
               cast(CtyShare.spending_share_pct, Float).label("p"), cast(Dl.spending_krw, Float).label("w"))
        .join(DimMonth, DimMonth.year_month == CtyShare.year_month)
        .join(Dl, and_(Dl.year_month == CtyShare.year_month, Dl.visitor_type == "외국인", Dl.industry_large == "전체"))
        .where(CtyShare.year_month.between(start, end))
    )
    return _rows(db, stmt)


def country_days(db: Session, start: str, end: str) -> dict[str, int]:
    """외국인 카드 소비 자료가 있는 달만의 날수 합 (계절마다)."""
    stmt = (
        select(DimMonth.season, func.sum(DimMonth.days_in_month).label("d"))
        .where(DimMonth.year_month.between(start, end), DimMonth.year_month.in_(select(Fc.year_month).distinct()))
        .group_by(DimMonth.season)
    )
    return {r.season: r.d for r in db.execute(stmt)}


def visitor_spending_monthly(db: Session, start: str, end: str, with_price: bool = False) -> list[dict]:
    """월별 입도객(dv·fv)과 항공운송을 뺀 관광 소비(ds·fs) {year_month, year, month, days_in_month, dv, fv, ds, fs}.
    with_price=True 면 그달 외식 메뉴 평균 가격(price)과 메뉴 수(price_n)도 (소비 변화 분해용)."""
    cols = [
        Island.year_month, DimMonth.year, DimMonth.month, DimMonth.days_in_month,
        cast(Island.domestic_visitors, Float).label("dv"), cast(Island.foreign_visitors, Float).label("fv"),
        _DOM.label("ds"), _FO.label("fs"),
    ]
    if with_price:
        cols += [
            select(cast(func.avg(Price.price_krw), Float)).where(Price.year_month == Island.year_month).scalar_subquery().label("price"),
            select(func.count()).select_from(Price).where(Price.year_month == Island.year_month).scalar_subquery().label("price_n"),
        ]
    stmt = (
        select(*cols)
        .join(DimMonth, DimMonth.year_month == Island.year_month)
        .join(Dl, and_(Dl.year_month == Island.year_month, NET_TOTAL))
        .where(Island.year_month.between(start, end))
        .group_by(Island.year_month, DimMonth.year, DimMonth.month, DimMonth.days_in_month,
                  Island.domestic_visitors, Island.foreign_visitors)
        .order_by(Island.year_month)
    )
    return _rows(db, stmt)


def industry_monthly(db: Session, visitor_type: str, industry_large: str | None, industry_mid: str | None) -> list[dict]:
    """한 업종(중분류 > 대분류 > 항공운송을 뺀 전체 순)의 월 소비 {year_month, year, month, days_in_month, v}, 자료 범위 2020-01 ~ 2026-10.
    visitor_type='전체' 면 내국인+외국인 합."""
    if industry_mid:
        cond = Dl.industry_mid == industry_mid
    else:
        cond = Dl.industry_large == industry_large if industry_large and industry_large != "전체" else NET_TOTAL
    stmt = (
        select(Dl.year_month, DimMonth.year, DimMonth.month, DimMonth.days_in_month, cast(func.sum(Dl.spending_krw), Float).label("v"))
        .join(DimMonth, DimMonth.year_month == Dl.year_month)
        .where(cond, Dl.year_month.between(DATA_START, DATA_END))
        .group_by(Dl.year_month, DimMonth.year, DimMonth.month, DimMonth.days_in_month)
        .order_by(Dl.year_month)
    )
    if visitor_type != "전체":
        stmt = stmt.where(Dl.visitor_type == visitor_type)
    return _rows(db, stmt)


def total_monthly_between(db: Session, start: str, end: str) -> list[dict]:
    """기간 안 월별 내국인(dom)·외국인(fo) 관광 소비, 항공운송 제외 (AI 근거 문장용)."""
    stmt = (
        select(Dl.year_month, _DOM.label("dom"), _FO.label("fo"))
        .where(NET_TOTAL, Dl.year_month.between(start, end))
        .group_by(Dl.year_month)
        .order_by(Dl.year_month)
    )
    return _rows(db, stmt)


def industry_age_rows(db: Session, industries: list[str], start: str, end: str) -> list[dict]:
    """시군구·업종·연령대별 관광소비 구성비의 월 평균 {sigungu, industry, age_group, share, months}. 금액이 없어 달마다 같은 무게로 평균."""
    stmt = (
        select(
            IndAge.sigungu_name.label("sigungu"), IndAge.industry_mid.label("industry"), IndAge.age_group,
            cast(func.avg(IndAge.share_pct), Float).label("share"), func.count(distinct(IndAge.year_month)).label("months"),
        )
        .where(IndAge.gender == "전체", IndAge.age_group != "전체", IndAge.industry_mid.in_(industries), IndAge.year_month.between(start, end))
        .group_by(IndAge.sigungu_name, IndAge.industry_mid, IndAge.age_group)
    )
    return _rows(db, stmt)


def age_spending_rows(db: Session, start: str, end: str, sigungu: str | None = None) -> list[dict]:
    """계절·연령대별 관광소비 구성비를 제주 전체(sigungu 를 주면 그 시만)로 합칠 재료 {season, age_group, sw, w, months}.
    읍면동마다 비율(%)이라, 그 달 그 동네 내국인 관광객 카드 매출(w)로 가중 → 비중 = sw / w (도민 매출은 가중치에서 뺌)."""
    w = (
        select(Card.year_month, Card.region_name, func.sum(Card.sales_krw).label("w"))
        .where(Card.consumer_type == "내국인 관광객", Card.year_month.between(start, end))
        .group_by(Card.year_month, Card.region_name)
        .subquery()
    )
    stmt = (
        select(
            DimMonth.season, AgeShare.age_group,
            cast(func.sum(AgeShare.share_pct * w.c.w), Float).label("sw"), cast(func.sum(w.c.w), Float).label("w"),
            func.count(distinct(AgeShare.year_month)).label("months"),
        )
        .join(DimMonth, DimMonth.year_month == AgeShare.year_month)
        .join(w, and_(w.c.year_month == AgeShare.year_month, w.c.region_name == AgeShare.region_name))
        .where(AgeShare.gender == "전체", AgeShare.age_group != "전체", AgeShare.year_month.between(start, end))
        .group_by(DimMonth.season, AgeShare.age_group)
    )
    if sigungu:
        stmt = stmt.where(AgeShare.sigungu_name == sigungu)
    return _rows(db, stmt)
