"""매달 자동 갱신(etl/update_monthly.py): API 오류가 나도 인증키가 출력되지 않는지 (2026-12-23 리뷰 반영).

DB · 인터넷 없이 가짜 응답(httpx.MockTransport)으로 확인합니다.
"""
import importlib.util
from pathlib import Path

import httpx
import pytest

_spec = importlib.util.spec_from_file_location("update_monthly", Path(__file__).resolve().parents[2] / "etl" / "update_monthly.py")
um = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(um)

SECRET = "FAKE-KEY-123"


def _boom(req):
    raise httpx.ConnectTimeout("timeout", request=req)


@pytest.mark.parametrize("handler", [
    lambda r: httpx.Response(500),
    lambda r: httpx.Response(401),
    lambda r: httpx.Response(200, text="<OpenAPI_ServiceResponse/>"),   # 키 오류는 XML 로 옴
    _boom,
], ids=["500", "401", "xml", "timeout"])
@pytest.mark.parametrize("url,params", [
    (um.ASOS_URL, {"serviceKey": SECRET}),                              # 기상청: 키가 serviceKey 에
    (um.DATAHUB_URL.format(api="x", key=SECRET), {}),                    # 제주데이터허브: 키가 주소 경로에
], ids=["asos", "datahub"])
def test_api_error_hides_key(monkeypatch, capsys, handler, url, params):
    def fake_get(u, timeout, params):
        with httpx.Client(transport=httpx.MockTransport(handler)) as c:
            return c.get(u, params=params)
    monkeypatch.setattr(um.httpx, "get", fake_get)
    with pytest.raises(SystemExit) as e:
        um.get_json("API", url, 3, params)
    out = capsys.readouterr()
    assert SECRET not in str(e.value) + out.out + out.err
    assert str(e.value).startswith("API ")


# ───────── 국가별 외국인 (2026-12-23 추가) ─────────
def _api(rows):
    return lambda api, a, b: [{"dtYearMonth": ym.replace("-", ""), "nationality": n, "visitorCnt": str(v)} for ym, n, v in rows]


def test_country_rows_match_db_names(monkeypatch):
    """API 이름을 DB 이름·대륙에 맞추고, 범위 밖 달은 빼고, 외국인 합 = 나라 합."""
    monkeypatch.setattr(um, "datahub_rows", _api([
        ("2026-11", "중국", 100), ("2026-11", "싱가포르", 5), ("2026-11", "아시아-기타", 7),
        ("2026-11", "미국", 20), ("2026-11", "서구-기타", 9), ("2026-12", "중국", 1)]))
    rows = um.country_rows(["2026-11"])
    got = {(r["region_group"], r["country"]): r["visitors"] for r in rows}
    assert got == {("아시아", "중국"): 100, ("아시아", "싱가폴"): 5, ("아시아", "기타"): 7,
                   ("서구등", "미국"): 20, ("서구등", "기타"): 9}
    monkeypatch.setattr(um, "datahub_rows", lambda api, a, b: [{"dtYearMonth": "202611", "visitPurpose": "개별여행", "visitorCnt": "1000"}])
    v = um.visitor_rows(["2026-11"], {}, rows)[0]
    assert (v["domestic_visitors"], v["foreign_visitors"], v["total_visitors"]) == (1000, 141, 1141)


def test_country_rows_unknown_name_stops(monkeypatch):
    """처음 보는 나라 이름이면 넣지 않고 멈춤 (합계가 조용히 틀어지지 않게)."""
    monkeypatch.setattr(um, "datahub_rows", _api([("2026-11", "몽골", 3)]))
    with pytest.raises(SystemExit) as e:
        um.country_rows(["2026-11"])
    assert "몽골" in str(e.value)
