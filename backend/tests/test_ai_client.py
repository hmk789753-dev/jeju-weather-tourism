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
    monkeypatch.setattr(ai_client, "health", lambda: True)

    def fake_post(url, headers, json, timeout):
        sent.update(url=url, headers=headers, json=json)
        return FakeResponse(200, {"result": "[MOCK] hello"})

    monkeypatch.setenv("AI_TEAM_TOKEN", "team9")
    monkeypatch.setattr(ai_client.httpx, "post", fake_post)
    assert ai_client.generate("hello") == "[MOCK] hello"
    assert sent["url"].endswith("/ai/generate")
    assert sent["headers"] == {"X-Team-Token": "team9"}
    assert sent["json"] == {"prompt": "hello" + ai_client.SHORT_RULE}


@pytest.mark.parametrize("second, want", [
    (FakeResponse(200, {"result": '{"summary": "두 번째는 온전해요.", "actions": []}'}), "두 번째는 온전해요."),
    (FakeResponse(500, {"detail": "x"}), "첫 문장이에요."),   # 다시 물은 게 실패하면 첫 답의 끝난 문장
])
def test_generate_asks_once_more_when_cut(monkeypatch, second, want):
    # #13: 잘린 답이면 한 번만 다시 물음
    answers = [FakeResponse(200, {"result": '{"summary": "첫 문장이에요. 두 번째는 중간에'}), second]
    monkeypatch.setattr(ai_client, "ANSWERS", {})
    monkeypatch.setattr(ai_client, "health", lambda: True)
    monkeypatch.setenv("AI_TEAM_TOKEN", "x")
    monkeypatch.setattr(ai_client.httpx, "post", lambda *a, **k: answers.pop(0))
    assert ai_client.parse_ai_result(ai_client.generate("q"))["summary"] == want and answers == []


def test_generate_errors(monkeypatch):
    monkeypatch.setattr(ai_client, "health", lambda: True)
    monkeypatch.setenv("AI_TEAM_TOKEN", "")
    with pytest.raises(HTTPException) as e:
        ai_client.generate("x")
    assert e.value.status_code == 503

    monkeypatch.setenv("AI_TEAM_TOKEN", "wrong")
    monkeypatch.setattr(ai_client.httpx, "post", lambda *a, **k: FakeResponse(401, {"detail": "x"}))
    with pytest.raises(HTTPException) as e:
        ai_client.generate("x")
    assert e.value.status_code == 502 and e.value.detail == ai_client.AI_OFF   # 이유(401)는 로그에만

    def down(*a, **k):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(ai_client.httpx, "post", down)
    with pytest.raises(HTTPException) as e:
        ai_client.generate("x")
    assert e.value.status_code == 502


def test_generate_checks_health_first(monkeypatch):
    # 꺼진 서버에는 질문을 보내지 않고 바로 안내
    def boom(*a, **k):
        raise AssertionError("꺼진 서버에 질문을 보내면 안 됨")

    monkeypatch.setenv("AI_TEAM_TOKEN", "team9")
    monkeypatch.setattr(ai_client, "health", lambda: False)
    monkeypatch.setattr(ai_client.httpx, "post", boom)
    with pytest.raises(HTTPException) as e:
        ai_client.generate("x")
    assert e.value.status_code == 503 and e.value.detail == ai_client.AI_OFF


def test_health_waits_about_three_seconds(monkeypatch):
    # 연결과 읽기를 따로 세므로 둘을 더해 3초를 넘지 않게
    seen = {}
    monkeypatch.setattr(ai_client, "AI_BASE_URL", "http://ai.test")
    monkeypatch.setattr(ai_client.httpx, "get", lambda url, timeout: seen.update(t=timeout) or FakeResponse(200, {}))
    assert ai_client.health() is True
    assert seen["t"].connect + seen["t"].read <= 3


def test_generate_empty_answer_is_error(monkeypatch):
    # 답이 비었는데 로딩만 끝나는 경우 → 빈 칸 대신 안내
    monkeypatch.setenv("AI_TEAM_TOKEN", "team9")
    monkeypatch.setattr(ai_client, "health", lambda: True)
    monkeypatch.setattr(ai_client.httpx, "post", lambda *a, **k: FakeResponse(200, {"result": "  "}))
    with pytest.raises(HTTPException) as e:
        ai_client.generate("x")
    assert e.value.status_code == 502


def test_parse_empty_summary_is_error():
    with pytest.raises(HTTPException) as e:
        ai_client.parse_ai_result('{"summary": "", "risks": [], "actions": []}')
    assert e.value.status_code == 502 and e.value.detail == ai_client.AI_OFF


def test_no_address_means_off(monkeypatch):
    # .env 에 AI_BASE_URL 이 없으면 어디에도 요청하지 않고 안내만
    monkeypatch.setenv("AI_TEAM_TOKEN", "team9")
    monkeypatch.setattr(ai_client, "AI_BASE_URL", "")
    assert ai_client.health() is False
    with pytest.raises(HTTPException) as e:
        ai_client.generate("x")
    assert e.value.status_code == 503 and e.value.detail == ai_client.AI_OFF


