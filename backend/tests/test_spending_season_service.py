"""뭐에 쓰젠 서비스 계산 테스트 (2026-12-22 김경철) — DB 없이 행을 직접 만들어 계산만 확인."""
from app.services import spending_season_service as svc

DAYS = {1: 31, 2: 28, 3: 31, 4: 30, 5: 31, 6: 30, 7: 31, 8: 31, 9: 30, 10: 31, 11: 30, 12: 31}


def month_rows(y0: int, m0: int, n: int, **vals) -> list[dict]:
    """y0-m0 부터 n달, 값은 모든 달 같게."""
    out = []
    y, m = y0, m0
    for _ in range(n):
        out.append({"year_month": f"{y}-{m:02d}", "year": y, "month": m, "days_in_month": DAYS[m], **vals})
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def test_trend_share_and_yoy():
    rows = month_rows(2021, 3, 24, v=1e9)
    for r in rows[12:]:
        r["v"] = 2e9   # 둘째 해는 두 배
    pts = svc.trend(rows, None, None)
    p = next(p for p in pts if p["season_year"] == 2022 and p["season"] == "여름")
    assert p["yoy_pct"] == 100.0
    assert p["spending_krw"] == 6_000_000_000
    # 네 계절이 다 찬 해는 비중 합이 100
    assert abs(sum(q["share_pct"] for q in pts if q["season_year"] == 2022) - 100) < 0.5


def test_trend_cuts_to_period():
    pts = svc.trend(month_rows(2021, 3, 24, v=100.0), "2021-07", "2021-09")
    assert [(p["season"], p["months"]) for p in pts] == [("여름", 2), ("가을", 1)]


def test_industry_season_total_and_reliable():
    rows = []
    for r in month_rows(2023, 3, 12):
        ym, m, d = r["year_month"], r["month"], r["days_in_month"]
        rows += [
            {"l": "전체", "mid": "관광총소비", "year_month": ym, "month": m, "days_in_month": d, "v": 1e10},
            {"l": "숙박업", "mid": "호텔", "year_month": ym, "month": m, "days_in_month": d, "v": 6e9 if m in (7, 8) else 3e9},
            {"l": "숙박업", "mid": "펜션", "year_month": ym, "month": m, "days_in_month": d, "v": 1e9},
            {"l": "기타", "mid": "기타", "year_month": ym, "month": m, "days_in_month": d, "v": 1e5},  # 하루 1천만 원 미만
        ]
    out = svc.industry_season("내국인", "large", None, "2023-03", "2024-02", rows, {})
    assert out.total.industry_mid == svc.TOTAL
    assert [i.industry_large for i in out.items] == ["숙박업", "기타"]   # 믿을 수 없는 업종은 뒤로
    assert out.items[0].peak_season == "여름" and not out.items[1].reliable
    mid = svc.industry_season("내국인", "mid", "숙박업", "2023-03", "2024-02", rows, {})
    assert {i.industry_mid for i in mid.items} == {"호텔", "펜션"}


def test_country_shares_and_per_use():
    rows = [
        {"c": "중국", "ind": "쇼핑", "season": "봄", "v": 300.0, "n": 3.0},
        {"c": "중국", "ind": "음식", "season": "봄", "v": 100.0, "n": 1.0},
        {"c": "일본", "ind": "쇼핑", "season": "봄", "v": 100.0, "n": 4.0},
    ]
    out = svc.country("2024-03", "2024-05", rows, {"봄": 3}, {"봄": 92})
    cn = out.items[0]
    assert cn.country == "중국" and cn.share_pct.봄 == 80.0 and cn.per_use_krw.봄 == 100
    assert cn.industry_share_pct["쇼핑"].봄 == 75.0 and cn.spending_krw.여름 is None


