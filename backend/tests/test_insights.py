"""AI 인사이트 테스트 (최글라라) — 층마다 따로 시험합니다. AI 서버는 부르지 않습니다(preview 또는 가짜 답).

  1. 서비스(services/insight_service)   : DB 없이 가짜 숫자로
  2. 리포지토리(repositories/...)       : 팀 DB를 ORM으로 읽기만
  (API 는 tests/test_data_apis.py 의 test_insight_* 가 시험)

실행 (backend/ 폴더에서): python -m pytest tests/test_insights.py -q
"""
from datetime import date

from app.services import insight_service as svc


# ── 1. 서비스 ──
def test_helpers():
    assert svc.month_bounds("2024-02", "2025-02") == (date(2024, 2, 1), date(2025, 2, 28))
    assert svc.signed(3.14) == "+3.1%" and svc.signed(-2, "%p") == "-2.0%p" and svc.signed(None) == "자료 없음"
    assert svc.sales_vs_avg_pct({"this": 110, "avg": 100, "n": 3}) == 10.0
    assert svc.sales_vs_avg_pct({"this": None, "avg": 100, "n": 3}) is None


def test_condition_row():
    r = {"description": "비 온 날", "difference_pct": -3.0,
         "groups": [{"group": "해당", "day_count": 5, "vs_expected_pct": -2.5}, {"group": "아님", "day_count": 25}]}
    assert svc.condition_row(r) == {"condition": "비 온 날", "days": 5, "vs_expected_pct": -2.5, "difference_pct": -3.0}
    assert svc.condition_row({**r, "groups": []})["days"] == 0


def _mrow(ym, daily, temp):
    return {"year_month": ym, "daily_avg_visitors": daily, "visitors_vs_month_avg_pct": 5.0,
            "avg_temp_c": temp, "rain_mm": 100, "rain_days": 10, "heatwave_days": 0, "max_gust_ms": 15}


def test_month_compares_same_month_only():
    rows = [_mrow("2024-08", 40000, 27.0), _mrow("2025-07", 39000, 26.0), _mrow("2025-08", 42000, 29.0)]
    data, prompt = svc.month("2025-08", "2024-01", "2025-12", rows, {"this": 120, "avg": 100, "n": 2})
    assert data["compared_years"] == 2                     # 8월만 (7월 제외)
    assert data["weather"]["avg_temp_c"] == {"value": 29.0, "month_avg": 28.0}
    assert data["card_sales_vs_month_avg_pct"] == 20.0
    assert prompt.startswith(svc.ROLE) and "42,000명" in prompt
    assert svc.month("2010-01", "2024-01", "2025-12", rows, {"this": None, "avg": None, "n": 0}) is None


def test_region_best_worst():
    rows = [{"year_month": f"2025-0{i}", "sales_vs_month_avg_pct": p, "sales_krw": 1e8, "avg_temp_c": 20,
             "rain_mm": 50, "rain_days": 5, "heatwave_days": 0} for i, p in enumerate([5, -10, 0, 12, None], 1)]
    info = {"sigungu": "제주시", "region_type": "읍면", "coastal_type": None}
    data, prompt = svc.region("애월읍", "2025-01", "2025-05", rows, info, [])
    assert [m["year_month"] for m in data["worst_months"]] == ["2025-02", "2025-03", "2025-01"]
    assert [m["year_month"] for m in data["best_months"]] == ["2025-04", "2025-01", "2025-03"]
    assert data["total_sales_krw"] == 5e8 and "연안 유형 미상" in prompt


def test_answer_preview_does_not_call_ai(monkeypatch):
    def boom(prompt):
        raise AssertionError("preview 인데 AI를 불렀음")
    monkeypatch.setattr(svc.ai_client, "generate", boom)
    assert svc.answer("t", {}, {}, "p", preview=True)["result"] is None


# ── 2. 리포지토리 ──
def test_repository_reads():
    from app.database import SessionLocal
    from app.repositories import insight_repository as repo

    with SessionLocal() as db:
        s = repo.card_sales_same_month(db, "2023-03", "2026-02", "2025-08")
        assert s["n"] == 3 and s["this"] > 0 and s["avg"] > 0
        assert repo.region_info(db, "애월읍")["sigungu"] == "제주시"
        assert repo.region_info(db, "없는동") is None
