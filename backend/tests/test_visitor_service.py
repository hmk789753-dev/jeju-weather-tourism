"""입도객 서비스 테스트 — DB 없이 계산만 (2026-12-23 최글라라, ORM 전환)."""
from decimal import Decimal

from app.models import VisitorIslandMonthly
from app.services import visitor_service as svc


def test_rounded_same_as_db():
    # DB의 ROUND 는 5를 올림. 파이썬 round() 는 0.125 → 0.12, 2.5 → 2
    assert svc.rounded(Decimal("0.125"), 2) == 0.13
    assert svc.rounded(Decimal("2.5"), 0) == 3.0
    assert svc.rounded(Decimal("-0.125"), 2) == -0.13
    assert svc.rounded(None, 2) is None


def test_monthly_percent_and_missing_yoy():
    row = VisitorIslandMonthly(
        year_month="2016-01", season="겨울", domestic_visitors=900, foreign_visitors=100, total_visitors=1000,
        daily_avg_visitors=Decimal("32.3"), foreign_ratio=Decimal("0.1000"), yoy_change_rate=None,
    )
    assert svc.monthly([row]) == [{
        "year_month": "2016-01", "season": "겨울", "domestic_visitors": 900, "foreign_visitors": 100,
        "total_visitors": 1000, "daily_avg_visitors": 32.3, "foreign_ratio_pct": 10.0,
        "yoy_change_pct": None,   # 2016년은 전년 자료가 없어 빈칸 (0 이 아님)
    }]


def test_by_month_rounds_after_average():
    rows = [{"month": 1, "years": 2, "avg_daily": Decimal("100.25"), "avg_foreign_ratio": Decimal("0.123450")}]
    assert svc.by_month(rows) == [
        {"month": 1, "years": 2, "avg_daily_visitors": 100.3, "avg_foreign_ratio_pct": 12.35}]
    assert svc.by_month([]) == [] and svc.monthly([]) == []   # 자료 없는 기간
