/* ─────────────────────────────────────────────────────────────
   누게 오맨 (who.html) — 누가 제주에 오나 (담당: 김경철)
   · 화면: 숫자 카드 4 → 어디서 제주로 오나(지도) → 계절 달 방문 막대(계절 버튼에 따라 바뀜, 뭐에 쓰젠과 같은 모양) + 누가 오나 원그래프 → 한눈에 → AI (유리 박스 안 스크롤)
   · 데이터: 팀 백엔드 (backend/app/routers/season.py, 명세 docs/04_API_명세.md '계절' 절)
       /api/visitors/season/trend     계절연도 × 계절 하루 평균 입도객 (내국인·외국인)
       /api/visitors/season/segments  집단별 계절 비중 (방문 목적·여행 형태·연령 / 외국인 국적 country / 내국인 출발 권역 origin)
       /api/visitors/monthly          월별 내국인·외국인 방문 수 (고른 기간의 첫 달 ~ 마지막 달)
   · 비교 기준 = 전년 같은 계절. 계절마다 '석 달이 다 찬 가장 최근 계절'과 그 전년을 비교 (숫자 카드·국적 모두)
   · 서버가 꺼져 있으면 data 가 null → 아래 fallback() 이 data.js 예시값으로 그림
   ───────────────────────────────────────────────────────────── */
