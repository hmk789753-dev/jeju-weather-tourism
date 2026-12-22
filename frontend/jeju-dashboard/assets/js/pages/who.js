/* ─────────────────────────────────────────────────────────────
   누게 오맨 (who.html) — 누가 제주에 오나 (담당: 김경철)
   · 화면: 숫자 카드 4 → 어디서 제주로 오나(지도) → 계절 달 방문 막대(계절 버튼에 따라 바뀜, 뭐에 쓰젠과 같은 모양) + 누가 오나 원그래프 → 한눈에 (유리 박스 안 스크롤) · AI 인사이트는 상단 검색창 드롭다운
   · 데이터: 팀 백엔드 (backend/app/routers/season.py, 명세 docs/04_API_명세.md '계절' 절)
       /api/visitors/season/trend     계절연도 × 계절 하루 평균 입도객 (내국인·외국인)
       /api/visitors/season/segments  집단별 계절 비중 (방문 목적·여행 형태·연령 / 외국인 국적 country / 내국인 출발 권역 origin)
       /api/visitors/monthly          월별 내국인·외국인 방문 수 (고른 기간의 첫 달 ~ 마지막 달)
   · 비교 기준 = 고른 기간의 처음 → 끝 (JejuCharts.span). 계절마다 기간 안 석 달이 다 찬 첫 계절과 마지막 계절을 비교 (숫자 카드·국적 모두)
     기간 안에 그 계절이 하나뿐이면 비교 없음(기간 밖 전년 안 씀) · 기준이 코로나 기간이면 경고 — 2026-12-21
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

  function load() {
    // 4계절이 모두 들어 있는 API → 처음 한 번만 부르고 이후엔 기억한 값 사용
    // 1) trend 로 계절마다 최근 완료 계절·자료 마지막 달을 알아낸 뒤 2) 나머지를 한꺼번에 부름 (날짜를 코드에 박지 않음)
    var seg = function (dim, r) { return JejuAPI.get('/api/visitors/season/segments', r ? { dim: dim, start: r[0], end: r[1] } : { dim: dim }); };
    // 기간을 고르지 않았으면 기간 달력의 기본(최근 3년)으로 — 상단 버튼에 보이는 기간과 화면 숫자를 맞춤
    var R = JejuCharts.span.range();
    // 고른 기간 그대로 받음 (2026-12-21: 기간 밖 전년과 비교하지 않음)
    return JejuAPI.get('/api/visitors/season/trend', { start: JejuCharts.span.from(), end: R.end }).then(function (trend) {
      // 월별 그래프 범위 = 고른 기간 안 계절의 첫 달 ~ 마지막 달
      var inP = trend.filter(function (p) { return p.end_month >= R.start; });
      var firstMonth = inP.reduce(function (m, p) { return p.start_month < m ? p.start_month : m; }, '9999-12');
      var lastMonth = inP.reduce(function (m, p) { return p.end_month > m ? p.end_month : m; }, '0000-01');
      // 국적 비중: 계절마다 비교 기준 계절(기간 처음)과 마지막 계절
      var kos = JejuCharts.SEASONS.map(function (ko) { return { ko: ko, sp: JejuCharts.span(trend, ko) }; }).filter(function (x) { return x.sp && x.sp.base; });
      var countryCalls = [];
      kos.forEach(function (x) {
        countryCalls.push(seg('country', [x.sp.base.start_month, x.sp.base.end_month]), seg('country', [x.sp.now.start_month, x.sp.now.end_month]));
      });
      // 2026-12-22: 지도 국적 비중 = 고른 기간 전체(출발 권역과 같은 기준) · 처음 → 끝 계절 짝은 변화(작은 숫자)·'가장 늘어난 국적'용
      var countryAll = seg('country', [R.start, R.end]).catch(function () { return null; });
      return Promise.all([
        seg('purpose'), seg('travel_type'), seg('age'), seg('origin'),
        JejuAPI.get('/api/visitors/monthly', { start: firstMonth, end: lastMonth })
      ].concat(countryCalls, [countryAll])).then(function (r) {
        var country = {};
        kos.forEach(function (x, k) { country[x.ko] = { year: x.sp.now.season_year, y0: x.sp.base.season_year, base: r[5 + k * 2], now: r[6 + k * 2] }; });
        return { trend: trend, seg: { purpose: r[0], travel_type: r[1], age: r[2] }, origin: r[3], monthly: r[4], country: country, countryAll: r[r.length - 1] };
      });
    });
  }

  // 고른 기간에 자료가 없을 때 쓰는 문구 (두 탭 공통) · none(글, 이유) = 빈 칸
  var NODATA = '해당 기간의 데이터는 없습니다';
  var none = function (t, why) { return '<div class="empty"><b>' + t + '</b>' + (why ? '<code>' + why + '</code>' : '') + '</div>'; };

  var pp = function (n) { return (n > 0 ? '+' : '') + P.f1(n) + '%p'; };

  // 국적: 기타(아시아)·기타(서구등)는 '그 외 나라'로 합침
  //   p = 고른 기간 전체의 이 계절 비중 (지도·표) · a = 비교 기준 계절(기간 처음), b = 마지막 계절 (짝이 있을 때만, 변화 표시용)
  function countries(d, ko) {
    var by = {}, c = d.country[ko], src = [];
    if (d.countryAll) src.push(['p', d.countryAll]);
    if (c) src.push(['a', c.base], ['b', c.now]);
    src.forEach(function (x) {
      x[1].items.forEach(function (i) {
        var n = i.name.indexOf('기타') === 0 ? '그 외 나라' : i.name, r = by[n] = by[n] || { name: n, p: 0, a: 0, b: 0, dp: 0, da: 0, db: 0, raw: [] };
        r[x[0]] += i.share_pct[ko] || 0; r['d' + x[0]] += i.daily_avg[ko] || 0;
        if (x[0] === 'p' && n !== i.name) r.raw.push({ name: i.name, p: i.share_pct[ko] || 0 });   // 원천 '기타(서구등)'·'기타(아시아)'
      });
    });
    return Object.keys(by).map(function (k) { return by[k]; }).filter(function (r) { return r.p || r.a || r.b; });
  }
  // 출발 권역: rel = 그 계절 비중 ÷ 그 권역 계절 평균 비중 × 100 (평소보다 많이 오나)
  // 고른 기간에 그 계절 출발 권역 값이 없으면 빼고 그림
  function origins(d, ko) {
    return d.origin.items.filter(function (i) { return i.share_pct[ko] != null; }).map(function (i) {
      var vs = D.seasonOrder.map(function (k) { return i.share_pct[D.seasons[k].ko]; }).filter(function (v) { return v != null; });
      var m = vs.reduce(function (a, v) { return a + v; }, 0) / vs.length;
      return { name: i.name, share: i.share_pct, rel: function (ko) { return i.share_pct[ko] / m * 100; }, mean: m };
    });
  }

  // 지도에 그릴 국적: 비중 큰 7개 + 그 외 나라
  function foreignRows(d, ko) {
    var cs = countries(d, ko); if (!cs.length) return [];   // 고른 기간에 국적 자료가 없으면 국기 없이
    var top = cs.filter(function (c) { return c.name !== '그 외 나라'; }).sort(function (a, b) { return b.p - a.p; }).slice(0, 7);
    var rest = cs.filter(function (c) { return top.indexOf(c) < 0; }).reduce(function (r, c) {
      r.p += c.p; r.a += c.a; r.b += c.b; r.dp += c.dp; r.da += c.da; r.db += c.db;
      if (c.name === '그 외 나라') r.raw = c.raw; else r.small.push(c);   // 툴팁에 안에 든 나라를 보여 주려고 기억
      return r;
    }, { name: '그 외 나라', p: 0, a: 0, b: 0, dp: 0, da: 0, db: 0, raw: [], small: [] });
    return top.concat([rest]);
  }

  // '그 외 나라' 안에 든 것: 원천 자료가 나라를 나누지 않은 '기타' + 비중이 작아 지도 7개에 못 든 나라 (2026-12-22)
  function restList(c) {
    return c.raw.concat(c.small).filter(function (x) { return x.p > 0; }).sort(function (a, b) { return b.p - a.p; })
      .map(function (x) { return x.name + ' ' + P.f1(x.p) + '%'; }).join(', ');
  }
  function restTip(c) {
    if (!c.small) return '';
    var raw = c.raw.filter(function (x) { return x.p > 0; }).sort(function (a, b) { return b.p - a.p; });
    var small = c.small.filter(function (x) { return x.p > 0; }).sort(function (a, b) { return b.p - a.p; });
    return '\n\n이 안에 든 것' +
      (raw.length ? '\n· 원천 자료의 ' + raw.map(function (x) { return x.name + ' ' + P.f1(x.p) + '%'; }).join(', ') + ' (나라 구분 없음)' : '') +
      (small.length ? '\n· 작아서 합친 나라: ' + small.map(function (x) { return x.name + ' ' + P.f1(x.p) + '%'; }).join(', ') : '');
  }

  /* ── 지도: 어디서 제주로 오나 (숫자 카드 바로 아래) ── */
  function mapTile(ko, d, org, sp) {
    var C = JejuCharts, crow = foreignRows(d, ko), cy = sp.now.season_year, by = sp.by;   // by = 비교 기준 해 (기간 첫해)
    var pair = !!(d.country[ko] && sp.base);   // 처음 → 끝 비교 짝이 있나 (기간에 이 계절이 하나뿐이면 없음)
    return { col: 12, row: '2', cls: 'more', html: function () {
        if (!window.JEJU_MAP) return P.head('어디서 제주로 오나? — ' + ko, '') + P.empty('지도 파일(korea_map.js)을 불러오지 못했습니다', 'assets/js/korea_map.js');
        var dom = org.map(function (o) {
          var at = REGION_AT[o.name] || {};
          return { name: o.name, lon: at.lon, lat: at.lat, bend: at.bend, dx: at.dx, dy: at.dy, anchor: at.anchor, share: o.share[ko],
            tip: o.name + ' → 제주 · ' + ko + '\n내국인 관광객 중 ' + P.f1(o.share[ko]) + '% (' + PT() + ')\n4계절 평균 ' + P.f1(o.mean) + '% · 이 계절은 평소의 ' + Math.round(o.rel(ko)) + '%' };
        }).filter(function (r) { return r.lon != null; });
        var fr = crow.map(function (c) {
          var dd = c.b - c.a;
          return { name: c.name, share: c.p, sub: pair ? pp(dd) : '', up: dd >= 0,
            tip: c.name + ' → 제주 · ' + ko + '\n외국인 입도객 중 ' + P.f1(c.p) + '% (' + PT() + ' ' + ko + ' 평균)' +
              (pair ? '\n' + by + ' ' + ko + ' ' + P.f1(c.a) + '% → ' + cy + ' ' + ko + ' ' + P.f1(c.b) + '% (' + pp(dd) + ')' : '') + restTip(c) };
        });
        return P.head('어디서 제주로 오나? — ' + ko, '화살표 굵기 = 비중 · 계절은 위 계절 버튼으로') +
          C.legend([['sw', '내국인 출발 권역 · 내국인 관광객 중 비중 (' + (org.length ? PT() : NODATA) + ')', '#fff'], ['sw', '외국인 국적 · 외국인 입도객 중 비중 (' + (crow.length ? PT() : NODATA) + ')', 'var(--accent)']]) +
          C.flowMap(window.JEJU_MAP, dom, fr) +
          '<div class="jc-how">' + (pair ? '국기 옆 작은 숫자 = 고른 기간의 처음 → 끝(' + by + ' → ' + cy + ' ' + ko + ') 비중 변화' : '기간 안에 ' + ko + '이 하나뿐이라 처음 → 끝 변화는 표시하지 않음') + (sp.warn ? ' · <b>' + sp.warn + '</b>' : '') + '. 내국인 출발 권역은 통신 기반 방문 건수라 사람 수가 아니라 비중으로만 봅니다. 화살표에 마우스를 올리면 자세한 수치.</div>' +
          C.table(['구분', '출발', ko + ' 비중 (기간 평균)', '비교'],
            org.map(function (o) { return ['내국인', o.name, P.f1(o.share[ko]) + '%', '계절 평균 ' + P.f1(o.mean) + '%']; })
              .concat(crow.map(function (c) { return ['외국인', c.name + (c.small ? ' (' + restList(c) + ')' : ''), P.f1(c.p) + '%', pair ? by + ' ' + P.f1(c.a) + '% → ' + cy + ' ' + P.f1(c.b) + '% (' + pp(c.b - c.a) + ')' : '--']; })));
      } };
  }

  /* ── API 데이터로 그리기 ── */
  function tiles(s, d) {
    if (!d) return fallback(s);
    var ko = s.ko, C = JejuCharts, st = C.state;
    var sp = C.span(d.trend, ko);   // 비교 짝: 기간 처음 → 끝 (하나뿐이면 비교 없음)
    if (!sp) return noData(s, '고른 기간(' + PT() + ')에 석 달이 다 찬 ' + ko + '이 없습니다');   // 예: 2025.12~2026.11 의 가을은 자료가 10월까지라 미완료
    var lp = sp.now, b0 = sp.base;   // b0 = 비교 기준 계절
    var cs = countries(d, ko).filter(function (c) { return c.name !== '그 외 나라'; });
    var grow = d.country[ko] ? cs.slice().sort(function (x, y) { return (y.b - y.a) - (x.b - x.a); })[0] : null;
    var warn = sp.short ? ' · ' + sp.short : '';   // 숫자 카드는 짧게 (긴 설명은 지도·폭포 설명에)
    var org = origins(d, ko).sort(function (x, y) { return y.share[ko] - x.share[ko]; });

    // 선 그래프: 고른 기간의 월별 방문 수 (내국인·외국인을 같은 y축에)
    var months = d.monthly || [];

    var dimOf = function () { return st.dim && DIMS[st.dim] ? st.dim : 'purpose'; };
    var pTot = sp.avg('total_daily', null, sp.days) || lp.total_daily, pFo = sp.avg('foreign_daily', null, sp.days) || lp.foreign_daily;   // 기간 평균 (날수 가중)
    // 숫자 카드 = 기간 평균 계절 합계 (2026-12-22): 고른 기간 안 이 계절 합계를 계절연도마다 더해 평균 · 석 달이 다 찬 계절만 (없으면 있는 달로, 아래 글에 표시)
    var full = sp.pts.filter(function (p) { return p.is_complete; }), cu = full.length ? full : sp.pts;
    var mean = function (f) { return cu.reduce(function (t, p) { return t + f(p); }, 0) / cu.length; };
    var sTot = mean(function (p) { return p.total_visitors; }), sFo = mean(function (p) { return p.foreign_daily * sp.days(p); });
    var part = full.length ? '' : ' · ' + cu[0].months + '개월치';

    var first = [
      // 2026-12-21: 숫자 = 고른 기간 안 이 계절 평균, 아래 글 = 기간 처음 → 끝 비교 (기간 밖 자료 없음)
      P.kpi('users', ko + ' 입도객 · 기간 평균', P.f1(sTot / 1e4), '만 명',
        sp.yyTxt(b0 && b0.total_daily, lp.total_daily, ko) + part + warn),
      P.kpi('globe', ko + ' 외국인 입도객 · 기간 평균', P.f1(sFo / 1e4), '만 명',
        sp.yyTxt(b0 && b0.foreign_daily, lp.foreign_daily, ko) + ' · 기간 전체의 ' + P.f1(pTot ? pFo / pTot * 100 : 0) + '%' + part + warn),
      grow
        ? P.kpi('flag', ko + ' 가장 늘어난 국적', grow.name, '',
            '외국인 중 ' + P.f1(grow.a) + '% → ' + P.f1(grow.b) + '% (' + sp.yy + ')' + warn)
        : P.kpi('flag', ko + ' 가장 늘어난 국적', '--', '', NODATA + ' (비교할 계절)', true),
      org.length
        ? P.kpi('pin', ko + ' 내국인 중 ' + org[0].name, P.f1(org[0].share[ko]), '%',
            (org[1] ? '다음: ' + org[1].name + ' ' + P.f1(org[1].share[ko]) + '% · ' : '') + PT())
        : P.kpi('pin', ko + ' 내국인 출발 권역', '--', '', NODATA, true),

      mapTile(ko, d, org, sp),
      { col: 7, row: '3', html: function () {
        if (!months.length) return P.head('월별 방문', '') + none(NODATA, '/api/visitors/monthly');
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
        if (!groups.length) return P.head(ko + ' 달마다 방문객', '') + none(NODATA, '고른 기간(' + PT() + ')에 ' + ko + ' 달이 없음');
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
          if (!items.length) return head + '<div class="empty"><b>' + NODATA + '</b></div>';
          return head +
            C.donut(items.map(function (i) {
              return { name: i.name, v: i.share_pct[ko], tip: i.name + ' · ' + ko + '\n' + DIMS[k] + ' 중 ' + i.share_pct[ko] + '%\n4계절 평균 ' + P.f1(avg(i)) + '%' };
            }), { center: [top ? Math.round(top.share_pct[ko]) + '%' : '', top ? top.name : ''], w: 500, h: 250 });
        });
      } }
    ];
    return first.concat(more(ko, d, { lp: lp, b0: b0, sp: sp, grow: grow, org: org, months: months }));
  }

  /* ── 아래로 짧은 스크롤: 한눈에 · 주의 (AI 인사이트는 상단 검색창 드롭다운) ── */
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
          x.b0 && x.grow && '외국인 비율 ' + x.sp.by + ' ' + P.f1(x.b0.foreign_ratio_pct) + '% → ' + x.lp.season_year + ' <b>' + P.f1(x.lp.foreign_ratio_pct) + '%</b>. 가장 늘어난 국적은 <b>' + x.grow.name + '</b> (' + pp(x.grow.b - x.grow.a) + ')',
          org.length && '내국인 관광객의 <b>' + P.f1(org[0].share[ko]) + '%</b>가 ' + org[0].name + '. ' + ko + '에 평소보다 많이 오는 권역은 <b>' + relTop.name + '</b>',
          segTop.length && ko + '에 가장 많은 집단 — ' + segTop.join(', ')
        ].filter(Boolean);
        return P.head('한눈에 — ' + ko, '위 그래프 숫자 요약') + '<ul class="jc-sum">' + li.map(function (t) { return '<li>' + t + '</li>'; }).join('') + '</ul>';
      } },
      { col: 12, row: '5', cls: 'more', html: function () {
        return '<div class="jc-note"><b>해석할 때 주의</b> · 입도객 수 기준이며 원인을 단정하지 않습니다. · 겨울은 12월 + 다음 해 1·2월, 연도는 12월이 속한 해입니다. · 비교는 고른 기간(' + PT() + ') 안에서 석 달이 다 찬 처음 계절 → 마지막 계절입니다(그 계절이 하나뿐이면 비교하지 않고, 기간 밖 자료는 쓰지 않음). 두 해 이상 떨어지면 연평균 증감률을 함께 적습니다. 옅은 막대는 코로나 기간(2020~2023)이며, 비교 기준이 그 안이면 숫자 카드에 표시합니다. · 출발 권역은 통신 기반 방문 건수(사람 수 아님)입니다. · 자료는 2020.01 – 2026.10만 씁니다. · 출발 권역·원그래프 비중은 고른 기간(' + PT() + ')의 해당 계절 합계 기준입니다.<br>출처: 제주관광공사 입도객(국적·목적·형태·연령·거주지) · 지도: 통계청 2013 행정구역 경계(southkorea-maps, 단순화) · API /api/visitors/season/*</div>';
      } }
    ];
  }

  /* ── 고른 기간에 이 계절 자료가 없을 때: 숫자 카드는 '--', 아래는 '해당 기간의 데이터는 없습니다' (예시값은 서버가 꺼졌을 때만) ── */
  function noData(s, why) {
    var k = function (ic, t, u) { return P.kpi(ic, s.ko + ' ' + t, '--', u || '', NODATA, true); };
    return [
      k('users', '입도객 · 기간 평균', '만 명'), k('globe', '외국인 입도객 · 기간 평균', '만 명'), k('flag', '가장 늘어난 국적'), k('pin', '내국인 출발 권역'),
      { col: 12, row: '2', html: function () { return P.head('누게 오맨? — ' + s.ko, PT()) + none(NODATA, why + ' · 기간이나 계절을 바꿔 보세요'); } }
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

  // AI 인사이트 = 상단 검색창 드롭다운 한 곳에서만 (2026-12-21 아래쪽 타일에서 옮김 · search.js 드롭다운 모드)
  //   검색창을 누르면 예시 질문 · 인사이트 생성 · 답(핵심 | 근거 데이터 | 제안)이 펼쳐짐 · 질문은 고른 기간으로
  if (window.JejuSearch) JejuSearch.use({
    dropdown: function (ko) { return JejuCharts.live('ai', function () { return JejuCharts.aiPanel('who', ko, AIQ(ko)); }); },
    ask: function (q, ko) { JejuCharts.askAI('who', ko, q); }
  });

  JejuSub.page('who', { load: load, tiles: tiles, long: true });
})();
