"""소비·야간관광 조회 (2026-12-23 김경철, routers/spending.py 에서 옮김). 조건이 None 이면 그 조건은 걸지 않음.
계산이 거의 없어 서비스는 두지 않습니다 (계절 탭의 소비 계산은 spending_season_*)."""
from sqlalchemy import Float, Numeric, and_, cast, func, select
from sqlalchemy.orm import Session

from app.models import BccardIndustrySpendingMonthly as Bccard
from app.models import CardRegionIndustrySales as Card
from app.models import DatalabTourSpendingIndustryMonthly as TourIndustry
from app.models import DatalabTourSpendingMonthly as Tour
from app.models import NightPoiCategoryRank, NightPoiRank, NightSpendingRegion, NightVisitorRegion
from app.models import NightSpendingRatioMonthly as NightRatio
from app.models import NightVisitorMonthly as NightVisitor
from app.models import TourSpendingIndustryShare as IndustryShare
from app.models import TourSpendingSigunguShare as SigunguShare


def _eq(*pairs) -> list:
    """(열, 값) 중 값이 있는 것만 '열 = 값' 조건으로."""
    return [col == value for col, value in pairs if value is not None]


def _rows(db: Session, stmt) -> list[dict]:
    return [dict(r) for r in db.execute(stmt).mappings()]


# ── 카드 매출 (같은 조합이 여러 행이라 항상 SUM) ──
def card_region_monthly(db: Session, start: str, end: str, region: str | None, consumer: str | None, industry: str | None) -> list[dict]:
    stmt = (
        select(Card.year_month, Card.region_name, func.sum(Card.sales_krw).label("sales_krw"))
        .where(Card.year_month.between(start, end),
               *_eq((Card.region_name, region), (Card.consumer_type, consumer), (Card.industry_name, industry)))
        .group_by(Card.year_month, Card.region_name)
        .order_by(Card.year_month, Card.region_name)
    )
    return _rows(db, stmt)


def card_region_industry(db: Session, year_month: str, region: str, consumer: str | None, limit: int) -> list[dict]:
    """한 달·한 읍면동의 업종별 매출과 비중(%, 전체 업종 합 대비). 매출이 큰 순서로 limit 개."""
    s = (
        select(Card.industry_name, cast(func.sum(Card.sales_krw), Numeric).label("sales_krw"))
        .where(Card.year_month == year_month, Card.region_name == region, *_eq((Card.consumer_type, consumer)))
        .group_by(Card.industry_name)
        .cte("s")
    )
    share = func.round(100 * s.c.sales_krw / func.nullif(func.sum(s.c.sales_krw).over(), 0), 2)
    return _rows(db, select(s.c.industry_name, s.c.sales_krw, cast(share, Float).label("share_pct"))
                 .order_by(s.c.sales_krw.desc(), s.c.industry_name).limit(limit))


def bccard_monthly(db: Session, start: str, end: str, consumer: str | None, industry: str | None) -> list[dict]:
    stmt = (
        select(Bccard.year_month, Bccard.consumer_type, Bccard.industry_name, Bccard.spending_krw)
        .where(Bccard.year_month.between(start, end), *_eq((Bccard.consumer_type, consumer), (Bccard.industry_name, industry)))
        .order_by(Bccard.year_month, Bccard.consumer_type, Bccard.industry_name)
    )
    return _rows(db, stmt)


# ── 관광 소비 (데이터랩) ──
def tour_monthly(db: Session, start: str, end: str, visitor: str | None) -> list[dict]:
    stmt = (
        select(Tour.year_month, Tour.visitor_type, Tour.spending_krw)
        .where(Tour.year_month.between(start, end), *_eq((Tour.visitor_type, visitor)))
        .order_by(Tour.year_month, Tour.visitor_type)
    )
    return _rows(db, stmt)


