"""서비스 — 계산·판단 담당. SQL도 HTTP도 모릅니다 (리포지토리가 준 값을 받아 결과만 돌려줌).

예외 3개(spot_service · correlation_service · season_analysis_service)는 DB 세션을 받아 리포지토리 함수에 넘깁니다. 이때도 SQL은 쓰지 않습니다.
"""
