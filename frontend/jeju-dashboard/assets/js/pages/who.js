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
      JejuAPI.get('/api/visitors/season/segments', { dim: 'age' })
    ]).then(function (r) {
      return { trend: r[0], cruise: r[1], seg: { purpose: r[2], travel_type: r[3], age: r[4] } };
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

    return [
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

  JejuSub.page('who', { load: load, tiles: tiles });
})();
