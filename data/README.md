# data

데이터 파일은 **각자 PC에만** 둡니다. 이 폴더는 `README.md`를 빼고 GitHub에 올라가지 않습니다 (`.gitignore`).

## 폴더 나누는 법 (권장)

```
data/
├─ raw/        # 내려받은 원본 그대로 (수정 금지)
└─ processed/  # 정리한 결과 (DB에 올리기 전 확인용)
```

## 정리 규칙
- 원본은 고치지 않고, 정리는 코드로 합니다 (코드는 각 담당 폴더 `weather/` `region/` `spending/` `rentcar/`에).
- 정리한 데이터는 팀 DB(`jeju_db`)에 올려서 공유합니다. 파일을 주고받지 않습니다.
- 공통 키
  - `year_month`: `YYYY-MM` 문자열 (예: `2025-08`)
  - `region_name`: 행정 읍면동 이름만 (예: `노형동`, 제주 43개, `region_weather_station` 테이블 목록과 같아야 함)

## 데이터 출처·적재 방식
- 최글라라가 적재한 테이블(날씨, 제주관광빅데이터플랫폼 21개, 데이터랩 2024~2026 소비)의 출처와 다시 실행하는 방식(임시표 → UPSERT)은 [`etl/README.md`](../etl/README.md)
- 김경철이 적재한 테이블(데이터랩 야간관광·관광소비·외래객·읍면동 성연령, 카드)의 원본 위치(`data/raw/spending/`)·정제·적재 순서는 [`spending/README.md`](../spending/README.md)
