"""교육용 AI 서버(강사 PC) 호출과 응답 정리.

- 주소: .env 의 AI_BASE_URL. 코드·문서에는 주소를 적지 않습니다 (공개 저장소, 2026-12-22 강사 피드백). 강의실 내부망에서만 닿습니다.
- 인증: .env 의 AI_TEAM_TOKEN 을 X-Team-Token 헤더로 보냅니다. 토큰은 브라우저 코드에 넣지 않습니다.
- 부르는 순서: 같은 질문의 답이 있으면 그것 → 서버가 살아 있는지 확인(3초) → 켜져 있을 때만 질문(최대 AI_TIMEOUT_SEC 초).
- 답이 중간에 잘렸으면 한 번만 다시 물음 (#13).
- 오류가 나면 화면에는 AI_OFF 문구만, 자세한 이유(주소·토큰·상태 코드)는 로그에만 남깁니다.
- 팀 프롬프트 규칙: 첫 줄에 역할, 원본 행 대신 집계값만, JSON 한 개로만 답하게, JSON이 아니면 parsed=false.
"""
import json
import os
import re
import time

import httpx
from fastapi import HTTPException

from app.db import connect  # noqa: F401  (.env 를 먼저 읽게 하려고 import)
from app.logging_setup import logger

AI_BASE_URL = os.getenv("AI_BASE_URL", "").strip().rstrip("/")
AI_TIMEOUT_SEC = float(os.getenv("AI_TIMEOUT_SEC", "60"))
HEALTH_TIMEOUT = httpx.Timeout(2, connect=1)   # 연결 1초 + 읽기 2초 = 약 3초. timeout=3 은 연결과 읽기를 따로 세어 6초까지 갈 수 있음 (2026-12-23 강사 피드백)
AI_OFF = "지금은 AI 해설을 받을 수 없습니다. 잠시 후 다시 이용해 주세요."

# #13: AI 서버 답이 약 1,000자에서 잘려 JSON이 깨짐 → 답 길이를 줄이게 함 (summary 2~3문장, 항목 최대 3개·60자 이내)
OUTPUT_RULE = (
    '반드시 JSON 한 개로만 답해. 다른 글은 쓰지 마. 전체 500자 이내로 짧게.\n'
    '{"summary": "핵심 해설 2~3문장(200자 이내)", "risks": ["주의할 점 (최대 3개, 각 60자 이내)"], "actions": ["할 일 제안 (최대 3개, 각 60자 이내)"]}'
)

# 2026-12-23 실제 서버로 확인(#13): 답이 100~380자에서도 끊김. 한 번에 쓸 수 있는 양을 생각하는 데 먼저 쓰는 것으로 보임
#   → 모든 질문 끝에 붙임. 붙이기 전 8번 중 4번 잘림, 붙인 뒤 14번 중 1번 잘림
SHORT_RULE = "\n\n아주 중요: 계산 과정 없이 바로 JSON만. summary는 2문장, 120자 이내."
RETRY_WITHIN_SEC = 25   # 첫 답이 이보다 오래 걸렸으면 다시 묻지 않음 (화면이 90초까지만 기다림)


# 같은 프롬프트(= 같은 화면·계절·기간·질문·근거 숫자)의 온전한 답을 기억해 둠. 백엔드를 끄면 지워짐 (2026-12-22 강사 피드백 5장)
#   → 시연 때 다시 기다리지 않고, AI 서버가 멈춰도 이미 받은 답은 보여 줌. 잘리거나 모양이 틀린 답은 기억하지 않음
ANSWERS: dict[str, str] = {}
MAX_ANSWERS = 200


def _state(text: str) -> str:
    """답의 상태: 온전 / 잘림 / 이상 (JSON 이 아니거나 해설이 빈 답)"""
    try:
        r = parse_ai_result(text)
    except HTTPException:
        return "이상"
    return "잘림" if r["truncated"] else "온전" if r["parsed"] else "이상"


def _remember(prompt: str, text: str) -> None:
    if _state(text) == "온전":
        if len(ANSWERS) >= MAX_ANSWERS:
            ANSWERS.pop(next(iter(ANSWERS)))   # 가장 먼저 넣은 것부터 버림
        ANSWERS[prompt] = text


def generate(prompt: str, rule: str = SHORT_RULE, again: bool = False) -> str:
    """프롬프트를 보내고 AI가 만든 문장을 돌려줍니다. 꺼져 있거나 토큰·주소가 없으면 503, 답이 잘못되면 502.
    rule = 질문 끝에 붙이는 길이 규칙. 긴 답을 받다가 잘리면 두 번째는 늘 SHORT_RULE 로 짧게 물음
    again = 화면의 '다시 받기': 기억한 답을 쓰지 않고 새로 물음. 새 답이 온전하면 그 답을 기억함"""
    if not again and prompt in ANSWERS:
        return ANSWERS[prompt]
    t0 = time.monotonic()
    text = _ask(prompt + rule)
    if _state(text) == "잘림" and time.monotonic() - t0 < RETRY_WITHIN_SEC:
        logger.warning("AI 답이 잘려(%d자) 한 번 더 물음", len(text))
        try:
            again = _ask(prompt + SHORT_RULE)
            if _state(again) == "온전":
                text = again
        except HTTPException:   # 두 번째가 실패하면 첫 답의 끝난 문장이라도 보여 줌
            pass
    _remember(prompt, text)
    return text


