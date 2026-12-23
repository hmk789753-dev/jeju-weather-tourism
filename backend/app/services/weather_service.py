"""날씨 API 계산 (2026-12-23 최글라라, ORM 전환). DB를 모르고, 읽어 온 평균값의 반올림만 맞춥니다."""
from collections.abc import Iterable

from app.services.visitor_service import rounded

KEYS = {"year_month", "station_count"}   # 반올림하지 않는 칸


def jeju_monthly(rows: Iterable[dict]) -> list[dict]:
    """관측소 4곳 평균을 소수 1자리로 (DB의 ROUND 와 같은 반올림)."""
    return [{k: v if k in KEYS else rounded(v, 1) for k, v in r.items()} for r in rows]
