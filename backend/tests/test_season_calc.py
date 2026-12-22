"""계절 계산 규칙 테스트 — DB 없이 돕니다 (test_season.py 는 DB가 없으면 파일째 건너뛰어서 여기로 옮김, 2026-12-22)."""
from app.services.season_calc import season_range, season_year


def test_season_year_rule():
    """겨울 = 12월 + 다음 해 1·2월, 연도는 12월이 속한 해 (기상청 방식)."""
    assert season_year(2025, 1) == 2024 and season_year(2025, 2) == 2024
    assert season_year(2024, 12) == 2024 and season_year(2025, 3) == 2025
    assert season_range(2024, "겨울") == ("2024-12", "2025-02")
    assert season_range(2025, "가을") == ("2025-09", "2025-11")
