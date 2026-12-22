"""누게 오맨 서비스 테스트 — DB 없이 계산만 (2026-12-21 김경철, ORM 층 구조 전환)."""
from app.services import visitor_season_service as svc

DAYS = {1: 31, 2: 28, 3: 31, 4: 30, 5: 31, 6: 30, 7: 31, 8: 31, 9: 30, 10: 31, 11: 30, 12: 31}


def _months(y0: int, y1: int, dom: float, fgn: float) -> list[dict]:
    return [{"year_month": f"{y}-{m:02d}", "year": y, "month": m, "days_in_month": DAYS[m],
             "d": dom * DAYS[m], "f": fgn * DAYS[m]}
            for y in range(y0, y1 + 1) for m in range(1, 13)]


def test_trend_season_year_and_ratio():
    pts = svc.trend(_months(2020, 2021, 900, 100), None, None)
    w20 = next(p for p in pts if p["season_year"] == 2020 and p["season"] == "겨울")
    assert (w20["start_month"], w20["end_month"], w20["is_complete"]) == ("2020-12", "2021-02", True)
    assert w20["total_daily"] == 1000 and w20["foreign_ratio_pct"] == 10.0
    first = pts[0]   # 2019 겨울 = 2020년 1·2월뿐 → 덜 찬 계절, 기간 밖 달(2019-12)을 가리키지 않음
    assert (first["season_year"], first["start_month"], first["end_month"]) == (2019, "2020-01", "2020-02")
    assert not first["is_complete"] and "vs_2019_pct" not in first   # 2019 비교 없음 (2026-12-21 팀 결정)
    assert next(p for p in pts if p["season_year"] == 2021 and p["season"] == "봄")["total_yoy_pct"] == 0.0


def test_trend_uses_only_months_in_period():
    """고른 기간 안 달로만 계산 (2026-12-21 팀 규칙): 잘린 계절은 실제 달만, 전년 대비도 기간 안끼리."""
    pts = svc.trend(_months(2020, 2021, 900, 100), "2021-04", "2021-07")
    assert [(p["season_year"], p["season"], p["months"]) for p in pts] == [(2021, "봄", 2), (2021, "여름", 2)]
    assert pts[0]["start_month"] == "2021-04" and pts[1]["end_month"] == "2021-07"
    assert all(p["total_yoy_pct"] is None for p in pts)   # 전년(2020)은 기간 밖이라 비교 없음


def test_segments_index_and_share():
    rows = [{"k": k, "v": v * DAYS[m], "month": m, "days_in_month": DAYS[m]}
            for m in range(1, 13) for k, v in [("A", 300 if m in (6, 7, 8) else 100), ("B", 100)]]
    out = svc.segments("purpose", "2023-03", "2024-02", rows, {"봄": 3, "여름": 3})
    a = next(i for i in out.items if i.name == "A")
    assert out.items[0].name == "A" and a.peak_season == "여름" and a.share_pct.여름 == 75.0
    assert out.months_per_season == {"봄": 3, "여름": 3, "가을": 0, "겨울": 0}
    assert out.description == svc.SEGMENT_DESC["purpose"]
