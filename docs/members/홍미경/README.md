# 홍미경 진행 상황

- **담당:** 지역 관련 데이터 모음 관리
- **브랜치 / 코드 폴더:** `hong` / `region/`
- **DB 테이블:** `visitor_island_monthly`, `visitor_island_daily`, `beach_info`, `beach_visitor_yearly`, `visitjeju_place`, `marine_visitor_monthly`, `marine_visitor_region_yearly`, `marine_region_coastal_type`

## 진행 기록 (최근 날짜가 위)

| 날짜 | 한 일 | 다음 할 일 | 막힌 점 / 도움 필요 |
|---|---|---|---|
| 2026-12-11 | main에 프로젝트 뼈대 생성 (팀원 폴더, 회고·회의록 양식, 협업 규칙) / 정리·업로드 코드를 `region/`으로 옮겨 hong 브랜치에 커밋 | | |
| 2026-12-10 | 연안(해양관광) 방문자 3개 테이블 업로드 (한국관광 데이터랩, 2018-12~2026-11) / `visitjeju_place` 읍면동을 좌표(행정동 경계) 기준으로 재판정, `adm_cd` 추가 / 2026 해수욕장 이용객 추가(보도 수치 5곳) / 중문색달해변 읍면동 정정(중문동 → 예래동) | | `visitjeju_place` 읍면동 빈칸 3건 (좌표가 바다) |
| 2026-12-09 | 입도 관광객(월·일), 해수욕장, VISIT JEJU 여행장소 정리 후 팀 DB 업로드 | | |

## 데이터 정리 메모
- `visitjeju_place.region_name`은 **좌표 기준**입니다. 주소는 사용자 입력이라 좌표와 어긋나는 경우가 많습니다.
- 데이터랩 zip 파일 이름의 기간은 실제 내용과 다를 수 있습니다. 파일 안의 `기준년월`로 확인하세요.
- `beach_visitor_yearly`의 2026년은 언론 보도 수치(반올림, 12곳 중 5곳)입니다 (`is_approx` 열).