def test_same_question_reuses_full_answer(monkeypatch):
    calls = []
    full, cut = '{"summary": "겨울에 줄었어요.", "actions": []}', '{"summary": "첫 문장이에요. 두 번째는'
    monkeypatch.setenv("AI_TEAM_TOKEN", "team9")
    monkeypatch.setattr(ai_client, "health", lambda: True)
    monkeypatch.setattr(ai_client.httpx, "post", lambda url, headers, json, timeout: calls.append(1) or FakeResponse(200, {"result": cut if json["prompt"].startswith("cut") else full}))
    assert ai_client.generate("a") == full and ai_client.generate("cut") == cut
    monkeypatch.setattr(ai_client, "health", lambda: False)   # 그 뒤 AI 서버가 멈춤
    assert ai_client.generate("a") == full and len(calls) == 3   # a 한 번 + 잘린 답이라 두 번, 그 뒤는 받아 둔 답
    with pytest.raises(HTTPException):
        ai_client.generate("cut")                                 # 잘린 답은 기억하지 않음


def test_again_asks_new_answer(monkeypatch):
    # 화면의 '다시 받기': 기억한 답이 있어도 새로 묻고, 그 뒤로는 새 답을 기억함
    answers = [f'{{"summary": "{n} 답이에요.", "actions": []}}' for n in ("첫", "새")]
    monkeypatch.setattr(ai_client, "_ask", lambda prompt: answers.pop(0))
    first = ai_client.generate("a")
    assert ai_client.generate("a") == first and len(answers) == 1
    new = ai_client.generate("a", again=True)
    assert new != first and answers == [] and ai_client.generate("a") == new


def test_unverified_numbers():
    facts = ["겨울 월평균 1,020,345명, 전년 대비 -17.2%", "외국인 비중 11.0%", "카드 매출 35.4억 원", "비 오는 달 r -0.60, 2024 → 2025"]
    ok = {"summary": "2025년 겨울 월평균 102만 명으로 17% 줄었고 외국인은 11%예요.", "risks": ["매출 35억 원"], "actions": ["2가지를 하세요"]}
    assert ai_client.unverified(ok, facts) == []
    bad = {"summary": "외국인이 25% 늘었어요.", "risks": [], "actions": ["25% 할인", "3만 명 유치"]}
    assert ai_client.unverified(bad, facts) == ["25%", "3만 명"]


@pytest.mark.parametrize("fact, answer, want", [
    ("입도객 12명", "12명이에요", []),
    ("입도객 12명", "12%예요", ["12%"]),                        # 숫자는 같아도 단위가 다름 (강사님 예)
    ("비중 +2.5%p", "2.5% 늘었어요", ["2.5%"]),                 # %p 와 % 는 다름
    ("비 온 날 12일, 검색 12위", "12% 줄었어요", ["12%"]),       # 날수·순위를 비율로 바꿔 말함
    ("상관 r 0.60, 2025년", "0.6% 줄었고 2025명", ["0.6%", "2025명"]),   # 단위 없는 숫자·연도
    ("해변·바다 26.2→22.3%", "26.2%에서 22.3%로", []),          # 단위가 뒤에만 적힌 근거
    ("1인당 25.1만 → 24.0만 원", "25만 원에서 24만 원", []),
    ("세화해수욕장 ×4.77", "4.8배 더 찾아요", []),
    ("같은 달 2,224억", "2,224억 원", []),
    ("같은 달 2억", "2% 늘었어요", ["2%"]),
    ("평균기온 7.9℃", "평균 7.9도", []),                        # 말만 다르고 같은 단위
    ("비 온 날 12.0일(같은 달 평균 13.0일)", "비 온 날이 20일로 평소 13일보다 많았어요", ["20일"]),   # 날 수도 확인
    ("비 온 날 월 12일", "비 온 날이 월 15일이에요", ["15일"]),    # '월 15일' = 한 달에 15일
    ("일조시간 150.2시간", "일조시간 150시간, 99시간", ["99시간"]),
    ("비 온 날 12일", "12시간 내렸어요", ["12시간"]),
    ("비 온 날 10→12일", "10일에서 12일로", []),
    ("입도객 3만 명", "1일 평균 3만 명, 3월 5일부터 2박 3일 상품", []),   # 날짜 · 여행 일정 · '1일 평균' 은 자료의 날 수가 아님
    ("입도객 3만 명", "24시간 운영, 주 5일 개방, 7일 전 예약, 3시간 코스, 3일 이내 안내", []),   # 할 일 제안에 쓰는 말
    ("비 온 날 12일", "비가 15일 왔고 제주 20일 전체, 99시간", ["15일", "20일", "99시간"]),        # 자료를 말하는 날 수·시간은 그대로 확인
    ("봄 5~10 일교차", "비 온 날 5일", ["5일"]),              # '~10 일교차' 의 '일' 은 날 수가 아님 (PAIR 도 같은 기준)
])
def test_unverified_checks_unit(fact, answer, want):
    # 2026-12-23 강사 피드백 2-4: 숫자만 보지 말고 단위까지
    assert ai_client.unverified({"summary": answer, "risks": [], "actions": []}, [fact]) == want


def test_long_rule_falls_back_to_short_rule_when_cut(monkeypatch):
    # 긴 답을 부탁했다가 잘리면 두 번째는 짧은 규칙으로 물음
    asked, answers = [], ['{"summary": "끝난 문장이에요. 잘린', '{"summary": "짧은 답", "actions": []}']
    monkeypatch.setattr(ai_client, "_ask", lambda p: asked.append(p) or answers.pop(0))
    assert ai_client.parse_ai_result(ai_client.generate("긴 질문", " 길게"))["summary"] == "짧은 답"
    assert asked == ["긴 질문 길게", "긴 질문" + ai_client.SHORT_RULE]
