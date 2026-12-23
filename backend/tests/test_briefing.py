"""기관 브리핑 테스트 (2026-12-23 홍미경) — 계산은 DB 없이 가짜 자료로, API 는 팀 DB로.

실행 (backend/ 폴더에서): python -m pytest tests/test_briefing.py -q
"""
from fastapi.testclient import TestClient

from app.models import VisitorIslandMonthly, WeatherStationMonthly
from app.schemas.briefing import Briefing
from app.services import briefing_service as bs
from app.services import forecast_service
from tests.test_forecast import DEC15, _rows, _weather


def _brief():
    rows = _rows(years=4, grow=1.0, start=2023)          # 2023-01 ~ 2026-12, 해마다 같은 계절 모양
    return bs.build(rows, _weather(), forecast_service.visitors_forecast(rows, today=DEC15))


def test_build_shape_and_next_three_months():
    d = _brief()
    Briefing.model_validate(d)
    assert [m["year_month"] for m in d["months"]] == ["2027-01", "2027-02", "2027-03"]
    assert d["usual_years"] == "2024–2026"                # 12달이 다 있는 최근 3년
    assert len(d["festival_calendar"]) == 12


def test_crowd_is_per_day():
    """2월처럼 날수가 적은 달도 하루 평균으로 비교 — 가짜 자료는 하루 평균 모양이 shape 그대로."""
    cal = _brief()["festival_calendar"]
    # shape: 1월 80 · 8월 140 → 1월은 연평균보다 적고, 8월은 가장 많음
    assert cal[0]["crowd_pct"] < 0 and max(cal, key=lambda p: p["crowd_pct"])["month"] == 8


def test_festival_kind_rules():
    base = {"rain_days": 9.0, "temp_c": 15.0, "heatwave_days": 0.0}
    assert bs.festival_kind({**base, "crowd_pct": 4.0})["kind"] == "busy"            # 이미 붐빔
    assert bs.festival_kind({**base, "crowd_pct": -6.0})["kind"] == "outdoor"        # 한산 + 날씨 좋음
    assert bs.festival_kind({**base, "crowd_pct": -6.0, "rain_days": 13.0})["kind"] == "indoor"   # 비 잦음
    assert bs.festival_kind({**base, "crowd_pct": -6.0, "temp_c": 7.0})["kind"] == "indoor"       # 추움


def test_risks_and_peak():
    d = _brief()
    # 가짜 날씨: 최대 순간풍속 20 m/s, 1월 평균기온 6℃ → 강풍 없음 · 추위 있음
    jan = d["months"][0]
    assert [r["kind"] for r in jan["risks"]] == ["cold"]
    # 3월 뒤 처음 오는 성수기(+3% 이상) = 4월(shape 110), 준비는 2개월 전 2월까지
    assert d["peak"] == {"year_month": "2027-04", "crowd_pct": d["festival_calendar"][3]["crowd_pct"], "prepare_by": "2027-02"}


def test_pick_prefers_outdoor_then_quieter():
    d = _brief()
    pick = d["festival_pick"]
    kinds = {m["year_month"]: m["festival"]["kind"] for m in d["months"]}
    if "outdoor" in kinds.values():
        assert pick["kind"] == "outdoor"
    assert pick["year_month"] in kinds


def test_recent_years_needs_full_year():
    rows = [VisitorIslandMonthly(year_month=f"2025-{m:02d}", total_visitors=1) for m in range(1, 13)]
    rows += [VisitorIslandMonthly(year_month="2026-01", total_visitors=1)]
    assert bs.recent_years(rows) == [2025]
    assert bs.month_profile(rows, [WeatherStationMonthly(station_id=184, year_month="2025-01")], []) == []


