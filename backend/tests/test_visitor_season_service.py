"""누게 오맨 서비스 테스트 — DB 없이 계산만 (2026-12-21 김경철, ORM 층 구조 전환)."""
from app.services import visitor_season_service as svc

DAYS = {1: 31, 2: 28, 3: 31, 4: 30, 5: 31, 6: 30, 7: 31, 8: 31, 9: 30, 10: 31, 11: 30, 12: 31}


def _months(y0: int, y1: int, dom: float, fgn: float) -> list[dict]:
    return [{"year": y, "month": m, "days_in_month": DAYS[m], "d": dom * DAYS[m], "f": fgn * DAYS[m]}
            for y in range(y0, y1 + 1) for m in range(1, 13)]


def test_trend_season_year_and_ratio():
    pts = svc.trend(_months(2019, 2020, 900, 100), None, None)
    w19 = next(p for p in pts if p["season_year"] == 2019 and p["season"] == "겨울")
    assert (w19["start_month"], w19["end_month"], w19["is_complete"]) == ("2019-12", "2020-02", True)
    assert w19["total_daily"] == 1000 and w19["foreign_ratio_pct"] == 10.0
    first = pts[0]   # 2018 겨울 = 2019년 1·2월뿐 → 덜 찬 계절
    assert first["season_year"] == 2018 and not first["is_complete"] and first["vs_2019_pct"] is None
    assert next(p for p in pts if p["season_year"] == 2020 and p["season"] == "봄")["vs_2019_pct"] == 0.0


def test_trend_clip_keeps_seasons_touching_period():
    pts = svc.trend(_months(2019, 2020, 900, 100), "2020-04", "2020-07")
    assert [(p["season_year"], p["season"]) for p in pts] == [(2020, "봄"), (2020, "여름")]


def test_segments_index_and_share():
    rows = [{"k": k, "v": v * DAYS[m], "month": m, "days_in_month": DAYS[m]}
            for m in range(1, 13) for k, v in [("A", 300 if m in (6, 7, 8) else 100), ("B", 100)]]
    out = svc.segments("purpose", "2023-03", "2024-02", rows, {"봄": 3, "여름": 3})
    a = next(i for i in out.items if i.name == "A")
    assert out.items[0].name == "A" and a.peak_season == "여름" and a.share_pct.여름 == 75.0
    assert out.months_per_season == {"봄": 3, "여름": 3, "가을": 0, "겨울": 0}
    assert out.description == svc.SEGMENT_DESC["purpose"]
