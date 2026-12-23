"""관광지 창 API 응답 모양 (2026-12-22 최글라라). GET /api/season/spot — 어디 감나 지도에서 관광지 기호를 눌렀을 때."""
from typing import Any

from pydantic import BaseModel


class SpotResponse(BaseModel):
    name: str
    season: str
    kind: str | None = None
    region_name: str | None = None
    sigungu: str | None = None
    search: int | None = None          # 고른 계절·기간 검색 수 합계 (연령 전체)
    rank: int | None = None            # 같은 계절·기간 제주 전체 관광지 중 검색 순위
    spot_count: int | None = None
    by_season: dict[str, dict[str, Any]] = {}   # 계절마다 검색 수·순위 (어느 계절에 뜨나)
    by_age: list[dict[str, Any]] = []            # 연령대마다 순위·검색 수
    yearly: list[dict[str, Any]] = []            # 계절연도마다 순위
    center: dict[str, Any] | None = None         # 내비 동선 중심 관광지 Top 100: 평균 순위·든 달
    monthly: list[dict[str, Any]] = []           # 달마다 검색 수 · 동선 중심 순위 · 그 지역 기온·강수량
