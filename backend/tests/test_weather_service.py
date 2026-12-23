"""날씨 서비스 테스트 (DB 없이)."""
from decimal import Decimal

from app.services import weather_service


def test_jeju_monthly_rounds_like_db():
    """반올림은 DB의 ROUND 와 같게 (0.25 → 0.3), 달 · 관측소 수 · 빈 값은 그대로."""
    rows = [{"year_month": "2026-01", "station_count": 4, "avg_temp_c": Decimal("0.25"), "min_temp_c": Decimal("-0.25"), "rain_mm": None}]
    r = weather_service.jeju_monthly(rows)[0]
    assert (r["year_month"], r["station_count"], r["rain_mm"]) == ("2026-01", 4, None)
    assert float(r["avg_temp_c"]) == 0.3
    assert float(r["min_temp_c"]) == -0.3
