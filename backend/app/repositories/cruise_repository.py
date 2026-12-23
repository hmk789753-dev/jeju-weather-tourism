"""크루즈 조회 (2026-12-23 김경철, routers/season.py 에서 옮김). 계산은 services/cruise_service.py."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import CruiseForeignCountryMonthly as Cruise
from app.models import CruiseShipMonthly as Ship
from app.models import DatalabTourSpendingIndustryMonthly as Spend
from app.models import DimMonth
from app.models import ForeignVisitorCountryMonthly as Country
from app.models import VisitorIslandMonthly as Island
from app.repositories.season_context_repository import CRUISE_START


def monthly(db: Session) -> list[dict]:
    """2024-01 부터 달마다 {year_month, year, month, days_in_month, fv 외국인 입도객, cr 크루즈 외국인 승객(자료 없는 달 None),
    fs 외국인 관광 소비(항공운송 뺌)}."""
    cr = select(func.sum(Cruise.passengers)).where(Cruise.year_month == Island.year_month).scalar_subquery()
    fs = (
        select(func.sum(Spend.spending_krw))
        .where(Spend.year_month == Island.year_month, Spend.visitor_type == "외국인", Spend.industry_large != "전체", Spend.industry_mid != "항공운송")
        .scalar_subquery()
    )
    stmt = (
        select(Island.year_month, DimMonth.year, DimMonth.month, DimMonth.days_in_month,
               Island.foreign_visitors.label("fv"), cr.label("cr"), fs.label("fs"))
        .join(DimMonth, DimMonth.year_month == Island.year_month)
        .where(Island.year_month >= CRUISE_START)
        .order_by(Island.year_month)
    )
    return [dict(r) for r in db.execute(stmt).mappings()]


def _by_country(db: Session, t, value, start: str, end: str) -> dict[str, int]:
    stmt = select(t.country, func.sum(value)).where(t.year_month.between(start, end)).group_by(t.country)
    return {k: int(v) for k, v in db.execute(stmt)}


def passengers_by_country(db: Session, start: str, end: str) -> dict[str, int]:
    """나라마다 크루즈 외국인 승객."""
    return _by_country(db, Cruise, Cruise.passengers, start, end)


def visitors_by_country(db: Session, start: str, end: str) -> dict[str, int]:
    """나라마다 외국인 입도객 (대륙별로 나뉜 '기타'는 하나로 합쳐짐)."""
    return _by_country(db, Country, Country.visitors, start, end)


def ship_rows(db: Session, start: str, end: str) -> list[dict]:
    """달 × 배마다 승객 {year_month, ship_name, total_passengers, foreign_passengers}. 이름은 원본 표기 그대로."""
    stmt = (
        select(Ship.year_month, Ship.ship_name, Ship.total_passengers, Ship.foreign_passengers)
        .where(Ship.year_month.between(start, end)).order_by(Ship.year_month, Ship.ship_name)
    )
    return [dict(r) for r in db.execute(stmt).mappings()]
