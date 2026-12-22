/* ─────────────────────────────────────────────────────────────
   뭐에 쓰젠 (spend.html) — 무엇에 쓰나 (담당: 김경철)
   · 화면: 숫자 카드 4 → 계절 달 막대 + 업종 트리맵 → 나라별 원그래프(국기 · 누르면 업종 비율) → 연령별 소비 비중(가로 막대) → 기간 처음보다 실제로 늘었나(폭포 2) → 한눈에 (유리 박스 안 스크롤) · AI 인사이트는 상단 검색창 드롭다운
   · 데이터: 팀 백엔드 (backend/app/routers/season.py · spending.py, 명세 docs/04_API_명세.md)
       /api/spending/season/trend        계절연도 × 계절 하루 평균 관광 소비 (전년 대비 yoy_pct)
       /api/spending/tour/industry/monthly  월별 관광 총소비 (내국인·외국인, 고른 기간)
       /api/spending/season              업종별 계절 하루 평균 소비 (고른 기간 합계) → 업종 비중
       /api/spending/season/decompose    비교 기준 → 마지막 계절 소비 변화를 입도객·1인당·물가로 나눔
       /api/spending/season/country      외국인 카드 소비: 카드 발급 국가별 비중·업종 구성·1회 평균 결제액 (2020년부터)
       /api/spending/season?by=mid       업종 중분류 22개 (면세점·골프장·렌터카 등)
       /api/spending/season/age          연령별 관광 소비 비중 (계절별, 데이터랩 읍면동 구성비 · 2026-12-22)
   · 비교 기준 = 고른 기간의 처음 → 끝 (JejuCharts.span, 누게 오맨과 같음). 기간 안에 그 계절이 하나뿐이면 비교 없음 — 2026-12-21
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
  var soft = function (p) { return p.catch(function () { return null; }); };   // 기간에 자료가 없으면(404) 그 부분만 비움

  // 고른 기간에 자료가 없을 때 쓰는 문구 (두 탭 공통) · none(글, 이유) = 빈 칸
  var NODATA = '해당 기간의 데이터는 없습니다';
  var none = function (t, why) { return '<div class="empty"><b>' + t + '</b>' + (why ? '<code>' + why + '</code>' : '') + '</div>'; };

  function load() {
    // 기간을 고르지 않았으면 기간 달력의 기본(최근 3년)으로 — 상단 버튼에 보이는 기간과 화면 숫자를 맞춤
    var R = JejuCharts.span.range();
    // 고른 기간 그대로 받음 (2026-12-21: 기간 밖 전년과 비교하지 않음)
    return JejuAPI.get('/api/spending/season/trend', { start: JejuCharts.span.from(), end: R.end }).then(function (trend) {
      // 계절마다 비교 짝(기간 처음 → 끝)의 소비 분해 · 같은 연도 짝은 한 번만 부름
      var pairs = [];
      JejuCharts.SEASONS.forEach(function (ko) {
        var sp = JejuCharts.span(trend, ko); if (!sp || !sp.base) return;
        var k = sp.base.season_year + '-' + sp.now.season_year; if (pairs.indexOf(k) < 0) pairs.push(k);
      });
      var cty = function (a, b) { return soft(JejuAPI.get('/api/spending/season/country', { start: a, end: b })); };
      // 고른 기간 전체를 한 번에 → 계절마다 그 기간의 평균(기간 합계 기준 비중) · 2026-12-21 '최근 계절만'에서 바꿈
      var countryCalls = [cty(R.start, R.end)];
      // 연령별 소비 비중 (2026-12-22) · api.js 기간 목록에 없는 새 API라 country 처럼 기간을 직접 붙임
      var ageCall = soft(JejuAPI.get('/api/spending/season/age', { start: R.start, end: R.end }));
      return Promise.all([
        JejuAPI.get('/api/spending/tour/industry/monthly', { industry_large: '전체', start: R.start, end: R.end }),
        soft(JejuAPI.get('/api/spending/season', { visitor_type: '내국인' })),
        soft(JejuAPI.get('/api/spending/season', { visitor_type: '외국인' })),
        soft(JejuAPI.get('/api/spending/season', { visitor_type: '내국인', by: 'mid' })),
        soft(JejuAPI.get('/api/spending/season', { visitor_type: '외국인', by: 'mid' }))
      ].concat(pairs.map(function (k) { return soft(JejuAPI.get('/api/spending/season/decompose', { base_year: +k.slice(0, 4), target_year: +k.slice(5) })); }), countryCalls, [ageCall])).then(function (r) {
        var N = 5, dec = {}, country = {};
        pairs.forEach(function (k, j) { dec[k] = r[N + j]; });
        country = { now: r[N + pairs.length], base: null };
        // 월별: 한 달에 내국인·외국인 두 줄 → 한 줄로
        var by = {};
        r[0].forEach(function (x) {
          var m = by[x.year_month] = by[x.year_month] || { year_month: x.year_month, season: SEASON_OF(x.year_month), dom: 0, fo: 0 };
          m[x.visitor_type === '외국인' ? 'fo' : 'dom'] += x.spending_krw;
        });
        var monthly = Object.keys(by).sort().map(function (k) { return by[k]; });
        return { trend: trend, monthly: monthly, ind: { dom: r[1], fo: r[2] }, mid: { dom: r[3], fo: r[4] }, dec: dec, country: country, age: r[N + pairs.length + 1] };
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
  // 툴팁 한 줄: 이 계절 소비가 평소(그 업종의 네 계절 하루 평균)보다 몇 % 많은지·적은지 (2026-12-22, AI 근거와 같은 계산)
  // 말할 수 없으면 '' = 네 계절이 다 없는 기간, 하루 평균 1천만 원 미만 업종, 외국인 집계 기준이 바뀐 달이 든 기간
  function usual(d, vt, ko, large, mid) {
    if (vt !== 'dom' && JejuCharts.span.range().end >= JUMP) return '';
    var now = 0, sum = 0, full = true;
    (vt === 'all' ? ['dom', 'fo'] : [vt]).forEach(function (k) {
      var x = (mid ? d.mid : d.ind)[k]; if (!x) return;
      x.items.forEach(function (i) {
        if (i.industry_large !== large || (mid && i.industry_mid !== mid)) return;
        now += i.daily_avg_krw[ko] || 0;
        JejuCharts.SEASONS.forEach(function (s) { if (i.daily_avg_krw[s] == null) full = false; else sum += i.daily_avg_krw[s]; });
      });
    });
    var avg = sum / 4;
    return full && avg >= 1e7 ? '\n평소(네 계절 평균)보다 ' + pct((now / avg - 1) * 100) : '';
  }
  // 외국인 카드 소비(국가별): 비중 1% 이상 나라 + 나머지는 '그 외 나라'로 합침 · a = 전년, b = 최근 계절
  var ALWAYS = ['태국', '말레이시아'];   // 비중이 작아도 '그 외 나라'에 넣지 않고 따로 보여 줄 나라
  function countryRows(c, ko) {
    if (!c || !c.now) return null;
    var base = {}; if (c.base) c.base.items.forEach(function (i) { base[i.country] = i; });
    var inds = c.now.industries, keep = [], rest = { country: '그 외 나라', v: 0, n: 0, ind: {}, a: 0, has: false, raw: null, names: [] };
    var fold = function (row) {   // 금액 가중으로 '그 외 나라'에 합침
      // 원천 '기타'(나라 구분 없음) 몫과, 이름은 있지만 작아서 합친 나라를 따로 기억 (설명용)
      if (row.country === '그 외 나라') rest.raw = row.share; else rest.names.push(row.country + ' ' + P.f1(row.share) + '%');
      rest.has = true; rest.share = (rest.share || 0) + row.share; rest.a += row.a || 0; rest.v += row.v || 0; rest.n += row.v && row.perUse ? row.v / row.perUse : 0;
      inds.forEach(function (k, j) { rest.ind[k] = (rest.ind[k] || 0) + (row.parts[j] || 0) * (row.v || 0) / 100; });
    };
    c.now.items.forEach(function (i) {
      var sh = i.share_pct[ko]; if (sh == null) return;
      var b = base[i.country], row = { country: i.country, share: sh, a: b ? b.share_pct[ko] : null, perUse: i.per_use_krw[ko], v: i.spending_krw[ko],
        parts: inds.map(function (k) { return i.industry_share_pct[k][ko]; }) };
      if (i.country !== '그 외 나라' && (sh >= 1 || ALWAYS.indexOf(i.country) >= 0)) keep.push(row); else fold(row);
    });
    keep.sort(function (x, y) { return y.share - x.share; });
    // 큰 6나라 + 태국·말레이시아(동남아 시장이라 늘 따로) · 나머지는 그 외 나라
    var big = keep.filter(function (r) { return ALWAYS.indexOf(r.country) < 0; }), extra = big.splice(6);
    extra.forEach(fold);
    keep = keep.filter(function (r) { return extra.indexOf(r) < 0; });
    if (rest.has) keep.push({ country: '그 외 나라', share: rest.share, a: c.base ? rest.a : null, perUse: rest.n ? rest.v / rest.n : null, v: rest.v,
      what: [rest.raw != null ? "원천 자료의 '기타' " + P.f1(rest.raw) + '% (나라 구분 없음)' : '', rest.names.length ? '작아서 합친 나라: ' + rest.names.join(', ') : ''].filter(Boolean),
      parts: inds.map(function (k) { return rest.v ? rest.ind[k] / rest.v * 100 : 0; }) });
    return { inds: inds, rows: keep };
  }

  /* ── API 데이터로 그리기 ── */
  function tiles(s, d) {
    if (!d) return fallback(s);
    var ko = s.ko, C = JejuCharts, st = C.state;
    var sp = C.span(d.trend, ko);   // 비교 짝: 기간 처음 → 끝 (하나뿐이면 비교 없음)
    if (!sp) return noData(s, '고른 기간(' + PT() + ')에 석 달이 다 찬 ' + ko + '이 없습니다');
    var lp = sp.now, b0 = sp.base;
    var jump = lp.end_month >= JUMP && (!b0 || b0.end_month < JUMP);   // 비교가 외국인 집계 변화를 사이에 둠
    var warn = sp.short ? ' · ' + sp.short : '';   // 숫자 카드는 짧게 (긴 설명은 지도·폭포 설명에)
    var decR = b0 && d.dec[sp.yy.replace('→', '-')], decS = decR ? decR.items.filter(function (i) { return i.season === ko; }) : [];
    var dD = decS.filter(function (i) { return i.visitor_type === '내국인'; })[0], dF = decS.filter(function (i) { return i.visitor_type === '외국인'; })[0];
    var all = industries(d, 'all', ko).sort(function (a, b) { return b.share - a.share; }), top = all[0];
    var months = d.monthly, m0 = months.length ? months[0].year_month : '', m1 = months.length ? months[months.length - 1].year_month : '';
    var vtOf = function () { return VTS[st.vt] ? st.vt : 'all'; };
    var ORDER = indOrder(d);
    var indOf = function () { return ORDER.indexOf(st.ind) >= 0 ? st.ind : (top ? top.name : ORDER[0]); };   // 중분류로 펼칠 업종

    var cs = sp.pts.filter(function (p) { return p.is_complete; }), cu = cs.length ? cs : sp.pts;
    var sTot = cu.reduce(function (t, p) { return t + p.spending_krw; }, 0) / cu.length;
    var first = [
      // 2026-12-21: 숫자 = 고른 기간 안 이 계절 평균, 아래 글 = 기간 처음 → 끝 비교
      // 2026-12-22: 숫자 = 기간 평균 계절 합계 (고른 기간 안 이 계절 소비 합계의 계절연도 평균, 석 달이 다 찬 계절만 · 없으면 있는 달로)
      P.kpi('wallet', ko + ' 관광 소비 · 기간 평균', P.fmt(sTot / 1e8), '억 원',
        sp.yyTxt(b0 && b0.daily_avg_krw, lp.daily_avg_krw, ko) + (cs.length ? '' : ' · ' + cu[0].months + '개월치') + (jump ? ' · 외국인 집계 변화 포함' : '') + warn),
      dD && dD.real_spending_change_pct != null
        ? P.kpi('chart', ko + ' 내국인 소비, 물가 빼면', pct(dD.real_spending_change_pct), '',
            sp.yy + ' · 결제액 ' + pct(dD.spending_change_pct) + ' · 외식 물가 ' + pct(dD.price_change_pct) + warn)
        : P.kpi('chart', ko + ' 내국인 소비, 물가 빼면', '--', '', NODATA + ' (비교 계절·물가)', true),
      dD
        ? P.kpi('users', ko + ' 1인당 관광 소비', man(dD.target_per_capita_krw), '만 원',
            '내국인 · ' + sp.by + '보다 ' + pct(dD.per_capita_change_pct) + (dF ? ' · 외국인 ' + man(dF.target_per_capita_krw) + '만 원' : '') + warn)
        : P.kpi('users', ko + ' 1인당 관광 소비', '--', '', NODATA + ' (비교 계절)', true),
      top
        ? P.kpi('up', ko + ' 가장 많이 쓰는 업종', top.name, '', '관광 소비 중 ' + P.f1(top.share) + '% · ' + PT())
        : P.kpi('up', ko + ' 가장 많이 쓰는 업종', '--', '', NODATA, true),

      { col: 7, row: '2', html: function () {
        if (!months.length) return P.head(ko + ' 달마다 관광 소비', '') + none(NODATA, '/api/spending/tour/industry/monthly');
        // 고른 계절의 달만 → 계절연도마다 묶음 (겨울 1·2월은 앞 해 겨울)
        var SM = { 봄: [3, 4, 5], 여름: [6, 7, 8], 가을: [9, 10, 11], 겨울: [12, 1, 2] }[ko], gs = {};
        months.forEach(function (r) {
          var mo = +r.year_month.slice(5), k = SM.indexOf(mo); if (k < 0) return;
          var sy = +r.year_month.slice(0, 4) - (ko === '겨울' && mo <= 2 ? 1 : 0);
          (gs[sy] = gs[sy] || { sy: sy, months: [] }).months[k] = r;
        });
        var groups = Object.keys(gs).sort().map(function (k) {
          var gr = gs[k];
          return { label: gr.sy + ' ' + ko, dim: gr.sy >= 2020 && gr.sy <= 2023 /* 코로나 2020~2023 (2026-12-21 팀 결정) */ || (gr.sy === 2019 && ko === '겨울'),
            months: SM.map(function (mo, k2) {
              var r = gr.months[k2]; if (!r) return null;
              return { m: mo + '월', a: r.dom, b: r.fo, open: r.year_month >= JUMP,
                tip: r.year_month.replace('-', '년 ') + '월\n내국인 ' + C.n0(r.dom / 1e8) + '억 원\n외국인 ' + C.n0(r.fo / 1e8) + '억 원' + (r.year_month >= JUMP ? ' (집계 기준 변화 뒤)' : '') + '\n합계 ' + C.n0((r.dom + r.fo) / 1e8) + '억 원' };
            }).filter(Boolean) };
        }).filter(function (g) { return g.months.length; });
        var hasJump = months.some(function (r) { return r.year_month >= JUMP && SM.indexOf(+r.year_month.slice(5)) >= 0; });
        var hasCovid = groups.some(function (g) { return g.dim; });
        return P.head(ko + ' 달마다 관광 소비', PT() + ' · ' + ko + '(' + SM.join('·') + '월)만 · 단위 억 원 · 막대 위 = 합계') +
          C.legend([['sw', '내국인', '#fff'], ['sw', '외국인', 'var(--accent)']]
            .concat(hasCovid ? [['sw', '옅은 막대 = 코로나 기간', 'rgba(255,255,255,.35)']] : [])
            .concat(hasJump ? [['open', '점선 = 외국인 집계 기준 변화 뒤 (2026.3~)']] : [])) +
          C.seasonBars(groups, { h: 300 });
      } },
      { col: 5, row: '2', html: function () {
        // 바깥 'ind:d' = 조각·목록을 누르면(업종 고름) 다시 그림, 안쪽 'vt' = 전체/내국인/외국인 버튼
        return C.live('ind:d', function () { return C.live('vt', function () {
          var vt = vtOf(), xs = industries(d, vt, ko);
          var head = P.head('어디에 쓰나? — ' + ko, VTS[vt] + ' 관광 소비 중 업종 비중 · ' + PT()) + C.chips('vt', Object.keys(VTS).map(function (k) { return [k, VTS[k]]; }), vt);
          if (!xs.length) return head + none(NODATA, '/api/spending/season');
          xs.sort(function (a, b) { return ORDER.indexOf(a.name) - ORDER.indexOf(b.name); });
          // 트리맵: 큰 네모 = 대분류, 안의 네모 = 중분류 · 고른 업종(ind)은 흰 테두리 + 아래 한 줄 요약
          var ind = indOf(), sel = xs.filter(function (x) { return x.name === ind; })[0] || xs[0], tbl = [];
          var groups = xs.map(function (x) {
            var ms = mids(d, vt, ko, x.name);
            ms.forEach(function (m) { tbl.push([x.name, m.name, P.f1(m.share) + '%', P.f1(m.share * x.share / 100) + '%', eok(m.v) + '억 원']); });
            return { name: x.name, v: Math.round(x.share * 10) / 10, tip: x.name + ' · ' + ko + '\n' + VTS[vt] + ' 관광 소비 중 ' + P.f1(x.share) + '%\n하루 평균 ' + eok(x.v) + '억 원' + usual(d, vt, ko, x.name) + '\n(누르면 아래에 세부 업종)',
              kids: ms.map(function (m) { return { name: m.name, v: m.share, tip: x.name + ' › ' + m.name + '\n' + x.name + ' 안 ' + P.f1(m.share) + '% · 전체의 ' + P.f1(m.share * x.share / 100) + '%\n하루 평균 ' + eok(m.v) + '억 원' + usual(d, vt, ko, x.name, m.name) }; }) };
          });
          var sk = groups.filter(function (g) { return g.name === sel.name; })[0].kids.slice().sort(function (a, b) { return b.v - a.v; });
          return head + C.how('큰 네모 = 업종, 안의 작은 네모 = 세부 업종. 넓을수록 돈을 많이 씁니다. 작아서 글자가 안 보이는 네모는 누르면 아래에 자세히 나옵니다.') +
            C.treemap(groups, { w: 560, h: 320, key: 'ind', sel: sel.name }) +
            '<div class="jc-how"><b>' + sel.name + '</b> ' + P.f1(sel.share) + '% · ' + (sk.length ? sk.map(function (m) { return m.name + ' ' + P.f1(m.v) + '%'; }).join(' · ') : '세부 업종 자료 없음') + '</div>' +
            C.table(['업종', '세부 업종', '업종 안 비중', '전체 중 비중', '하루 평균'], tbl);
        }); });
      } }
    ];
    return first.concat(more(ko, d, { lp: lp, sp: sp, jump: jump, dD: dD, dF: dF, decS: decS, all: all }));
  }

  /* ── 연령별 관광 소비 비중 (2026-12-22 김경철, /api/spending/season/age) ──
     막대 = 이 계절 관광 소비 중 연령대 몫 · 흰 세로선 = 고른 기간 네 계절 평균 · ▲▼ = 평균보다 많고 적은 %p */
  function ageRows(a, ko) {
    if (!a || !a.items.some(function (i) { return i.share_pct[ko] != null; })) return null;
    var xs = a.items.filter(function (i) { return i.share_pct[ko] != null; });
    var nS = JejuCharts.SEASONS.filter(function (s) { return a.items[0].share_pct[s] != null; }).length;   // 기간 안에 자료 있는 계절 수
    var by = function (f) { return xs.slice().sort(function (p, q) { return f(q) - f(p); })[0]; };
    var up = by(function (i) { return i.diff_pp[ko]; }), dn = by(function (i) { return -i.diff_pp[ko]; });
    return { xs: xs, nS: nS, top: by(function (i) { return i.share_pct[ko]; }),
      up: nS > 1 && up.diff_pp[ko] >= 0.5 ? up : null, dn: nS > 1 && dn.diff_pp[ko] <= -0.5 ? dn : null };
  }
  function ageTile(ko, a) {
    var C = JejuCharts, AG = ageRows(a, ko), m = a && a.months_per_season[ko];
    var head = P.head('누가 쓰나? — ' + ko, '관광 소비 중 연령대 몫 · ' + PT() + ' ' + ko + (m ? '(자료 ' + m + '개월)' : '') + ' · 내국인 카드 결제 기준');
    if (!AG) return head + none(NODATA, '/api/spending/season/age');
    var mx = Math.max.apply(null, AG.xs.map(function (i) { return Math.max(i.share_pct[ko], i.avg_pct || 0); })) * 1.1;
    var dtxt = function (v) { return Math.abs(v) < 0.5 ? '평균과 비슷' : (v > 0 ? '▲' : '▼') + P.f1(Math.abs(v)) + '%p'; };
    var bars = '<div class="jc-ib">' + AG.xs.map(function (i, j) {
      var v = i.share_pct[ko], dv = i.diff_pp[ko], top = i === AG.top;
      return '<div class="r" data-tip="' + C.esc(ko + ' · ' + i.age_group + '\n관광 소비 중 ' + P.f1(v) + '%' + (AG.nS > 1 ? '\n네 계절 평균 ' + P.f1(i.avg_pct) + '% (' + dtxt(dv) + ')' : '')) + '"><span class="n">' + i.age_group + '</span>' +
        '<div class="tr"><i style="width:' + (v / mx * 100) + '%;background:' + (top ? 'var(--accent)' : 'rgba(255,255,255,.55)') + ';animation-delay:' + (j * 60) + 'ms"></i>' +
        (AG.nS > 1 ? '<b style="left:' + (i.avg_pct / mx * 100) + '%"></b>' : '') + '</div>' +
        '<div class="v">' + P.f1(v) + '%<span' + (AG.nS > 1 && Math.abs(dv) >= 0.5 ? ' style="color:' + (dv > 0 ? C.UP : C.DOWN) + '"' : '') + '>' + (AG.nS > 1 ? dtxt(dv) : '') + '</span></div></div>';
    }).join('') + '</div>';
    var li = [
      ko + ' 관광 소비에서 가장 큰 몫은 <b>' + AG.top.age_group + ' ' + P.f1(AG.top.share_pct[ko]) + '%</b>',
      AG.up && '네 계절 평균보다 <b>' + AG.up.age_group + '</b> 몫이 <b>' + P.f1(AG.up.diff_pp[ko]) + '%p</b> 높아요',
      AG.dn && '<b>' + AG.dn.age_group + '</b> 몫은 평균보다 <b>' + P.f1(-AG.dn.diff_pp[ko]) + '%p</b> 낮아요',
      AG.nS < 2 && '고른 기간에 계절이 하나뿐이라 평균과 비교하지 않아요'
    ].filter(Boolean);
    return head + C.how('막대 = ' + ko + ' 관광 소비 중 그 연령대가 쓴 몫. 흰 세로선 = 고른 기간 네 계절 평균, 오른쪽 ▲▼ = 평균보다 많고 적은 정도. 가장 큰 연령대는 강조색입니다.') +
      '<div class="jc-two">' + bars + '<div><ul class="jc-sum">' + li.map(function (t) { return '<li>' + t + '</li>'; }).join('') + '</ul>' +
      '<div class="jc-how" style="margin-top:calc(14*var(--u))">금액이 아닌 비율입니다 · 내국인 카드 결제 기준(외국인은 연령 정보 없음) · 현지인(도민) 관광소비 약 5% 포함 · 읍면동 비율을 내국인 관광객 카드 매출로 가중해 제주 전체로 합침</div></div></div>' +
      C.table(['연령대'].concat(C.SEASONS, ['평균']), AG.xs.map(function (i) {
        return [i.age_group].concat(C.SEASONS.map(function (s) { var v = i.share_pct[s]; return v == null ? '--' : (s === ko ? '<b>' + P.f1(v) + '%</b>' : P.f1(v) + '%'); }), [i.avg_pct == null ? '--' : P.f1(i.avg_pct) + '%']);
      }));
  }

  /* ── 아래로 스크롤: 나라별 · 기간 처음보다 실제로 늘었나 · 한눈에 · 주의 (AI 인사이트는 상단 검색창 드롭다운) ── */
  function AIQ(ko) { return [ko + ' 관광 소비가 물가를 빼도 늘었나?', ko + '에 소비를 더 늘릴 업종은?', '1인당 씀씀이를 늘리려면?']; }
  function more(ko, d, x) {
    var C = JejuCharts, lp = x.lp, sp = x.sp, y0 = sp.base ? sp.base.season_year : lp.season_year, y1 = lp.season_year;
    // 두 폭포를 같은 눈금으로
    var wv = [0]; x.decS.forEach(function (i) { wv.push(i.visitors_change_pct, i.spending_change_pct); if (i.real_spending_change_pct != null) wv.push(i.real_spending_change_pct); });
    var lo = Math.min.apply(null, wv) - 6, hi = Math.max.apply(null, wv) + 8, wt = C.nice(lo, hi, 5);
    var wdom = [Math.min(wt[0], lo), Math.max(wt[wt.length - 1], hi)];
    var indTop = function (vt) { var t = industries(d, vt, ko).sort(function (a, b) { return b.share - a.share; })[0]; return t ? '<b>' + t.name + '</b>(' + P.f1(t.share) + '%)' : ''; };
    var dec1 = function (i) {
      return i.visitor_type + ' 소비 <b>' + pct(i.spending_change_pct) + '</b> = 입도객 ' + pct(i.visitors_change_pct) + ' × 1인당 ' + pct(i.per_capita_change_pct) +
        (i.real_spending_change_pct != null ? ', 물가를 빼면 <b>' + pct(i.real_spending_change_pct) + '</b>' : '');
    };

    var CR = countryRows(d.country, ko), cm = d.country.now && d.country.now.months_per_season[ko], AG = ageRows(d.age, ko);
    var tiles = [
      { col: 12, row: '3', cls: 'more', html: function () {
        var head = P.head('어느 나라 관광객이 어디에 쓰나? — ' + ko, '외국인 카드 소비 · ' + PT() + ' ' + ko + ' 평균' + (cm ? '(자료 있는 ' + cm + '개월)' : '') + ' · 카드 발급 국가 기준');
        if (!CR || !CR.rows.length) return head + none(NODATA, '외국인 카드 소비는 2020년부터 · /api/spending/season/country');
        var pp = function (n) { return n == null ? '' : ' (' + (n > 0 ? '+' : '') + P.f1(n) + '%p)'; };
        // 왼쪽 = 나라별 비중 원그래프(목록에 국기) · 조각이나 나라 이름을 누르면 오른쪽에 그 나라의 업종별 소비 비율
        var totV = CR.rows.reduce(function (t, r) { return t + (r.v || 0); }, 0) || 1;
        var avg = CR.inds.map(function (k, j) { return CR.rows.reduce(function (t, r) { return t + (r.parts[j] || 0) * (r.v || 0); }, 0) / totV; });
        var flagSvg = function (n) { return '<svg class="jc-flag" viewBox="0 0 24 16">' + C.flag(n, 0, 0, 24, 16) + '</svg>'; };
        return head + C.how('원그래프 = 고른 기간 이 계절의 외국인 카드 소비 중 나라별 비중(기간 평균). 조각이나 나라 이름을 누르면 오른쪽에 그 나라 사람이 어느 업종에 썼는지 나옵니다(흰 세로선 = 외국인 평균).') +
          C.live('cty', function () {
            var name = CR.rows.some(function (r) { return r.country === C.state.cty; }) ? C.state.cty : CR.rows[0].country;
            var r = CR.rows.filter(function (q) { return q.country === name; })[0];
            var mx = Math.max.apply(null, r.parts.concat(avg)) * 1.08 || 1;
            var gap = CR.inds.map(function (k, j) { return { k: k, d: (r.parts[j] || 0) - avg[j] }; }).sort(function (a, b) { return b.d - a.d; })[0];
            return '<div class="jc-two">' +
              C.donut(CR.rows.map(function (q) {
                // 색: 7번째부터는 기본 색(6가지 + 그 외 흰색)이 모자라 분홍·청회색을 더 씀 · 그 외 나라는 늘 흰색
                var k = CR.rows.indexOf(q), fc = q.country === '그 외 나라' ? C.FILL[6] : k < 6 ? null : [['#f48fb1', 1], ['#b0bec5', 1]][k - 6];
                return { name: q.country, v: q.share, fill: fc, tip: q.country + '\n외국인 카드 소비 중 ' + P.f1(q.share) + '%' + pp(q.a == null ? null : q.share - q.a) + '\n결제 1건 평균 ' + (q.perUse ? man(q.perUse) + '만 원' : '--') + (q.what ? '\n\n이 안에 든 것\n· ' + q.what.join('\n· ') : '') + '\n(누르면 업종별 비율)' };
              }), { w: 520, h: 260, key: 'cty', sel: name, flag: true, center: [P.f1(r.share) + '%', name] }) +
              '<div class="jc-ib" data-c="' + C.esc(name) + '">' +
                '<div class="hd">' + flagSvg(name) + '<b>' + C.esc(name) + '</b><span>외국인 카드 소비 중 ' + P.f1(r.share) + '%' + pp(r.a == null ? null : r.share - r.a) + ' · 결제 1건 ' + (r.perUse ? man(r.perUse) + '만 원' : '--') + '</span></div>' +
                (r.what ? '<div class="jc-how"><b>이 안에 든 것</b> · ' + r.what.map(C.esc).join(' · ') + '. 원천 자료가 나라를 나누지 않은 몫이라 어느 나라인지는 알 수 없습니다.</div>' : '') +
                CR.inds.map(function (k, j) {
                  var v = r.parts[j] || 0;
                  return '<div class="r" data-tip="' + C.esc(name + ' · ' + k + '\n이 나라 카드 소비 중 ' + P.f1(v) + '%\n외국인 평균 ' + P.f1(avg[j]) + '%') + '"><span class="n">' + k + '</span>' +
                    '<div class="tr"><i style="width:' + (v / mx * 100) + '%;background:' + C.fill(j) + ';animation-delay:' + (j * 60) + 'ms"></i><b style="left:' + (avg[j] / mx * 100) + '%"></b></div>' +
                    '<div class="v">' + P.f1(v) + '%<span>평균 ' + P.f1(avg[j]) + '%</span></div></div>';
                }).join('') +
                '<div class="jc-how">' + (gap && gap.d >= 3 ? '외국인 평균보다 <b>' + gap.k + '</b>에 <b>' + P.f1(gap.d) + '%p</b> 더 씁니다' : '업종 구성이 외국인 평균과 비슷합니다') + '</div>' +
              '</div></div>';
          }) +
          C.table(['나라', '비중', '1건 평균'].concat(CR.inds), CR.rows.map(function (r) { return [r.country, P.f1(r.share) + '%', r.perUse ? man(r.perUse) + '만' : '--'].concat(r.parts.map(function (v) { return P.f1(v) + '%'; })); }));
      } }
    ];
    tiles.push({ col: 12, row: '4', cls: 'more', html: function () { return ageTile(ko, d.age); } });
    [['내국인', x.dD], ['외국인', x.dF]].forEach(function (a, k) {
      tiles.push({ col: 6, row: '5', cls: 'more', html: function () {
        var i = a[1];
        return P.head(ko + ' 관광 소비, ' + (sp.base ? sp.by + '보다' : '기간 처음보다') + ' 실제로 늘었나 — ' + a[0], i ? i.base_range.replace(/-/g, '.') + ' → ' + i.target_range.replace(/-/g, '.') : '') +
          (k === 0 ? C.how('고른 기간의 처음 ' + ko + '(' + y0 + ') → 마지막 ' + ko + '(' + y1 + '). 왼쪽부터 쌓습니다. 사람이 늘어난 몫 + 1인당 씀씀이가 변한 몫 = 결제액 변화. 여기서 물가가 오른 몫을 빼면 실제 변화(강조색)입니다.' + (sp.warn ? ' <b>' + sp.warn + '</b>.' : ''))
            : C.how('두 그림은 같은 눈금입니다. 물가 = 제주 외식 메뉴 8개 평균 가격(근사치).' + (x.jump ? ' <b>' + y1 + ' ' + ko + '은 외국인 소비 집계 기준이 바뀐 뒤라 외국인 증가가 부풀려져 있을 수 있습니다.</b>' : ''))) +
          C.legend([['sw', '늘린 요인', '#fff'], ['open', '줄인 요인'], ['sw', '결제액 합계', 'rgba(255,255,255,.62)'], ['sw', '물가 뺀 합계', 'var(--accent)']]) +
          (i ? C.waterfall(i, wdom) : none(NODATA, (sp.base ? y0 + '→' + y1 + ' ' + ko + ' 비교 자료 없음' : '고른 기간에 ' + ko + '이 한 번뿐이라 비교하지 않아요 (기간 밖 자료는 안 씀) · 기간을 2년 이상으로 고르면 처음 → 끝 비교가 나와요')));
      } });
    });
    tiles.push(
      { col: 12, row: '6', cls: 'more', html: function () {
        var li = [
          lp.season_year + ' ' + ko + ' 하루 평균 관광 소비 <b>' + eok(lp.daily_avg_krw) + '억 원</b>' + (sp.base ? ', ' + sp.txt(sp.base.daily_avg_krw, lp.daily_avg_krw) : ''),
          x.dD && y0 + '→' + y1 + ' ' + dec1(x.dD),
          x.dF && dec1(x.dF) + (x.jump ? ' (집계 기준 변화 뒤)' : ''),
          '가장 많이 쓰는 업종: 내국인 ' + indTop('dom') + ', 외국인 ' + indTop('fo'),
          AG && '관광 소비에서 가장 큰 연령대 <b>' + AG.top.age_group + '</b>(' + P.f1(AG.top.share_pct[ko]) + '%)' + (AG.up ? ', 네 계절 평균보다 가장 많이 느는 연령대 <b>' + AG.up.age_group + '</b>(+' + P.f1(AG.up.diff_pp[ko]) + '%p)' : ''),
          CR && CR.rows.length && '외국인 카드 소비 1위 <b>' + CR.rows[0].country + '</b>(' + P.f1(CR.rows[0].share) + '%), 결제 1건 평균이 가장 큰 나라 <b>' + CR.rows.filter(function (r) { return r.perUse && r.country !== '그 외 나라'; }).sort(function (a, b) { return b.perUse - a.perUse; })[0].country + '</b>'
        ].filter(Boolean);
        return P.head('한눈에 — ' + ko, '위 그래프 숫자 요약') + '<ul class="jc-sum">' + li.map(function (t) { return '<li>' + t + '</li>'; }).join('') + '</ul>';
      } },
      { col: 12, row: '7', cls: 'more', html: function () {
        return '<div class="jc-note"><b>해석할 때 주의</b> · 금액은 카드 결제 기준 명목값입니다(현금·일부 해외카드 제외). · 비교는 고른 기간(' + PT() + ') 안에서 석 달이 다 찬 처음 계절 → 마지막 계절입니다(그 계절이 하나뿐이면 비교하지 않고, 기간 밖 자료는 쓰지 않음). 두 해 이상 떨어지면 연평균 증감률을 함께 적고, 비교 기준이 코로나 기간(2020~2023)이면 숫자 카드에 표시합니다. · \'물가를 빼면\'은 제주 외식 메뉴 8개 평균 가격으로 나눈 근사치이며 숙박·교통 물가는 반영하지 못합니다. · 업종 비중은 고른 기간의 해당 계절 합계 기준입니다. · 데이터랩 외국인 소비는 2026년 3월부터 약 1.6~1.9배로 계단식으로 올랐는데(같은 기간 외국인 입도객 약 1.2배) 집계 기준 변화일 수 있어, 그 뒤 외국인 수치는 그대로 비교하지 마세요. (제주관광공사 외국인 카드 소비에는 이런 급등이 없습니다: 2026.2→3월 +10%.) · \'그 외 나라\'는 원천 자료에서 나라 구분 없이 \'기타\'로 묶여 온 몫(어느 나라인지 알 수 없음)과, 이름은 있지만 비중이 작은 나라(인도네시아·베트남 등)를 합친 것입니다. · 국가별 외국인 소비는 국적이 아니라 카드 발급 국가 기준이고 알리페이 등 간편결제가 빠져 있어(중국은 적게 잡힘), 입도객으로 나눈 1인당 소비 대신 결제 1건 평균 금액을 씁니다. · 연령별 소비 비중은 데이터랩 읍면동 구성비(%)를 그 달 내국인 관광객 카드 매출로 가중해 합친 값으로, 내국인 카드 결제 기준(외국인은 연령 정보 없음)이며 현지인(도민) 관광소비가 약 5% 섞여 있습니다. · 외국인 카드 소비는 2020년부터, 그래프의 어두운 띠는 코로나 기간(2020~2023)입니다.<br>출처: 한국관광 데이터랩 업종별 관광 소비·읍면동 성·연령 구성비, 제주관광공사 외국인 카드 소비(모두 2020.01 – 2026.10만 사용)·외식 가격·입도객 · API /api/spending/*</div>';
      } }
    );
    return tiles;
  }

  /* ── 고른 기간에 이 계절 자료가 없을 때: 숫자 카드는 '--', 아래는 '해당 기간의 데이터는 없습니다' ── */
  function noData(s, why) {
    var k = function (ic, t, u) { return P.kpi(ic, s.ko + ' ' + t, '--', u || '', NODATA, true); };
    return [
      k('wallet', '관광 소비 · 기간 평균', '억 원'), k('chart', '내국인 소비, 물가 빼면'), k('users', '1인당 관광 소비', '만 원'), k('up', '가장 많이 쓰는 업종'),
      { col: 12, row: '2', html: function () { return P.head('뭐에 쓰젠? — ' + s.ko, PT()) + none(NODATA, why + ' · 기간이나 계절을 바꿔 보세요'); } }
    ];
  }

  /* ── 서버가 꺼져 있을 때: 새 화면과 같은 자리 구성 ── */
  function fallback(s, why) {
    var off = function (what, api) { return '<div class="empty"><b>' + (why || what) + '</b><code>' + api + '</code></div>'; };
    return [
      P.kpi('wallet', s.ko + ' 관광 소비 · 기간 평균', '--', '억 원', '카드 결제 기준', true),
      P.kpi('chart', s.ko + ' 내국인 소비, 물가 빼면', '--', '', '고른 기간 처음 → 끝', true),
      P.kpi('users', s.ko + ' 1인당 관광 소비', '--', '만 원', '관광 소비 ÷ 입도객', true),
      P.kpi('up', s.ko + ' 가장 많이 쓰는 업종', '--', '', '업종별 소비 비중', true),
      { col: 7, row: '2', html: function () { return P.head(s.ko + ' 달마다 관광 소비', '') + off('서버를 켜면 계절 달마다 관광 소비 그래프가 나옵니다', '/api/spending/tour/industry/monthly'); } },
      { col: 5, row: '2', html: function () { return P.head('어디에 쓰나? — ' + s.ko, '') + off('서버를 켜면 업종 비중 원그래프가 나옵니다', '/api/spending/season'); } }
    ];
  }

  // AI 인사이트 = 상단 검색창 드롭다운 한 곳에서만 (2026-12-21 아래쪽 타일에서 옮김 · search.js 드롭다운 모드)
  //   검색창을 누르면 예시 질문 · 인사이트 생성 · 답(핵심 | 근거 데이터 | 제안)이 펼쳐짐 · 질문은 고른 기간으로
  if (window.JejuSearch) JejuSearch.use({
    dropdown: function (ko) { return JejuCharts.live('ai', function () { return JejuCharts.aiPanel('what', ko, AIQ(ko)); }); },
    ask: function (q, ko) { JejuCharts.askAI('what', ko, q); }
  });

  JejuSub.page('spend', { load: load, tiles: tiles, long: true });
})();
