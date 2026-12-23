"""날씨 × 일별 소비 계산 테스트 (DB 없이). 2026-12-23 김경철"""
from decimal import Decimal

from app.services import analysis_spending_service as svc


def _row(mid, hit_sum, hit_exp, other_sum=100, other_exp=100, hit_days=20, avg=50_000_000):
    dec = lambda v: None if v is None else Decimal(v)  # noqa: E731
    return {"industry_large": "전체" if mid == svc.TOTAL else "여가서비스업", "industry_mid": mid, "hit_days": hit_days, "other_days": 80,
            "avg_daily_krw": avg, "hit_sum": dec(hit_sum), "hit_expected": dec(hit_exp), "other_sum": dec(other_sum), "other_expected": dec(other_exp)}


def test_vs_expected_pct():
    assert svc.vs_expected_pct(Decimal(90), Decimal(100)) == -10.0
    assert svc.vs_expected_pct(Decimal("100.125"), Decimal(100)) == 0.13   # 반올림은 DB의 ROUND 처럼 0.125 → 0.13
    assert svc.vs_expected_pct(None, None) is None                         # 해당 날이 하루도 없음
    assert svc.vs_expected_pct(Decimal(5), Decimal(0)) is None


def test_condition_effect_order_and_reliable():
    """총소비는 따로, 업종은 많이 줄어든 순서, 계산 못 하는 업종은 맨 뒤. 날이 적거나 금액이 작으면 reliable=false."""
    total, ind = svc.condition_effect([
        _row("문화서비스", 110, 100), _row("없는날", None, None, hit_days=0), _row("골프장", 80, 100, 105, 100),
        _row(svc.TOTAL, 95, 100), _row("날적음", 90, 100, hit_days=9), _row("금액작음", 95, 100, avg=9_999_999),
    ])
    assert total["difference_pct"] == -5.0
    assert [i["industry_mid"] for i in ind] == ["골프장", "날적음", "금액작음", "문화서비스", "없는날"]
    assert ind[0]["difference_pct"] == -25.0
    assert [i["reliable"] for i in ind] == [True, False, False, True, False]


def test_rain_levels_keeps_empty_level():
    """자료가 없는 단계도 빈칸으로 남고, 30일부터 reliable."""
    cell = lambda lv, g, days, a: {"level": lv, "grp": g, "day_count": days, "actual": Decimal(a), "expected": Decimal(100)}  # noqa: E731
    out = svc.rain_levels("streak", [cell("0", "total", 30, 101), cell("1", "total", 29, 97), cell("1", "outdoor", 29, 80)])
    assert [x["level"] for x in out] == ["0", "1", "2", "3+"]
    assert (out[0]["total_pct"], out[0]["reliable"], out[0]["outdoor_pct"]) == (1.0, True, None)
    assert (out[1]["total_pct"], out[1]["outdoor_pct"], out[1]["reliable"]) == (-3.0, -20.0, False)
    assert out[2]["day_count"] == 0 and out[2]["total_pct"] is None
