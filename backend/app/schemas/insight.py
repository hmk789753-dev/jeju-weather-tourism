"""AI 인사이트 응답 모양 (2026-12-21 최글라라). season.py · season_trend.py 의 AI 해설도 같은 모양을 씀."""
from typing import Any

from pydantic import BaseModel


class InsightResult(BaseModel):
    summary: str
    risks: list[str]
    actions: list[str]
    parsed: bool
    truncated: bool = False   # #13 AI 답이 잘려 끝난 문장·항목만 살렸는지


class Insight(BaseModel):
    topic: str
    params: dict[str, Any]
    data: dict[str, Any]
    prompt: str
    result: InsightResult | None
    is_mock: bool | None
    facts: list[str] | None = None   # 프롬프트에 넣은 근거 숫자 (화면에 함께 표시)
