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