def tour_industry_monthly(db: Session, start: str, end: str, visitor: str | None, large: str | None, mid: str | None) -> list[dict]:
    """합계 행(industry_large='전체')은 large='전체' 로 요청할 때만."""
    t = TourIndustry
    stmt = (
        select(t.year_month, t.visitor_type, t.industry_large, t.industry_mid, t.spending_krw)
        .where(t.year_month.between(start, end), t.industry_large != "전체" if large is None else t.industry_large == large,
               *_eq((t.visitor_type, visitor), (t.industry_mid, mid)))
        .order_by(t.year_month, t.visitor_type, t.industry_large, t.industry_mid)
    )
    return _rows(db, stmt)


def tour_industry_share(db: Session, year_start: str, visitor: str | None) -> list[dict]:
    t = IndustryShare
    stmt = (
        select(t.year_month_start, t.year_month_end, t.visitor_type, t.industry_large, t.industry_mid,
               cast(t.large_share_pct, Float).label("large_share_pct"), cast(t.mid_share_pct, Float).label("mid_share_pct"))
        .where(t.year_month_start == year_start, *_eq((t.visitor_type, visitor)))
        .order_by(t.visitor_type, t.large_share_pct.desc(), t.mid_share_pct.desc(), t.industry_large, t.industry_mid)
    )
    return _rows(db, stmt)


def tour_sigungu_share(db: Session, year_start: str, visitor: str | None) -> list[dict]:
    t = SigunguShare
    stmt = (
        select(t.year_month_start, t.year_month_end, t.visitor_type, t.sigungu_name, cast(t.share_pct, Float).label("share_pct"))
        .where(t.year_month_start == year_start, *_eq((t.visitor_type, visitor)))
        .order_by(t.visitor_type, t.sigungu_name)
    )
    return _rows(db, stmt)


# ── 야간관광 (데이터랩) ──
def night_monthly(db: Session, start: str, end: str, visitor: str | None) -> list[dict]:
    """야간 방문자 수와 야간 소비 비율. 한쪽 표에만 있는 달·구분도 남김 (없는 값은 None)."""
    ym = func.coalesce(NightVisitor.year_month, NightRatio.year_month)
    kind = func.coalesce(NightVisitor.visitor_type, NightRatio.visitor_type)
    stmt = (
        select(ym.label("year_month"), kind.label("visitor_type"), NightVisitor.night_visitor_cnt,
               cast(NightRatio.night_spending_ratio, Float).label("night_spending_ratio"))
        .select_from(NightVisitor)
        .join(NightRatio, and_(NightRatio.year_month == NightVisitor.year_month, NightRatio.visitor_type == NightVisitor.visitor_type), full=True)
        .where(ym.between(start, end), *_eq((kind, visitor)))
        .order_by(ym, kind)
    )
    return _rows(db, stmt)


def night_region(db: Session, year_start: str, metric: str, visitor: str | None, region: str | None, limit: int) -> list[dict]:
    """metric = spending 야간 소비 비율 / visitor 야간 방문자 비율이 높은 읍면동."""
    t, ratio = ((NightSpendingRegion, NightSpendingRegion.night_spending_ratio) if metric == "spending"
                else (NightVisitorRegion, NightVisitorRegion.night_visitor_ratio))
    stmt = (
        select(t.year_month_start, t.year_month_end, t.rank, t.sigungu_name, t.region_name, t.visitor_type, cast(ratio, Float).label("ratio_pct"))
        .where(t.year_month_start == year_start, *_eq((t.visitor_type, visitor), (t.region_name, region)))
        .order_by(t.visitor_type, t.rank, t.region_name)
        .limit(limit)
    )
    return _rows(db, stmt)


def night_poi(db: Session, year_start: str, sigungu: str | None, category: str | None, limit: int) -> list[dict]:
    """category 를 주면 그 카테고리 안 순위 표, 안 주면 전체 순위 표."""
    t = NightPoiCategoryRank if category else NightPoiRank
    stmt = (
        select(t.year_month_start, t.year_month_end, t.rank, t.sigungu_name, t.poi_name, t.road_address, t.category_mid, t.category_sub)
        .where(t.year_month_start == year_start, *_eq((t.sigungu_name, sigungu), (t.category_mid, category)))
        .order_by(t.rank, t.poi_name, t.id)
        .limit(limit)
    )
    return _rows(db, stmt)
