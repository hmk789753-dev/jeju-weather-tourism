"""팀 분석 자료 범위 (2026-12-21 최글라라).

자료는 2020-01 ~ 2026-10 의 월별 자료만 씁니다 (강사 피드백: 자료 없는 구간은 막고, 월 자료를 날로 쪼개지 않음).
이 범위 밖을 요청하면 422 "자료 없음" — 화면 달력도 같은 범위만 고르게 합니다(period.js).
내 라우터(analysis · weather · insights · season_trend)가 씁니다. 다른 라우터도 가져다 쓸 수 있습니다.
"""
from fastapi import HTTPException

from app.common import check_range

DATA_START, DATA_END = "2020-01", "2026-10"
DATA_START_YEAR, DATA_END_YEAR = 2020, 2026


def check_month_range(start: str, end: str) -> None:
    """start ≤ end 이고 2020-01 ~ 2026-10 안인지. 아니면 422."""
    check_range(start, end)
    if start < DATA_START or end > DATA_END:
        raise HTTPException(status_code=422, detail=f"자료 없음: 기간은 {DATA_START} ~ {DATA_END} 안에서 골라 주세요.")


def check_two_years(start: str, end: str) -> None:
    """같은 월끼리 비교하려면 24개월 이상이어야 함. 아니면 422."""
    (y1, m1), (y2, m2) = (map(int, x.split("-")) for x in (start, end))
    if (y2 - y1) * 12 + (m2 - m1) + 1 < 24:
        raise HTTPException(status_code=422, detail="같은 월끼리 비교하려면 기간이 24개월 이상이어야 합니다.")
