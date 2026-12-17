# 제주 계절별 관광현황 대시보드

제주 계절별 관광 흐름을 보여주는 5페이지 대시보드. 계절(봄·여름·가을·겨울)을 고르면 배경 사진과 모든 수치가 함께 바뀜.

- 자료 기간: **2018.01.01 – 2026.10.31 (월별)**
- 기본 계절: **오늘 날짜의 계절** (3–5월 봄 / 6–8월 여름 / 9–11월 가을 / 12–2월 겨울)

## 페이지

| 파일 | 메뉴 | 내용 |
|---|---|---|
| `index.html` | (로고 클릭) | 메인 — 계절 요약, 월별 입도객 곡선·월평균기온, 연안·비연안 방문자, Top 3 관광지 (API 연결) |
| `when.html` | 언제 왐서 | 보기 탭 4개(기관 질문 · 4계절 흐름 · 이 계절 흐름 · 이 계절 안에서): Q1 비수기·Q2 회복·Q11 날씨 충격·그래서·AI 자리 (최글라라 v3·API) |
| `who.html` | 누게 오맨 | 내국인·외국인 구성, 방문 목적별 계절 지수, 크루즈 (API 연결 · 김경철 와이어프레임·API) |
| `spend.html` | 뭐에 쓰젠 | 업종별 계절 지수, 1인당 소비, 물가 반영 소비 변화 (API 연결 · 김경철 와이어프레임·API) |
| `where.html` | 어디 감나 | 보기 탭 5개(지도 · 지역 변화 · 특화·연령 · 4계절 비교 · 날씨 × 유형): 지도(핀·읍면 이름을 누르면 지역 살펴보기), Q7·Q9·Q12 (최글라라 v3·API) |

## 폴더 구조

```
jeju-dashboard/
├─ index.html · when.html · who.html · spend.html · where.html
├─ assets/
│  ├─ css/
│  │  ├─ base.css   ← 모든 페이지 공통 (색·유리 효과·상단 바·배경·애니메이션)
│  │  ├─ main.css   ← 메인 페이지 전용
│  │  ├─ sub.css    ← 메뉴 4개 페이지 공통 (유리 타일 레이아웃)
│  │  └─ charts.css ← 스크롤 구역 차트 (누게 오맨·뭐에 쓰젠)
│  ├─ js/
│  │  ├─ icons.js   ← 아이콘 모음 (<use href="#i-이름">)
│  │  ├─ data.js    ← ★ 모든 수치가 모여 있는 파일
│  │  ├─ common.js  ← 계절 선택·배경 전환·메뉴 표시 (모든 페이지)
│  │  ├─ api.js     ← 팀 백엔드(FastAPI) 부르기 (서버 주소·캐시·시간 초과)
│  │  ├─ main.js    ← 메인 페이지 그리기 (API 연결됨)
│  │  ├─ sub.js     ← 메뉴 4개 페이지 공통 (타일 부품·배치·계절 전환)
│  │  ├─ charts.js  ← 차트 모음 JejuCharts (막대·점·폭포·AI 인사이트 칸)
│  │  └─ pages/     ← ★ 페이지별 내용 (담당자가 자기 파일만 수정)
│  │     ├─ season_kit.js ← 언제 왐서·어디 감나 공통 (계산·차트·보기 탭, 최글라라)
│  │     ├─ when.js   ← 언제 왐서 (API 연결됨)
│  │     ├─ who.js    ← 누게 오맨 (API 연결됨)
│  │     ├─ spend.js  ← 뭐에 쓰젠 (API 연결됨)
│  │     └─ where.js  ← 어디 감나 (API 연결됨)
│  └─ img/          ← 계절 사진 4장, logo.svg
```

## 실행 방법 (VS Code)

1. VS Code에서 `jeju-dashboard` 폴더 열기
2. 확장 프로그램 **Live Server** 설치 → `index.html` 우클릭 → **Open with Live Server**
3. 저장할 때마다 브라우저가 자동으로 새로고침됨

