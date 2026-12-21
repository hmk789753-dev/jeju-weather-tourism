"""AI 인사이트용 조회 (2026-12-21 최글라라). SQL 문장 대신 ORM(select)으로 읽습니다. 계산은 services/insight_service.py."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import CardRegionIndustrySales as Card
from app.models import MarineRegionCoastalType as Coastal
from app.models import RegionWeatherStation as Station


def card_sales_same_month(db: Session, start: str, end: str, year_month: str) -> dict:
    """기간 안 '같은 월'(예: 8월)의 월별 카드 매출 합계 → 그달 값(this) · 평균(avg) · 연도 수(n)."""
    t = (
        select(Card.year_month, func.sum(Card.sales_krw).label("s"))
        .where(Card.year_month.between(start, end), func.substr(Card.year_month, 6, 2) == year_month[5:])
        .group_by(Card.year_month)
        .cte("t")
    )
    this = select(t.c.s).where(t.c.year_month == year_month).scalar_subquery()
    stmt = select(this.label("this"), func.avg(t.c.s).label("avg"), func.count().label("n")).select_from(t)
    return dict(db.execute(stmt).mappings().one())


def region_info(db: Session, region_name: str) -> dict | None:
    """읍면동의 시 · 읍면/동 · 연안 구분. 없는 읍면동이면 None."""
    stmt = (
        select(Station.sigungu, Station.region_type, Coastal.coastal_type)
        .outerjoin(Coastal, Coastal.region_name == Station.region_name)
        .where(Station.region_name == region_name)
    )
    row = db.execute(stmt).mappings().first()
    return dict(row) if row else None