def test_decompose_splits_people_and_per_capita():
    rows = month_rows(2023, 3, 12, dv=100.0, fv=10.0, ds=1000.0, fs=100.0, price=10.0, price_n=8)
    rows += month_rows(2024, 3, 12, dv=110.0, fv=10.0, ds=1320.0, fs=100.0, price=11.0, price_n=8)
    out = svc.decompose(2023, 2024, rows)
    dom = next(i for i in out.items if i.season == "봄" and i.visitor_type == "내국인")
    assert (dom.spending_change_pct, dom.visitors_change_pct, dom.per_capita_change_pct) == (32.0, 10.0, 20.0)
    assert dom.price_change_pct == 10.0 and dom.real_spending_change_pct == 20.0
    assert svc.decompose(2020, 2024, rows).items == []   # 기준 해 자료 없음 → 빈 목록 (라우터가 404)


def test_per_visitor_pools_by_season():
    rows = month_rows(2024, 3, 3, dv=100.0, fv=10.0, ds=5000.0, fs=2000.0)
    out = svc.per_visitor("2024-03", "2024-05", rows)
    spring = next(s for s in out.seasons if s.season == "봄")
    assert (spring.domestic_krw, spring.foreign_krw) == (50, 200)
    assert out.trend[0].is_complete and out.trend[0].domestic_krw == 50


def test_age_spending_bands_and_diff():
    # 계절마다 8개 연령 구간 · 가중 합(sw)/가중치(w) = 비율
    def season(s, ages):
        return [{"season": s, "age_group": a, "sw": v * 10.0, "w": 10.0, "months": 3} for a, v in ages.items()]
    base = {"10대": 1, "20대": 11, "30대": 24, "40대": 24, "50대": 23, "60대": 13, "70대": 3, "80대": 1}
    summer = dict(base, **{"40대": 30, "60대": 7})   # 여름엔 40대 ↑ 60대 ↓
    rows = season("봄", base) + season("여름", summer) + season("가을", base) + season("겨울", base)
    out = svc.age_spending("2023-03", "2026-02", rows)
    assert [i.age_group for i in out.items] == svc.AGE_ORDER
    for s in ["봄", "여름"]:   # 다섯 칸 합 100
        assert abs(sum(getattr(i.share_pct, s) for i in out.items) - 100) < 0.3
    forty = next(i for i in out.items if i.age_group == "40대")
    assert forty.diff_pp.여름 > 0 > forty.diff_pp.봄
    assert next(i for i in out.items if i.age_group == "20대 이하").share_pct.봄 == 12.0   # 10대 + 20대
    assert out.months_per_season == {"봄": 3, "여름": 3, "가을": 3, "겨울": 3}


def test_age_spending_one_season_only():
    rows = [{"season": "여름", "age_group": a, "sw": 12.5, "w": 1.0, "months": 2} for a in svc.AGE_BANDS]
    out = svc.age_spending("2024-07", "2024-08", rows)
    assert out.items[0].share_pct.봄 is None and out.items[0].diff_pp.여름 == 0.0


def test_season_standouts():
    """평소(네 계절 평균)보다 많이·적게 쓰는 업종: 차이 큰 순, 5% 안쪽·금액이 작은 업종·네 계절이 안 찬 업종은 뺌."""
    def rows(name, spring, others, n=12):
        rs = month_rows(2024, 3, n, l="여가서비스업", mid=name)
        for r in rs:
            r["v"] = r["days_in_month"] * (spring if r["month"] in (3, 4, 5) else others)
        return rs
    data = (rows("골프장", 6e7, 2e7) + rows("콘도", 2e7, 6e7) + rows("쇼핑", 2.02e7, 2e7) + rows("작은업종", 6e5, 2e5)
            + rows("봄여름만", 6e7, 2e7, n=6) + [dict(r, l="전체", mid=svc.TOTAL) for r in month_rows(2024, 3, 12, v=1e9)])
    items = svc.industry_season("내국인", "mid", None, "2024-03", "2025-02", data, {}).items
    more, less = svc.season_standouts(items, "봄")
    assert more == [("골프장", 100.0)] and less == [("콘도", -60.0)]
    assert svc.season_standouts(items, "여름", top=1)[0] == [("콘도", 20.0)]