> 파일을 더블클릭해서 열어도 동작하지만, Live Server로 여는 쪽이 수정 확인이 편함.

## 실제 데이터(API) 보기

1. 백엔드 서버 켜기 (저장소의 `backend/` 폴더에서): `uvicorn app.main:app --reload` → http://127.0.0.1:8000/docs 에서 API 확인
2. Live Server로 `when.html` 열기 → 화면 아래에 **"실제 데이터 · 팀 DB"**라고 나오면 연결된 것
3. 서버가 꺼져 있으면 `data.js` 예시값으로 그리고, 아래에 "서버에 연결되지 않아 예시값을 보여 줍니다"라고 나옴
4. 서버 주소가 다르면 페이지 주소 뒤에 `?api=http://주소:포트`를 붙임

## 내 페이지에 API 붙이기 (팀원용)

`assets/js/pages/when.js`가 예시임. 내 페이지 파일(`pages/who.js` 등)에서 3가지만 하면 됨.

```js
// 1) load: 필요한 API를 부름 (계절 키 → 한글 이름은 JejuAPI.ko(key))
function load(key) {
  return JejuAPI.get('/api/season/summary', { season: JejuAPI.ko(key) })
    .then(function (rows) { return { summary: rows }; });
}

// 2) tiles: data 가 있으면 API 값으로, null 이면(서버 꺼짐) data.js 예시값으로 타일을 만듦
function tiles(s, data) {
  if (!data) return fallback(s);
  return [ P.kpi('users', '제목', '값', '단위', '설명'), /* ... */ ];
}

// 3) 등록
JejuSub.page('who', { load: load, tiles: tiles });
```

- 타일 = `{ col: 칸 수(12칸 중), row: '줄', cls, html: 함수 }`, 1줄째는 숫자 카드(KPI), 2~3줄은 그래프
- 부품: `P.kpi` 숫자 카드, `P.vbars` 세로 막대, `P.hbars` 가로 막대, `P.head` 제목, `P.empty` 연결 예정 자리
- 4줄부터 더 넣고 싶으면 `JejuSub.page('who', { load, tiles, long: true })` → 첫 화면(1~3줄)은 그대로, 4줄부터는 유리 박스 안에서 스크롤 (누게 오맨·뭐에 쓰젠이 사용)
- 계절 버튼을 누를 때마다 `load`가 다시 불림 (같은 주소는 기억해 두므로 두 번째부터는 바로 그려짐)

## 수치 바꾸기

- API가 연결되지 않은 페이지의 수치는 **와이어프레임 예시값**임 (`assets/js/data.js`). 서버가 꺼졌을 때도 이 값을 씀.
- 월별 기온(`monthlyTemp`)은 서버가 꺼졌을 때만 쓰는 예시값 (연결되면 `/api/weather/jeju/monthly` 최근 3년 평균).
- 점선 타일(“데이터 연결 예정”)은 `assets/js/pages/페이지.js`의 `P.empty('제목', '/api/주소')` 부분을 실제 차트로 바꾸면 됨.

## 계절 동작

- 처음 열면 오늘 날짜의 계절이 보임. 자동으로 계절이 바뀌지 않고, 상단 계절 버튼을 눌렀을 때만 바뀜.
- 배경 사진은 드론 샷처럼 천천히 움직임 (속도·폭은 `assets/css/base.css`의 `drone`에서 조절).
- 주소 뒤에 `?season=summer`(spring / summer / autumn / winter)를 붙이면 그 계절로 시작.
- 계절을 고른 뒤 상단 메뉴로 이동하면 고른 계절이 유지됨.


> 언제 왐서·어디 감나는 백엔드를 켜야 화면이 나와요. 서버가 꺼졌을 때 쓰는 값(`season_sd*.js`)은 DB 추출 데이터라 GitHub에 올리지 않았어요 (지도 해안선 모양도 그 파일에 있어서, 없으면 섬 윤곽 없이 표시).
