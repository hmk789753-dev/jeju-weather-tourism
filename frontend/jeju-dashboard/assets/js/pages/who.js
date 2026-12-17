/* ─────────────────────────────────────────────────────────────
   누게 오맨 (who.html) — 누가 제주에 오나
   · 와이어프레임: frontend/who_what/index.html '누가 오나' 탭 (김경철)
   · 데이터: 팀 백엔드 (backend/app/routers/season.py, 명세 docs/04_API_명세.md '계절' 절)
       /api/visitors/season/trend     계절연도 × 계절 하루 평균 입도객, 외국인 비율, 2019·전년 대비
       /api/visitors/season/segments  집단(방문 목적·여행 형태·연령)별 계절 지수 (그 집단 1년 평균 = 100, 최근 3년)
       /api/visitors/season/cruise    외국인 중 크루즈 승객 (2024~)
   · 서버가 꺼져 있으면 data 가 null → 아래 fallback() 이 data.js 예시값으로 그림
   ───────────────────────────────────────────────────────────── */
(function () {
  var D = JEJU, P = JejuSub.parts;
  var DIMS = { purpose: '방문 목적', travel_type: '여행 형태', age: '연령' };

  function load() {
    // 계절과 상관없이 4계절이 모두 들어 있는 API → 처음 한 번만 부르고 이후엔 기억한 값 사용
    return Promise.all([
      JejuAPI.get('/api/visitors/season/trend'),
      JejuAPI.get('/api/visitors/season/cruise'),
      JejuAPI.get('/api/visitors/season/segments', { dim: 'purpose' }),
      JejuAPI.get('/api/visitors/season/segments', { dim: 'travel_type' }),
      JejuAPI.get('/api/visitors/season/segments', { dim: 'age' }),
      // 아래로 스크롤하는 자세한 분석용: 2019(코로나 전) 같은 계절 지수, 월별 입도객
      JejuAPI.get('/api/visitors/season/segments', { dim: 'purpose', start: '2019-03', end: '2020-02' }),
      JejuAPI.get('/api/visitors/season/segments', { dim: 'travel_type', start: '2019-03', end: '2020-02' }),
      JejuAPI.get('/api/visitors/season/segments', { dim: 'age', start: '2019-03', end: '2020-02' }),
      JejuAPI.get('/api/visitors/monthly', { start: '2016-01', end: '2026-12' })
    ]).then(function (r) {
      return { trend: r[0], cruise: r[1], seg: { purpose: r[2], travel_type: r[3], age: r[4] },
        segB: { purpose: r[5], travel_type: r[6], age: r[7] }, monthly: r[8] };
    });
  }

  // 그 계절의 가장 최근 '완전한'(석 달 모두 있는) 계절
  function lastFull(rows, ko) {
    var xs = rows.filter(function (p) { return p.season === ko && p.is_complete; });
    return xs[xs.length - 1];
  }
  var pp = function (n) { return (n > 0 ? '+' : '') + P.f1(n) + '%p'; };
  var pct = function (n) { return n == null ? '--' : P.sgn(n) + '%'; };

  /* ── API 데이터로 그리기 ── */
  function tiles(s, d) {
    if (!d) return fallback(s);
    var ko = s.ko;
    var lp = lastFull(d.trend, ko);
    var b19 = d.trend.filter(function (p) { return p.season_year === 2019 && p.season === ko; })[0];

    // 세 가지 구분(목적·형태·연령)을 모두 모아 이 계절에 가장 몰리는 집단
    var all = [];
    Object.keys(DIMS).forEach(function (k) {
      d.seg[k].items.forEach(function (it) { if (it.index[ko] != null) all.push({ g: DIMS[k], name: it.name, v: it.index[ko] }); });
    });
    all.sort(function (a, b) { return b.v - a.v; });

    var crS = d.cruise.filter(function (p) { return p.is_complete && p.season === ko; });
    var crAvg = crS.length ? crS.reduce(function (a, p) { return a + p.cruise_share_pct; }, 0) / crS.length : null;

    // 방문 목적별 이 계절 지수 (큰 순)
    var purpose = d.seg.purpose.items.filter(function (it) { return it.index[ko] != null; })
      .sort(function (a, b) { return b.index[ko] - a.index[ko]; });
    var pMax = Math.max.apply(null, purpose.map(function (it) { return it.index[ko]; }));

    // 계절마다 가장 최근 완전한 계절의 외국인 비율
    var bySeason = D.seasonOrder.map(function (k) { return lastFull(d.trend, D.seasons[k].ko); });
    var fMax = Math.max.apply(null, bySeason.map(function (p) { return p.foreign_ratio_pct; }));

    var fp = lp.foreign_daily / lp.total_daily * 100;

    var first = [
      P.kpi('users', ko + ' 하루 평균 입도객', P.fmt(lp.total_daily), '명',
        lp.season_year + ' ' + ko + ' · 2019 대비 ' + pct(lp.vs_2019_pct)),
      P.kpi('globe', ko + ' 외국인 비율', P.f1(lp.foreign_ratio_pct), '%',
        b19 ? '2019년 ' + P.f1(b19.foreign_ratio_pct) + '% → ' + pp(lp.foreign_ratio_pct - b19.foreign_ratio_pct) : lp.season_year + ' ' + ko),
      P.kpi('up', ko + '에 가장 몰리는 집단', all[0].name, '',
        all[0].g + ' · 계절 지수 ' + Math.round(all[0].v) + ' (평소 = 100)'),
      crAvg == null
        ? P.kpi('wave', ko + ' 외국인 중 크루즈', '--', '', '크루즈 자료 없음', true)
        : P.kpi('wave', ko + ' 외국인 중 크루즈', Math.round(crAvg), '%', '2024년부터 같은 계절 평균'),

      { col: 7, row: '2', html: function () {
        return P.head('내국인 · 외국인 구성', lp.season_year + ' ' + ko + ' 하루 평균') +
          '<div style="flex:1;display:flex;flex-direction:column;justify-content:center;gap:calc(14*var(--u))">' +
          '<div class="ratio"><i style="width:' + (100 - fp) + '%">내국인 ' + P.f1(lp.domestic_daily / 10000) + '만 명</i>' +
          '<i style="width:' + Math.max(fp, 14) + '%">' + P.f1(lp.foreign_daily / 10000) + '만 명</i></div>' +
          '<div class="legend"><span>내국인 ' + P.f1(100 - fp) + '%</span><span>외국인 ' + P.f1(fp) + '%</span></div></div>';
      } },
      { col: 7, row: '3', html: function () {
        return P.head('계절별 외국인 비율', '가장 최근 계절 · %') + P.hbars(bySeason.map(function (p) {
          return { n: p.season + ' (' + p.season_year + ')', v: p.foreign_ratio_pct, label: P.f1(p.foreign_ratio_pct), on: p.season === ko };
        }), fMax * 1.1, '%');
      } },
      { col: 5, row: '2 / 4', cls: 'tall', html: function () {
        return P.head(ko + '에 몰리는 · 빠지는 방문 목적', '계절 지수 · 평소 = 100 · 최근 3년') + P.hbars(purpose.map(function (it) {
          return { n: it.name, v: it.index[ko], label: Math.round(it.index[ko]), on: it.index[ko] >= 100 };
        }), pMax * 1.05);
      } }
    ];
    return first.concat(more(ko, d));
  }

  /* ── 아래로 스크롤: 자세한 분석 (frontend/who_what '누가 오나' 탭을 유리 디자인으로 옮김) ── */
  var JUMP = '2026-03';   // 데이터랩 외국인 소비가 이 달부터 약 1.8배 → 1인당 소비 비교 주의
  function AIQ(ko) { return [ko + '에 어떤 집단을 겨냥해야 하나?', '외국인 비중을 늘리려면?', '크루즈 증가가 의미하는 것은?']; }
  function more(ko, d) {
    var C = JejuCharts, st = C.state, V = d.trend.filter(function (p) { return p.is_complete; });
    var shareOf = function (y, se, k) { var p = V.filter(function (x) { return x.season_year === y && x.season === se; })[0]; return p ? p[k] : null; };
    var ly = Math.max.apply(null, V.filter(function (p) { return p.share_pct != null; }).map(function (p) { return p.season_year; }));
    var years = []; d.trend.forEach(function (p) { if (p.season_year >= 2016 && years.indexOf(p.season_year) < 0) years.push(p.season_year); });
    var my = C.monthYears(d.monthly), myrs = my.years.filter(function (y) { return y === 2019 || y >= 2023; });
    var cr = d.cruise.filter(function (p) { return p.is_complete; });
    var dims = Object.keys(DIMS);
    var dimOf = function () { return st.dim && DIMS[st.dim] ? st.dim : 'purpose'; };
    var SOFT = 'rgba(255,255,255,.45)';

    return [
      { col: 12, row: '4', cls: 'more', html: function () {
        return '<div class="jc-sec"><h2>더 자세히</h2><small>아래로 스크롤 · 막대·점에 마우스를 올리면 수치 · <b>강조색</b> = 2019(코로나 전) 비교</small></div>';
      } },
      { col: 6, row: '5', cls: 'more', html: function () {
        return P.head('1년 입도객 중 계절별 몫 — 내국인 vs 외국인', ly + ' 계절연도 · %') +
          C.how('네 계절에 고르게 오면 막대가 모두 점선(25%)에 붙습니다. 내국인은 고르고, 외국인은 여름에 몰리고 겨울에 빠집니다.') +
          C.legend([['sw', '내국인', SOFT], ['sw', '외국인', '#fff'], ['mk', '2019'], ['dash', '25% = 고르게']]) +
          C.groupBars(C.SEASONS.map(function (x) { return { label: x, sel: x === ko }; }), [['내국인', 'domestic_share_pct', SOFT], ['외국인', 'foreign_share_pct', '#fff']].map(function (a) {
            return { name: a[0], col: a[2], vals: C.SEASONS.map(function (x) { return { v: shareOf(ly, x, a[1]), m: shareOf(2019, x, a[1]), tip: a[0] + ' · ' + ly + ' ' + x + ': 1년 중 ' + shareOf(ly, x, a[1]) + '%\n2019: ' + shareOf(2019, x, a[1]) + '%' }; }) };
          }), { ref: 25, unit: '%' }) +
          C.table(['계절연도'].concat(C.SEASONS.map(function (x) { return x + ' 내국인'; }), C.SEASONS.map(function (x) { return x + ' 외국인'; })),
            years.filter(function (y) { return shareOf(y, '봄', 'share_pct') != null; }).map(function (y) { return [y].concat(C.SEASONS.map(function (x) { return shareOf(y, x, 'domestic_share_pct') + '%'; }), C.SEASONS.map(function (x) { return shareOf(y, x, 'foreign_share_pct') + '%'; })); }));
      } },
      { col: 6, row: '5', cls: 'more', html: function () {
        return P.head(ko + ' 하루 평균 입도객, 해마다', '만 명/일 · 점선 = 2019') +
          C.how('같은 ' + ko + '끼리 해마다 비교합니다. 마지막 막대가 점선(2019)보다 높으면 코로나 전을 넘어선 것.') +
          C.yearBars(years, function (y) {
            var p = d.trend.filter(function (x) { return x.season_year === y && x.season === ko; })[0];
            return p ? { v: p.total_daily / 1e4, open: !p.is_complete, tip: y + ' ' + ko + ' (' + p.start_month + '~' + p.end_month + '): 하루 ' + C.n0(p.total_daily) + '명\n내국인 ' + C.n0(p.domestic_daily) + ' · 외국인 ' + C.n0(p.foreign_daily) + ' (' + p.foreign_ratio_pct + '%)' + (p.vs_2019_pct != null ? '\n2019 대비 ' + C.pct(p.vs_2019_pct) : '') + (p.is_complete ? '' : '\n석 달이 다 차지 않은 계절') } : null;
          }, { fmt: function (v) { return v.toFixed(1); } }) +
          C.legend([['sw', '가장 최근 ' + ko, '#fff'], ['sw', '이전 해', 'rgba(255,255,255,.38)'], ['open', '석 달 미만'], ['dash', '2019 수준']]);
      } },
      { col: 12, row: '6', cls: 'more', html: function () {
        return C.live('myear', function () {
          var y = +(st.myear || my.lastFull);
          return P.head('달마다 하루 평균 입도객 — ' + y + '년 vs 2019', '만 명/일 · 아래 % = 2019 같은 달 대비') +
            C.chips('myear', myrs.map(function (x) { return [x, x === 2019 ? '2019 (코로나 전)' : x + (my.by[x].some(function (r) { return !r; }) ? ' (진행 중)' : '')]; }), y) +
            C.legend([['sw', ko + ' 달', '#fff'], ['sw', '다른 달', 'rgba(255,255,255,.38)'], ['mk', '2019 같은 달']]) +
            C.monthBars(d.monthly, y, ko);
        });
      } },
      { col: 7, row: '7', cls: 'more', html: function () {
        return C.live('dim', function () {
          var k = dimOf(), B = {}; d.segB[k].items.forEach(function (i) { B[i.name] = i; });
          var rows = d.seg[k].items.filter(function (i) { return i.index[ko] != null; }).sort(function (a, b) { return b.index[ko] - a.index[ko]; }).map(function (i) {
            var b = B[i.name] ? B[i.name].index[ko] : null;
            return { name: i.name, v: i.index[ko], b: b, tip: i.name + ' · ' + ko + '\n최근 3년 지수 ' + Math.round(i.index[ko]) + ' / 2019 ' + (b == null ? '--' : Math.round(b)) + '\n' + ko + ' 입도객 중 몫 ' + (i.share_pct[ko] == null ? '--' : i.share_pct[ko]) + '%' };
          });
          return P.head(ko + '에 몰리는 · 빠지는 집단', '계절 지수 · 평소 = 100 · 최근 3년') +
            C.chips('dim', dims.map(function (x) { return [x, DIMS[x]]; }), k) +
            C.how('오른쪽으로 길면 ' + ko + '에 평소보다 많이 오고, 왼쪽으로 길면 ' + ko + '에 덜 옵니다. ○(2019)와 ●가 멀면 코로나 전과 달라진 집단.') +
            C.legend([['sw', '최근 3년', '#fff'], ['ring', '2019 같은 계절']]) +
            C.lollipop(rows);
        });
      } },
      { col: 5, row: '7', cls: 'more', html: function () {
        return C.live('dim:spread', function () {
          var k = dimOf(), items = d.seg[k].items.slice().sort(function (a, b) { return b.spread - a.spread; });
          var mx = Math.max.apply(null, items.map(function (i) { return i.spread; }));
          return P.head('계절을 가장 타는 ' + DIMS[k], '쏠림 = 가장 센 계절 − 가장 약한 계절') +
            C.how('막대가 길수록 계절에 따라 오고 안 오고가 심한 집단입니다. 이름 옆 = 가장 많이 오는 계절.') +
            P.hbars(items.map(function (i) { return { n: i.name + ' · ' + i.peak_season, v: i.spread, label: Math.round(i.spread), on: i.peak_season === ko }; }), mx * 1.05);
        });
      } },
      { col: 6, row: '8', cls: 'more', html: function () {
        return P.head('외국인 입도객 = 크루즈 + 그 외', '2024년부터 · 막대 위 = 크루즈 몫') +
          C.legend([['sw', '크루즈 승객', '#fff'], ['sw', '그 외 외국인', 'rgba(255,255,255,.38)']]) +
          C.colBars(cr.map(function (p) {
            return { season: p.season, year: p.season_year, sel: p.season === ko, top: Math.round(p.cruise_share_pct) + '%', segs: [
              { v: p.cruise_passengers, col: '#fff', tip: p.season_year + ' ' + p.season + ': 크루즈 ' + C.n0(p.cruise_passengers) + '명 (' + p.cruise_share_pct + '%)' },
              { v: p.foreign_visitors - p.cruise_passengers, col: 'rgba(255,255,255,.38)', tip: p.season_year + ' ' + p.season + ': 그 외 외국인 ' + C.n0(p.foreign_visitors - p.cruise_passengers) + '명\n외국인 합계 ' + C.n0(p.foreign_visitors) + '명' }] };
          }), { fmt: function (v) { return (v / 1e4).toFixed(0) + '만'; } });
      } },
      { col: 6, row: '8', cls: 'more', html: function () {
        return P.head('외국인 1인당 카드 관광 소비', '만 원 · 점선 막대 = 2026.3~ 집계 급증 구간(비교 주의)') +
          C.legend([['sw', '1인당 소비', '#fff'], ['open', '비교 주의']]) +
          C.colBars(cr.map(function (p) {
            var j = p.start_month >= JUMP;
            return { season: p.season, year: p.season_year, sel: p.season === ko, top: (p.foreign_per_capita_krw / 1e4).toFixed(0), segs: [
              { v: p.foreign_per_capita_krw, col: p.season === ko ? '#fff' : 'rgba(255,255,255,.55)', open: j, tip: p.season_year + ' ' + p.season + ': 1인당 ' + (p.foreign_per_capita_krw / 1e4).toFixed(1) + '만 원 · 크루즈 몫 ' + p.cruise_share_pct + '%' + (j ? '\n2026.3~ 외국인 소비 집계 급증 구간' : '') }] };
          }), { fmt: function (v) { return (v / 1e4).toFixed(0) + '만'; } }) +
          C.table(['계절', '외국인', '크루즈', '몫', '1인당'], cr.map(function (p) { return [p.season_year + ' ' + p.season, C.n0(p.foreign_visitors), C.n0(p.cruise_passengers), p.cruise_share_pct + '%', (p.foreign_per_capita_krw / 1e4).toFixed(1) + '만 원']; }));
      } },
      { col: 12, row: '9', cls: 'more', html: function () { return C.live('ai', function () { return C.aiPanel('who', ko, AIQ(ko)); }); } },
      { col: 12, row: '10', cls: 'more', html: function () {
        return '<div class="jc-note"><b>해석할 때 주의</b> · 입도객 수 기준이며 원인을 단정하지 않습니다. · 겨울은 12월 + 다음 해 1·2월, 연도는 12월이 속한 해입니다. · 2019 겨울(2019.12~2020.02)에는 코로나 초기 영향이 섞여 있습니다. · 연령은 2019년부터, 크루즈는 2024년부터 집계됩니다. · 숫자가 작은 집단은 몇천 명 차이로도 지수가 크게 움직입니다.<br>출처: 제주관광공사 입도객(목적·형태·연령·크루즈), 한국관광 데이터랩 관광 소비 · API /api/visitors/season/*</div>';
      } }
    ];
  }

  /* ── 서버가 꺼져 있을 때: data.js 예시값 ── */
  function fallback(s) {
    var dom = s.visitors - s.foreignN;
    var best = D.seasonOrder.map(function (k) { return D.seasons[k]; }).sort(function (a, b) { return b.foreignN - a.foreignN; })[0];
    return [
      P.kpi('globe', '외국인 방문객 비율', P.f1(s.foreign), '%', s.ko + ' 월평균 기준'),
      P.kpi('globe', '외국인 월평균', P.f1(s.foreignN), '만 명', s.ko + ' · ' + s.range),
      P.kpi('users', '내국인 월평균', P.f1(dom), '만 명', '입도객 − 외국인'),
      P.kpi('up', '외국인이 가장 많은 계절', best.ko, '', '월평균 ' + P.f1(best.foreignN) + '만 명'),
      { col: 7, row: '2', html: function () {
        var fp = s.foreignN / s.visitors * 100;
        return P.head('내국인 · 외국인 구성', s.ko + ' 월평균') +
          '<div style="flex:1;display:flex;flex-direction:column;justify-content:center;gap:calc(14*var(--u))">' +
          '<div class="ratio"><i style="width:' + (100 - fp) + '%">내국인 ' + P.f1(dom) + '만</i><i style="width:' + Math.max(fp, 14) + '%">' + P.f1(s.foreignN) + '만</i></div>' +
          '<div class="legend"><span>내국인 ' + P.f1(100 - fp) + '%</span><span>외국인 ' + P.f1(fp) + '%</span></div></div>';
      } },
      { col: 7, row: '3', html: function () {
        return P.head('계절별 외국인 방문객', '월평균 · 만 명') + P.hbars(P.seasonRows(s, function (x) { return x.foreignN; }), 12);
      } },
      { col: 5, row: '2 / 4', cls: 'tall', html: function () { return P.head('계절에 몰리는 방문 목적', s.ko) + P.empty('방문 목적별 계절 지수', '/api/visitors/season/segments'); } }
    ];
  }

  JejuSub.page('who', { load: load, tiles: tiles, long: true });
})();
