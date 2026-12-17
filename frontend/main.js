// =====================================================
// 제주 계절별 관광현황 - 메인 페이지 (와이어프레임)
// 숫자 출처: data/ 폴더 CSV의 2021~2025 평균
//  - 입도객: jeju_visitors_monthly.csv
//  - 연안/비연안: jeju_marine_visitors_monthly.csv
//  - 인기 관광지: jeju_popular_spots_monthly.csv (연령대 '전체')
// 날씨 값은 아직 DB 연결 전이라 '--' 로 둠
// 나중에 FastAPI 연결하면 아래 SEASON_DATA 대신 fetch로 받아오면 됨
// =====================================================

// ===== 1. 데이터 =====

// 계절별 강조 색
const SEASON_COLOR = {
  '봄': '#B5376E',
  '여름': '#1D67AE',
  '가을': '#B0540E',
  '겨울': '#475569',
};

// 계절별 데이터
// visitors: 월평균 입도객, vsAvg: 연평균 대비, coastal/inland: 월평균 방문객(만 명)
// top: [관광지 이름, 검색 비중 %] 1~5위
const SEASON_DATA = {
  '봄': {
    visitors: '112.0만', vsAvg: '+0.4%', foreign: '7.0%', foreignN: '8.1만',
    coastal: 1305, inland: 456, months: [3, 4, 5],
    top: [['함덕해수욕장', 8.2], ['성산일출봉', 8.1], ['협재해수욕장', 6.4], ['오설록티뮤지엄', 5.1], ['이호테우해변', 4.6]],
    weatherNote: '벚꽃·유채 개화 시기, 황사·미세먼지 일수, 일교차를 함께 표시함',
  },
  '여름': {
    visitors: '120.6만', vsAvg: '+8.2%', foreign: '8.5%', foreignN: '10.6만',
    coastal: 1371, inland: 482, months: [6, 7, 8],
    top: [['함덕해수욕장', 8.8], ['협재해수욕장', 7.4], ['성산일출봉', 6.1], ['이호테우해변', 5.0], ['곽지해수욕장', 4.8]],
    weatherNote: '장마 시작·종료일(weather_monsoon), 폭염일수, 열대야일수, 태풍 영향을 강조함',
  },
  '가을': {
    visitors: '115.4만', vsAvg: '+3.5%', foreign: '7.7%', foreignN: '9.0만',
    coastal: 1327, inland: 468, months: [9, 10, 11],
    top: [['성산일출봉', 7.6], ['함덕해수욕장', 7.6], ['협재해수욕장', 6.6], ['새별오름', 5.2], ['이호테우해변', 5.0]],
    weatherNote: '맑은 날 수(일조시간), 가을 태풍, 억새철 기온을 함께 표시함',
  },
  '겨울': {
    visitors: '98.1만', vsAvg: '-12.0%', foreign: '5.5%', foreignN: '5.5만',
    coastal: 1134, inland: 435, months: [12, 1, 2],
    top: [['성산일출봉', 8.5], ['함덕해수욕장', 6.5], ['협재해수욕장', 5.7], ['오설록티뮤지엄', 5.4], ['카멜리아힐', 5.0]],
    weatherNote: '강풍(평균 풍속), 최저기온, 한라산 적설·결항 가능일을 강조함',
  },
};

// 관광지 위치 (지도 박스 안의 % 좌표) + 읍면동
const SPOT_POS = {
  '성산일출봉':     { x: 93.4, y: 35.0, area: '성산읍' },
  '함덕해수욕장':   { x: 63.2, y: 16.7, area: '조천읍' },
  '협재해수욕장':   { x: 15.5, y: 49.1, area: '한림읍' },
  '오설록티뮤지엄': { x: 21.1, y: 68.3, area: '안덕면' },
  '이호테우해변':   { x: 39.2, y: 26.6, area: '이호동' },
  '곽지해수욕장':   { x: 22.7, y: 36.8, area: '애월읍' },
  '새별오름':       { x: 28.5, y: 55.2, area: '애월읍' },
  '카멜리아힐':     { x: 30.0, y: 71.8, area: '안덕면' },
};

// 라벨이 다른 표시와 겹쳐서 점 왼쪽에 붙일 관광지
const LABEL_LEFT = ['이호테우해변', '오설록티뮤지엄', '성산일출봉'];

// 기상 관측소 4곳
const STATIONS = [
  { name: '제주', x: 47.7, y: 23.0 },
  { name: '고산', x: 7.0, y: 70.9 },
  { name: '성산', x: 86.7, y: 50.7 },
  { name: '서귀포', x: 51.7, y: 81.3 },
];

// 날씨 카드 (값은 DB 연결 후 채움, field 는 DB 컬럼 이름)
const WEATHER_ITEMS = [
  { label: '평균기온', value: '--.- ℃', field: 'avg_temp_c' },
  { label: '강수량', value: '--- mm', field: 'rain_mm' },
  { label: '강수일수', value: '-- 일', field: 'rain_days' },
  { label: '평균 풍속', value: '-.- m/s', field: 'avg_wind_ms' },
  { label: '폭염·열대야', value: '-- / -- 일', field: 'heatwave_days' },
  { label: '불쾌지수', value: '--', field: 'discomfort_index' },
];

