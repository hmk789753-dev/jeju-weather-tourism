"""여러 라우터가 함께 쓰는 파라미터 규칙 (팀 공통 키: year_month, region_name)."""
from typing import Annotated

from fastapi import HTTPException, Query

YEAR_MONTH_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"

# 기획서의 분석 기간 (고정)
DEFAULT_START = "2021-01"
DEFAULT_END = "2025-12"

YearMonth = Annotated[str, Query(pattern=YEAR_MONTH_PATTERN, examples=["2025-08"])]
StartMonth = Annotated[
    str, Query(pattern=YEAR_MONTH_PATTERN, description="시작 연월 (포함)", examples=[DEFAULT_START])
]
EndMonth = Annotated[
    str, Query(pattern=YEAR_MONTH_PATTERN, description="끝 연월 (포함)", examples=[DEFAULT_END])
]
RegionName = Annotated[
    str | None, Query(description="읍면동 이름 (제주 43개)", examples=["노형동"])
]


def check_range(start: str, end: str) -> None:
    if start > end:
        raise HTTPException(status_code=422, detail="start 가 end 보다 늦습니다.")
