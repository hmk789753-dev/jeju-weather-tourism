"""날씨 API 테스트 (팀 DB를 읽기만 함).

실행 (backend/ 폴더에서): python -m pytest tests -q
DB 서버(choi PC)에 연결되지 않으면 전부 건너뜁니다.
"""
import pytest
from fastapi.testclient import TestClient

from app.db import connect
from app.main import app

try:
    connect().close()
except Exception as e:  # DB 서버가 꺼져 있거나 .env 가 없을 때
    pytest.skip(f"DB 연결 안 됨: {e}", allow_module_level=True)

client = TestClient(app)


def get(url, **params):
    r = client.get(url, params=params)
    assert r.status_code == 200, r.text
    return r.json()


def test_stations():
    rows = get("/api/weather/stations")
    assert [r["station_id"] for r in rows] == [184, 185, 188, 189]
    assert sum(r["region_count"] for r in rows) == 43


def test_regions():
    assert len(get("/api/weather/regions")) == 43
    jeju_si = get("/api/weather/regions", sigungu="제주시")
    assert 0 < len(jeju_si) < 43
    assert {r["sigungu"] for r in jeju_si} == {"제주시"}


def test_region_monthly_default_period():
    rows = get("/api/weather/region/monthly", region_name="노형동")
    assert len(rows) == 60  # 기본 기간 2021-01 ~ 2025-12
    assert rows[0]["year_month"] == "2021-01" and rows[-1]["year_month"] == "2025-12"
    assert rows[0]["station_name"] == "제주시"
    assert isinstance(rows[0]["avg_temp_c"], float)


def test_region_monthly_all_regions_one_month():
    rows = get("/api/weather/region/monthly", start="2025-08", end="2025-08")
    assert len(rows) == 43


def test_region_monthly_unknown_region():
    r = client.get("/api/weather/region/monthly", params={"region_name": "없는동"})
    assert r.status_code == 404


def test_station_monthly():
    rows = get("/api/weather/station/monthly", start="2024-08", end="2024-08", station_id=184)
    assert len(rows) == 1
    assert rows[0]["station_name"] == "제주시"
    assert rows[0]["heatwave_days"] is not None


def test_jeju_monthly():
    rows = get("/api/weather/jeju/monthly", start="2025-01", end="2025-12")
    assert len(rows) == 12
    assert all(r["station_count"] == 4 for r in rows)
    aug = next(r for r in rows if r["year_month"] == "2025-08")
    jan = next(r for r in rows if r["year_month"] == "2025-01")
    assert aug["avg_temp_c"] > jan["avg_temp_c"]


def test_station_daily():
    rows = get("/api/weather/station/daily", start_date="2025-08-01", end_date="2025-08-31", station_id=184)
    assert len(rows) == 31 and {r["station_id"] for r in rows} == {184}
    all4 = get("/api/weather/station/daily", start_date="2025-08-01", end_date="2025-08-01")
    assert [r["station_id"] for r in all4] == [184, 185, 188, 189]


def test_station_daily_too_long():
    r = client.get("/api/weather/station/daily", params={"start_date": "2024-01-01", "end_date": "2025-12-31"})
    assert r.status_code == 422


def test_bad_month_format():
    r = client.get("/api/weather/region/monthly", params={"start": "202501"})
    assert r.status_code == 422


def test_monsoon():
    rows = get("/api/weather/monsoon", start_year=2023, end_year=2023)
    assert len(rows) == 4
    assert all(r["monsoon_days"] for r in rows)
