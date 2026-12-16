"""교육용 AI 서버(강사 PC) 호출과 응답 정리.

- 주소: .env 의 AI_BASE_URL (기본 http://172.18.31.50:8001). 같은 내부망(172.18.31.x)에서만 닿습니다.
- 인증: .env 의 AI_TEAM_TOKEN 을 X-Team-Token 헤더로 보냅니다. 토큰은 브라우저 코드에 넣지 않습니다.
- 팀 프롬프트 규칙: 첫 줄에 역할, 원본 행 대신 집계값만, JSON 한 개로만 답하게, JSON이 아니면 parsed=false.
"""
import json
import os
import re

import httpx
from fastapi import HTTPException

from app.db import connect  # noqa: F401  (.env 를 먼저 읽게 하려고 import)
from app.logging_setup import logger

AI_BASE_URL = os.getenv("AI_BASE_URL", "http://172.18.31.50:8001").rstrip("/")
AI_TIMEOUT_SEC = float(os.getenv("AI_TIMEOUT_SEC", "60"))

OUTPUT_RULE = (
    '반드시 JSON 한 개로만 답해. 다른 글은 쓰지 마.\n'
    '{"summary": "핵심 해설 3~4문장", "risks": ["주의할 점", ...], "actions": ["관광업계·여행자를 위한 제안", ...]}'
)


def generate(prompt: str) -> str:
    """프롬프트를 보내고 AI가 만든 문장을 돌려줍니다. 실패하면 502/503."""
    token = os.getenv("AI_TEAM_TOKEN", "").strip()
    if not token:
        raise HTTPException(status_code=503, detail=".env 의 AI_TEAM_TOKEN 이 비어 있습니다 (팀 토큰 team1~team6).")
    try:
        res = httpx.post(
            f"{AI_BASE_URL}/ai/generate",
            headers={"X-Team-Token": token},
            json={"prompt": prompt},
            timeout=AI_TIMEOUT_SEC,
        )
    except httpx.HTTPError as e:
        logger.error("AI 서버 연결 실패 %s: %s", AI_BASE_URL, e)
        raise HTTPException(
            status_code=502,
            detail=f"AI 서버({AI_BASE_URL})에 연결하지 못했습니다. 내 PC IP가 172.18.31.x인지, 서버가 켜져 있는지 확인하세요.",
        ) from e
    if res.status_code == 401:
        raise HTTPException(status_code=502, detail="팀 토큰이 올바르지 않습니다(401). .env 의 AI_TEAM_TOKEN 확인")
    if res.status_code != 200:
        logger.error("AI 서버 응답 %s: %s", res.status_code, res.text[:300])
        raise HTTPException(status_code=502, detail=f"AI 서버가 오류를 돌려줬습니다({res.status_code}).")
    return str(res.json().get("result", ""))


def parse_ai_result(text: str) -> dict:
    """AI 답에서 JSON을 꺼냅니다. 실패하면 원문을 summary 에 넣고 parsed=false."""
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if match:
        try:
            data = json.loads(match.group(0))
            if isinstance(data, dict) and "summary" in data:
                return {
                    "summary": str(data.get("summary", "")),
                    "risks": [str(x) for x in data.get("risks", []) or []],
                    "actions": [str(x) for x in data.get("actions", []) or []],
                    "parsed": True,
                }
        except json.JSONDecodeError:
            pass
    return {"summary": text, "risks": [], "actions": [], "parsed": False}


def health() -> bool:
    try:
        return httpx.get(f"{AI_BASE_URL}/health", timeout=3).status_code == 200
    except httpx.HTTPError:
        return False