def test_api_briefing(team_db, monkeypatch):
    from app import tour_client
    from app.main import app
    monkeypatch.setattr(tour_client, "concentration", lambda: None)   # 관광공사 API 는 부르지 않음 → crowd = null
    r = TestClient(app).get("/api/briefing")
    assert r.status_code == 200
    d = r.json()
    assert len(d["months"]) == 3 and len(d["festival_calendar"]) == 12
    assert all(m["level"] in ("붐빔", "보통", "한산") for m in d["months"])
    assert d["crowd"] is None


# ── ④ 외국인 · ⑤ 요일 · ⑥ 야간 (services/briefing_extra, 2026-12-23) — DB 없이 가짜 읽기 함수로 ──
from decimal import Decimal  # noqa: E402

from app.models import NightPoiRank, NightSpendingRatioMonthly, NightVisitorMonthly, NightVisitorRegion  # noqa: E402
from app.services import briefing_extra as bx  # noqa: E402


def test_same_months():
    assert bx.same_months("2027-01", [2023, 2024, 2025]) == ["2023-01", "2024-01", "2025-01"]


def test_foreign_languages_weighted():
    rows = _rows(years=4, grow=1.0, start=2023)
    fc = forecast_service.visitors_forecast(rows, today=DEC15)
    asked = []

    def countries(yms):
        asked.append(yms)
        return [{"country": "중국", "visitors": 60}, {"country": "대만", "visitors": 20}, {"country": "기타", "visitors": 10},
                {"country": "미국", "visitors": 10}]
    d = bx.foreign(fc, [2024, 2025, 2026], countries)
    assert asked[0] == ["2024-01", "2025-01", "2026-01"]
    jan = d["months"][0]
    assert [c["country"] for c in jan["top_countries"]] == ["중국", "대만", "미국"]          # '기타'는 순위에서 뺌
    assert jan["top_countries"][0]["share_pct"] == 60.0                                    # 분모엔 '기타' 포함
    langs = {x["language"]: x["share_pct"] for x in d["languages"]}
    assert langs == {"중국어(간체)": 60.0, "중국어(번체)": 20.0, "영어": 20.0}               # 기타 → 영어


def test_weekdays_pct_and_gap():
    def reader(yms):
        base = {"월": 100, "화": 80, "수": 100, "목": 100, "금": 110, "토": 110, "일": 100}   # 평균 100
        return [{"weekday": w, "avg": float(v), "days": 4} for w, v in base.items()]
    d = bx.weekdays(["2027-01"], [2025], reader)
    pct = {x["weekday"]: x["pct"] for x in d["overall"]}
    assert [x["weekday"] for x in d["overall"]] == list(bx.WEEK)
    assert pct["화"] == -20.0 and pct["토"] == 10.0
    assert d["months"][0]["busiest"] in ("금", "토") and d["months"][0]["quietest"] == "화"
    assert d["weekend_gap_pct"] == round((10 + 10 + 0) / 3 - (0 - 20 + 0 + 0) / 4, 1)     # 금·토·일 − 월~목


def test_night_month_vs_year():
    vis = [NightVisitorMonthly(year_month=f"2025-{m:02d}", visitor_type="내국인", night_visitor_cnt=(200 if m == 1 else 100) * 31)
           for m in range(1, 13)]
    ratio = [NightSpendingRatioMonthly(year_month="2025-01", visitor_type="외지인", night_spending_ratio=Decimal("30.5"))]
    reg = [NightVisitorRegion(year_month_start="2026-01", year_month_end="2026-10", visitor_type="외국인", region_name="연동",
                              sigungu_name="제주시", night_visitor_ratio=Decimal("58.3"), rank=1)]
    poi = [NightPoiRank(id=1, poi_name="동문재래시장", category_mid="쇼핑", sigungu_name="제주시")]
    d = bx.night(["2027-01"], [2025], vis, ratio, reg, poi)
    assert d["months"][0]["vs_year_pct"] > 50                       # 1월이 1년 평균보다 훨씬 많음 (하루 평균으로 비교)
    assert d["months"][0]["spending_ratio_pct"] == 30.5
    assert d["regions"]["외국인"][0]["region_name"] == "연동" and d["regions_period"] == "2026-01 ~ 2026-10"
    assert d["places"][0]["name"] == "동문재래시장"


