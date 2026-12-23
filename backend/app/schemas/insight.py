"""AI 인사이트 응답 모양 (2026-12-21 최글라라). season.py · season_trend.py 의 AI 해설도 같은 모양을 씀."""
from typing import Any

from pydantic import BaseModel


class InsightResult(BaseModel):
    summary: str
    risks: list[str]
    actions: list[str]
    parsed: bool
    truncated: bool = False   # #13 AI 답이 잘려 끝난 문장·항목만 살렸는지
    unverified: list[str] = []   # 답에 나왔지만 근거 문장에서 찾지 못한 숫자 (화면에 '확인 필요')
    basis: list[int] | None = None   # AI가 해설에 쓴 근거 번호 (언제 왐서·어디 감나·누게 오맨·뭐에 쓰젠)


class Insight(BaseModel):
    topic: str
    params: dict[str, Any]
    data: dict[str, Any]
    prompt: str
    result: InsightResult | None
    is_mock: bool | None
    facts: list[str] | None = None   # 프롬프트에 넣은 근거 숫자 (화면에 함께 표시)
    evidence: list[dict[str, Any]] | None = None   # 근거 카드: 번호·문장·'그래프 보기'로 갈 칸 제목
    period: dict[str, Any] | None = None   # 분석 기간 · 비교 계절