(function () {
  // 화면 문구의 기간: 상단 기간 달력에서 고른 기간 (안 고르면 '최근 3년') — 2026-12-17 최글라라, 기간을 바꿔도 '최근 3년'으로 고정돼 보이던 문제
  function PT() { return window.JejuPeriod ? JejuPeriod.text() : '최근 3년'; }
  var D = JEJU, P = JejuSub.parts;
  var DIMS = { purpose: '방문 목적', travel_type: '여행 형태', age: '연령' };
  // 지도: 권역 화살표 시작점(경도·위도)·휘는 정도·이름표 위치 (국기는 오른쪽 한 줄)
  var REGION_AT = {
    '수도권': { lon: 127.0, lat: 37.5, bend: 30, dx: -8, anchor: 'end' },
    '강원': { lon: 128.3, lat: 37.75, bend: -20 },
    '충청권': { lon: 127.15, lat: 36.55, bend: 20, dx: -8, anchor: 'end' },
    '대구·경북': { lon: 128.65, lat: 36.2, bend: -10 },
    '호남권': { lon: 126.95, lat: 35.25, bend: 25, dx: -8, anchor: 'end' },
    '부산·울산·경남': { lon: 128.7, lat: 35.3, bend: -15, dy: 16 }
  };

  // 'YYYY-MM' 의 연도만 n 만큼 옮김 (전년 같은 계절 구간 만들기)
  var shiftY = function (ym, n) { return (+ym.slice(0, 4) + n) + ym.slice(4); };

  function load() {
    // 4계절이 모두 들어 있는 API → 처음 한 번만 부르고 이후엔 기억한 값 사용
    // 1) trend 로 계절마다 최근 완료 계절·자료 마지막 달을 알아낸 뒤 2) 나머지를 한꺼번에 부름 (날짜를 코드에 박지 않음)
    var seg = function (dim, r) { return JejuAPI.get('/api/visitors/season/segments', r ? { dim: dim, start: r[0], end: r[1] } : { dim: dim }); };
    // 기간을 고르지 않았으면 기간 달력의 기본(최근 3년)으로 — 상단 버튼에 보이는 기간과 화면 숫자를 맞춤
    var R = window.JejuPeriod ? (JejuPeriod.range || JejuPeriod.DEFAULT) : null;
    return JejuAPI.get('/api/visitors/season/trend', R ? { start: R.start, end: R.end } : {}).then(function (trend) {
      // trend 는 고른 기간(기간 달력)으로 잘려 옴 → 그 첫 달 ~ 마지막 달을 월별 그래프 범위로
      var firstMonth = trend.reduce(function (m, p) { return p.start_month < m ? p.start_month : m; }, '9999-12');
      var lastMonth = trend.reduce(function (m, p) { return p.end_month > m ? p.end_month : m; }, '0000-01');
      var kos = JejuCharts.SEASONS.map(function (ko) { return { ko: ko, lp: lastFull(trend, ko) }; }).filter(function (x) { return x.lp; });
      var countryCalls = [];
      kos.forEach(function (x) {
        countryCalls.push(seg('country', [shiftY(x.lp.start_month, -1), shiftY(x.lp.end_month, -1)]), seg('country', [x.lp.start_month, x.lp.end_month]));
      });
      return Promise.all([
        seg('purpose'), seg('travel_type'), seg('age'), seg('origin'),
        JejuAPI.get('/api/visitors/monthly', { start: firstMonth, end: lastMonth })
      ].concat(countryCalls)).then(function (r) {
        var country = {};
        kos.forEach(function (x, k) { country[x.ko] = { year: x.lp.season_year, base: r[5 + k * 2], now: r[6 + k * 2] }; });
        return { trend: trend, seg: { purpose: r[0], travel_type: r[1], age: r[2] }, origin: r[3], monthly: r[4], country: country };
      });
    });
  }

  function pick(rows, y, ko) { return rows.filter(function (p) { return p.season_year === y && p.season === ko; })[0]; }
  function lastFull(rows, ko) { var xs = rows.filter(function (p) { return p.season === ko && p.is_complete; }); return xs[xs.length - 1]; }
  var sgnPct = function (n) { return (n > 0 ? '+' : '') + P.f1(n) + '%'; };
  var pp = function (n) { return (n > 0 ? '+' : '') + P.f1(n) + '%p'; };

  // 국적: 기타(아시아)·기타(서구등)는 '그 외 나라'로 합침 · a = 전년, b = 최근 계절
  function countries(d, ko) {
    var by = {}, c = d.country[ko];
    [['a', c.base], ['b', c.now]].forEach(function (x) {
      x[1].items.forEach(function (i) {
        var n = i.name.indexOf('기타') === 0 ? '그 외 나라' : i.name, r = by[n] = by[n] || { name: n, a: 0, b: 0, da: 0, db: 0 };
        r[x[0]] += i.share_pct[ko] || 0; r['d' + x[0]] += i.daily_avg[ko] || 0;
      });
    });
    return Object.keys(by).map(function (k) { return by[k]; });
  }
  // 출발 권역: rel = 그 계절 비중 ÷ 그 권역 계절 평균 비중 × 100 (평소보다 많이 오나)
  // 출발 권역 자료는 2019.3부터 → 고른 기간에 그 계절 값이 없으면 빼고 그림
  function origins(d, ko) {
    return d.origin.items.filter(function (i) { return i.share_pct[ko] != null; }).map(function (i) {
      var vs = D.seasonOrder.map(function (k) { return i.share_pct[D.seasons[k].ko]; }).filter(function (v) { return v != null; });
      var m = vs.reduce(function (a, v) { return a + v; }, 0) / vs.length;
      return { name: i.name, share: i.share_pct, rel: function (ko) { return i.share_pct[ko] / m * 100; }, mean: m };
    });
  }

  // 지도에 그릴 국적: 비중 큰 7개 + 그 외 나라
  function foreignRows(d, ko) {
    var cs = countries(d, ko), top = cs.filter(function (c) { return c.name !== '그 외 나라'; }).sort(function (a, b) { return Math.max(b.a, b.b) - Math.max(a.a, a.b); }).slice(0, 7);
    var rest = cs.filter(function (c) { return top.indexOf(c) < 0; }).reduce(function (r, c) { r.a += c.a; r.b += c.b; r.da += c.da; r.db += c.db; return r; }, { name: '그 외 나라', a: 0, b: 0, da: 0, db: 0 });
    return top.sort(function (a, b) { return b.b - a.b; }).concat([rest]);
  }

  /* ── 지도: 어디서 제주로 오나 (숫자 카드 바로 아래) ── */
  function mapTile(ko, d, org) {
    var C = JejuCharts, crow = foreignRows(d, ko), cy = d.country[ko].year;
    return { col: 12, row: '2', cls: 'more', html: function () {
        if (!window.JEJU_MAP) return P.head('어디서 제주로 오나? — ' + ko, '') + P.empty('지도 파일(korea_map.js)을 불러오지 못했습니다', 'assets/js/korea_map.js');
        var dom = org.map(function (o) {
          var at = REGION_AT[o.name] || {};
          return { name: o.name, lon: at.lon, lat: at.lat, bend: at.bend, dx: at.dx, dy: at.dy, anchor: at.anchor, share: o.share[ko],
            tip: o.name + ' → 제주 · ' + ko + '\n내국인 관광객 중 ' + P.f1(o.share[ko]) + '% (' + PT() + ')\n4계절 평균 ' + P.f1(o.mean) + '% · 이 계절은 평소의 ' + Math.round(o.rel(ko)) + '%' };
        }).filter(function (r) { return r.lon != null; });
        var fr = crow.map(function (c) {
          var dd = c.b - c.a;
          return { name: c.name, share: c.b, sub: pp(dd), up: dd >= 0,
            tip: c.name + ' → 제주 · ' + ko + '\n외국인 입도객 중 ' + P.f1(c.b) + '% (' + cy + ' ' + ko + ')\n전년(' + (cy - 1) + ') ' + P.f1(c.a) + '% → ' + pp(dd) + '\n하루 평균 ' + C.n0(c.da) + '명 → ' + C.n0(c.db) + '명' };
        });
        return P.head('어디서 제주로 오나? — ' + ko, '화살표 굵기 = 비중 · 계절은 위 계절 버튼으로') +
          C.legend([['sw', '내국인 출발 권역 · 내국인 관광객 중 비중 (' + (org.length ? PT() : '이 기간 자료 없음 · 2019.3부터') + ')', '#fff'], ['sw', '외국인 국적 · 외국인 입도객 중 비중 (' + cy + ' ' + ko + ')', 'var(--accent)']]) +
          C.flowMap(window.JEJU_MAP, dom, fr) +
          '<div class="jc-how">국기 옆 작은 숫자 = 전년(' + (cy - 1) + ') 같은 계절 대비 비중 변화. 내국인 출발 권역은 통신 기반 방문 건수라 사람 수가 아니라 비중으로만 봅니다. 화살표에 마우스를 올리면 자세한 수치.</div>' +
          C.table(['구분', '출발', ko + ' 비중', '비교'],
            org.map(function (o) { return ['내국인', o.name, P.f1(o.share[ko]) + '%', '계절 평균 ' + P.f1(o.mean) + '%']; })
              .concat(crow.map(function (c) { return ['외국인', c.name, P.f1(c.b) + '%', '전년 ' + P.f1(c.a) + '% (' + pp(c.b - c.a) + ')']; })));
      } };
  }

  /* ── API 데이터로 그리기 ── */
  function tiles(s, d) {
    if (!d) return fallback(s);
    var ko = s.ko, C = JejuCharts, st = C.state;
    var lp = lastFull(d.trend, ko);
    if (!lp) return fallback(s, '고른 기간(' + PT() + ')에 석 달이 다 찬 ' + ko + '이 없습니다');   // 예: 2025.12~2026.11 의 가을은 자료가 10월까지라 미완료
    var b0 = pick(d.trend, lp.season_year - 1, ko);   // b0 = 전년 같은 계절
    var vsBase = b0 ? (lp.total_daily / b0.total_daily - 1) * 100 : null;
    var cs = countries(d, ko).filter(function (c) { return c.name !== '그 외 나라'; });
    var grow = cs.slice().sort(function (x, y) { return (y.b - y.a) - (x.b - x.a); })[0];
    var fBase = b0 && b0.foreign_daily ? (lp.foreign_daily / b0.foreign_daily - 1) * 100 : null;   // 외국인 하루 평균, 전년 같은 계절 대비
    var org = origins(d, ko).sort(function (x, y) { return y.share[ko] - x.share[ko]; });

    // 선 그래프: 고른 기간의 월별 방문 수 (내국인·외국인을 같은 y축에)
    var months = d.monthly || [];

    var dimOf = function () { return st.dim && DIMS[st.dim] ? st.dim : 'purpose'; };

    var first = [
      P.kpi('users', ko + ' 하루 평균 입도객', P.fmt(lp.total_daily), '명',
        lp.season_year + ' ' + ko + (vsBase == null ? '' : ' · 전년보다 ' + sgnPct(vsBase))),
      P.kpi('globe', ko + ' 외국인 하루 평균', P.fmt(lp.foreign_daily), '명',
        lp.season_year + ' ' + ko + (fBase == null ? '' : ' · 전년보다 ' + sgnPct(fBase)) + ' · 전체의 ' + P.f1(lp.foreign_ratio_pct) + '%'),
      P.kpi('flag', ko + ' 가장 늘어난 국적', grow.name, '',
        '외국인 중 ' + P.f1(grow.a) + '% → ' + P.f1(grow.b) + '% (' + (lp.season_year - 1) + '→' + lp.season_year + ')'),
      org.length
        ? P.kpi('pin', ko + ' 내국인 중 ' + org[0].name, P.f1(org[0].share[ko]), '%',
            (org[1] ? '다음: ' + org[1].name + ' ' + P.f1(org[1].share[ko]) + '% · ' : '') + PT())
        : P.kpi('pin', ko + ' 내국인 출발 권역', '--', '', '이 기간 자료 없음 (2019.3부터)', true),

      mapTile(ko, d, org),
      { col: 7, row: '3', html: function () {
        if (!months.length) return P.head('월별 방문', '') + P.empty('월별 자료를 불러오지 못했습니다', '/api/visitors/monthly');
        // 계절 버튼에 따라 바뀜: 고른 계절의 석 달만, 계절연도마다 묶어 내국인(흰색) + 외국인(강조색)을 쌓은 막대 — 뭐에 쓰젠 '달마다 관광 소비'와 같은 모양
        var SM = { 봄: [3, 4, 5], 여름: [6, 7, 8], 가을: [9, 10, 11], 겨울: [12, 1, 2] }[ko], gs = {};
        months.forEach(function (r) {
          var mo = +r.year_month.slice(5), k = SM.indexOf(mo); if (k < 0) return;
          var sy = +r.year_month.slice(0, 4) - (ko === '겨울' && mo <= 2 ? 1 : 0);   // 겨울 1·2월은 앞 해 겨울
          (gs[sy] = gs[sy] || { sy: sy, months: [] }).months[k] = r;
        });
        var groups = Object.keys(gs).sort().map(function (k) {
          var gr = gs[k];
          return { label: gr.sy + ' ' + ko, dim: gr.sy >= 2020 && gr.sy <= 2023 /* 코로나 2020~2023 (2026-12-21 팀 결정) */ || (gr.sy === 2019 && ko === '겨울'),
            months: SM.map(function (mo, k2) {
              var r = gr.months[k2]; if (!r) return null;
              return { m: mo + '월', a: r.domestic_visitors, b: r.foreign_visitors,
                tip: r.year_month.replace('-', '년 ') + '월\n내국인 ' + C.n0(r.domestic_visitors) + '명\n외국인 ' + C.n0(r.foreign_visitors) + '명 (' + r.foreign_ratio_pct + '%)\n합계 ' + C.n0(r.domestic_visitors + r.foreign_visitors) + '명' };
            }).filter(Boolean) };
        }).filter(function (g) { return g.months.length; });
        if (!groups.length) return P.head(ko + ' 달마다 방문객', '') + P.empty('고른 기간에 ' + ko + ' 달이 없습니다', PT());
        var hasCovid = groups.some(function (g) { return g.dim; });
        return P.head(ko + ' 달마다 방문객', PT() + ' · ' + ko + '(' + SM.join('·') + '월)만 · 단위 만 명 · 막대 위 = 합계') +
          C.legend([['sw', '내국인', '#fff'], ['sw', '외국인', 'var(--accent)']].concat(hasCovid ? [['sw', '옅은 막대 = 코로나 기간', 'rgba(255,255,255,.35)']] : [])) +
          C.seasonBars(groups, { h: 300, fmt: function (v) { return Math.round(v / 1e4).toLocaleString('ko-KR') + '만'; }, barFmt: function (v) { return Math.round(v / 1e4); } });
      } },
      { col: 5, row: '3', html: function () {
        return C.live('dim', function () {
          // 색 순서는 4계절 평균 비중 순(연령은 나이 순)으로 고정 → 계절을 바꿔도 같은 집단은 같은 색
          var k = dimOf(), avg = function (i) { return C.SEASONS.reduce(function (t, x) { return t + (i.share_pct[x] || 0); }, 0) / 4; };
          var items = d.seg[k].items.filter(function (i) { return i.share_pct[ko] != null; }).sort(k === 'age' ? function (a, b) { return a.name < b.name ? -1 : 1; } : function (a, b) { return avg(b) - avg(a); });   // 연령은 나이 순
          var top = items.slice().sort(function (a, b) { return b.share_pct[ko] - a.share_pct[ko]; })[0];
          var head = P.head('이 계절엔 누가 오나? — ' + ko, DIMS[k] + '별 비중 · ' + PT()) + C.chips('dim', Object.keys(DIMS).map(function (x) { return [x, DIMS[x]]; }), k);
          if (!items.length) return head + '<div class="empty"><b>고른 기간에 ' + ko + ' ' + DIMS[k] + ' 자료가 없습니다</b><code>연령은 2019.3부터</code></div>';
          return head +
            C.donut(items.map(function (i) {
              return { name: i.name, v: i.share_pct[ko], tip: i.name + ' · ' + ko + '\n' + DIMS[k] + ' 중 ' + i.share_pct[ko] + '%\n4계절 평균 ' + P.f1(avg(i)) + '%' };
            }), { center: [top ? Math.round(top.share_pct[ko]) + '%' : '', top ? top.name : ''], w: 500, h: 250 });
        });
      } }
    ];
    return first.concat(more(ko, d, { lp: lp, b0: b0, vsBase: vsBase, grow: grow, org: org, months: months }));
  }

  /* ── 아래로 짧은 스크롤: 한눈에 · AI · 주의 ── */
  function AIQ(ko) { return [ko + '에 어떤 집단을 겨냥해야 하나?', '대만·동남아 관광객을 늘리려면?', ko + '에 수도권 밖 권역 비중을 높이려면?']; }
  function more(ko, d, x) {
    var C = JejuCharts;
    var org = x.org;
    // 분류마다 이 계절 비중 1위
    var segTop = Object.keys(DIMS).map(function (k) {
      var i = d.seg[k].items.filter(function (i) { return i.share_pct[ko] != null; }).sort(function (a, b) { return b.share_pct[ko] - a.share_pct[ko]; })[0];
      return i ? DIMS[k] + ' <b>' + i.name + '</b>(' + P.f1(i.share_pct[ko]) + '%)' : '';
    }).filter(Boolean);
    var relTop = org.slice().sort(function (a, b) { return b.rel(ko) - a.rel(ko); })[0];
    // 기간의 마지막 달과, 기간 안에서 가장 이른 같은 달 비교 (1년짜리 기간이면 같은 달이 없어 줄을 뺌)
    var mN = x.months[x.months.length - 1], mA = mN && x.months.filter(function (r) { return r !== mN && r.year_month.slice(5) === mN.year_month.slice(5); })[0];
    var man = function (v) { return P.f1(v / 1e4) + '만'; };

    return [
      { col: 12, row: '4', cls: 'more', html: function () {
        var li = [
          mN && mA ? (+mN.year_month.slice(0, 4)) + '년 ' + (+mN.year_month.slice(5)) + '월 내국인 <b>' + man(mN.domestic_visitors) + '</b>명(' + mA.year_month.slice(0, 4) + '년 같은 달 ' + man(mA.domestic_visitors) + '), 외국인 <b>' + man(mN.foreign_visitors) + '</b>명(' + mA.year_month.slice(0, 4) + '년 ' + man(mA.foreign_visitors) + ')' : '',
          x.b0 && '외국인 비율 전년 ' + P.f1(x.b0.foreign_ratio_pct) + '% → <b>' + P.f1(x.lp.foreign_ratio_pct) + '%</b>. 가장 늘어난 국적은 <b>' + x.grow.name + '</b> (' + pp(x.grow.b - x.grow.a) + ')',
          org.length && '내국인 관광객의 <b>' + P.f1(org[0].share[ko]) + '%</b>가 ' + org[0].name + '. ' + ko + '에 평소보다 많이 오는 권역은 <b>' + relTop.name + '</b>',
          segTop.length && ko + '에 가장 많은 집단 — ' + segTop.join(', ')
        ].filter(Boolean);
        return P.head('한눈에 — ' + ko, '위 그래프 숫자 요약') + '<ul class="jc-sum">' + li.map(function (t) { return '<li>' + t + '</li>'; }).join('') + '</ul>';
      } },
      { col: 12, row: '5', cls: 'more', html: function () { return C.live('ai', function () { return C.aiPanel('who', ko, AIQ(ko)); }); } },
      { col: 12, row: '6', cls: 'more', html: function () {
        return '<div class="jc-note"><b>해석할 때 주의</b> · 입도객 수 기준이며 원인을 단정하지 않습니다. · 겨울은 12월 + 다음 해 1·2월, 연도는 12월이 속한 해입니다. · 비교는 전년 같은 계절 기준이며, 그래프의 어두운 띠는 코로나 기간(2020~2022)입니다. · 출발 권역은 통신 기반 방문 건수(사람 수 아님)이며 2019년부터, 연령은 2019년부터 집계됩니다. · 출발 권역·원그래프 비중은 고른 기간(' + PT() + ')의 해당 계절 합계 기준입니다.<br>출처: 제주관광공사 입도객(국적·목적·형태·연령·거주지) · 지도: 통계청 2013 행정구역 경계(southkorea-maps, 단순화) · API /api/visitors/season/*</div>';
      } }
    ];
  }

  /* ── 서버가 꺼져 있을 때: data.js 예시값 · 새 화면과 같은 자리 구성 (지도·원그래프는 서버를 켜야 나옴) ── */
  function fallback(s, why) {
    var dom = s.visitors - s.foreignN, fp = s.foreignN / s.visitors * 100;
    var off = function (what, api) { return '<div class="empty"><b>' + (why || what) + '</b><code>' + api + '</code></div>'; };
    return [
      P.kpi('users', s.ko + ' 월평균 입도객', P.f1(s.visitors), '만 명', s.ko + ' · ' + s.range + ' · 예시값'),
      P.kpi('globe', s.ko + ' 외국인 월평균', P.f1(s.foreignN), '만 명', '전체의 ' + P.f1(s.foreign) + '% · 예시값'),
      P.kpi('users', s.ko + ' 내국인 월평균', P.f1(dom), '만 명', '입도객 − 외국인'),
      P.kpi('pin', s.ko + ' 내국인 출발 권역', '--', '', '서버를 켜면 나옵니다', true),
      { col: 12, row: '2', html: function () {
        return P.head('어디서 제주로 오나? — ' + s.ko, '') + off('서버를 켜면 국적·출발 권역 지도가 나옵니다', '/api/visitors/season/segments');
      } },
      { col: 7, row: '3', html: function () {
        return P.head('내국인 · 외국인 구성 — ' + s.ko, '월평균 · 예시값') +
          '<div style="display:flex;flex-direction:column;gap:calc(14*var(--u));margin-bottom:calc(18*var(--u))">' +
          '<div class="ratio"><i style="width:' + (100 - fp) + '%">내국인 ' + P.f1(dom) + '만</i><i style="width:' + Math.max(fp, 14) + '%">' + P.f1(s.foreignN) + '만</i></div>' +
          '<div class="legend"><span>내국인 ' + P.f1(100 - fp) + '%</span><span>외국인 ' + P.f1(fp) + '%</span></div></div>' +
          P.head('계절별 외국인 방문객', '월평균 · 만 명') + P.hbars(P.seasonRows(s, function (x) { return x.foreignN; }), 12);
      } },
      { col: 5, row: '3', html: function () {
        return P.head('이 계절엔 누가 오나? — ' + s.ko, '') + off('서버를 켜면 방문 목적·여행 형태·연령 원그래프가 나옵니다', '/api/visitors/season/segments');
      } }
    ];
  }

  JejuSub.page('who', { load: load, tiles: tiles, long: true });
})();