def test_api_briefing_extra(team_db, monkeypatch):
    from app import tour_client
    from app.main import app
    monkeypatch.setattr(tour_client, "concentration", lambda: None)
    d = TestClient(app).get("/api/briefing").json()
    assert len(d["foreign"]["months"]) == 3 and d["foreign"]["languages"]
    assert [x["weekday"] for x in d["weekdays"]["overall"]] == list(bx.WEEK)
    assert len(d["night"]["months"]) == 3 and all(p["category"] != "숙박" for p in d["night"]["places"])



# ── 몰릴 곳: 관광지 집중률 (2026-12-23) — 인터넷 없이 가짜 응답으로 ──
def test_match_names_strips_suffix_and_skips_unknown():
    api = ["성산일출봉 [유네스코 세계자연유산]", "오설록 티뮤지엄", "산방산(제주)", "제주 산방산탄산온천", "카멜리아힐"]
    got = bx.match_names(["카멜리아힐", "성산일출봉", "오설록티뮤지엄", "산방산탄산온천", "제주국제공항"], api)
    assert got == {"카멜리아힐": "카멜리아힐", "성산일출봉": "성산일출봉 [유네스코 세계자연유산]",
                   "오설록티뮤지엄": "오설록 티뮤지엄", "산방산탄산온천": "제주 산방산탄산온천"}


def _conc(spec):
    return [{"name": n, "city": "제주시", "date": d, "rate": v} for n, pts in spec.items() for d, v in pts]


def test_crowd_ranks_popular_only_and_months():
    rows = _conc({
        "작은오름": [("2026-12-31", 100), ("2027-01-01", 100)],          # 인기관광지 아님 → 빠짐
        "카멜리아힐": [("2026-12-31", 90), ("2027-01-01", 70)],
        "동문재래시장": [("2026-12-31", 50), ("2027-01-01", 95)],
    })
    c = bx.crowd(rows, ["동문재래시장", "카멜리아힐"], ["2027-01", "2027-02", "2027-03"])
    assert (c["start"], c["end"], c["matched"]) == ("2026-12-31", "2027-01-01", 2)
    assert [s["name"] for s in c["spots"]] == ["카멜리아힐", "동문재래시장"]          # 평균 80 > 72.5
    assert c["spots"][0]["busy_days"] == 1 and c["spots"][1]["peak_date"] == "2027-01-01"
    assert c["spots"][0]["rates"] == [90.0, 70.0]
    assert [m["year_month"] for m in c["months"]] == ["2027-01"]                     # 2·3월은 예측 기간 밖
    assert c["months"][0]["top"][0] == {"name": "동문재래시장", "avg_rate": 95.0}      # 1월만 보면 시장이 1등


def test_crowd_none_when_api_failed_or_no_match():
    assert bx.crowd(None, ["카멜리아힐"], ["2027-01"]) is None
    assert bx.crowd(_conc({"작은오름": [("2027-01-01", 99)]}), ["카멜리아힐"], ["2027-01"]) is None


def test_tour_client_failure_is_cached_and_hides_key(monkeypatch, caplog):
    import httpx

    from app import tour_client as tc
    calls = []

    def boom(url, params, timeout):
        calls.append(1)
        raise httpx.ConnectTimeout("timeout")
    monkeypatch.setenv("DATA_GO_KR_KEY", "FAKE-KEY-123")
    monkeypatch.setattr(tc.httpx, "get", boom)
    monkeypatch.setattr(tc, "_cache", {})
    assert tc.concentration() is None
    first = len(calls)
    assert tc.concentration() is None
    assert first >= 1 and len(calls) == first               # 두 번째는 실패 기억(10분) → 다시 안 부름
    assert "FAKE-KEY-123" not in caplog.text


