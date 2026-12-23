"""평소와 다른 달·추세 계산 시험 (DB 없이, 2026-12-23 김경철)."""
from app.services import season_analysis_service as svc


def _rows(years, bump=None):
    """해마다 10%씩 늘고 7월이 1월의 2배인 가짜 자료. bump = {연월: 배수}"""
    out = []
    for i, y in enumerate(years):
        for m in range(1, 13):
            ym = f"{y}-{m:02d}"
            wiggle = 1 + 0.01 * ((i * 5 + m * 7) % 3 - 1)
            out.append({"year_month": ym, "v": 1000 * 1.1 ** i * (2 if m == 7 else 1) * wiggle * (bump or {}).get(ym, 1)})
    return out


def test_unusual_finds_only_the_bumped_month():
    got, judged = svc.unusual(_rows([2023, 2024, 2025], {"2024-05": 0.7}))
    assert [g["year_month"] for g in got] == ["2024-05"] and len(judged) == 36
    assert -33 < got[0]["diff_pct"] < -27   # 해마다 늘고 7월이 높은 것은 '평소'로 봄


def test_unusual_needs_three_same_months():
    assert svc.unusual(_rows([2024, 2025], {"2024-05": 0.5})) == ([], set())


def test_holiday_reason_follows_direction():
    assert svc.holiday_reason("2025-02", False, False) == "설(1월 29일)이 이 달이 아니라 1월에 있었음"
    assert svc.holiday_reason("2025-02", True, False) is None and svc.holiday_reason("2025-10", True, False) == "추석(10월 6일)이 이 달에 있었음"
    assert svc.holiday_reason("2025-10", True, True) is None and svc.holiday_reason("2025-07", True, False) is None


def test_reasons_same_direction_only():
    ctx = {"2024-07": {"flights": 100, "rain_days": 10}, "2025-07": {"flights": 90, "rain_days": 4}}
    got = svc.reasons("2025-07", False, False, "명", ctx, [], "", 1000)
    assert got == ["항공편이 다른 해 같은 달보다 -10.0%"]   # 비가 적었던 것은 줄어든 것과 반대 방향이라 뺌
    assert svc.reasons("2025-08", False, False, "명", ctx, [], "", 1000) == []


def test_amount_text():
    assert [svc.amount(v, "명") for v in (999, 12345)] == ["999명", "1.2만 명"]
    assert [svc.amount(v, "원") for v in (235000, 5.42e7, 8.4e8, 1.95e11)] == ["23.5만 원", "5,420만 원", "8.4억 원", "1,950억 원"]


def test_industry_trend_orders_by_money_and_skips_tiny():
    """처음 해 → 마지막 해 금액 차이 순. 금액이 아주 작은 업종은 몇 배가 돼도 뺌."""
    pts = [{"season_year": y, "start_month": f"{y}-03", "end_month": f"{y}-05", "days": 1} for y in (2023, 2024)]
    v = {"외식": (50e8, 60e8), "면세점": (40e8, 30e8), "호텔": (10e8, 8e8), "여행업": (1e6, 9e6), "새업종": (0, 5e8)}
    rows = [{"year_month": f"{y}-04", "k": k, "v": x[i]} for k, x in v.items() for i, y in enumerate((2023, 2024))]
    g = svc.industry_trend("내국인", pts, rows + [{"year_month": "2024-08", "k": "외식", "v": 9e9}])   # 다른 계절 달은 세지 않음
    assert [i.name for i in g.up] == ["외식", "새업종"] and [i.name for i in g.down] == ["면세점", "호텔"]
    assert (g.up[0].change_text, g.up[0].pct_text) == ("+10.0억 원", "+20%") and g.up[1].change_pct is None
    assert g.down[0].change_text == "-10.0억 원" and [p.covid for p in g.total] == [True, False]
    assert svc.industry_trend("내국인", pts[:1], rows) is None