def _ask(prompt: str) -> str:
    """AI 서버에 한 번 묻기"""
    token = os.getenv("AI_TEAM_TOKEN", "").strip()
    if not token:
        logger.error("AI 토큰 없음: .env 의 AI_TEAM_TOKEN 이 비어 있습니다")
        raise HTTPException(status_code=503, detail=AI_OFF)
    if not AI_BASE_URL:
        logger.error("AI 서버 주소 없음: .env 의 AI_BASE_URL 이 비어 있습니다")
        raise HTTPException(status_code=503, detail=AI_OFF)
    if not health():   # 꺼진 서버에 60초씩 기다리지 않게
        logger.error("AI 서버 응답 없음 %s (켜져 있는지, 같은 내부망인지 확인)", AI_BASE_URL)
        raise HTTPException(status_code=503, detail=AI_OFF)
    try:
        res = httpx.post(
            f"{AI_BASE_URL}/ai/generate",
            headers={"X-Team-Token": token},
            json={"prompt": prompt},
            timeout=AI_TIMEOUT_SEC,
        )
    except httpx.HTTPError as e:
        logger.error("AI 서버 연결 실패 %s: %s", AI_BASE_URL, e)
        raise HTTPException(status_code=502, detail=AI_OFF) from e
    if res.status_code == 401:
        logger.error("AI 서버 401: 팀 토큰이 올바르지 않음 (.env 의 AI_TEAM_TOKEN 확인)")
        raise HTTPException(status_code=502, detail=AI_OFF)
    if res.status_code != 200:
        logger.error("AI 서버 응답 %s: %s", res.status_code, res.text[:300])
        raise HTTPException(status_code=502, detail=AI_OFF)
    try:
        text = str(res.json().get("result") or "")
    except ValueError:   # JSON 이 아닌 답
        text = ""
    if not text.strip():   # 답이 비었는데 로딩만 끝나 빈 칸이 되는 것 방지
        logger.error("AI 서버가 빈 답을 돌려줌: %s", res.text[:300])
        raise HTTPException(status_code=502, detail=AI_OFF)
    return text


JSON_STR = r'"((?:[^"\\]|\\.)*)"'   # 끝 따옴표까지 온전한 JSON 문자열 하나


def _unq(s: str) -> str:
    try:
        return json.loads(f'"{s}"')
    except json.JSONDecodeError:
        return s


def _sentences(s: str) -> str:
    """끝까지 쓰지 못한 문장은 버리고, 마침표(다./요./. 등)로 끝난 문장까지만."""
    m = re.match(r"(.*[.!?。])", s, re.DOTALL)
    return m.group(1).strip() if m else ""


def salvage(text: str) -> dict | None:
    """잘린 JSON(#13)에서 살릴 수 있는 것만 꺼냄: 끝난 summary(또는 그 안의 끝난 문장들), 끝까지 쓴 risks·actions 항목."""
    m = re.search(r'"summary"\s*:\s*"', text)
    if not m:
        return None
    rest = text[m.end() - 1:]
    whole = re.match(JSON_STR, rest)
    if whole:
        summary = _unq(whole.group(1))
    else:   # summary 자체가 잘림 → 끝난 문장까지, 문장이 하나도 안 끝났으면 쓴 데까지 + '…'
        part = rest[1:].replace('\\"', '"').rstrip('\\')
        summary = _sentences(part) or (part.strip() + "…" if part.strip() else "")

    def items(key: str) -> list[str]:
        k = re.search(rf'"{key}"\s*:\s*\[', text)
        if not k:
            return []
        body = text[k.end():]
        end = body.find("]")
        body = body if end < 0 else body[:end]
        return [_unq(x) for x in re.findall(JSON_STR, body)]   # 끝 따옴표가 없는(잘린) 항목은 빠짐

    if not summary:
        return None
    return {"summary": summary, "risks": items("risks"), "actions": items("actions"), "parsed": True, "truncated": True}


