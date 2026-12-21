/* ─────────────────────────────────────────────────────────────
   뭐에 쓰젠 (spend.html) — 무엇에 쓰나 (담당: 김경철)
   · 화면: 숫자 카드 4 → 월별 관광 소비 선 그래프 + 업종 비중 원그래프 → 전년보다 실제로 늘었나(폭포 2) → 관광객 vs 도민 + 한눈에 → AI (유리 박스 안 스크롤)
   · 데이터: 팀 백엔드 (backend/app/routers/season.py · spending.py, 명세 docs/04_API_명세.md)
       /api/spending/season/trend        계절연도 × 계절 하루 평균 관광 소비 (전년 대비 yoy_pct)
       /api/spending/tour/industry/monthly  월별 관광 총소비 (내국인·외국인, 고른 기간)
       /api/spending/season              업종별 계절 하루 평균 소비 (고른 기간 합계) → 업종 비중
       /api/spending/season/decompose    전년 → 최근 계절 소비 변화를 입도객·1인당·물가로 나눔
       /api/spending/season/consumer     BC카드 관광객 vs 도민 계절 쏠림 (2020년부터)
       /api/spending/season/country      외국인 카드 소비: 카드 발급 국가별 비중·업종 구성·1회 평균 결제액 (2020년부터)
       /api/spending/season?by=mid       업종 중분류 22개 (면세점·골프장·렌터카 등)
   · 비교 기준 = 전년 같은 계절. 계절마다 '고른 기간 안에서 석 달이 다 찬 가장 최근 계절'과 그 전년 (누게 오맨과 같음)
   · 데이터랩 외국인 소비는 2026.3월부터 약 1.6~1.9배로 계단식 상승(집계 기준 변화 의심) → 그 달이 들어간 비교·그래프엔 경고 표시
   · 서버가 꺼져 있으면 data 가 null → 아래 fallback() 이 '데이터 연결 예정' 자리로 그림
   ───────────────────────────────────────────────────────────── */