def test_tour_client_pages_and_shape(monkeypatch):
    from app import tour_client as tc

    class R:
        def __init__(self, items, total):
            self._d = {"response": {"header": {"resultCode": "0000", "resultMsg": "OK"},
                                    "body": {"items": {"item": items}, "totalCount": total}}}

        def raise_for_status(self):
            pass

        def json(self):
            return self._d

    def fake(url, params, timeout):
        one = {"tAtsNm": "용두암" if params["signguCd"] == "50110" else "천지연폭포", "baseYmd": "20270101", "cnctrRate": "88.5"}
        return R([one] * (tc.ROWS if params["pageNo"] == 1 else 1), tc.ROWS + 1)
    monkeypatch.setenv("DATA_GO_KR_KEY", "k")
    monkeypatch.setattr(tc.httpx, "get", fake)
    monkeypatch.setattr(tc, "_cache", {})
    rows = tc.concentration()
    assert len(rows) == 2 * (tc.ROWS + 1)                   # 시마다 2쪽
    assert rows[0] == {"name": "용두암", "city": "제주시", "date": "2027-01-01", "rate": 88.5}


def test_tour_client_total_time_limit(monkeypatch):
    """쪽마다 2.8초씩 걸려도 모두 합쳐 TOTAL_SEC 를 넘기면 그만 받고 None → '몰릴 곳'만 비고 브리핑은 실제 값 (2026-12-23 강사 피드백).
    실제로 기다리지 않게 시계(time.monotonic)를 가짜로 돌림."""
    from app import tour_client as tc

    now = [0.0]
    timeouts = []

    class R:
        def raise_for_status(self):
            pass

        def json(self):
            return {"response": {"header": {"resultCode": "0000", "resultMsg": "OK"},
                                 "body": {"items": {"item": [{"tAtsNm": "용두암", "baseYmd": "20270101", "cnctrRate": "1"}] * tc.ROWS},
                                          "totalCount": tc.ROWS * 3}}}

    def slow(url, params, timeout):
        timeouts.append(timeout.connect + timeout.read)   # 한 번 호출에 기다리는 최대 시간
        now[0] += 2.8
        return R()
    monkeypatch.setenv("DATA_GO_KR_KEY", "k")
    monkeypatch.setattr(tc, "CITIES", {"50110": "제주시"})   # 한 시만 (스레드 하나라 시계 계산이 단순)
    monkeypatch.setattr(tc.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(tc.httpx, "get", slow)
    monkeypatch.setattr(tc, "_cache", {})
    assert tc.concentration() is None
    assert len(timeouts) == 2                                 # 0초 · 2.8초에 부르고, 5.6초에는 시간이 지나 안 부름
    assert timeouts[0] <= tc.TIMEOUT and timeouts[1] <= tc.TOTAL_SEC - 2.8 + 1e-9   # 한 번은 3초까지, 다음은 남은 시간만


# ── ② 선택한 달 살펴보기 (/api/briefing/months, 2026-12-23) — DB 없이 가짜 묶음 행으로 ──
def test_shares_vs_year():
    """1월 비중과 1년 비중 차이(%p): 1월에 교육여행이 몰리면 + 로 나옴."""
    rows = [{"mm": "01", "purpose": "휴양", "v": 60}, {"mm": "01", "purpose": "교육", "v": 40},
            {"mm": "07", "purpose": "휴양", "v": 90}, {"mm": "07", "purpose": "교육", "v": 10}]
    got = bx._shares(rows, "purpose", 1)
    assert got[0] == {"name": "휴양", "share_pct": 60.0, "vs_year_pp": -15.0}     # 1년 = 150/200 = 75%
    assert got[1] == {"name": "교육", "share_pct": 40.0, "vs_year_pp": 15.0}


def test_countries_skips_other_no_2019():
    rows = [{"mm": "01", "country": "중국", "v": 300}, {"mm": "01", "country": "기타", "v": 100}, {"mm": "01", "country": "일본", "v": 30}]
    got = bx._countries(rows, 1)
    assert [c["name"] for c in got] == ["중국", "일본"]                          # 기타는 순위에서 뺌 (비중 계산에는 넣음)
    assert got[0] == {"name": "중국", "share_pct": round(300 / 430 * 100, 1)}   # 2019 비교 없음 (팀 규칙)


def test_spots_lift():
    rows = [{"mm": "01", "spot_name": "동백숲", "category": "자연", "v": 50}, {"mm": "01", "spot_name": "시장", "category": "시장", "v": 50},
            {"mm": "07", "spot_name": "시장", "category": "시장", "v": 100}]
    got = bx._spots(rows, 1)
    assert got[0]["name"] == "동백숲" and got[0]["vs_year_pct"] == 100            # 1월 50% ÷ 1년 25% = 2배 → +100%
    assert got[1]["vs_year_pct"] == -33                                           # 1월 50% ÷ 1년 75% → −33%


def test_weather_parts_and_best():
    rows = [{"mm": "08", "part": 1, "days": 100, "rain_days": 30, "wind_days": 0, "heat_days": 30, "temp": 28.0},
            {"mm": "08", "part": 3, "days": 110, "rain_days": 44, "wind_days": 11, "heat_days": 0, "temp": 27.0},
            {"mm": "08", "part": 2, "days": 100, "rain_days": 40, "wind_days": 0, "heat_days": 10, "temp": 27.5}]
    wx = bx._weather(rows, 8)
    assert [p["part"][:2] for p in wx] == ["상순", "중순", "하순"]
    assert wx[2] == {"part": bx.PARTS[3], "days": 110, "rain_pct": 40, "wind_pct": 10, "heat_pct": 0, "temp_c": 27.0}
    assert bx.best_part(wx) == bx.PARTS[2] and bx.best_part([]) is None          # 50 < 60 · 50 — 같으면 앞의 것


def test_month_details_shape():
    out = bx.month_details([2023, 2024, 2025], (2016, 2025),
                           [{"mm": "01", "purpose": "휴양", "v": 1}], [], [{"mm": "01", "age_group": 70, "v": 1}, {"mm": "01", "age_group": 20, "v": 1}],
                           [{"mm": "01", "origin_sido": "서울특별시", "v": 1}], [], [], [])
    assert len(out["months"]) == 12 and out["years"] == "2023–2025" and out["weather_years"] == "2016–2025"
    w = out["months"][0]["who"]
    assert [a["name"] for a in w["ages"]] == ["20대", "70대+"] and w["origins"][0]["name"] == "서울"
    assert out["months"][5]["weather"] == [] and out["months"][5]["weather_best"] is None


def test_api_briefing_months(team_db):
    from app.main import app
    from app.schemas.briefing import BriefingMonths
    r = TestClient(app).get("/api/briefing/months")
    assert r.status_code == 200
    d = BriefingMonths.model_validate(r.json())
    assert [m.month for m in d.months] == list(range(1, 13))
    assert all(len(m.weather) == 3 for m in d.months)


def test_briefing_not_enough_data_is_422(monkeypatch):
    """자료 부족은 422 — 503 이면 화면(api.js)이 'DB 꺼짐'으로 보고 다른 메뉴까지 예시값으로 바꿈 (12-23)"""
    from app.database import get_db
    from app.main import app
    from app.repositories import visitor_repository
    from app.services import forecast_service
    def boom(rows, ahead=3):
        raise forecast_service.NotEnoughData("예측에 필요한 입도객 자료가 부족합니다")
    monkeypatch.setattr(visitor_repository, "list_monthly", lambda db: [])
    monkeypatch.setattr(forecast_service, "visitors_forecast", boom)
    app.dependency_overrides[get_db] = lambda: None
    try:
        c = TestClient(app)
        assert c.get("/api/briefing").status_code == 422
        assert c.get("/api/briefing/months").status_code == 422   # 12달 다 있는 해가 없음
    finally:
        app.dependency_overrides.pop(get_db, None)
