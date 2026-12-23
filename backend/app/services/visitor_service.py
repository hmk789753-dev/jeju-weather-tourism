"""입도객 API 계산 (2026-12-23 최글라라, ORM 전환). DB를 모르고, 읽어 온 값의 단위와 반올림만 맞춥니다."""
from collections.abc import Iterable
from decimal import ROUND_HALF_UP, Decimal

from app.models import VisitorIslandMonthly


def rounded(value: Decimal | None, digits: int) -> float | None:
    """DB의 ROUND 와 같은 반올림 (5는 올림). 파이썬 round()는 12.5 → 12 처럼 짝수로 맞춰서 값이 달라질 수 있음."""
    if value is None:
        return None
    return float(value.quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP))


def percent(ratio: Decimal | None) -> float | None:
    """비율(0.1234) → 퍼센트(12.34)"""
    return None if ratio is None else rounded(100 * ratio, 2)


def monthly(rows: Iterable[VisitorIslandMonthly]) -> list[dict]:
    return [
        {
            "year_month": r.year_month,
            "season": r.season,
            "domestic_visitors": r.domestic_visitors,
            "foreign_visitors": r.foreign_visitors,
            "total_visitors": r.total_visitors,
            "daily_avg_visitors": rounded(r.daily_avg_visitors, 1),   # 열이 소수 1자리라 값은 그대로
            "foreign_ratio_pct": percent(r.foreign_ratio),
            "yoy_change_pct": percent(r.yoy_change_rate),
        }
        for r in rows
    ]


def by_month(rows: Iterable[dict]) -> list[dict]:
    return [
        {
            "month": r["month"],
            "years": r["years"],
            "avg_daily_visitors": rounded(r["avg_daily"], 1),
            "avg_foreign_ratio_pct": percent(r["avg_foreign_ratio"]),
        }
        for r in rows
    ]
