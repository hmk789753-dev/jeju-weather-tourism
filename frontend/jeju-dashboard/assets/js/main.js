/* ─────────────────────────────────────────────────────────────
   메인 대시보드(index.html) 화면 그리기
   · 데이터: 팀 백엔드 API — 하위 페이지와 같은 '최근 3년'(/api/season/when 의 recent, 2023–2025) 평균. 상단 기간 달력(period.js)으로 기간을 고르면 그 기간 평균
       /api/season/when           월별 입도객 (dom 내국인 · fgn 외국인) → 월별 곡선, 계절 월평균, 외국인 비율
       /api/weather/jeju/monthly  제주 월 날씨 (관측소 4곳 평균) → 월평균기온 줄
       /api/region/marine/monthly 연안 유형별 월 방문자 → 연안·비연안 월 방문자
       /api/season/spots          계절 검색 Top 3 관광지 (카드를 누르면 detail.js 가 자세한 내용)
   · 서버가 꺼져 있으면 data.js 예시값으로 그림 (아래 fallback)
   ───────────────────────────────────────────────────────────── */
(function () {
  var D = JEJU;
  var $ = function (id) { return document.getElementById(id); };
  var use = function (n) { return '<svg class="ic"><use href="#i-' + n + '"/></svg>'; };
  var fmt = function (n) { return Math.round(n).toLocaleString('ko-KR'); };
  var f1 = function (n) { return n.toFixed(1); };
  var KIND_ICON = { '해변·바다': 'wave', '오름·산': 'mount', '숲·정원·자연': 'leaf', '테마·실내': 'grid' };
  var foot = document.querySelector('.foot'), fhead = document.querySelector('.fhead span');
  var FOOT_DEMO = foot.innerHTML, FHEAD_DEMO = fhead.textContent;

  /* ── API → 화면용 숫자 (계절과 무관한 부분: 한 번만 계산) ── */
  var base = null;   // { live, MV, temp, recent, seasons: { key: {...} } }

  function loadBase() {
    return JejuAPI.get('/api/season/when').then(function (w) {
      // 기간 달력으로 기간을 골랐으면 그 기간, 아니면 최근 3년(연 단위)
      var r = JejuPeriod.range, start = r ? r.start : w.recent[0] + '-01', end = r ? r.end : w.recent[1] + '-12';
      // 고른 기간 안 자료만 받음 (2026-12-21 규칙: 기간 밖 자료로 채우지 않음)
      var from = start;
      return Promise.all([
        JejuAPI.get('/api/weather/jeju/monthly', { start: from, end: end }),
        JejuAPI.get('/api/region/marine/monthly', { start: from, end: end })
      ]).then(function (r) { return build(w, r[0], r[1], start, end); });
    });
  }

  // 1~12월 평균 (rows 중 lo~hi 연월, pick(row) 값을 달마다 평균)
  // 기간 안에 자료가 없는 달은 기간 앞쪽에서 그 달의 가장 최근 값으로 채우고, filled 에 그 연월을 남김
  function byMonth(rows, ymKey, pick, lo, hi, filled) {
    var sum = [], cnt = [], prev = [];
    rows.forEach(function (r) {
      var ym = r[ymKey].slice(0, 7), m = +ym.slice(5) - 1;
      var v = pick(r); if (v == null || ym > hi) return;
      if (ym < lo) { if (!prev[m] || ym > prev[m].ym) prev[m] = { ym: ym, v: v }; return; }
      sum[m] = (sum[m] || 0) + v; cnt[m] = (cnt[m] || 0) + 1;
    });
    var out = [];
    for (var i = 0; i < 12; i++) {
      if (cnt[i]) out.push(sum[i] / cnt[i]);
      else if (prev[i]) { out.push(prev[i].v); if (filled && filled.indexOf(prev[i].ym) < 0) filled.push(prev[i].ym); }
      else out.push(NaN);
    }
    return out;
  }

  function build(w, weather, marine, y0, y1) {   // y0·y1 = 평균 낼 첫·끝 연월 ('2023-01')
    var filled = [];   // 자료가 없어 앞선 해 값으로 채운 달 (입도객 기준)
    var tot = byMonth(w.monthly, 'ym', function (r) { return r.dom + r.fgn; }, y0, y1, filled);
    var fgn = byMonth(w.monthly, 'ym', function (r) { return r.fgn; }, y0, y1);
    var MV = tot.map(function (v) { return +(v / 10000).toFixed(1); });
    var temp = byMonth(weather, 'year_month', function (r) { return r.avg_temp_c; }, y0, y1);
    // 연안 = 연안 도시 + 연안 어촌 (같은 달끼리 먼저 더함), 비연안 = 비연안
    var mm = {};
    marine.forEach(function (r) {
      var o = mm[r.year_month] = mm[r.year_month] || { year_month: r.year_month, coastal: 0, inland: 0 };
      if (r.visitor_group === '연안 도시' || r.visitor_group === '연안 어촌') o.coastal += r.total_visitors;
      if (r.visitor_group === '비연안') o.inland += r.total_visitors;
    });
    var mrows = Object.keys(mm).map(function (k) { return mm[k]; });
    var coastal = byMonth(mrows, 'year_month', function (r) { return r.coastal; }, y0, y1);
    var inland = byMonth(mrows, 'year_month', function (r) { return r.inland; }, y0, y1);
    var yearAvg = tot.reduce(function (a, v) { return a + v; }, 0) / 12;
    var avg = function (arr, ms) { return ms.reduce(function (a, m) { return a + arr[m - 1]; }, 0) / ms.length; };

    var seasons = {};
    D.seasonOrder.map(function (k) {
      var ms = D.seasons[k].months, v = avg(tot, ms), f = avg(fgn, ms);
      seasons[k] = {
        visitors: v / 10000,
        vsAvg: (v / yearAvg - 1) * 100,
        foreign: f / v * 100, foreignN: f / 10000,
        coastal: avg(coastal, ms) / 10000, inland: avg(inland, ms) / 10000,
        temp: avg(temp, ms)
      };
    });
    // M: 1~12월 평균 원값 (큰 카드 자세히 보기 detail.js 에서 달별 구성으로 씀)
    return { live: true, MV: MV, temp: temp, recent: w.recent, seasons: seasons, filled: filled.sort(),
      M: { tot: tot, fgn: fgn, coastal: coastal, inland: inland } };
  }

  function fallback() {
    var seasons = {};
    D.seasonOrder.forEach(function (k) {
      var s = D.seasons[k];
      seasons[k] = { visitors: s.visitors, vsAvg: parseFloat(s.vsAvg), foreign: s.foreign, foreignN: s.foreignN, coastal: s.coastal, inland: s.inland };
    });
    return { live: false, MV: D.monthlyVisitors, temp: D.monthlyTemp, seasons: seasons };
  }

  /* ── 월별 곡선 · 기온 줄 (계절과 무관 — 데이터가 정해지면 한 번만 그림) ── */
  var MY = [];
  function drawChart(B) {
    var MV = B.MV, hi = Math.max.apply(null, MV), lo = Math.min.apply(null, MV);
    var top = hi + (hi - lo) * 0.1, bot = lo - (hi - lo) * 0.25;
    // 차트 y좌표 (viewBox 0 0 835 230) — 값 bot~top 을 y 200~50으로 변환
    MY = MV.map(function (v) { return 200 - (v - bot) / (top - bot) * 150; });

    // 곡선 path 생성 (Catmull-Rom → 베지어)
    var W = 835 / 12, P = MY.map(function (y, i) { return [(i + .5) * W, y]; });
    P.unshift([0, MY[0]]); P.push([835, MY[11]]);
    var d = 'M' + P[0][0] + ',' + P[0][1].toFixed(1);
    for (var i = 0; i < P.length - 1; i++) {
      var p0 = P[Math.max(i - 1, 0)], p1 = P[i], p2 = P[i + 1], p3 = P[Math.min(i + 2, P.length - 1)];
      d += ' C' + (p1[0] + (p2[0] - p0[0]) / 6).toFixed(1) + ',' + (p1[1] + (p2[1] - p0[1]) / 6).toFixed(1) +
           ' ' + (p2[0] - (p3[0] - p1[0]) / 6).toFixed(1) + ',' + (p2[1] - (p3[1] - p1[1]) / 6).toFixed(1) +
           ' ' + p2[0].toFixed(1) + ',' + p2[1].toFixed(1);
    }
    document.querySelectorAll('.wline').forEach(function (el) { el.setAttribute('d', d); });
    $('wfill').setAttribute('d', d + ' L835,230 L0,230 Z');

    var t = '', m = '';
    for (var k = 0; k < 12; k++) {
      t += '<div class="t" style="--i:' + k + '">' + use(D.monthlyIcon[k]) + '<b>' + Math.round(B.temp[k]) + '°</b></div>';
      m += '<span style="--i:' + k + '" data-m="' + (k + 1) + '">' + (k + 1) + '월</span>';
    }
    $('temps').innerHTML = t; $('days').innerHTML = m;

    if (B.live) {
      var yr = JejuPeriod.range ? JejuPeriod.text() : B.recent[0] + '–' + B.recent[1];
      fhead.textContent = '위: 월평균기온 · 아래: ' + yr + ' 월평균 입도객';
      var gap = (B.filled || []).map(function (ym) { return +ym.slice(5) + '월'; }).join('·');
      foot.hidden = false;
      foot.textContent = '실제 데이터 · 팀 DB (API ' + JejuAPI.base + ') · ' + (JejuPeriod.range ? '기간 ' : '최근 3년 ') + yr + ' 평균' +
        (gap ? ' · ' + gap + '은 기간 안에 자료가 없어 ' + B.filled.map(function (ym) { return ym.replace('-', '.'); }).join('·') + ' 값' : '') +
        ' · 관광지는 검색 수 기준(방문객 수 아님)';
    } else {
      fhead.textContent = FHEAD_DEMO;
      foot.hidden = true;   // 2026-12-22 팀 결정: 오류 때는 예시값만, 아래 출처 줄은 숨김
    }
  }

  function bandsFor(months) {
    var s = months.slice().sort(function (a, b) { return a - b; }), groups = [], g = [s[0]];
    for (var k = 1; k < s.length; k++) { if (s[k] === s[k - 1] + 1) g.push(s[k]); else { groups.push(g); g = [s[k]]; } }
    groups.push(g);
    return groups.map(function (g) {
      return '<div class="band" style="left:' + ((g[0] - 1) / 12 * 100) + '%;width:' + (g.length / 12 * 100) + '%"></div>';
    }).join('');
  }

  /* ── 계절이 바뀔 때마다 그리는 부분 ──
     빨리 보이게 순서대로 (2026-12-23): ① 월별 입도객 추이(drawChart) → ② 제주 계절 평균(drawSeason) → ③ 인기 장소(drawSpots)
     ②는 ③(인기 장소 API)을 기다리지 않고 먼저 그림. 소개 글의 '검색 1위'는 ③이 오면 채움 */
  function blurb(key, B, spots) {
    var s = D.seasons[key], x = B.seasons[key];
    if (B.live) {
      var kind = x.vsAvg >= 5 ? ' 많은 성수기' : x.vsAvg <= -5 ? ' 적은 비수기' : (x.vsAvg >= 0 ? ' 많은' : ' 적은') + ' 편';
      $('blurb').innerHTML = (JejuPeriod.range ? JejuPeriod.text() + ' ' : '최근 3년 ') + '월평균 입도객 <b>' + f1(x.visitors) + '만 명</b>, 연평균보다 ' + f1(Math.abs(x.vsAvg)) + '%' + kind + '입니다. ' +
        (spots && spots[0] ? '검색 1위는 <b>' + spots[0].name + '</b>이고, ' : '') + '평균기온은 ' + f1(x.temp) + '℃입니다.';
    } else {
      $('blurb').innerHTML = s.blurb;
    }
  }

  function drawSeason(key, B) {
    var s = D.seasons[key], x = B.seasons[key];
    var vs = (x.vsAvg > 0 ? '+' : '') + f1(x.vsAvg) + '%';
    blurb(key, B, null);

    $('kLabel').textContent = '제주 · ' + s.ko + ' 평균';
    $('kTrend').textContent = vs;
    $('kVis').innerHTML = f1(x.visitors) + '<i>만 명</i>';
    $('kFor').textContent = f1(x.foreign) + '%'; $('kForN').textContent = '외국인 월 ' + f1(x.foreignN) + '만';
    $('kCoast').textContent = fmt(x.coastal) + '만'; $('kIn').textContent = fmt(x.inland) + '만';

    $('bands').innerHTML = bandsFor(s.months);
    $('dots').innerHTML = s.months.map(function (m, k) {
      return '<div class="dot" style="left:' + ((m - .5) / 12 * 100) + '%;top:' + (MY[m - 1] / 230 * 100) + '%;--k:' + k + '"><span>' + f1(B.MV[m - 1]) + '</span></div>';
    }).join('');
    document.querySelectorAll('#days span').forEach(function (el) {
      el.classList.toggle('on', s.months.indexOf(+el.dataset.m) > -1);
    });
  }

  function drawSpots(key, B, spots) {
    var s = D.seasons[key];
    if (spots) blurb(key, B, spots);
    document.querySelectorAll('.card.row').forEach(function (card, i) {
      var name, sub, icon, val, em;
      if (spots) {
        var t = spots[i];
        name = t.name; sub = (i + 1) + '위 · ' + t.region_name; icon = KIND_ICON[t.kind] || 'pin';
        val = f1(t.search / 10000) + '만'; em = (JejuPeriod.range ? '기간' : '최근 3년') + ' 검색 수 · ' + t.kind;
      } else {
        var a = D.spots[s.top[i][0]];
        name = s.top[i][0]; sub = (i + 1) + '위 · ' + a[0]; icon = a[1];
        val = f1(s.top[i][1]) + '%'; em = '내비 검색 비율';
      }
      card.querySelector('small').textContent = sub;
      card.querySelector('strong').textContent = name;
      card.querySelector('em').textContent = em;
      card.querySelector('use').setAttribute('href', '#i-' + icon);
      card.querySelector('b').textContent = val;
      // 카드를 누르면 자세한 내용(detail.js)이 이 장소 이름으로 자료를 불러옴 (예시값이면 비워 둠)
      card.dataset.name = spots ? t.name : ''; card.dataset.kind = spots ? t.kind : '';
    });
  }

  /* ── 시작: API 를 먼저 불러보고, 실패하면 예시값 ── */
  var ready = loadBase().then(function (B) { return B; }, function (err) {
    console.warn('[main] API 연결 실패 → data.js 예시값으로 그림', err);
    return fallback();
  }).then(function (B) { base = B; drawChart(B); return B; });

  var seq = 0;
  JejuApp.onSeason(function (key) {
    var s = D.seasons[key], my = ++seq;
    // 계절 제목은 바로 바꿈 (숫자는 데이터가 오면)
    $('chip').textContent = s.ko + ' · ' + s.range + ' 관광 날씨';
    $('h1a').textContent = s.h1[0]; $('h1b').textContent = s.h1[1];
    // 인기 장소는 기본 자료(입도객·날씨)를 기다리지 않고 바로 요청 (동시에 받음)
    var spotsP = JejuAPI.get('/api/season/spots', { season: s.ko, limit: 3 })
      .then(function (r) { return r.seasons[s.ko].top; }, function () { return null; });
    ready.then(function (B) {
      if (my !== seq) return;
      drawSeason(key, B);                                   // ② 계절 평균 먼저
      if (!B.live) { drawSpots(key, B, null); return; }     // 서버 꺼짐 → data.js 예시값
      return spotsP.then(function (spots) {                 // ③ 인기 장소는 오는 대로
        if (my === seq) drawSpots(key, B, spots);
      });
    });
  });

  // 큰 카드 자세히 보기(detail.js)가 같은 숫자를 쓰도록 공유
  window.JejuMain = { ready: ready };

  JejuApp.start();
})();
