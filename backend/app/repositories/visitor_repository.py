"""입도객 조회 (2026-12-21 홍미경 · 12-23 최글라라: /api/visitors 전환). SQL 문장 대신 ORM(select)으로 읽습니다."""
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import VisitorIslandMonthly
from app.models.visitor import VisitorIslandDaily


def list_monthly(db: Session, start: str | None = None, end: str | None = None) -> list[VisitorIslandMonthly]:
    """월별 입도객을 오래된 달부터. start·end(YYYY-MM, 포함)를 안 주면 전체."""
    stmt = select(VisitorIslandMonthly).order_by(VisitorIslandMonthly.year_month)
    if start is not None:
        stmt = stmt.where(VisitorIslandMonthly.year_month >= start)
    if end is not None:
        stmt = stmt.where(VisitorIslandMonthly.year_month <= end)
    return list(db.scalars(stmt))


def list_daily(db: Session, start: date, end: date) -> list[VisitorIslandDaily]:
    """일별 입도객 (start ~ end, 포함)을 오래된 날부터."""
    stmt = select(VisitorIslandDaily).where(VisitorIslandDaily.visit_date.between(start, end))
    return list(db.scalars(stmt.order_by(VisitorIslandDaily.visit_date)))


def average_by_month(db: Session, start: str, end: str) -> list[dict]:
    """달(1~12월)마다: 들어간 해의 수, 일평균 입도객 평균, 외국인 비율(0~1) 평균. 반올림은 서비스에서."""
    m = VisitorIslandMonthly
    stmt = (
        select(
            m.month,
            func.count().label("years"),
            func.avg(m.daily_avg_visitors).label("avg_daily"),
            func.avg(m.foreign_ratio).label("avg_foreign_ratio"),
        )
        .where(m.year_month.between(start, end))
        .group_by(m.month)
        .order_by(m.month)
    )
    return [dict(r) for r in db.execute(stmt).mappings()]