// 월별 입도객 평균 (만 명, 1~12월)
const MONTHLY_VISITORS = [94.2, 94.4, 97.1, 115.9, 122.9, 119.3, 121.2, 121.3, 107.5, 124.9, 113.7, 105.6];

// 막대 길이 기준값 (이 값이 100%)
const MAX_SPOT_PCT = 9;        // 인기 관광지 검색 비중 %
const MAX_REGION_MAN = 1400;   // 연안/비연안 방문객 (만 명)
const MAX_MONTH_MAN = 130;     // 월별 입도객 (만 명)
const MONTH_CHART_PX = 160;    // 월별 차트 막대 최대 높이

// ===== 2. 작은 도우미 함수 =====

// 숫자 → '1,371만' 형식
function toMan(n) {
  return n.toLocaleString('ko-KR') + '만';
}

// id로 요소 찾아 글자 넣기
function setText(id, text) {
  document.getElementById(id).textContent = text;
}

// ===== 3. 화면 그리기: 계절이 바뀔 때마다 실행 =====

function render(season) {
  const d = SEASON_DATA[season];

  // 1) 계절 색 바꾸기 (CSS 변수 --accent)
  document.documentElement.style.setProperty('--accent', SEASON_COLOR[season]);

  // 2) 계절 버튼 선택 표시
  document.querySelectorAll('.season-btn').forEach((btn) => {
    const on = btn.dataset.season === season;
    btn.classList.toggle('active', on);
    btn.setAttribute('aria-pressed', on);
  });

  // 3) 계절 이름이 들어가는 곳
  document.querySelectorAll('.js-season-name').forEach((el) => { el.textContent = season; });

  // 4) KPI 카드
  setText('kpi-visitors', d.visitors);
  setText('kpi-vs-avg', d.vsAvg);
  setText('kpi-foreign', d.foreign);
  setText('kpi-foreign-n', d.foreignN);
  setText('kpi-coastal', toMan(d.coastal));
  setText('kpi-inland', toMan(d.inland));
  setText('kpi-top1', d.top[0][0]);
  setText('kpi-top1-pct', d.top[0][1].toFixed(1) + '%');

  // 5) 날씨 패널
  document.getElementById('weather-grid').innerHTML = WEATHER_ITEMS.map((w) => `
    <div class="weather-item">
      <span class="muted small">${w.label}</span>
      <strong>${w.value}</strong>
      <code>${w.field}</code>
    </div>`).join('');
  setText('weather-note', d.weatherNote);
  // 기온 막대는 자리만 잡아 둔 예시 높이 (DB 연결 후 실제 기온으로 바꿈)
  document.getElementById('temp-bars').innerHTML = d.months.map((m, i) => `
    <div class="mini-col">
      <div class="mini-bar" style="height:${30 + i * 10}px"></div>
      <span>${m}월</span>
    </div>`).join('');

  // 6) 지도 마커 (이전 마커 지우고 새로 그림)
  const map = document.getElementById('map');
  map.querySelectorAll('.station, .spot').forEach((el) => el.remove());

  STATIONS.forEach((st) => {
    map.insertAdjacentHTML('beforeend', `
      <div class="station" style="left:${st.x}%; top:${st.y}%">
        <i></i><span>${st.name} --℃</span>
      </div>`);
  });

  d.top.forEach(([name], i) => {
    const p = SPOT_POS[name];
    const leftClass = LABEL_LEFT.includes(name) ? ' left' : '';
    map.insertAdjacentHTML('beforeend', `
      <div class="spot${leftClass}" style="left:${p.x}%; top:${p.y}%">
        <span>${i + 1}. ${name}</span><i></i>
      </div>`);
  });

  // 7) 관광 정보: 인기 관광지 Top 5
  document.getElementById('spot-list').innerHTML = d.top.map(([name, pct], i) => `
    <li>
      <div class="spot-row">
        <span>${i + 1}. ${name} <em>· ${SPOT_POS[name].area}</em></span>
        <strong>${pct.toFixed(1)}%</strong>
      </div>
      <div class="track"><div class="fill" style="width:${pct / MAX_SPOT_PCT * 100}%"></div></div>
    </li>`).join('');

  // 8) 연안 vs 비연안
  document.getElementById('bar-coastal').style.width = (d.coastal / MAX_REGION_MAN * 100) + '%';
  document.getElementById('bar-inland').style.width = (d.inland / MAX_REGION_MAN * 100) + '%';
  setText('val-coastal', toMan(d.coastal));
  setText('val-inland', toMan(d.inland));

  // 9) 월별 입도객 차트 (선택 계절의 달 강조)
  document.getElementById('month-chart').innerHTML = MONTHLY_VISITORS.map((v, i) => {
    const month = i + 1;
    const on = d.months.includes(month) ? ' on' : '';
    return `
      <div class="month-col">
        <span class="val">${v}</span>
        <div class="month-bar${on}" style="height:${v / MAX_MONTH_MAN * MONTH_CHART_PX}px"></div>
        <span>${month}월</span>
      </div>`;
  }).join('');
}

// ===== 4. 계절 버튼 클릭 연결 =====

document.querySelectorAll('.season-btn').forEach((btn) => {
  btn.addEventListener('click', () => render(btn.dataset.season));
});

// 처음 열면 '여름' 화면으로 시작
render('여름');
