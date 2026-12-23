"""소비·야간관광 API(/api/spending) 테스트. 앞쪽은 DB 없이 만들어진 조회문만 보고, 뒤쪽은 팀 DB로 응답을 봅니다."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql

from app.main import app
from app.repositories import spending_repository as repo

client = TestClient(app)
BASE = "/api/spending"


class FakeDb:
    """실행하지 않고 조회문만 적어 두는 가짜 세션."""

    def execute(self, stmt):
        compiled = stmt.compile(dialect=postgresql.dialect())
        self.sql, self.values = str(compiled), list(compiled.params.values())
        return self

    def mappings(self):
        return []


def test_empty_condition_is_not_added():
    db = FakeDb()
    repo.bccard_monthly(db, "2025-01", "2025-12", None, None)
    assert "consumer_type =" not in db.sql and "industry_name =" not in db.sql
    repo.bccard_monthly(db, "2025-01", "2025-12", "도민", None)
    assert "consumer_type =" in db.sql and "도민" in db.values


def test_total_row_only_when_asked():
    db = FakeDb()
    repo.tour_industry_monthly(db, "2025-01", "2025-12", None, None, None)
    assert "industry_large !=" in db.sql and "전체" in db.values
    repo.tour_industry_monthly(db, "2025-01", "2025-12", None, "전체", None)
    assert "industry_large =" in db.sql


@pytest.mark.parametrize("metric, table", [("spending", "datalab_night_spending_region"), ("visitor", "datalab_night_visitor_region")])
def test_night_region_table_by_metric(metric, table):
    db = FakeDb()
    repo.night_region(db, "2025-01", metric, None, None, 43)
    assert f"FROM {table}" in db.sql


@pytest.mark.parametrize("category, table", [(None, "datalab_night_poi_rank"), ("음식", "datalab_night_poi_category_rank")])
def test_night_poi_table_by_category(category, table):
    db = FakeDb()
    repo.night_poi(db, "2025-01", None, category, 20)
    assert f"FROM {table}" in db.sql


@pytest.mark.parametrize("url", [
    "/tour/monthly?start=2025-12&end=2025-01",
    "/region/industry?year_month=2025-13&region_name=노형동",
    "/night/region?year=2017",
    "/night/region?year=2025&metric=etc",
    "/night/poi?year=2025&limit=0",
])
def test_wrong_input_is_422(url):
    assert client.get(BASE + url).status_code == 422


@pytest.mark.parametrize("url", [
    "/region/monthly?start=2025-01&end=2025-02",
    "/industry/monthly?start=2025-01&end=2025-02",
    "/tour/monthly?start=2025-01&end=2025-02",
    "/tour/industry/monthly?start=2025-01&end=2025-02",
    "/night/monthly?start=2025-01&end=2025-02",
    "/night/region?year=2025",
    "/night/region?year=2025&metric=visitor",
    "/night/poi?year=2025",
    "/night/poi?year=2025&category_mid=음식",
    "/tour/industry/share?year=2025",
    "/tour/sigungu/share?year=2025",
])
def test_reads_rows(team_db, url):
    r = client.get(BASE + url)
    assert r.status_code == 200 and r.json()


def test_region_industry_share(team_db):
    rows = client.get(BASE + "/region/industry", params={"year_month": "2025-01", "region_name": "노형동", "limit": 100}).json()
    sales = [r["sales_krw"] for r in rows]
    assert sales == sorted(sales, reverse=True)
    assert sum(r["share_pct"] for r in rows) == pytest.approx(100, abs=0.5)


def test_industry_rows_add_up_to_total(team_db):
    """화면이 쓰는 값: 업종을 다 더하면 합계 행('전체')과 거의 같아야 함."""
    def total(**p):
        rows = client.get(BASE + "/tour/industry/monthly", params={"start": "2025-01", "end": "2025-01", "visitor_type": "내국인", **p}).json()
        return sum(r["spending_krw"] for r in rows)
    assert total() == pytest.approx(total(industry_large="전체"), rel=0.01)
