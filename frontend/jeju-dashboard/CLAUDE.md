# CLAUDE.md — 작업 규칙 (Claude Code용)

## 프로젝트
- 제주 계절별 관광현황 대시보드. 정적 HTML/CSS/JS, 프레임워크·빌드 도구 없음.
- 사용자는 개발 초보(부트캠프 수강생). 변경 이유를 짧고 쉽게 설명할 것.
- 화면 문구는 한국어. 메뉴 이름은 제주어 그대로 유지: 언제 왐서 / 누게 오맨 / 뭐에 쓰젠 / 어디 감나.

## 디자인 규칙 (유지할 것)
- 기준 화면 1357×871. 모든 크기는 `calc(N*var(--u))` 사용 (px 직접 쓰지 않기).
- 리퀴드 글래스: 반투명 흰색 그라데이션 + `backdrop-filter: blur() saturate()`. 불투명 흰 카드·진한 그림자·보라색 금지.
- 유리 카드 기본 스타일은 `base.css`의 `.card`.
- 메뉴 4개 페이지는 **큰 유리 박스(`.panel.card`) 1개만** 사용. 안쪽 섹션(`.tile`)은 배경 없이 구분선(`sepL`/`sepT`)으로만 나눔. 섹션마다 유리 박스를 따로 만들지 말 것.
- 글자색은 흰색. 계절 강조색은 `--accent` (base.css의 `.stage[data-season=…]`).
- 데스크톱은 한 화면에 고정(스크롤 없음), 860px 이하에서 한 줄 스크롤 + 하단 메뉴.
  - 예외: 페이지 정의에 `long: true`를 주면 첫 화면(1~3줄)은 그대로 두고 4줄부터 유리 박스 안에서 스크롤 (누게 오맨·뭐에 쓰젠). 차트는 `charts.js`(`JejuCharts`) 사용.

## 코드 구조
- 실제 수치는 팀 백엔드 API(`backend/`, 기본 `http://127.0.0.1:8000`)에서 받음. API 호출은 `api.js`의 `JejuAPI.get(path, params)`로만 (fetch 직접 쓰지 않기).
- 예시값·서버가 꺼졌을 때 쓰는 값은 `assets/js/data.js`의 `window.JEJU`에. 다른 파일에 숫자 하드코딩하지 않기.
- **서버 오류 때는 예시값** (2026-12-22 팀 결정): `api.js`가 서버에 연결되지 않거나 5xx면 `assets/js/api_example.js`(API 응답 저장본)에서 같은 주소의 값을 돌려주고, `<html class="api-demo">`로 아래 출처 줄(`.foot`, `.sub-foot`)을 숨김. 화면이 새 API를 부르면 `frontend/tools/api_example_urls.txt`에 주소를 추가하고 `python -X utf8 frontend/tools/make_api_example.py`로 저장본을 다시 만들 것 (직접 고치지 않기). 저장본은 기본 기간(2023.03~2026.02) 값뿐이라, 다른 기간을 고른 상태에서 서버가 꺼지면 기본 기간으로 다시 열고 기간 버튼 아래에 '저장된 예시값 (기간)'을 표시함 (12-23 리뷰).
- 계절은 **오늘 날짜의 계절이 기본**이고, 사용자가 계절 버튼을 눌렀을 때만 바뀜. 시간이 지나면 자동으로 계절이 넘어가는 기능은 넣지 않음.
- 분석 기간은 상단 기간 달력(`period.js`, `JejuPeriod.range` = null이면 기본 최근 3년). 자료 기간은 **2020.01.01 ~ 2026.10.31로 통일**(2026-12-21, 데이터 관리 최글라라). 메인은 연도 달력, 메뉴 4개 페이지는 **월 달력만**(일 선택 없음, 2026-12-21 강사 피드백). 고른 달은 `JejuPeriod.picked`({a,b} 'YYYY-MM'), 메뉴 페이지의 `range`는 **고른 달 그대로**(계절·1년으로 늘리지 않음), 메인(연도 달력)만 계절 단위. 기간 밖 자료로 비교하지 않음(기간 처음 → 끝). 코로나 = 2020~2023. 주소 `?from=&to=`로 유지, 적용 시 새로고침. 기간을 받는 API에는 `api.js`가 `start`·`end`를 자동으로 붙이므로 페이지에서 직접 붙이지 않기.
- 화면에 HTML을 넣을 때는 `dom.js`의 `JejuDom.set(요소, 글자)`만 사용(`innerHTML`·`insertAdjacentHTML`·`onclick=` 쓰지 않기). 서버에서 받은 이름은 `JejuDom.esc()`로 감싸기. API 주소·파일 이름은 화면에 쓰지 않기.
- 계절 변경은 `common.js`의 `JejuApp.onSeason(fn)`으로 받음. 메인은 `main.js` 마지막에 `JejuApp.start()`, 하위 페이지는 `JejuSub.page()`가 대신 호출.
- 하위 페이지 내용은 `assets/js/pages/페이지.js`에서 `JejuSub.page('페이지', { load(key), tiles(s, data) })`로 등록. `data`가 null이면(서버 꺼짐) data.js 예시값으로 그릴 것.
- 타일 = `{ col, row, cls, html(s) }`. 12칸 그리드, 3행(KPI 1행 + 2행). 부품은 `sub.js`의 `JejuSub.parts`.
- 공통 상단 바(로고·계절 버튼·메뉴)는 5개 HTML에 똑같이 들어 있음 → 바꿀 때 5개 파일 모두 수정.
- 아이콘 추가는 `icons.js`에 `<symbol id="i-이름" viewBox="0 0 24 24">` 추가.

## 배경 사진
- 배경은 드론 샷 효과(`base.css`의 `@keyframes drone`)로 천천히 움직임. 움직임 줄이기 설정(prefers-reduced-motion)에서는 멈춤.
- `assets/img/jeju-*.jpg`는 원본에서 한 번만 변환한 파일(품질 94). 수정 작업 중 다시 저장·압축하지 말 것.
- 더 선명하게 하려면 원본(가로 2560px 이상)을 같은 이름으로 교체.

## 확인
- 수정 후 4계절 모두(`?season=spring|summer|autumn|winter`)와 모바일 폭(390px)에서 겹침이 없는지 확인.
