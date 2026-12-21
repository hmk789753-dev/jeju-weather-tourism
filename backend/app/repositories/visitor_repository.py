"""입도객 조회 (2026-12-21 홍미경). SQL 문장 대신 ORM(select)으로 읽습니다."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import VisitorIslandMonthly


def list_monthly(db: Session) -> list[VisitorIslandMonthly]:
    """월별 입도객 전체를 오래된 달부터."""
    stmt = select(VisitorIslandMonthly).order_by(VisitorIslandMonthly.year_month)
    return list(db.scalars(stmt))
