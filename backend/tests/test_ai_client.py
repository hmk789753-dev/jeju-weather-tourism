"""AI 서버 호출·응답 정리 테스트 (DB·AI 서버 없이 돌아감: httpx 를 가짜로 바꿔 끼움)."""
import httpx
import pytest
from fastapi import HTTPException

from app import ai_client


class FakeResponse:
    def __init__(self, status_code, body):
        self.status_code = status_code
        self._body = body
        self.text = str(body)

    def json(self):
        return self._body


def test_parse_json_answer():
    text = '```json\n{"summary": "비 오면 줄어요", "risks": ["강풍"], "actions": ["실내 코스"]}\n```'
    r = ai_client.parse_ai_result(text)
    assert r == {"summary": "비 오면 줄어요", "risks": ["강풍"], "actions": ["실내 코스"], "parsed": True, "truncated": False}


def test_parse_truncated_answer_keeps_sentences():
    # #13: AI 서버 답이 약 1,000자에서 잘려 JSON 이 깨진 경우 → 원문 JSON 이 아니라 끝난 문장·항목만
    text = ('{"summary": "겨울 입도객은 전년보다 17% 늘었어요. 외국인이 증가를 이끌었어요.", '
            '"risks": ["강풍 날 -3.8%", "비 오는 날 -4.8%"], "actions": ["대만을 비롯해 겨울 개별여행자(FIT)용')
    r = ai_client.parse_ai_result(text)
    assert r["parsed"] is True and r["truncated"] is True
    assert r["summary"] == "겨울 입도객은 전년보다 17% 늘었어요. 외국인이 증가를 이끌었어요."
    assert r["risks"] == ["강풍 날 -3.8%", "비 오는 날 -4.8%"] and r["actions"] == []   # 잘린 항목은 뺌
    assert "{" not in r["summary"]


def test_parse_truncated_inside_summary():
    r = ai_client.parse_ai_result('{"summary": "첫 문장이에요. 두 번째 문장은 중간에')
    assert r["summary"] == "첫 문장이에요." and r["truncated"] is True
    r = ai_client.parse_ai_result('{"summary": "끝나지 않은 첫 문장')
    assert r["summary"] == "끝나지 않은 첫 문장…"


def test_output_rule_asks_short_answer():
    assert "500자" in ai_client.OUTPUT_RULE and "최대 3개" in ai_client.OUTPUT_RULE


def test_parse_mock_answer_falls_back():
    r = ai_client.parse_ai_result("[MOCK] 너는 제주 관광 데이터 분석가야...")
    assert r["parsed"] is False and r["summary"].startswith("[MOCK]") and r["risks"] == []


def test_generate_sends_token(monkeypatch):
    sent = {}

    def fake_post(url, headers, json, timeout):
        sent.update(url=url, headers=headers, json=json)
        return FakeResponse(200, {"result": "[MOCK] hello"})

    monkeypatch.setenv("AI_TEAM_TOKEN", "team9")
    monkeypatch.setattr(ai_client.httpx, "post", fake_post)
    assert ai_client.generate("hello") == "[MOCK] hello"
    assert sent["url"].endswith("/ai/generate")
    assert sent["headers"] == {"X-Team-Token": "team9"}
    assert sent["json"] == {"prompt": "hello"}


def test_generate_errors(monkeypatch):
    monkeypatch.setenv("AI_TEAM_TOKEN", "")
    with pytest.raises(HTTPException) as e:
        ai_client.generate("x")
    assert e.value.status_code == 503

    monkeypatch.setenv("AI_TEAM_TOKEN", "wrong")
    monkeypatch.setattr(ai_client.httpx, "post", lambda *a, **k: FakeResponse(401, {"detail": "x"}))
    with pytest.raises(HTTPException) as e:
        ai_client.generate("x")
    assert e.value.status_code == 502 and "401" in e.value.detail

    def down(*a, **k):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(ai_client.httpx, "post", down)
    with pytest.raises(HTTPException) as e:
        ai_client.generate("x")
    assert e.value.status_code == 502
