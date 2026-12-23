"""크루즈 계산 테스트 (DB 없이). 2026-12-23 김경철"""
from app.services import cruise_service as svc


def _ship(ym, name, p, f=0):
    return {"year_month": ym, "ship_name": name, "total_passengers": p, "foreign_passengers": f}


def test_ships_merge_names():
    """띄어쓰기·대소문자가 다르거나 이름이 바뀐 배는 하나로. 이름은 가장 최근 달, 같은 달이면 대문자로만 쓴 것이 아닌 쪽."""
    out = svc.ships([
        _ship("2025-01", "ASUKA2", 10, 9), _ship("2025-01", "Asuka 2", 20, 18), _ship("2024-05", "ASUKA2", 5, 5),
        _ship("2024-03", "MEDITERRANEA", 100, 90), _ship("2025-03", "Adora Mediterranea", 200, 190),
    ])
    assert out == [
        {"ship_name": "Adora Mediterranea", "p": 300, "f": 280, "months": 2},
        {"ship_name": "Asuka 2", "p": 35, "f": 32, "months": 2},
    ]


def test_countries_share_and_other():
    """두 자료에 다 있는 나라만, 많은 순서로. '기타'는 '그 외 나라', 입도객이 0이면 비중 없음."""
    out = svc.countries({"일본": 10, "기타": 50, "없는나라": 99, "태국": 0}, {"일본": 40, "기타": 200, "태국": 0})
    assert [(c.country, c.cruise_share_pct) for c in out] == [("그 외 나라", 25.0), ("일본", 25.0), ("태국", None)]


def test_months_without_cruise_data():
    """크루즈 자료가 없는 달은 월별 목록에서 빠지고, 계절 합계에서는 0으로 셈."""
    row = lambda ym, m, cr: {"year_month": ym, "year": 2026, "month": m, "days_in_month": 30, "fv": 100, "cr": cr, "fs": 1000}  # noqa: E731
    rows = [row("2026-09", 9, 40), row("2026-10", 10, None)]
    assert [m.year_month for m in svc.known_months(rows)] == ["2026-09"]
    p, = svc.season_points(rows)
    assert (p.foreign_visitors, p.cruise_passengers, p.cruise_share_pct, p.foreign_per_capita_krw, p.is_complete) == (200, 40, 20.0, 10, False)