def parse_ai_result(text: str) -> dict:
    """AI 답에서 JSON을 꺼냅니다. 잘린 JSON 이면 끝난 문장·항목만 살리고 truncated=true,
    그래도 안 되면 원문을 summary 에 넣고 parsed=false."""
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if match:
        try:
            data = json.loads(match.group(0))
            if isinstance(data, dict) and "summary" in data:
                if not str(data["summary"] or "").strip():   # 모양은 맞는데 해설이 빈 답 → 빈 칸 대신 안내
                    logger.error("AI 답의 summary 가 비어 있음")
                    raise HTTPException(status_code=502, detail=AI_OFF)
                return {
                    "summary": str(data.get("summary", "")),
                    "risks": [str(x) for x in data.get("risks", []) or []],
                    "actions": [str(x) for x in data.get("actions", []) or []],
                    "parsed": True,
                    "truncated": False,
                }
        except json.JSONDecodeError:
            pass
    saved = salvage(cleaned)
    if saved:
        logger.warning("AI 답이 잘려 JSON을 못 읽음(%d자) → 끝난 문장·항목만 사용", len(text))
        return saved
    return {"summary": text, "risks": [], "actions": [], "parsed": False, "truncated": False}


# 단위가 붙은 숫자만 확인 (연도·월·순위·'2가지' 는 제외)
# 날 수(비 온 날 12일)와 시간(일조 150시간)도 봄 (2026-12-23)
UNIT = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(만|억)?\s*(%p|%|배|명|원|회|건|대|℃|도|mm|m/s|시간|일(?!조|교차))")
NOT_DAYS = re.compile(r"(?:\d월|박|(?<!제)주)\s*$")   # '3월 5일'(날짜) · '2박 3일' · '주 5일' 의 '일' 은 자료의 날 수가 아님. '월 12일'(한 달에 12일)은 날 수라 확인함
# 할 일 제안에 쓰는 말: '24시간 운영' · '7일 전 예약' · '3시간 코스' 는 자료의 숫자가 아니라 뺌 (2026-12-23 리뷰)
PLAN = re.compile(r"\s*(?:전(?!체|년|국)|이내|코스|일정|여행|체험|투어|운영|영업|개방|이용권|패스)")
# 근거에서 '26.2→22.3%', '25.1만 → 24.0만 원', '5~10%' 처럼 단위를 뒤에만 적은 앞 숫자
PAIR = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(만|억)?\s*(?:→|~|–)\s*[+-]?(?=(\d[\d,]*(?:\.\d+)?)\s*(만|억)?\s*(%p|%|배|명|원|회|건|℃|도|mm|m/s|시간|일(?!조|교차)))")
TIMES = re.compile(r"×\s*(\d[\d,]*(?:\.\d+)?)")   # '×4.77' = 4.77배
BARE = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(만|억)(?!\s*(?:명|원|회|건))")   # '2,224억' 처럼 단위를 줄여 적은 근거 → 사람·돈·횟수로만 인정
SCALE = {"만": 1e4, "억": 1e8, None: 1.0, "": 1.0}
SAME_UNIT = {"도": "℃"}   # 쓰는 말만 다르고 같은 단위


def unverified(result: dict, facts: list[str]) -> list[str]:
    """AI 답에 나온 숫자 중 근거 문장에서 찾지 못한 것 (화면에 '확인 필요'로 표시).

    숫자와 단위가 모두 같아야 통과합니다: 근거가 12명인데 답이 12%면 '확인 필요' (2026-12-23 강사 피드백).
    반올림한 숫자는 같은 것으로 봅니다."""
    val = lambda n, u: float(n.replace(",", "")) * SCALE[u]  # noqa: E731
    unit = lambda x: SAME_UNIT.get(x, x)  # noqa: E731
    known = [(val(n, u), unit(x)) for f in facts for n, u, x in UNIT.findall(f)]
    known += [(val(n, u or (u2 if x in "명원" else "")), unit(x)) for f in facts for n, u, _, u2, x in PAIR.findall(f)]
    known += [(val(n, None), "배") for f in facts for n in TIMES.findall(f)]
    known += [(val(n, u), x) for f in facts for n, u in BARE.findall(f) for x in "명원회건"]
    out: list[str] = []
    for text in [result["summary"], *result["risks"], *result["actions"]]:
        for m in UNIT.finditer(text):
            n, u, x = m.groups()
            if x == "일" and (n == "1" or NOT_DAYS.search(text[:m.start()])):   # '1일 평균' 은 단위라 뺌
                continue
            if x in ("일", "시간") and PLAN.match(text, m.end()):
                continue
            half = 0.5 * 10 ** -len(n.partition(".")[2]) * SCALE[u] + 1e-9   # 적은 자릿수에서 반올림할 때 생기는 차이
            if not any(unit(x) == ku and abs(val(n, u) - k) <= half for k, ku in known) and m.group(0) not in out:
                out.append(m.group(0))
    return out


def health() -> bool:
    """AI 서버가 살아 있는지 약 3초 안에 확인."""
    if not AI_BASE_URL:
        return False
    try:
        return httpx.get(f"{AI_BASE_URL}/health", timeout=HEALTH_TIMEOUT).status_code == 200
    except httpx.HTTPError:
        return False