(function () {
  // 화면 문구의 기간: 상단 기간 달력에서 고른 기간 (안 고르면 '최근 3년') — 2026-12-17 최글라라
  function PT() { return window.JejuPeriod ? JejuPeriod.text() : '최근 3년'; }
  var P = JejuSub.parts;
  var JUMP = '2026-03';      // 이 달부터 외국인 소비 집계가 계단식으로 뜀
  var VTS = { all: '전체', dom: '내국인', fo: '외국인' };
  var SEASON_OF = function (ym) { var m = +ym.slice(5); return m >= 3 && m <= 5 ? '봄' : m <= 8 && m >= 6 ? '여름' : m >= 9 && m <= 11 ? '가을' : '겨울'; };
  var shiftY = function (ym, n) { return (+ym.slice(0, 4) + n) + ym.slice(4); };   // 'YYYY-MM' 연도만 옮김
  var soft = function (p) { return p.catch(function () { return null; }); };   // 기간에 자료가 없으면(404) 그 부분만 비움

  function lastFull(rows, ko) { var xs = rows.filter(function (p) { return p.season === ko && p.is_complete; }); return xs[xs.length - 1]; }

  function load() {
    // 기간을 고르지 않았으면 기간 달력의 기본(최근 3년)으로 — 상단 버튼에 보이는 기간과 화면 숫자를 맞춤
    var R = window.JejuPeriod ? (JejuPeriod.range || JejuPeriod.DEFAULT) : { start: '2023-03', end: '2026-02' };
    return JejuAPI.get('/api/spending/season/trend', { start: R.start, end: R.end }).then(function (trend) {
      // 계절마다 최근 완료 계절의 연도 → 그 전년과 비교하는 소비 분해를 연도별로 한 번씩
      var years = [], kos = [];
      JejuCharts.SEASONS.forEach(function (ko) { var lp = lastFull(trend, ko); if (!lp) return; kos.push({ ko: ko, lp: lp }); if (years.indexOf(lp.season_year) < 0) years.push(lp.season_year); });
      // 외국인 카드 소비(국가별): 계절마다 최근 계절과 그 전년 같은 계절 구간
      var cty = function (a, b) { return soft(JejuAPI.get('/api/spending/season/country', { start: a, end: b })); };
      var countryCalls = [];
      kos.forEach(function (x) { countryCalls.push(cty(shiftY(x.lp.start_month, -1), shiftY(x.lp.end_month, -1)), cty(x.lp.start_month, x.lp.end_month)); });
      return Promise.all([
        JejuAPI.get('/api/spending/tour/industry/monthly', { industry_large: '전체', start: R.start, end: R.end }),
        soft(JejuAPI.get('/api/spending/season', { visitor_type: '내국인' })),
        soft(JejuAPI.get('/api/spending/season', { visitor_type: '외국인' })),
        soft(JejuAPI.get('/api/spending/season/consumer')),
        soft(JejuAPI.get('/api/spending/season', { visitor_type: '내국인', by: 'mid' })),
        soft(JejuAPI.get('/api/spending/season', { visitor_type: '외국인', by: 'mid' }))
      ].concat(years.map(function (y) { return soft(JejuAPI.get('/api/spending/season/decompose', { base_year: y - 1, target_year: y })); }), countryCalls)).then(function (r) {
        var N = 6, dec = {}, country = {};
        years.forEach(function (y, k) { dec[y] = r[N + k]; });
        kos.forEach(function (x, k) { country[x.ko] = { year: x.lp.season_year, base: r[N + years.length + k * 2], now: r[N + years.length + k * 2 + 1] }; });
        // 월별: 한 달에 내국인·외국인 두 줄 → 한 줄로
        var by = {};
        r[0].forEach(function (x) {
          var m = by[x.year_month] = by[x.year_month] || { year_month: x.year_month, season: SEASON_OF(x.year_month), dom: 0, fo: 0 };
          m[x.visitor_type === '외국인' ? 'fo' : 'dom'] += x.spending_krw;
        });
        var monthly = Object.keys(by).sort().map(function (k) { return by[k]; });
        return { trend: trend, monthly: monthly, ind: { dom: r[1], fo: r[2] }, mid: { dom: r[4], fo: r[5] }, con: r[3], dec: dec, country: country };
      });
    });
  }

  var eok = function (krw) { return (krw / 1e8).toFixed(1); };   // 원 → 억 원
  var man = function (krw) { return (krw / 1e4).toFixed(1); };   // 원 → 만 원
  var pct = function (n) { return n == null ? '--' : (n > 0 ? '+' : '') + P.f1(n) + '%'; };

  // 업종 비중: vt = all/dom/fo · 이 계절 하루 평균 소비를 업종끼리 나눔 (고른 기간 합계 기준)
  function industries(d, vt, ko) {
    var acc = {};
    (vt === 'all' ? ['dom', 'fo'] : [vt]).forEach(function (k) {
      var x = d.ind[k]; if (!x) return;
      x.items.forEach(function (i) {
        var a = acc[i.industry_large] = acc[i.industry_large] || { name: i.industry_large, v: 0, avg: 0 };
        a.v += i.daily_avg_krw[ko] || 0;
        a.avg += JejuCharts.SEASONS.reduce(function (t, s) { return t + (i.daily_avg_krw[s] || 0); }, 0) / 4;
      });
    });
    var xs = Object.keys(acc).map(function (k) { return acc[k]; }), tot = xs.reduce(function (t, x) { return t + x.v; }, 0) || 1;
    xs.forEach(function (x) { x.share = x.v / tot * 100; });
    return xs;
  }
  // 색 순서: 전체(내+외) 4계절 평균 소비 순으로 고정 → 계절·구분을 바꿔도 같은 업종은 같은 색
  function indOrder(d) {
    return industries(d, 'all', '봄').sort(function (a, b) { return b.avg - a.avg; }).map(function (x) { return x.name; });
  }

  // 업종 중분류: vt = all/dom/fo · 고른 대분류(ind) 안에서 이 계절 하루 평균 소비 비중
  function mids(d, vt, ko, ind) {
    var acc = {};
    (vt === 'all' ? ['dom', 'fo'] : [vt]).forEach(function (k) {
      var x = d.mid[k]; if (!x) return;
      x.items.forEach(function (i) {
        if (i.industry_large !== ind) return;
        var a = acc[i.industry_mid] = acc[i.industry_mid] || { name: i.industry_mid, v: 0 };
        a.v += i.daily_avg_krw[ko] || 0;
      });
    });
    var xs = Object.keys(acc).map(function (k) { return acc[k]; }), tot = xs.reduce(function (t, x) { return t + x.v; }, 0) || 1;
    xs.forEach(function (x) { x.share = x.v / tot * 100; });
    return xs.sort(function (a, b) { return b.v - a.v; });
  }
  // 외국인 카드 소비(국가별): 비중 1% 이상 나라 + 나머지는 '그 외 나라'로 합침 · a = 전년, b = 최근 계절
  function countryRows(c, ko) {
    if (!c || !c.now) return null;
    var base = {}; if (c.base) c.base.items.forEach(function (i) { base[i.country] = i; });
    var inds = c.now.industries, keep = [], rest = { country: '그 외 나라', v: 0, n: 0, ind: {}, a: 0, has: false };
    c.now.items.forEach(function (i) {
      var sh = i.share_pct[ko]; if (sh == null) return;
      var b = base[i.country], row = { country: i.country, share: sh, a: b ? b.share_pct[ko] : null, perUse: i.per_use_krw[ko], v: i.spending_krw[ko],
        parts: inds.map(function (k) { return i.industry_share_pct[k][ko]; }) };
      if (sh >= 1 && i.country !== '그 외 나라') keep.push(row);
      else {   // 금액 가중으로 합침
        rest.has = true; rest.share = (rest.share || 0) + sh; rest.a += row.a || 0; rest.v += row.v || 0; rest.n += row.v && row.perUse ? row.v / row.perUse : 0;
        inds.forEach(function (k, j) { rest.ind[k] = (rest.ind[k] || 0) + (row.parts[j] || 0) * (row.v || 0) / 100; });
      }
    });
    keep.sort(function (x, y) { return y.share - x.share; });
    if (rest.has) keep.push({ country: '그 외 나라', share: rest.share, a: c.base ? rest.a : null, perUse: rest.n ? rest.v / rest.n : null, v: rest.v,
      parts: inds.map(function (k) { return rest.v ? rest.ind[k] / rest.v * 100 : 0; }) });
    return { inds: inds, rows: keep };
  }

  /* ── API 데이터로 그리기 ── */
  function tiles(s, d) {
    if (!d) return fallback(s);
    var ko = s.ko, C = JejuCharts, st = C.state;
    var lp = lastFull(d.trend, ko);
    if (!lp) return fallback(s, '고른 기간(' + PT() + ')에 석 달이 다 찬 ' + ko + '이 없습니다');
    var jump = lp.end_month >= JUMP;                               // 최근 계절이 외국인 집계 변화 뒤
    var decR = d.dec[lp.season_year], decS = decR ? decR.items.filter(function (i) { return i.season === ko; }) : [];
    var dD = decS.filter(function (i) { return i.visitor_type === '내국인'; })[0], dF = decS.filter(function (i) { return i.visitor_type === '외국인'; })[0];
    var all = industries(d, 'all', ko).sort(function (a, b) { return b.share - a.share; }), top = all[0];
    var months = d.monthly, m0 = months.length ? months[0].year_month : '', m1 = months.length ? months[months.length - 1].year_month : '';
    var vtOf = function () { return VTS[st.vt] ? st.vt : 'all'; };
    var ORDER = indOrder(d);
    var indOf = function () { return ORDER.indexOf(st.ind) >= 0 ? st.ind : (top ? top.name : ORDER[0]); };   // 중분류로 펼칠 업종

    var first = [
      P.kpi('wallet', ko + ' 하루 평균 관광 소비', eok(lp.daily_avg_krw), '억 원',
        lp.season_year + ' ' + ko + (lp.yoy_pct == null ? '' : ' · 전년보다 ' + pct(lp.yoy_pct)) + (jump ? ' · 외국인 집계 변화 포함' : '')),
      dD && dD.real_spending_change_pct != null
        ? P.kpi('chart', ko + ' 내국인 소비, 물가 빼면', pct(dD.real_spending_change_pct), '',
            (lp.season_year - 1) + '→' + lp.season_year + ' · 결제액 ' + pct(dD.spending_change_pct) + ' · 외식 물가 ' + pct(dD.price_change_pct))
        : P.kpi('chart', ko + ' 내국인 소비, 물가 빼면', '--', '', '전년 자료 또는 물가 자료 없음', true),
      dD
        ? P.kpi('users', ko + ' 1인당 관광 소비', man(dD.target_per_capita_krw), '만 원',
            '내국인 · 전년보다 ' + pct(dD.per_capita_change_pct) + (dF ? ' · 외국인 ' + man(dF.target_per_capita_krw) + '만 원' : ''))
        : P.kpi('users', ko + ' 1인당 관광 소비', '--', '', '전년 자료 없음', true),
      top
        ? P.kpi('up', ko + ' 가장 많이 쓰는 업종', top.name, '', '관광 소비 중 ' + P.f1(top.share) + '% · ' + PT())
        : P.kpi('up', ko + ' 가장 많이 쓰는 업종', '--', '', '업종 자료 없음', true),

      { col: 7, row: '2', html: function () {
        if (!months.length) return P.head('내국인·외국인 월별 관광 소비', '') + P.empty('월별 소비를 불러오지 못했습니다', '/api/spending/tour/industry/monthly');
        var hasJump = m1 >= JUMP && m0 < JUMP;
        return P.head('내국인·외국인 월별 관광 소비', m0.replace('-', '.') + ' ~ ' + m1.replace('-', '.') + ' · 단위 억 원 · 옅은 띠 = ' + ko) +
          C.legend([['sw', '내국인', '#fff'], ['sw', '외국인', 'var(--accent)']]
            .concat(m0 <= '2022-12' && m1 >= '2020-01' ? [['sw', '코로나 기간', 'rgba(6,22,34,.4)']] : [])
            .concat(hasJump ? [['dash', '외국인 집계 기준 변화 (2026.3~)']] : [])) +
          C.monthLines(months, [{ key: 'dom', name: '내국인', col: '#fff' }, { key: 'fo', name: '외국인', col: 'var(--accent)' }], {
            season: ko, h: 300, covid: ['2020-01', '2022-12'], covidLabel: '코로나 기간 (2020~2022)',
            mark: hasJump ? { at: JUMP, label: '외국인 집계 변화' } : null,
            ax: function (t) { return Math.round(t / 1e8).toLocaleString('ko-KR') + '억'; },
            val: function (v) { return Math.round(v / 1e8).toLocaleString('ko-KR') + '억'; },
            tipRow: function (r) {
              return r.year_month.replace('-', '년 ') + '월 (' + r.season + ')\n내국인 ' + C.n0(r.dom / 1e8) + '억 원\n외국인 ' + C.n0(r.fo / 1e8) + '억 원' + (r.year_month >= JUMP ? '\n외국인: 집계 기준 변화 뒤' : '');
            }
          });
      } },
      { col: 5, row: '2', html: function () {
        // 바깥 'ind:d' = 조각을 누르면(업종 고름) 다시 그림, 안쪽 'vt' = 전체/내국인/외국인 버튼
        return C.live('ind:d', function () { return C.live('vt', function () {
          var vt = vtOf(), xs = industries(d, vt, ko);
          var head = P.head('어디에 쓰나? — ' + ko, VTS[vt] + ' 관광 소비 중 업종 비중 · ' + PT()) + C.chips('vt', Object.keys(VTS).map(function (k) { return [k, VTS[k]]; }), vt);
          if (!xs.length) return head + '<div class="empty"><b>고른 기간에 업종별 소비 자료가 없습니다</b><code>/api/spending/season</code></div>';
          xs.sort(function (a, b) { return ORDER.indexOf(a.name) - ORDER.indexOf(b.name); });
          var t = xs.slice().sort(function (a, b) { return b.share - a.share; })[0];
          return head + C.donut(xs.map(function (x) {
            return { name: x.name, v: Math.round(x.share * 10) / 10, tip: x.name + ' · ' + ko + '\n' + VTS[vt] + ' 관광 소비 중 ' + P.f1(x.share) + '%\n하루 평균 ' + eok(x.v) + '억 원' };
          }), { center: [Math.round(t.share) + '%', t.name], w: 500, h: 250, key: 'ind', sel: indOf() });
        }); });
      } }
    ];
    return first.concat(more(ko, d, { lp: lp, jump: jump, dD: dD, dF: dF, decS: decS, all: all, vtOf: vtOf, indOf: indOf, ORDER: ORDER }));
  }

  /* ── 아래로 스크롤: 전년보다 실제로 늘었나 · 관광객 vs 도민 · 한눈에 · AI · 주의 ── */
  function AIQ(ko) { return [ko + ' 관광 소비가 물가를 빼도 늘었나?', ko + '에 소비를 더 늘릴 업종은?', '1인당 씀씀이를 늘리려면?']; }
  function more(ko, d, x) {
    var C = JejuCharts, lp = x.lp, y0 = lp.season_year - 1, y1 = lp.season_year;
    // 두 폭포를 같은 눈금으로
    var wv = [0]; x.decS.forEach(function (i) { wv.push(i.visitors_change_pct, i.spending_change_pct); if (i.real_spending_change_pct != null) wv.push(i.real_spending_change_pct); });
    var lo = Math.min.apply(null, wv) - 6, hi = Math.max.apply(null, wv) + 8, wt = C.nice(lo, hi, 5);
    var wdom = [Math.min(wt[0], lo), Math.max(wt[wt.length - 1], hi)];
    // 2026-12-21 최글라라: BC카드 자료는 2020-01부터 → 그 전이 섞인 기간이면 빠진 계절이 생겨 spread=null, toFixed에서 화면이 깨지던 문제
    var con = d.con ? d.con.items.filter(function (i) { return i.spread != null; }).sort(function (a, b) { return b.spread - a.spread; }) : [];
    var dom = con.filter(function (i) { return i.consumer_type === '도민'; })[0], fo = con.filter(function (i) { return i.consumer_type === '외국인 관광객'; })[0];
    var indTop = function (vt) { var t = industries(d, vt, ko).sort(function (a, b) { return b.share - a.share; })[0]; return t ? '<b>' + t.name + '</b>(' + P.f1(t.share) + '%)' : ''; };
    var dec1 = function (i) {
      return i.visitor_type + ' 소비 <b>' + pct(i.spending_change_pct) + '</b> = 입도객 ' + pct(i.visitors_change_pct) + ' × 1인당 ' + pct(i.per_capita_change_pct) +
        (i.real_spending_change_pct != null ? ', 물가를 빼면 <b>' + pct(i.real_spending_change_pct) + '</b>' : '');
    };

    var CR = countryRows(d.country[ko], ko), cy = d.country[ko] ? d.country[ko].year : y1;
    var tiles = [
      { col: 7, row: '3', cls: 'more', html: function () {
        var head = P.head('어느 나라 관광객이 어디에 쓰나? — ' + ko, '외국인 카드 소비 · ' + cy + ' ' + ko + ' · 카드 발급 국가 기준');
        if (!CR || !CR.rows.length) return head + '<div class="empty"><b>고른 기간에 외국인 카드 소비 자료가 없습니다</b><code>2020년부터 · /api/spending/season/country</code></div>';
        var pp = function (n) { return n == null ? '' : ' (' + (n > 0 ? '+' : '') + P.f1(n) + '%p)'; };
        return head + C.how('막대 한 줄 = 그 나라 카드 소비의 업종 구성(100%). 오른쪽 = 외국인 카드 소비 중 그 나라 비중(괄호 = 전년 ' + (cy - 1) + ' 대비)과 결제 1건 평균 금액.') +
          C.legend(CR.inds.map(function (k, j) { var f = [['var(--accent)', 1], ['#fff', .85], ['var(--accent)', .55], ['#fff', .5], ['var(--accent)', .3]][j]; return ['sw', k, 'color-mix(in srgb, ' + f[0] + ' ' + Math.round(f[1] * 100) + '%, transparent)']; })) +
          C.stackBars(CR.rows.map(function (r) {
            return { label: r.country, strong: r === CR.rows[0], sub: P.f1(r.share) + '%' + pp(r.a == null ? null : r.share - r.a) + ' · 1건 ' + (r.perUse ? man(r.perUse) + '만 원' : '--'),
              parts: r.parts.map(function (v, j) { return { v: v, tip: r.country + ' · ' + CR.inds[j] + '\n이 나라 카드 소비 중 ' + P.f1(v) + '%\n외국인 카드 소비 중 ' + P.f1(r.share) + '%' + (r.perUse ? ' · 결제 1건 평균 ' + man(r.perUse) + '만 원' : '') }; }) };
          }), CR.inds, { flag: true, w: 680, R: 190 }) +
          C.table(['나라', '비중', '전년', '1건 평균'].concat(CR.inds), CR.rows.map(function (r) { return [r.country, P.f1(r.share) + '%', r.a == null ? '--' : P.f1(r.a) + '%', r.perUse ? man(r.perUse) + '만' : '--'].concat(r.parts.map(function (v) { return P.f1(v) + '%'; })); }));
      } },
      { col: 5, row: '3', cls: 'more', html: function () {
        // 바깥 'ind' = 업종(버튼·원그래프 조각), 안쪽 'vt:mid' = 전체/내국인/외국인 버튼
        return C.live('ind', function () { return C.live('vt:mid', function () {
          var ind = x.indOf(), vt = x.vtOf(), ms = mids(d, vt, ko, ind);
          var head = P.head('어디에 쓰나, 자세히 — ' + ind, VTS[vt] + ' · ' + ko + ' · 업종 안 비중 · ' + PT()) +
            C.chips('ind', x.ORDER.map(function (k) { return [k, k.replace('업', '')]; }), ind);
          if (!ms.length) return head + '<div class="empty"><b>중분류 자료가 없습니다</b><code>/api/spending/season?by=mid</code></div>';
          var mx = Math.max.apply(null, ms.map(function (m) { return m.share; }));
          return head + C.how('위 원그래프의 조각을 눌러도 바뀝니다. 막대 = 그 업종 소비 중 비중.') +
            '<div class="jc-hb">' + P.hbars(ms.map(function (m, k) { return { n: m.name, v: m.share, label: P.f1(m.share) + '%', on: k === 0 }; }), mx * 1.05) + '</div>' +
            C.table(['중분류', '업종 안 비중', '하루 평균'], ms.map(function (m) { return [m.name, P.f1(m.share) + '%', eok(m.v) + '억 원']; }));
        }); });
      } }
    ];
    [['내국인', x.dD], ['외국인', x.dF]].forEach(function (a, k) {
      tiles.push({ col: 6, row: '4', cls: 'more', html: function () {
        var i = a[1];
        return P.head(ko + ' 관광 소비, 전년보다 실제로 늘었나 — ' + a[0], i ? i.base_range.replace(/-/g, '.') + ' → ' + i.target_range.replace(/-/g, '.') : '') +
          (k === 0 ? C.how('왼쪽부터 쌓습니다. 사람이 늘어난 몫 + 1인당 씀씀이가 변한 몫 = 결제액 변화. 여기서 물가가 오른 몫을 빼면 실제 변화(강조색)입니다.')
            : C.how('두 그림은 같은 눈금입니다. 물가 = 제주 외식 메뉴 8개 평균 가격(근사치).' + (x.jump ? ' <b>' + y1 + ' ' + ko + '은 외국인 소비 집계 기준이 바뀐 뒤라 외국인 증가가 부풀려져 있을 수 있습니다.</b>' : ''))) +
          C.legend([['sw', '늘린 요인', '#fff'], ['open', '줄인 요인'], ['sw', '결제액 합계', 'rgba(255,255,255,.62)'], ['sw', '물가 뺀 합계', 'var(--accent)']]) +
          (i ? C.waterfall(i, wdom) : '<div class="empty"><b>' + y0 + ' ' + ko + ' 자료가 없어 비교할 수 없습니다</b><code>관광 소비는 2018년부터</code></div>');
      } });
    });
    tiles.push(
      { col: 6, row: '5', cls: 'more', html: function () {
        var head = P.head('계절은 관광객이 만든다 — 관광객 vs 도민', 'BC카드 · 쏠림 = 가장 센 계절 − 가장 약한 계절 · ' + PT());
        if (!con.length) return head + '<div class="empty"><b>고른 기간에 BC카드 자료가 없습니다</b><code>BC카드 소비는 2020년부터</code></div>';
        var mx = Math.max.apply(null, con.map(function (i) { return i.spread; }));
        return head + C.how('1년 평균 = 100으로 놓고, 계절마다 얼마나 오르내리는지 봅니다. 도민은 계절을 거의 타지 않고, 계절 차이는 관광객(특히 외국인)이 만듭니다.') +
          P.hbars(con.map(function (i) { return { n: i.consumer_type, v: i.spread, label: i.spread.toFixed(1), on: i.consumer_type !== '도민' }; }), mx * 1.05) +
          C.table(['구분'].concat(C.SEASONS), con.map(function (i) { return [i.consumer_type].concat(C.SEASONS.map(function (s) { return i.index[s] == null ? '--' : Math.round(i.index[s]); })); }));
      } },
      { col: 6, row: '5', cls: 'more', html: function () {
        var li = [
          lp.season_year + ' ' + ko + ' 하루 평균 관광 소비 <b>' + eok(lp.daily_avg_krw) + '억 원</b>' + (lp.yoy_pct != null ? ', 전년보다 ' + pct(lp.yoy_pct) : ''),
          x.dD && y0 + '→' + y1 + ' ' + dec1(x.dD),
          x.dF && dec1(x.dF) + (x.jump ? ' (집계 기준 변화 뒤)' : ''),
          '가장 많이 쓰는 업종: 내국인 ' + indTop('dom') + ', 외국인 ' + indTop('fo'),
          CR && CR.rows.length && '외국인 카드 소비 1위 <b>' + CR.rows[0].country + '</b>(' + P.f1(CR.rows[0].share) + '%), 결제 1건 평균이 가장 큰 나라 <b>' + CR.rows.filter(function (r) { return r.perUse && r.country !== '그 외 나라'; }).sort(function (a, b) { return b.perUse - a.perUse; })[0].country + '</b>',
          dom && fo && '계절 쏠림: 외국인 관광객 <b>' + fo.spread.toFixed(1) + '</b> vs 도민 ' + dom.spread.toFixed(1) + ' (BC카드)'
        ].filter(Boolean);
        return P.head('한눈에 — ' + ko, '위 그래프 숫자 요약') + '<ul class="jc-sum">' + li.map(function (t) { return '<li>' + t + '</li>'; }).join('') + '</ul>';
      } },
      { col: 12, row: '6', cls: 'more', html: function () { return C.live('ai', function () { return C.aiPanel('what', ko, AIQ(ko)); }); } },
      { col: 12, row: '7', cls: 'more', html: function () {
        return '<div class="jc-note"><b>해석할 때 주의</b> · 금액은 카드 결제 기준 명목값입니다(현금·일부 해외카드 제외). · 비교는 고른 기간(' + PT() + ') 안에서 석 달이 다 찬 가장 최근 계절과 그 전년 같은 계절입니다. · \'물가를 빼면\'은 제주 외식 메뉴 8개 평균 가격으로 나눈 근사치이며 숙박·교통 물가는 반영하지 못합니다. · 업종 비중은 고른 기간의 해당 계절 합계 기준입니다. · 데이터랩 외국인 소비는 2026년 3월부터 약 1.6~1.9배로 계단식으로 올랐는데(같은 기간 외국인 입도객 약 1.2배) 집계 기준 변화일 수 있어, 그 뒤 외국인 수치는 그대로 비교하지 마세요. (제주관광공사 외국인 카드 소비에는 이런 급등이 없습니다: 2026.2→3월 +10%.) · 국가별 외국인 소비는 국적이 아니라 카드 발급 국가 기준이고 알리페이 등 간편결제가 빠져 있어(중국은 적게 잡힘), 입도객으로 나눈 1인당 소비 대신 결제 1건 평균 금액을 씁니다. · BC카드·외국인 카드 소비는 2020년부터, 그래프의 어두운 띠는 코로나 기간(2020~2022)입니다.<br>출처: 한국관광 데이터랩 업종별 관광 소비(2018~), BC카드 소비자 유형별 소비(2020~), 제주관광공사 외국인 카드 소비(2020~)·외식 가격·입도객 · API /api/spending/*</div>';
      } }
    );
    return tiles;
  }

  /* ── 서버가 꺼져 있을 때(또는 고른 기간에 자료가 없을 때): 새 화면과 같은 자리 구성 ── */
  function fallback(s, why) {
    var off = function (what, api) { return '<div class="empty"><b>' + (why || what) + '</b><code>' + api + '</code></div>'; };
    return [
      P.kpi('wallet', s.ko + ' 하루 평균 관광 소비', '--', '억 원', '카드 결제 기준', true),
      P.kpi('chart', s.ko + ' 내국인 소비, 물가 빼면', '--', '', '전년 같은 계절 대비', true),
      P.kpi('users', s.ko + ' 1인당 관광 소비', '--', '만 원', '관광 소비 ÷ 입도객', true),
      P.kpi('up', s.ko + ' 가장 많이 쓰는 업종', '--', '', '업종별 소비 비중', true),
      { col: 7, row: '2', html: function () { return P.head('내국인·외국인 월별 관광 소비', '') + off('서버를 켜면 월별 관광 소비 그래프가 나옵니다', '/api/spending/tour/industry/monthly'); } },
      { col: 5, row: '2', html: function () { return P.head('어디에 쓰나? — ' + s.ko, '') + off('서버를 켜면 업종 비중 원그래프가 나옵니다', '/api/spending/season'); } }
    ];
  }

  JejuSub.page('spend', { load: load, tiles: tiles, long: true });
})();
