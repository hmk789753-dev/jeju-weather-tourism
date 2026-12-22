"""교육용 AI 서버(강사 PC) 호출과 응답 정리.

- 주소: .env 의 AI_BASE_URL. 코드·문서에는 주소를 적지 않습니다 (공개 저장소, 2026-12-22 강사 피드백). 강의실 내부망에서만 닿습니다.
- 인증: .env 의 AI_TEAM_TOKEN 을 X-Team-Token 헤더로 보냅니다. 토큰은 브라우저 코드에 넣지 않습니다.
- 부르는 순서: 서버가 살아 있는지 확인(3초) → 켜져 있을 때만 질문(최대 AI_TIMEOUT_SEC 초).
- 오류가 나면 화면에는 AI_OFF 문구만, 자세한 이유(주소·토큰·상태 코드)는 로그에만 남깁니다.
- 팀 프롬프트 규칙: 첫 줄에 역할, 원본 행 대신 집계값만, JSON 한 개로만 답하게, JSON이 아니면 parsed=false.
"""
import json
import os
import re

import httpx
from fastapi import HTTPException

from app.db import connect  # noqa: F401  (.env 를 먼저 읽게 하려고 import)
from app.logging_setup import logger

AI_BASE_URL = os.getenv("AI_BASE_URL", "").strip().rstrip("/")
AI_TIMEOUT_SEC = float(os.getenv("AI_TIMEOUT_SEC", "60"))
AI_OFF = "지금은 AI 해설을 받을 수 없습니다. 잠시 후 다시 이용해 주세요."

# #13: AI 서버 답이 약 1,000자에서 잘려 JSON이 깨짐 → 답 길이를 줄이게 함 (summary 2~3문장, 항목 최대 3개·60자 이내)
OUTPUT_RULE = (
    '반드시 JSON 한 개로만 답해. 다른 글은 쓰지 마. 전체 500자 이내로 짧게.\n'
    '{"summary": "핵심 해설 2~3문장(200자 이내)", "risks": ["주의할 점 (최대 3개, 각 60자 이내)"], "actions": ["할 일 제안 (최대 3개, 각 60자 이내)"]}'
)


def generate(prompt: str) -> str:
    """프롬프트를 보내고 AI가 만든 문장을 돌려줍니다. 꺼져 있거나 토큰·주소가 없으면 503, 답이 잘못되면 502."""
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


def health() -> bool:
    """AI 서버가 살아 있는지 3초 안에 확인."""
    if not AI_BASE_URL:
        return False
    try:
        return httpx.get(f"{AI_BASE_URL}/health", timeout=3).status_code == 200
    except httpx.HTTPError:
        return False
