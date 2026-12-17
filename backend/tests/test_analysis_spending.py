"""날씨 × 소비 결합 분석 API 테스트 (팀 DB를 읽기만 함).

실행 (backend/ 폴더에서): python -m pytest tests -q
"""
import pytest
from fastapi.testclient import TestClient

from app.db import connect
from app.main import app

try:
    connect().close()
except Exception as e:
    pytest.skip(f"DB 연결 안 됨: {e}", allow_module_level=True)

client = TestClient(app)
URL = "/api/analysis/spending/daily-condition"


@pytest.mark.parametrize("condition", ["rain", "heavy_rain", "strong_wind", "heat"])
def test_spending_daily_condition(condition):
    r = client.get(URL, params={"condition": condition})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["total"]["industry_mid"] == "관광총소비"
    assert d["total"]["hit_days"] + d["total"]["other_days"] > 1700  # 2021~2025 하루 1행
    diffs = [i["difference_pct"] for i in d["industries"]]
    assert "관광총소비" not in [i["industry_mid"] for i in d["industries"]]
    assert diffs == sorted(diffs)  # 많이 줄어든 순서


def test_spending_rain_moves_indoor():
    """비 오는 날: 관광 총소비는 줄고, 야외(수상운송·골프장)는 크게 줄고, 실내(문화서비스)는 늘어남."""
    d = client.get(URL, params={"condition": "rain"}).json()
    by = {i["industry_mid"]: i["difference_pct"] for i in d["industries"]}
    assert d["total"]["difference_pct"] < 0
    assert by["수상운송"] < -20 and by["골프장"] < -10
    assert by["문화서비스"] > 0


def test_spending_filters_and_errors():
    d = client.get(URL, params={"industry_large": "여가서비스업"}).json()
    assert {i["industry_large"] for i in d["industries"]} == {"여가서비스업"}
    assert d["total"] is not None  # 대분류로 좁혀도 총소비는 같이 줌

    d = client.get(URL, params={"visitor_type": "외국인"}).json()
    assert any(not i["reliable"] for i in d["industries"])  # 금액 작은 업종 표시

    assert client.get(URL, params={"industry_large": "없는업종"}).status_code == 404
    assert client.get(URL, params={"visitor_type": "외지인"}).status_code == 422
    assert client.get(URL, params={"start_date": "2025-02-01", "end_date": "2025-01-01"}).status_code == 422
    assert client.get(URL, params={"start_date": "2025-01-01", "end_date": "2025-01-10"}).status_code == 422


PROFILE = "/api/analysis/spending/rain-profile"


def test_rain_profile_streak():
    """비가 3일째 이상 이어지면 1일째보다 총소비가 더 줄고, 실내 소비도 줄어듦."""
    d = client.get(PROFILE, params={"by": "streak", "start_date": "2018-01-01", "end_date": "2026-10-31"}).json()
    lv = {l["level"]: l for l in d["levels"]}
    assert list(lv) == ["0", "1", "2", "3+"]
    assert lv["3+"]["total_pct"] < lv["1"]["total_pct"] < lv["0"]["total_pct"]
    assert lv["1"]["indoor_pct"] > lv["3+"]["indoor_pct"]
    assert set(d["groups"]) == {"야외", "실내", "숙박"}


def test_rain_profile_amount():
    d = client.get(PROFILE, params={"by": "amount"}).json()
    lv = {l["level"]: l for l in d["levels"]}
    assert list(lv) == ["0", "1-10", "10-30", "30-80", "80+"]
    assert lv["80+"]["total_pct"] < lv["1-10"]["total_pct"]
    assert lv["80+"]["reliable"] is False  # 2021~2025 80mm 이상은 30일 미만
    # 비 없는 날 수는 두 방식이 같음
    s = client.get(PROFILE, params={"by": "streak"}).json()
    assert s["levels"][0]["day_count"] == lv["0"]["day_count"]


def test_rain_profile_errors():
    assert client.get(PROFILE, params={"by": "wind"}).status_code == 422
    assert client.get(PROFILE, params={"start_date": "2025-01-01", "end_date": "2025-02-01"}).status_code == 422
