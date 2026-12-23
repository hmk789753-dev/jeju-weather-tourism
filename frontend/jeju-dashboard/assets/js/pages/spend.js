/* ─────────────────────────────────────────────────────────────
   뭐에 쓰젠 (spend.html) — 무엇에 쓰나 (담당: 김경철)
   · 화면: 숫자 카드 4 → 늘고 있나 줄고 있나(해마다/달마다 · 내국인/외국인 버튼) → 업종 트리맵 | 나라별 국기 카드(누르면 업종 창) 한 줄 → 제주시·서귀포시 연령대 지도(칸을 누르면 업종 창) → 한눈에 (유리 박스 안 스크롤) · AI 인사이트는 상단 검색창 드롭다운
   · 데이터: 팀 백엔드 (backend/app/routers/season.py · spending.py, 명세 docs/04_API_명세.md)
       /api/spending/season/trend        계절연도 × 계절 하루 평균 관광 소비 (전년 대비 yoy_pct)
       /api/spending/tour/industry/monthly  월별 관광 소비 (내국인·외국인, 고른 기간) = 총합 − 항공운송 (2026-12-23)
       /api/spending/season              업종별 계절 하루 평균 소비 (고른 기간 합계) → 업종 비중
       /api/spending/season/decompose    비교 기준 → 마지막 계절 소비 변화를 입도객·1인당·물가로 나눔
       /api/spending/season/country      외국인 카드 소비: 카드 발급 국가별 비중·업종 구성·1회 평균 결제액 (2020년부터)
       /api/spending/season?by=mid       업종 중분류 22개 (면세점·골프장·렌터카 등)
       /api/spending/season/age          연령별 관광 소비 비중 (계절별, 데이터랩 읍면동 구성비 · 2026-12-22, sigungu 로 제주시·서귀포시 구분 · 2026-12-23)
       /api/spending/season/industry-age 업종마다 연령대 몫 (제주시·서귀포시, 고른 기간 평균 · 2026-12-23)
       /api/spending/season/flow         연령대별 소비·외지인 소비 비중이 늘고 있나 줄고 있나 (관광수요 지수 세부지표 → 지도 창 · '한눈에' · 2026-12-23)
       /api/visitors/season/national     관광자원수요 지수 (관광지·맛집을 얼마나 찾나, 전국평균과 비교 → '한눈에' 한 줄 · 2026-12-23)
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
  var none = function (t, why) { why = String(why || '').replace(/(\s*·\s*)?\/api\/\S*/g, ''); return '<div class="empty"><b>' + t + '</b>' + (why ? '<code>' + why + '</code>' : '') + '</div>'; };

  // 제주 지도 파일: 어디 감나와 같은 것 (해안선·읍면동 경계·3D 섬). 공용 HTML 을 고치지 않도록 여기서 부름 · 못 받아도 화면은 그대로 나옴
  var DIR = document.currentScript.src.replace(/[^/]*$/, '');
  var mapFiles = Promise.all(['jeju_coast.js', 'jeju_emd.js', '../island3d.js'].map(function (f) {
    return new Promise(function (ok) { var t = document.createElement('script'); t.src = DIR + f; t.onload = t.onerror = ok; document.head.appendChild(t); });
  }));

  function load() { return Promise.all([loadData(), mapFiles]).then(function (x) { return x[0]; }); }
  function loadData() {
    // 기간을 고르지 않았으면 기간 달력의 기본(최근 3년)으로 — 상단 버튼에 보이는 기간과 화면 숫자를 맞춤
    var R = JejuCharts.span.range();
    // 고른 기간 그대로 받음 (2026-12-21: 기간 밖 전년과 비교하지 않음)
    return JejuAPI.get('/api/spending/season/trend', { start: JejuCharts.span.from(), end: R.end }).then(function (trend) {
      // 계절마다 기간 처음 → 뒤의 해들의 소비 분해 · 같은 연도 짝은 한 번만 부름
      var pairs = [];
      JejuCharts.SEASONS.forEach(function (ko) {
        var sp = JejuCharts.span(trend, ko); if (!sp || !sp.base) return;
        // 기간 처음 → 그 뒤 모든 해 (끝 해까지): '늘고 있나 줄고 있나' 막대가 해마다 값을 씀
        sp.pts.forEach(function (p) {
          var k = sp.base.season_year + '-' + p.season_year;
          if (p.is_complete && p.season_year > sp.base.season_year && pairs.indexOf(k) < 0) pairs.push(k);
        });
      });
      var cty = function (a, b) { return soft(JejuAPI.get('/api/spending/season/country', { start: a, end: b })); };
      // 고른 기간 전체를 한 번에 → 계절마다 그 기간의 평균(기간 합계 기준 비중) · 2026-12-21 '최근 계절만'에서 바꿈
      var countryCalls = [cty(R.start, R.end)];
      // 연령별 소비 비중 (2026-12-22) · api.js 기간 목록에 없는 새 API라 country 처럼 기간을 직접 붙임
      var ageCall = soft(JejuAPI.get('/api/spending/season/age', { start: R.start, end: R.end }));
      var ageCity = ['제주시', '서귀포시'].map(function (c) { return soft(JejuAPI.get('/api/spending/season/age', { start: R.start, end: R.end, sigungu: c })); });   // 지역 버튼용 (2026-12-23)
      var natCall = soft(JejuAPI.get('/api/visitors/season/national', { start: R.start, end: R.end }));
      var indAgeCall = soft(JejuAPI.get('/api/spending/season/industry-age', { start: R.start, end: R.end }));
      var flowCall = soft(JejuAPI.get('/api/spending/season/flow', { start: R.start, end: R.end }));
      return Promise.all([
        JejuAPI.get('/api/spending/tour/industry/monthly', { industry_large: '전체', start: R.start, end: R.end }),
        soft(JejuAPI.get('/api/spending/season', { visitor_type: '내국인' })),
        soft(JejuAPI.get('/api/spending/season', { visitor_type: '외국인' })),
        soft(JejuAPI.get('/api/spending/season', { visitor_type: '내국인', by: 'mid' })),
        soft(JejuAPI.get('/api/spending/season', { visitor_type: '외국인', by: 'mid' })),
        JejuAPI.get('/api/spending/tour/industry/monthly', { industry_large: '운송업', industry_mid: '항공운송', start: R.start, end: R.end })
      ].concat(pairs.map(function (k) { return soft(JejuAPI.get('/api/spending/season/decompose', { base_year: +k.slice(0, 4), target_year: +k.slice(5) })); }), countryCalls, [ageCall, natCall, indAgeCall], ageCity, [flowCall])).then(function (r) {
        var N = 6, dec = {}, country = {};
        pairs.forEach(function (k, j) { dec[k] = r[N + j]; });
        country = { now: r[N + pairs.length], base: null };
        // 월별: 한 달에 내국인·외국인 두 줄 → 한 줄로
        var by = {};
        r[0].forEach(function (x) {
          var m = by[x.year_month] = by[x.year_month] || { year_month: x.year_month, season: SEASON_OF(x.year_month), dom: 0, fo: 0 };
          m[x.visitor_type === '외국인' ? 'fo' : 'dom'] += x.spending_krw;
        });
        // 항공권 결제는 해마다 잡히는 금액이 크게 달라 총액에서 뺌 (백엔드 NET_TOTAL 과 같은 기준)
        r[5].forEach(function (x) { if (by[x.year_month]) by[x.year_month][x.visitor_type === '외국인' ? 'fo' : 'dom'] -= x.spending_krw; });
        var monthly = Object.keys(by).sort().map(function (k) { return by[k]; });
        return { trend: trend, monthly: monthly, ind: { dom: r[1], fo: r[2] }, mid: { dom: r[3], fo: r[4] }, dec: dec, country: country, age: r[N + pairs.length + 1], national: r[N + pairs.length + 2], indAge: r[N + pairs.length + 3], ageCity: { '제주시': r[N + pairs.length + 4], '서귀포시': r[N + pairs.length + 5] }, flow: r[N + pairs.length + 6] };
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
  var narrow = function () { return matchMedia('(max-width:860px)').matches; };   // 휴대폰에서는 그래프를 좁게 그려 글자 크기를 지킴
  function tiles(s, d) {
    if (!d) { WHO.close(); CTY.close(); return fallback(s); }
    var ko = s.ko, C = JejuCharts, st = C.state;
    var sp = C.span(d.trend, ko);   // 비교 짝: 기간 처음 → 끝 (하나뿐이면 비교 없음)
    if (!sp) { WHO.close(); CTY.close(); } else WHO.use({ ko: ko, city: d.ageCity, ind: d.indAge, flow: d.flow, color: ageColor(((d.age || {}).items || []).map(function (i) { return i.age_group; })) });
    if (!sp) return noData(s, '고른 기간(' + PT() + ')에 석 달이 다 찬 ' + ko + '이 없습니다');
    var lp = sp.now, b0 = sp.base;
    var jump = lp.end_month >= JUMP && (!b0 || b0.end_month < JUMP);   // 비교가 외국인 집계 변화를 사이에 둠
    var warn = sp.short ? ' · ' + sp.short : '';   // 숫자 카드는 짧게 (긴 설명은 아래 타일에)
    var decR = b0 && d.dec[sp.yy.replace('→', '-')], decS = decR ? decR.items.filter(function (i) { return i.season === ko; }) : [];
    var dD = decS.filter(function (i) { return i.visitor_type === '내국인'; })[0], dF = decS.filter(function (i) { return i.visitor_type === '외국인'; })[0];
    var all = industries(d, 'all', ko).sort(function (a, b) { return b.share - a.share; }), top = all[0];
    var months = d.monthly, m0 = months.length ? months[0].year_month : '', m1 = months.length ? months[months.length - 1].year_month : '';
    var vtOf = function () { return VTS[st.vt] ? st.vt : 'all'; };
    var ORDER = indOrder(d);
    var indOf = function () { return ORDER.indexOf(st.ind) >= 0 ? st.ind : (top ? top.name : ORDER[0]); };   // 중분류로 펼칠 업종

    var cs = sp.pts.filter(function (p) { return p.is_complete; }), cu = cs.length ? cs : sp.pts;
    var sTot = cu.reduce(function (t, p) { return t + p.spending_krw; }, 0) / cu.length;
    var monthBody = function () {
      if (!months.length) return P.head(ko + ' 달마다 관광 소비', '') + viewChips('month') + none(NODATA, '/api/spending/tour/industry/monthly');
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
      return P.head(ko + ' 달마다 관광 소비', PT() + ' · ' + ko + '(' + SM.join('·') + '월)만 · 단위 억 원 · 막대 위 = 합계 · 항공운송 제외') + viewChips('month') +
        C.legend([['sw', '내국인', '#fff'], ['sw', '외국인', 'var(--accent)']]
          .concat(hasCovid ? [['sw', '옅은 막대 = 코로나 기간', 'rgba(255,255,255,.35)']] : [])
          .concat(hasJump ? [['open', '점선 = 외국인 집계 기준 변화 뒤 (2026.3~)']] : [])) +
        C.seasonBars(groups, { w: narrow() ? 680 : 1200, h: 300 });
    };
    var first = [
      // 2026-12-21: 숫자 = 고른 기간 안 이 계절 평균, 아래 글 = 기간 처음 → 끝 비교
      // 2026-12-22: 숫자 = 기간 평균 계절 합계 (고른 기간 안 이 계절 소비 합계의 계절연도 평균, 석 달이 다 찬 계절만 · 없으면 있는 달로)
      P.kpi('wallet', ko + ' 관광 소비 · 기간 평균', P.fmt(sTot / 1e8), '억 원',
        sp.yyTxt(b0 && b0.daily_avg_krw, lp.daily_avg_krw, ko) + (cs.length ? '' : ' · ' + cu[0].months + '개월치') + ' · 항공운송 제외' + (jump ? ' · 외국인 집계 변화 포함' : '') + warn),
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

      // 해마다(물가 뺀 흐름) / 달마다(결제액 그대로) — 2026-12-23 아래쪽 '늘고 있나 줄고 있나' 타일 2개를 여기로 합침
      { col: 12, row: '2', html: function () {
        return C.live('trView', function () {
          var view = st.trView || (sp.base ? 'year' : 'month');   // 계절이 하나뿐인 기간이면 흐름이 없으니 달마다부터
          return view === 'month' ? monthBody() : trendTile(d, sp, ko);
        });
      } },
      { col: 6, row: '3', html: function () {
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
          return head + C.how('큰 네모 = 업종, 안의 작은 네모 = 세부 업종. 넓을수록 돈을 많이 씁니다. 작아서 글자가 안 보이는 네모는 누르면 아래에 자세히 나옵니다. 여기에는 <b>항공운송(항공권 결제)도 들어 있습니다</b>. 해마다 잡히는 금액이 크게 다르니 비중만 참고하세요.') +
            C.treemap(groups, { w: 560, h: narrow() ? 320 : 330, key: 'ind', sel: sel.name }) +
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
  /* ── 제주시·서귀포시, 어느 연령대가 쓰나 (2026-12-23 '누가 쓰나' + '업종마다 누가 쓰나' 를 지도 하나로 합침) ──
     지도 = 어디 감나와 같은 해안선·읍면동 경계·3D 섬. 섬을 두 시로 나누고, 시마다 땅 넓이를 연령대 몫만큼 세로로 나눔 (칸 넓이 = 비중, 칸 위치는 뜻 없음)
     칸을 누르면 오른쪽 창(WHO): 그 시에서 그 연령대 몫이 큰 업종 (/api/spending/season/industry-age) */
  var CITIES = ['제주시', '서귀포시'];
  var SGP = ['대정읍', '남원읍', '성산읍', '안덕면', '표선면', '송산동', '정방동', '중앙동', '천지동', '효돈동', '영천동', '동홍동', '서홍동', '대륜동', '대천동', '중문동', '예래동'];   // 서귀포시 읍면동 (나머지 = 제주시)
  var GEO = null;
  function geo() {
    var K = window.JEJU_COAST, E = window.JEJU_EMD, I = window.JejuIsland;
    if (GEO || !K || !E || !I) return GEO;
    var xy = function (ring) { return ring.map(function (q) { return [30 + (q[1] - 126.14) * 694, 26 + (33.575 - q[0]) * 831]; }); };   // where.js 와 같은 좌표
    GEO = { land: I.smooth(xy(K.coast)), isl: K.islets.map(function (r) { return I.smooth(xy(r)); }), city: {} };
    CITIES.forEach(function (c) {
      var emd = Object.keys(E).filter(function (n) { return (SGP.indexOf(n) >= 0) === (c === '서귀포시'); }).map(function (n) { return E[n].map(xy); });
      // 세로줄(2칸 간격)마다 땅 길이·가운데 높이 → 넓이를 비중대로 나눌 때 씀
      var cols = [];
      for (var x = 21; x < 660; x += 2) {
        var len = 0, sy = 0;
        emd.forEach(function (rings) {
          var ys = [];
          rings.forEach(function (r) { for (var i = 0, j = r.length - 1; i < r.length; j = i++) if ((r[i][0] > x) !== (r[j][0] > x)) ys.push(r[i][1] + (x - r[i][0]) / (r[j][0] - r[i][0]) * (r[j][1] - r[i][1])); });
          ys.sort(function (m, n) { return m - n; });
          for (var k = 0; k + 1 < ys.length; k += 2) { len += ys[k + 1] - ys[k]; sy += (ys[k + 1] - ys[k]) * (ys[k + 1] + ys[k]) / 2; }
        });
        if (len) cols.push({ x: x, len: len, sy: sy });
      }
      GEO.city[c] = { cols: cols, sum: cols.reduce(function (t, q) { return t + q.len; }, 0),
        d: emd.map(function (rings) { return rings.map(function (r) { return 'M' + r.map(function (q) { return q[0].toFixed(1) + ',' + q[1].toFixed(1); }).join('L') + 'Z'; }).join(''); }).join('') };
    });
    return GEO;
  }
  // 시 하나를 비중대로 나눈 칸 [{x0, x1, cx, cy}] (서쪽부터 젊은 연령대)
  function slices(g, vs) {
    var tot = vs.reduce(function (t, v) { return t + v; }, 0), out = [], i = 0, acc = 0, goal = 0, x0 = 0;
    vs.forEach(function (v, k) {
      goal += v / tot * g.sum; var L = 0, sx = 0, sy = 0;
      while (i < g.cols.length && (acc + g.cols[i].len / 2 <= goal || k === vs.length - 1)) { var q = g.cols[i++]; acc += q.len; L += q.len; sx += q.x * q.len; sy += q.sy; }
      var x1 = k === vs.length - 1 ? 700 : g.cols[i].x - 1;
      out.push({ x0: x0, x1: x1, cx: L ? sx / L : x0, cy: L ? sy / L : 0 }); x0 = x1;
    });
    return out;
  }
  var shareOf = function (a, ag, ko) { var i = a && a.items.filter(function (x) { return x.age_group === ag; })[0]; return i && i.share_pct[ko] != null ? i : null; };

  // 칸을 누르면 나오는 창 (누게 오맨 나라 창과 같은 모양 · 지도를 가리지 않게 오른쪽)
  var WHO = (function () {
    var box, open = null, ctx = null;   // open = [시, 연령대]
    var css = document.createElement('style');
    css.textContent = '.wh{display:grid;grid-template-columns:1.75fr 1fr;gap:calc(40*var(--u));align-items:center;margin-top:calc(4*var(--u))}.wh>*{min-width:0}' +
      '.wh-a{cursor:pointer;outline:none}rect.wh-a{fill:#fff;fill-opacity:0;transition:fill-opacity .2s}rect.wh-a:hover,rect.wh-a:focus-visible{fill-opacity:.28}rect.wh-a.on{fill-opacity:.12;stroke:#fff;stroke-width:6}.wh-f{fill-opacity:.88;stroke:rgba(8,24,36,.5);stroke-width:1.2}.wh svg text{pointer-events:none}' +
      '.wh-dw{position:absolute;z-index:30;right:calc(38*var(--u));top:calc(150*var(--u));bottom:calc(46*var(--u));width:calc(430*var(--u));padding:calc(20*var(--u));overflow:auto;border-radius:calc(24*var(--u));transform:translateX(calc(480*var(--u)));opacity:0;visibility:hidden;transition:transform .45s var(--e-out),opacity .3s,visibility 0s .45s;display:flex;flex-direction:column;gap:calc(14*var(--u))}' +
      '.wh-dw.card{background:linear-gradient(180deg,rgba(14,38,56,.94),rgba(10,28,42,.96));animation:none}.wh-dw.card::before,.wh-dw.card::after{display:none}' +
      '.wh-dw.card.open{transform:none;opacity:1;visibility:visible;transition:transform .45s var(--e-out),opacity .3s}' +
      '.wh-dw .x{position:absolute;top:calc(10*var(--u));right:calc(14*var(--u));border:0;background:none;color:#fff;font-size:calc(22*var(--u));cursor:pointer}' +
      '.wh-dw h2{margin:0;font-size:calc(22*var(--u));font-weight:600;display:flex;align-items:center;gap:calc(10*var(--u))}.wh-dw h2 i{width:calc(16*var(--u));height:calc(16*var(--u));border-radius:calc(4*var(--u))}' +
      '.wh-dw h3{margin:0;font-size:calc(15*var(--u));font-weight:600}.wh-dw .key{font-size:calc(14*var(--u));line-height:1.6}' +
      '@media (max-width:860px){.wh{grid-template-columns:1fr;gap:calc(16*var(--u))}.wh-dw{position:fixed;left:calc(12*var(--u));right:calc(12*var(--u));top:auto;bottom:calc(90*var(--u));width:auto;max-height:70vh;transform:translateY(110%)}}' +
      '@media (prefers-reduced-motion:reduce){.wh-dw,.wh-dw.card.open{transition:none}}';
    document.head.appendChild(css);
    var is = function (el) { return open && el.dataset.whc === open[0] && el.dataset.wha === open[1]; };
    function mark() { document.querySelectorAll('.wh-a').forEach(function (r) { var on = is(r); r.classList.toggle('on', !!on); }); }
    function close() { if (!open) return; open = null; box.classList.remove('open'); mark(); }
    function render() {
      var C = JejuCharts, c = open[0], ag = open[1], ko = ctx.ko, a = ctx.city[c], i = shareOf(a, ag, ko), ot = CITIES[1 - CITIES.indexOf(c)], o = shareOf(ctx.city[ot], ag, ko);
      if (!i) return close();   // 바꾼 계절에 자료가 없음
      var v = i.share_pct[ko], nS = C.SEASONS.filter(function (s) { return i.share_pct[s] != null; }).length, dv = i.diff_pp[ko], dO = o ? v - o.share_pct[ko] : 0;
      var say = function (d, than) { return than + (Math.abs(d) < 0.5 ? ' <b>비슷해요</b>' : ' <b style="color:' + (d > 0 ? C.UP : C.DOWN) + '">' + P.f1(Math.abs(d)) + '%p ' + (d > 0 ? '높아요' : '낮아요') + '</b>'); };
      var rg = ctx.ind && ctx.ind.regions.filter(function (r) { return r.sigungu_name === c; })[0], body = none(NODATA, c + ' 업종별 연령 자료 없음');
      if (rg) {
        var avg = rg.total_pct[ag], xs = rg.items.slice().sort(function (p, q) { return q.share_pct[ag] - p.share_pct[ag]; });
        var mx = Math.max(avg, xs[0].share_pct[ag]) * 1.08;
        body = '<div><h3>어디에 많이 쓰나 — 업종마다 ' + ag + ' 몫</h3><div class="jc-how" style="margin:calc(4*var(--u)) 0 calc(12*var(--u))">' + PT() + ' 평균(계절 구분 없음) · 흰 세로선 = ' + c + ' 관광 소비 전체에서 ' + ag + ' 몫 ' + P.f1(avg) + '%</div><div class="jc-ib">' + xs.map(function (x, j) {
          var d = x.diff_pp[ag], big = Math.abs(d) >= 0.5;
          return '<div class="r" data-tip="' + C.esc(x.industry_mid + '에서 쓰인 돈 중\n' + ag + ' 몫 ' + P.f1(x.share_pct[ag]) + '%') + '"><span class="n">' + x.industry_mid + '</span><div class="tr"><i style="width:' + (x.share_pct[ag] / mx * 100) + '%;background:' + (d >= 0.5 ? ctx.color(ag) : 'rgba(255,255,255,.5)') + ';animation-delay:' + (j * 40) + 'ms"></i><b style="left:' + (avg / mx * 100) + '%"></b></div>' +
            '<div class="v">' + P.f1(x.share_pct[ag]) + '%<span' + (big ? ' style="color:' + (d > 0 ? C.UP : C.DOWN) + '"' : '') + '>' + (big ? (d > 0 ? '▲' : '▼') + P.f1(Math.abs(d)) + '%p' : '전체와 비슷') + '</span></div></div>';
        }).join('') + '</div></div>' +
          '<div class="jc-how">예: ' + xs[0].industry_mid + '에서 쓰인 돈의 ' + P.f1(xs[0].share_pct[ag]) + '%를 ' + ag + (/상$/.test(ag) ? '이' : '가') + ' 썼어요. 금액 자료가 아니라서 ' + ag + '의 돈이 어느 업종에 가장 많이 가는지는 알 수 없습니다 · 내국인·외국인 구분 없음 · 자료가 고른 업종 8개</div>';
      }
      JejuDom.set(box, '<button type="button" class="x" data-whx aria-label="닫기">×</button><h2><i style="background:' + ctx.color(ag) + '"></i>' + c + ' · ' + ag + '</h2>' +
        '<div class="key">' + ko + ' 관광 소비 중 <b>' + P.f1(v) + '%</b><br>' + [nS > 1 && say(dv, '네 계절 평균' + (Math.abs(dv) < 0.5 ? '과' : '보다')), o && say(dO, ot + (Math.abs(dO) < 0.5 ? '와' : '보다'))].filter(Boolean).join('<br>') + '</div>' + ageFlow(ctx.flow, ag, ko) + body);
      box.scrollTop = 0;
    }
    function pick(c, ag) {
      if (!ctx) return;
      if (open && open[0] === c && open[1] === ag) return close();
      if (!box) { box = document.createElement('aside'); box.className = 'card wh-dw'; box.setAttribute('aria-label', '연령대별 업종'); document.querySelector('.ui').appendChild(box); }
      open = [c, ag]; mark(); render();
      void box.offsetWidth; if (open) box.classList.add('open');   // 처음 만든 창도 미끄러져 나오게 한 번 계산시킨 뒤 바로 엶
    }
    document.addEventListener('click', function (e) {
      var b = e.target.closest('[data-wha]');
      if (b) pick(b.dataset.whc, b.dataset.wha);
      else if (open && (e.target.closest('[data-whx]') || (!e.target.closest('.wh-dw') && e.target.closest('.panel')))) close();
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') return close();
      var b = (e.key === 'Enter' || e.key === ' ') && e.target.closest && e.target.closest('[data-wha]');
      if (b) { e.preventDefault(); pick(b.dataset.whc, b.dataset.wha); }
    });
    return { close: close, use: function (x) { ctx = x; if (open) { render(); setTimeout(mark, 0); } } };   // 계절을 바꾸면 열린 창도 새 계절로
  })();
  /* ── 나라 창: 국기를 누르면 그 나라의 업종별 소비 비율 (2026-12-23 김경철) ──
     국기가 오른쪽이라 창은 왼쪽에서 열림 → 연 채로 다른 국기를 누를 수 있음 */
  var CTY = (function () {
    var box, open = null, ctx = null, css = document.createElement('style');
    css.textContent = '.wh-dw.cy-dw{right:auto;bottom:auto;max-height:calc(100% - 196*var(--u));left:calc(38*var(--u));transform:translateX(calc(-480*var(--u)))}.wh-dw.cy-dw.card.open{transform:none}.cy-dw h2 svg{width:calc(42*var(--u));height:calc(28*var(--u))}' +
      '.cy-g{display:grid;grid-template-columns:repeat(3,1fr);gap:calc(10*var(--u));margin-top:calc(8*var(--u))}' +
      '.cy-c{display:grid;grid-template-columns:auto 1fr;gap:calc(4*var(--u)) calc(12*var(--u));align-items:center;padding:calc(22*var(--u)) calc(14*var(--u));border-radius:calc(14*var(--u));border:1px solid rgba(255,255,255,.22);background:rgba(255,255,255,.08);color:#fff;text-align:left;cursor:pointer;font:inherit;transition:background .2s}' +
      '.cy-c:hover,.cy-c:focus-visible{background:rgba(255,255,255,.2)}.cy-c.on{background:rgba(255,255,255,.26);border-color:#fff}.cy-c svg{grid-row:1/3;width:calc(48*var(--u));height:calc(32*var(--u))}.cy-c span{font-size:calc(13*var(--u))}.cy-c b{font-size:calc(18*var(--u));line-height:1.1}' +
      '.cy-c i{grid-column:1/3;height:calc(5*var(--u));border-radius:9px;background:rgba(255,255,255,.14);margin-top:calc(5*var(--u))}.cy-c u{display:block;height:100%;border-radius:inherit;background:var(--accent)}' +
      '@media (max-width:860px){.cy-c{padding:calc(13*var(--u))}.cy-g{grid-template-columns:1fr 1fr}.wh-dw.cy-dw{bottom:calc(90*var(--u));max-height:70vh;left:calc(12*var(--u));right:calc(12*var(--u));transform:translateY(110%)}}';
    document.head.appendChild(css);
    function close() { if (!open) return; open = null; box.classList.remove('open'); mark(); }
    function mark() { document.querySelectorAll('[data-ctn]').forEach(function (b) { b.classList.toggle('on', b.dataset.ctn === open); }); }
    function render() {
      var C = JejuCharts, CR = ctx.cr, r = CR.rows.filter(function (q) { return q.country === open; })[0];
      if (!r) return close();
      var tot = CR.rows.reduce(function (t, q) { return t + (q.v || 0); }, 0) || 1;
      var xs = CR.inds.map(function (k, j) { return { k: k, v: r.parts[j] || 0, a: CR.rows.reduce(function (t, q) { return t + (q.parts[j] || 0) * (q.v || 0); }, 0) / tot }; }).sort(function (p, q) { return q.v - p.v; });
      var mx = Math.max.apply(null, xs.map(function (x) { return Math.max(x.v, x.a); })) * 1.08 || 1;
      var gap = xs.slice().sort(function (p, q) { return (q.v - q.a) - (p.v - p.a); })[0];
      JejuDom.set(box, '<button type="button" class="x" data-cyx aria-label="닫기">×</button><h2><svg viewBox="0 0 36 24">' + C.flag(open, 1, 1, 34, 22) + '</svg>' + C.esc(open) + '</h2>' +
        '<div class="key">' + ctx.ko + ' 외국인 카드 소비 중 <b>' + P.f1(r.share) + '%</b><br>결제 1건 평균 <b>' + (r.perUse ? man(r.perUse) + '만 원' : '--') + '</b></div>' +
        '<div><h3>어느 업종에 쓰나</h3><div class="jc-how" style="margin:calc(4*var(--u)) 0 calc(12*var(--u))">' + PT() + ' ' + ctx.ko + ' · 흰 세로선 = 외국인 평균</div><div class="jc-ib">' + xs.map(function (x, j) {
          return '<div class="r"><span class="n">' + x.k + '</span><div class="tr"><i style="width:' + (x.v / mx * 100) + '%;background:var(--accent);animation-delay:' + (j * 60) + 'ms"></i><b style="left:' + (x.a / mx * 100) + '%"></b></div><div class="v">' + P.f1(x.v) + '%<span>평균 ' + P.f1(x.a) + '%</span></div></div>';
        }).join('') + '</div></div><div class="key">' + (gap.v - gap.a >= 3 ? '외국인 평균보다 <b>' + gap.k + '</b> 비중이 <b>' + P.f1(gap.v - gap.a) + '%p</b> 높아요' : '업종 구성이 외국인 평균과 비슷해요') + '</div>' +
        (r.what ? '<div class="jc-how"><b>이 안에 든 것</b> · ' + r.what.map(C.esc).join(' · ') + '</div>' : ''));
      box.scrollTop = 0;
    }
    function pick(n) {
      if (!ctx) return; if (open === n) return close();
      if (!box) { box = document.createElement('aside'); box.className = 'card wh-dw cy-dw'; box.setAttribute('aria-label', '나라별 업종'); document.querySelector('.ui').appendChild(box); }
      open = n; mark(); render(); void box.offsetWidth; if (open) box.classList.add('open');
    }
    document.addEventListener('click', function (e) {
      var b = e.target.closest('[data-ctn]');
      if (b) pick(b.dataset.ctn);
      else if (open && (e.target.closest('[data-cyx]') || (!e.target.closest('.cy-dw') && e.target.closest('.panel')))) close();
    });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') close(); });
    return { close: close, use: function (x) { ctx = x; if (open) setTimeout(function () { if (open) { render(); mark(); } }, 0); } };   // 계절을 바꾸면 열린 창도 새 계절로
  })();
  // 늘고 있나 줄고 있나 (/api/spending/season/flow 의 말 그대로): 고른 기간의 이 계절끼리 비교
  var flowOf = function (f, name) { return f && f.items.filter(function (i) { return i.name === name; })[0]; };
  var flowSay = function (w) { return '<b' + (w.direction ? ' style="color:' + (w.direction > 0 ? JejuCharts.UP : JejuCharts.DOWN) + '"' : '') + '>' + w.text + '</b>'; };
  // 지도 창: 20대 이하 = 20대, 60대 이상 = 60대·70대 (같은 말이면 한 줄로)
  function ageFlow(f, ag, ko) {
    var ns = ag === '20대 이하' ? ['20대'] : ag === '60대 이상' ? ['60대', '70대'] : [ag];
    var xs = ns.map(function (n) { var i = flowOf(f, n + ' 소비'); return i && { n: n, w: i.flow[ko] }; }).filter(Boolean);
    if (!xs.length) return '';
    var ws = xs.filter(function (x) { return x.w; }), h = '<div><h3>소비가 늘고 있나, 줄고 있나?</h3>';
    if (!ws.length) return h + '<div class="jc-how" style="margin-top:calc(4*var(--u))">고른 기간에 ' + ko + '이 한 번뿐이라 볼 수 없어요 · 기간을 2년 이상으로 고르면 나와요</div></div>';
    if (ws.length === 2 && ws[0].w.text === ws[1].w.text) ws = [{ n: ws[0].n + '·' + ws[1].n, w: ws[0].w }];
    return h + '<div class="key" style="margin-top:calc(4*var(--u))">' + ws.map(function (x) { return x.n + ' 소비는 ' + flowSay(x.w); }).join('<br>') + '</div>' +
      '<div class="jc-how">' + ws[0].w.base_year + ' → ' + ws[0].w.target_year + ' ' + ko + ' · 시별 자료가 없어 제주 전체 기준 · 물가가 오른 몫 포함</div></div>';
  }
  var eun = function (ag) { return /상$/.test(ag) ? '은' : '는'; };   // 60대 이상은 · 30대는
  var ageColor = function (ages) { return function (ag) { return JejuCharts.FILL[ages.indexOf(ag)][0]; }; };

  function whoTile(ko, whole, byCity) {
    var C = JejuCharts, G = geo(), has = CITIES.filter(function (c) { return byCity[c] && ageRows(byCity[c], ko); });
    var head = P.head('제주시·서귀포시, 어느 연령대가 쓰나? — ' + ko, '관광 소비 중 연령대 몫 · ' + PT() + (has.length ? ' ' + ko + '(자료 ' + byCity[has[0]].months_per_season[ko] + '개월)' : ''));
    if (!has.length) return head + none(NODATA, '/api/spending/season/age');
    var ages = byCity[has[0]].items.map(function (i) { return i.age_group; }), color = ageColor(ages), nr = narrow();
    var at = function (c, ag) { var i = shareOf(byCity[c], ag, ko); return i ? i.share_pct[ko] : null; };
    var cell = function (c, ag) { return ' class="wh-a" data-whc="' + c + '" data-wha="' + ag + '" tabindex="0" role="button" aria-label="' + c + ' ' + ag + ' ' + P.f1(at(c, ag)) + '%" data-tip="' + C.esc(c + ' · ' + ag + '\n' + ko + ' 관광 소비 중 ' + P.f1(at(c, ag)) + '%\n(누르면 어디에 쓰는지)') + '"'; };
    var map = '';
    if (G) {
      var I = window.JejuIsland, tx = function (x, y, t, fs, fw, c) { return '<text x="' + x.toFixed(1) + '" y="' + y.toFixed(1) + '" text-anchor="middle" style="fill:' + c + ';font-size:' + fs + 'px;font-weight:' + fw + '">' + t + '</text>'; };
      map = '<svg class="jc" viewBox="18 0 644 378" role="group" aria-label="제주시·서귀포시 연령대 비중 지도">' + I.svg(G.land) + G.isl.map(function (d) { return I.svg(d, { depth: 4, stroke: 1 }); }).join('') +
        '<defs><clipPath id="whL"><path d="' + G.land + G.isl.join('') + '"/></clipPath>' + CITIES.map(function (c, k) { return '<clipPath id="whC' + k + '"><path d="' + G.city[c].d + '"/></clipPath>'; }).join('') +
        '<mask id="whM" maskUnits="userSpaceOnUse" x="0" y="0" width="700" height="420"><path d="' + G.city['서귀포시'].d + '" style="fill:#fff;stroke:#fff;stroke-width:16"/><path d="' + G.city['제주시'].d + '" style="fill:#000"/></mask>' +
        '<mask id="whN" maskUnits="userSpaceOnUse" x="0" y="0" width="700" height="420"><rect width="700" height="420" fill="#fff"/><rect width="700" height="420" fill="#000" mask="url(#whM)"/></mask></defs><g clip-path="url(#whL)">';
      // 색(wh-f)과 누르는 칸(wh-a)을 따로 그림: 읍면동 경계 사이 실금·해안 틈까지 색을 채우되, 누르는 자리는 그 시 땅만
      var lab = '', hits = '';
      CITIES.forEach(function (c, k) {
        if (has.indexOf(c) < 0) return;
        map += '<g mask="url(#' + (k ? 'whM' : 'whN') + ')" pointer-events="none">'; hits += '<g clip-path="url(#whC' + k + ')">';
        slices(G.city[c], ages.map(function (ag) { return at(c, ag); })).forEach(function (q, j) {
          var box = ' x="' + q.x0 + '" y="0" width="' + (q.x1 - q.x0) + '" height="378"';
          map += '<rect class="wh-f"' + box + ' style="fill:' + color(ages[j]) + '"/>'; hits += '<rect' + cell(c, ages[j]) + box + '/>';
          var nm = nr ? ages[j].replace('대 이하', '↓').replace('대 이상', '↑') : ages[j];
          lab += tx(q.cx, q.cy - (nr ? 2 : 1), nm, nr ? 21 : 13, 600, '#0a2233') + tx(q.cx, q.cy + (nr ? 22 : 18), nr ? Math.round(at(c, ages[j])) + '%' : P.f1(at(c, ages[j])) + '%', nr ? 23 : 17, 700, '#0a2233');
        });
        map += '</g>'; hits += '</g>';
      });
      // 두 시의 경계: 서귀포시 테두리가 제주시 쪽으로 넘친 부분만 보임
      map += hits + '<g clip-path="url(#whC0)"><path d="' + G.city['서귀포시'].d + '" style="fill:none;stroke:#fff;stroke-width:5;stroke-linejoin:round" pointer-events="none"/></g></g>' + lab +
        tx(300, nr ? 48 : 50, '제주시', nr ? 25 : 18, 700, '#fff') + tx(330, nr ? 366 : 360, '서귀포시', nr ? 25 : 18, 700, '#fff') + '</svg>';
    } else {   // 지도 파일을 못 받으면 버튼으로
      map = has.map(function (c) { return '<div class="jc-how"><b>' + c + '</b></div><div class="jc-chips">' + ages.map(function (ag) { return '<button type="button"' + cell(c, ag).replace('class="wh-a"', '') + '>' + ag + ' ' + P.f1(at(c, ag)) + '%</button>'; }).join('') + '</div>'; }).join('');
    }
    var li = has.map(function (c) {
      var A = ageRows(byCity[c], ko);
      return '<b>' + c + '</b>는 <b>' + A.top.age_group + ' ' + P.f1(A.top.share_pct[ko]) + '%</b>로 가장 커요' + (A.up ? '. 네 계절 평균보다 <b>' + A.up.age_group + '</b> 몫이 ' + P.f1(A.up.diff_pp[ko]) + '%p 높아요' : '');
    });
    if (has.length === 2) {
      var df = ages.map(function (ag) { return { ag: ag, d: at('제주시', ag) - at('서귀포시', ag) }; }).sort(function (p, q) { return q.d - p.d; }), z = df[df.length - 1];
      if (df[0].d >= 0.5) li.push('<b>' + df[0].ag + '</b>' + eun(df[0].ag) + ' 제주시 몫이 <b>' + P.f1(df[0].d) + '%p</b> 더 커요');
      if (z.d <= -0.5) li.push('<b>' + z.ag + '</b>' + eun(z.ag) + ' 서귀포시 몫이 <b>' + P.f1(-z.d) + '%p</b> 더 커요');
    }
    var rows = [];
    [['제주 전체', whole]].concat(CITIES.map(function (c) { return [c, byCity[c]]; })).forEach(function (x) {
      var A = x[1] && ageRows(x[1], ko); if (!A) return;
      A.xs.forEach(function (i) { rows.push([x[0], i.age_group].concat(C.SEASONS.map(function (s) { var v = i.share_pct[s]; return v == null ? '--' : (s === ko ? '<b>' + P.f1(v) + '%</b>' : P.f1(v) + '%'); }), [i.avg_pct == null ? '--' : P.f1(i.avg_pct) + '%'])); });
    });
    return head + C.how('시마다 땅을 연령대 몫만큼 나눴습니다. 칸이 넓을수록 그 연령대가 많이 씁니다(칸의 위치는 뜻이 없습니다). <b>칸을 누르면 어디에 쓰는지 나옵니다.</b>') +
      '<div class="wh"><div>' + map + '</div><div><ul class="jc-sum">' + li.map(function (t) { return '<li>' + t + '</li>'; }).join('') + '</ul>' +
      '<div class="jc-how" style="margin-top:calc(14*var(--u))">금액이 아닌 비율입니다 · 내국인 카드 결제 기준(외국인은 연령 정보 없음) · 현지인(도민) 관광소비 약 5% 포함 · 읍면동 비율을 내국인 관광객 카드 매출로 가중해 시별로 합침</div></div></div>' +
      C.table(['지역', '연령대'].concat(C.SEASONS, ['평균']), rows);
  }

  /* ── 기간 동안 늘고 있나, 줄고 있나 (2026-12-23 김경철, 폭포 그래프 대신) ──
     막대 = 고른 기간의 해마다 이 계절 석 달 소비(물가를 빼서 첫 해 가격으로 맞춤, 억 원) · 막대 아래 = 바로 앞 해보다 · 큰 글씨 = 흐름 */
  (function () {
    var css = document.createElement('style');
    css.textContent = '.sp-2{display:grid;grid-template-columns:1fr 1fr;gap:calc(52*var(--u));margin-top:calc(14*var(--u))}.sp-2>div{min-width:0}.sp-2 .who{font-size:calc(15*var(--u));font-weight:700}@media (max-width:860px){.sp-2{grid-template-columns:1fr;gap:calc(28*var(--u))}}' +
      '.sp-tr .big{font-size:calc(26*var(--u));font-weight:700;line-height:1.3;margin:calc(4*var(--u)) 0}.sp-tr .sub{font-size:calc(13.5*var(--u));color:rgba(255,255,255,.88);line-height:1.6}' +
      '.sp-tr .cols{display:flex;align-items:flex-end;gap:calc(12*var(--u));margin:calc(16*var(--u)) 0 calc(12*var(--u))}.sp-tr .c{flex:1;min-width:0;max-width:calc(110*var(--u));text-align:center;font-size:calc(12.5*var(--u));white-space:nowrap}' +
      '.sp-tr .c .p{height:calc(210*var(--u));display:flex;flex-direction:column;justify-content:flex-end;align-items:center;gap:calc(5*var(--u))}.sp-tr .c i{display:block;width:62%;box-sizing:border-box;border-radius:calc(5*var(--u)) calc(5*var(--u)) 0 0;background:rgba(255,255,255,.55);transform-origin:bottom;animation:sptr .55s cubic-bezier(.2,.8,.2,1) both}' +
      '.sp-tr .c.on i{background:var(--accent)}.sp-tr .c i.open{border:1.5px dashed rgba(255,255,255,.95);border-bottom:0}.sp-tr .c .y{border-top:1px solid rgba(255,255,255,.45);padding-top:calc(6*var(--u))}.sp-tr .c small{display:block;margin-top:calc(2*var(--u));font-size:calc(11.5*var(--u));color:rgba(255,255,255,.75)}' +
      '.sp-tr .why{margin:0 0 calc(6*var(--u));font-size:calc(13.5*var(--u));line-height:1.6}@keyframes sptr{from{transform:scaleY(0)}}@media (prefers-reduced-motion:reduce){.sp-tr .c i{animation:none}}';
    document.head.appendChild(css);
  })();
  // 해마다 값: 첫 해 = 결제액 그대로, 다음 해부터 첫 해 대비 물가 뺀 증감률(decompose)로 계산 · 한 해라도 물가가 없으면 모두 결제액 그대로
  function trendRows(d, sp, ko, vt) {
    if (!sp.base) return null;
    var key = vt === '외국인' ? 'fo' : 'dom', y0 = sp.base.season_year;
    var sum = function (p) {
      var xs = d.monthly.filter(function (m) { return m.year_month >= p.start_month && m.year_month <= p.end_month; });
      return xs.length === 3 ? xs.reduce(function (t, m) { return t + m[key]; }, 0) : null;
    };
    var b = sum(sp.base); if (!b) return null;
    var rows = [{ y: y0, p: sp.base, paid: b, v: b, it: null }];
    sp.pts.filter(function (p) { return p.is_complete && p.season_year > y0; }).forEach(function (p) {
      var q = d.dec[y0 + '-' + p.season_year], it = q && q.items.filter(function (i) { return i.season === ko && i.visitor_type === vt; })[0], paid = sum(p);
      if (it && paid != null) rows.push({ y: p.season_year, p: p, paid: paid, it: it, v: it.real_spending_change_pct == null ? null : b * (1 + it.real_spending_change_pct / 100) });
    });
    if (rows.length < 2) return null;
    var real = rows.every(function (r) { return r.v != null; });
    if (!real) rows.forEach(function (r) { r.v = r.paid; });
    rows.forEach(function (r, n) { r.chg = n ? (r.v / rows[n - 1].v - 1) * 100 : null; });
    return { rows: rows, real: real };
  }
  // 흐름을 한 마디로: 앞 해보다 2% 안쪽 변화는 '그대로'로 보고, 방향이 몇 번 바뀌었는지로 정함 → [글, 방향]
  function trendWord(rows) {
    var dirs = rows.slice(1).map(function (r) { return Math.abs(r.chg) < 2 ? 0 : r.chg > 0 ? 1 : -1; }).filter(Boolean);
    var runs = dirs.filter(function (x, n) { return !n || x !== dirs[n - 1]; });
    if (!runs.length) return ['거의 그대로예요', 0];
    if (rows.length === 2) return runs[0] > 0 ? ['늘었어요', 1] : ['줄었어요', -1];
    if (runs.length === 1) return runs[0] > 0 ? ['늘고 있어요', 1] : ['줄고 있어요', -1];
    if (runs.length === 2) return runs[1] > 0 ? ['줄다가 다시 늘고 있어요', 1] : ['늘다가 줄고 있어요', -1];
    // 방향이 두 번 넘게 바뀌면 전체 기울기(해마다 평균의 5% 넘게)로 큰 방향만 말함
    var n = rows.length, mid = (n - 1) / 2, avg = rows.reduce(function (t, r) { return t + r.v; }, 0) / n;
    var slope = rows.reduce(function (t, r, i) { return t + (i - mid) * r.v; }, 0) / rows.reduce(function (t, r, i) { return t + (i - mid) * (i - mid); }, 0) / avg;
    return slope > 0.05 ? ['오르내리며 늘고 있어요', 1] : slope < -0.05 ? ['오르내리며 줄고 있어요', -1] : ['오르내리고 있어요', 0];
  }
  var trendPct = function (v, short) {   // 4배 넘게 늘면 '약 n배' · short = 막대가 많을 때 소수점 없이
    return Math.abs(v) < (short ? 0.5 : 0.05) ? short ? '그대로' : '변화 없음' : '<b style="color:' + (v > 0 ? JejuCharts.UP : JejuCharts.DOWN) + '">' + (v >= 300 ? '약 ' + Math.round(1 + v / 100) + '배' : (v > 0 ? '▲' : '▼') + (short ? Math.round(Math.abs(v)) : P.f1(Math.abs(v))) + '%') + '</b>';
  };
  function trendBars(t, ko, vt) {
    var C = JejuCharts, rows = t.rows, a = rows[0], z = rows[rows.length - 1], w = trendWord(rows), mx = Math.max.apply(null, rows.map(function (r) { return r.v; }));
    var won = function (v) { return Math.round(v / 1e8).toLocaleString('ko-KR'); };
    var ud = trendPct;
    var top = rows.slice().sort(function (p, q) { return q.v - p.v; })[0];
    return '<div class="sp-tr"><div class="big" style="color:' + (w[1] > 0 ? C.UP : w[1] < 0 ? C.DOWN : '#fff') + '">' + w[0] + '</div>' +
      '<div class="sub">' + z.y + '년은 ' + a.y + '년보다 ' + ud((z.v / a.v - 1) * 100) + (rows.length > 2 ? ' · 바로 앞 ' + rows[rows.length - 2].y + '년보다 ' + ud(z.chg) + ' · 가장 많았던 해 <b>' + top.y + '년</b>' : '') + '</div>' +
      '<div class="cols">' + rows.map(function (r, n) {
        var open = vt === '외국인' && r.p.end_month >= JUMP;
        return '<div class="c' + (r === z ? ' on' : '') + '" data-tip="' + C.esc(r.y + ' ' + ko + ' (' + r.p.start_month.replace('-', '.') + '~' + r.p.end_month.replace('-', '.') + ')\n' + (t.real ? '물가 뺀 소비 ' + won(r.v) + '억 원\n' : '') + '결제한 금액 그대로 ' + won(r.paid) + '억 원' + (open ? '\n외국인 집계 기준이 바뀐 뒤' : '')) + '">' +
          '<div class="p"><b>' + won(r.v) + '</b><i' + (open ? ' class="open"' : '') + ' style="height:' + Math.max(r.v / mx * 80, 1) + '%;animation-delay:' + (n * 70) + 'ms"></i></div><div class="y">' + r.y + '<small>' + (n ? ud(r.chg, rows.length > 4) : '첫 해') + '</small></div></div>';
      }).join('') + '</div>' +
      '<div class="why"><b>왜?</b> ' + a.y + '년보다 온 사람 ' + ud(z.it.visitors_change_pct) + ' · 한 사람이 쓴 돈 ' + ud(t.real ? z.it.real_per_capita_change_pct : z.it.per_capita_change_pct) + '</div></div>';
  }

  var viewChips = function (on) { return JejuCharts.chips('trView', [['year', '해마다'], ['month', '달마다']], on); };
  // 왼쪽 내국인 · 오른쪽 외국인 (금액 차이가 커서 막대 높이는 각자 맞춤)
  function trendTile(d, sp, ko) {
    var y1 = sp.now.season_year, ts = ['내국인', '외국인'].map(function (vt) { return { vt: vt, t: trendRows(d, sp, ko, vt) }; });
    var has = ts.filter(function (x) { return x.t; }), y0 = has.length ? has[0].t.rows[0].y : null, real = has.every(function (x) { return x.t.real; });
    var head = P.head((y0 ? y0 + '~' + y1 + ' ' : '') + ko + ' 관광 소비, 늘고 있나 줄고 있나?', y0 ? '단위 억 원 · 항공운송 제외' + (real ? ' · 물가를 빼고 ' + y0 + '년 가격으로 맞춤' : ' · 결제한 금액 그대로(물가 자료 없음)') : '') + viewChips('year');
    if (!has.length) return head + none(NODATA, sp.base ? sp.base.season_year + '→' + y1 + ' ' + ko + ' 비교 자료 없음' : '고른 기간에 ' + ko + '이 한 번뿐이라 흐름을 볼 수 없어요 (기간 밖 자료는 안 씀) · 기간을 2년 이상으로 고르면 해마다 막대가 나와요');
    var jumpIn = ts[1].t && ts[1].t.rows.some(function (r) { return r.p.end_month >= JUMP; });
    return head + '<div class="sp-2">' + ts.map(function (x) {
      return '<div><div class="who">' + x.vt + '</div>' + (x.t ? trendBars(x.t, ko, x.vt) : none(NODATA, x.vt + ' 비교 자료 없음')) + '</div>';
    }).join('') + '</div>' +
      '<div class="jc-how">막대 = 해마다 ' + ko + ' 석 달 소비, 아래 % = 바로 앞 해보다. <b>막대 높이는 내국인·외국인을 따로 맞췄으니 둘의 크기는 숫자로 비교하세요.</b>' + (ko === '겨울' ? ' 겨울은 12월이 속한 해로 부릅니다(' + y1 + ' 겨울 = ' + y1 + '.12~' + (y1 + 1) + '.02).' : '') + ' 물가 = 제주 외식 메뉴 8개 평균 가격(근사치).' +
      (sp.warn ? ' <b>' + sp.warn + '</b>.' : '') + (jumpIn ? ' <b>점선 막대는 외국인 소비 집계 기준이 바뀐 뒤라 부풀려져 있을 수 있습니다.</b>' : '') + '</div>';
  }

  /* ── 아래로 스크롤: 나라별 · 연령대 지도 · 한눈에 · 주의 (AI 인사이트는 상단 검색창 드롭다운) ── */
  /* ── 관광지·맛집을 얼마나 찾나: 관광자원수요 지수를 전국평균과 비교 ('한눈에' 한 줄, 2026-12-23) ── */
  function searchLine(ko, n, sp) {
    var i = n && n.items.filter(function (x) { return x.name === '관광자원수요'; })[0];
    if (!i || i.diff[ko] == null) return null;
    var d = i.diff[ko], sg = function (v) { return (v > 0 ? '+' : v < 0 ? '−' : '') + P.f1(Math.abs(v)); };
    var at = function (y) { return i.trend.filter(function (t) { return t.season === ko && t.season_year === y && t.is_complete; })[0]; };
    var a = sp.base && at(sp.base.season_year), b = at(sp.now.season_year);
    return '관광지·맛집을 찾는 정도(내비 검색·SNS·업종 소비를 합친 지수)는 ' + (Math.abs(d) < 0.5 ? '<b>전국평균과 비슷</b>' : '전국평균보다 <b>' + P.f1(Math.abs(d)) + ' ' + (d > 0 ? '높음' : '낮음') + '</b>') +
      ' (제주 ' + P.f1(i.jeju[ko]) + ' · 전국 ' + P.f1(i.national[ko]) + ')' + (a && b ? ', 전국과의 차이 ' + a.season_year + ' ' + sg(a.diff) + ' → ' + b.season_year + ' <b>' + sg(b.diff) + '</b>' : '');
  }

  /* ── 제주 소비가 관광객에게 얼마나 기대나: 외지인 소비 비중 지수 ('한눈에' 한 줄, 2026-12-23) ── */
  function touristLine(ko, f) {
    var i = flowOf(f, '외지인 소비 비중'); if (!i || i.avg[ko] == null) return null;
    var ss = JejuCharts.SEASONS.filter(function (s) { return i.avg[s] != null; }).sort(function (a, b) { return i.avg[b] - i.avg[a]; }), k = ss.indexOf(ko), w = i.flow[ko];
    return '제주 전체 소비에서 관광객(외지인) 소비가 차지하는 정도는 ' + (ss.length > 1 ? ko + '이 ' + (k === 0 ? '<b>가장 높아요</b>' : k === ss.length - 1 ? '<b>가장 낮아요</b>' : '<b>' + (k + 1) + '번째로 높아요</b>') +
      ' (지수 ' + ss.map(function (s) { return s + ' ' + P.f1(i.avg[s]); }).join(' · ') + ')' : ko + ' 지수 ' + P.f1(i.avg[ko])) + (w ? '. ' + w.base_year + ' → ' + w.target_year + ' ' + ko + '에는 ' + flowSay(w) : '');
  }

  function AIQ(ko) { return [ko + ' 관광 소비가 물가를 빼도 늘었나?', ko + '에 소비를 더 늘릴 업종은?', '1인당 씀씀이를 늘리려면?']; }
  function more(ko, d, x) {
    var C = JejuCharts, lp = x.lp, sp = x.sp, y0 = sp.base ? sp.base.season_year : lp.season_year, y1 = lp.season_year;
    var indTop = function (vt) { var t = industries(d, vt, ko).sort(function (a, b) { return b.share - a.share; })[0]; return t ? '<b>' + t.name + '</b>(' + P.f1(t.share) + '%)' : ''; };
    var dec1 = function (i) {
      return i.visitor_type + ' 소비 <b>' + pct(i.spending_change_pct) + '</b> = 입도객 ' + pct(i.visitors_change_pct) + ' × 1인당 ' + pct(i.per_capita_change_pct) +
        (i.real_spending_change_pct != null ? ', 물가를 빼면 <b>' + pct(i.real_spending_change_pct) + '</b>' : '');
    };

    var CR = countryRows(d.country, ko), cm = d.country.now && d.country.now.months_per_season[ko], AG = ageRows(d.age, ko);
    var tiles = [
      // 국기 카드 (2026-12-23 원그래프 대신) · 누르면 나라 창(CTY)에 업종별 비율
      { col: 6, row: '3', html: function () {
        var head = P.head('어느 나라 관광객이 어디에 쓰나? — ' + ko, '외국인 카드 소비 · ' + PT() + (cm ? ' (자료 ' + cm + '개월)' : ''));
        if (!CR || !CR.rows.length) { CTY.close(); return head + none(NODATA, '외국인 카드 소비는 2020년부터 · /api/spending/season/country'); }
        CTY.use({ ko: ko, cr: CR });
        var mx = Math.max.apply(null, CR.rows.map(function (r) { return r.share; })) || 1;
        return head + C.how('외국인 카드 소비 중 나라별 비중(카드 발급 국가 기준). <b>국기를 누르면 어느 업종에 쓰는지 창이 열립니다.</b>') +
          '<div class="cy-g">' + CR.rows.map(function (r) {
            var n = C.esc(r.country);
            return '<button type="button" class="cy-c" data-ctn="' + n + '" aria-haspopup="dialog" data-tip="' + C.esc(r.country + '\n(누르면 업종별 비율)') + '"><svg viewBox="0 0 48 32" aria-hidden="true">' + C.flag(r.country, 1, 1, 46, 30) + '</svg>' +
              '<span>' + n + '</span><b>' + P.f1(r.share) + '%</b><i><u style="width:' + (r.share / mx * 100) + '%"></u></i></button>';
          }).join('') + '</div>' +
          C.table(['나라', '비중', '1건 평균'].concat(CR.inds), CR.rows.map(function (r) { return [r.country, P.f1(r.share) + '%', r.perUse ? man(r.perUse) + '만' : '--'].concat(r.parts.map(function (v) { return P.f1(v) + '%'; })); }));
      } }
    ];
    tiles.push({ col: 12, row: '4', cls: 'more', html: function () { return whoTile(ko, d.age, d.ageCity); } });
    tiles.push(
      { col: 12, row: '5', cls: 'more', html: function () {
        var li = [
          lp.season_year + ' ' + ko + ' 하루 평균 관광 소비 <b>' + eok(lp.daily_avg_krw) + '억 원</b>' + (sp.base ? ', ' + sp.txt(sp.base.daily_avg_krw, lp.daily_avg_krw) : ''),
          x.dD && y0 + '→' + y1 + ' ' + dec1(x.dD),
          x.dF && dec1(x.dF) + (x.jump ? ' (집계 기준 변화 뒤)' : ''),
          '가장 많이 쓰는 업종: 내국인 ' + indTop('dom') + ', 외국인 ' + indTop('fo'),
          AG && '관광 소비에서 가장 큰 연령대 <b>' + AG.top.age_group + '</b>(' + P.f1(AG.top.share_pct[ko]) + '%)' + (AG.up ? ', 네 계절 평균보다 가장 많이 느는 연령대 <b>' + AG.up.age_group + '</b>(+' + P.f1(AG.up.diff_pp[ko]) + '%p)' : ''),
          CR && CR.rows.length && '외국인 카드 소비 1위 <b>' + CR.rows[0].country + '</b>(' + P.f1(CR.rows[0].share) + '%), 결제 1건 평균이 가장 큰 나라 <b>' + CR.rows.filter(function (r) { return r.perUse && r.country !== '그 외 나라'; }).sort(function (a, b) { return b.perUse - a.perUse; })[0].country + '</b>',
          searchLine(ko, d.national, sp),
          touristLine(ko, d.flow)
        ].filter(Boolean);
        return P.head('한눈에 — ' + ko, '위 그래프 숫자 요약 · 전국 비교 · 소비 금액은 항공운송 제외') + '<ul class="jc-sum">' + li.map(function (t) { return '<li>' + t + '</li>'; }).join('') + '</ul>';
      } },
      { col: 12, row: '6', cls: 'more', html: function () {
        return '<div class="jc-note"><b>해석할 때 주의</b> · 금액은 카드 결제 기준 명목값입니다(현금·일부 해외카드 제외). · 소비 총액·1인당 소비·늘고 줄어든 정도는 <b>항공운송(항공권 결제)을 뺀 값</b>입니다. 원본에서 내국인 항공운송이 한 달 2021년 3억~13억 원, 2024년 170억~411억 원, 2025년 2~11월 64억~137억 원으로 해마다 크게 달라, 넣으면 추세가 흐려지기 때문입니다. \'어디에 쓰나\'의 업종 비중에는 들어 있습니다. · 비교는 고른 기간(' + PT() + ') 안에서 석 달이 다 찬 처음 계절 → 마지막 계절입니다(그 계절이 하나뿐이면 비교하지 않고, 기간 밖 자료는 쓰지 않음). 두 해 이상 떨어지면 연평균 증감률을 함께 적고, 비교 기준이 코로나 기간(2020~2023)이면 숫자 카드에 표시합니다. · \'물가를 빼면\'은 제주 외식 메뉴 8개 평균 가격으로 나눈 근사치이며 숙박·교통 물가는 반영하지 못합니다. · 업종 비중은 고른 기간의 해당 계절 합계 기준입니다. · 데이터랩 외국인 소비는 2026년 3월부터 약 1.6~1.9배로 계단식으로 올랐는데(같은 기간 외국인 입도객 약 1.2배) 집계 기준 변화일 수 있어, 그 뒤 외국인 수치는 그대로 비교하지 마세요. (제주관광공사 외국인 카드 소비에는 이런 급등이 없습니다: 2026.2→3월 +10%.) · \'그 외 나라\'는 원천 자료에서 나라 구분 없이 \'기타\'로 묶여 온 몫(어느 나라인지 알 수 없음)과, 이름은 있지만 비중이 작은 나라(인도네시아·베트남 등)를 합친 것입니다. · 국가별 외국인 소비는 국적이 아니라 카드 발급 국가 기준이고 알리페이 등 간편결제가 빠져 있어(중국은 적게 잡힘), 입도객으로 나눈 1인당 소비 대신 결제 1건 평균 금액을 씁니다. · 연령별 소비 비중은 데이터랩 읍면동 구성비(%)를 그 달 내국인 관광객 카드 매출로 가중해 합친 값으로, 내국인 카드 결제 기준(외국인은 연령 정보 없음)이며 현지인(도민) 관광소비가 약 5% 섞여 있습니다. · 업종마다 연령대 몫은 데이터랩 월별 비율의 평균이고 내국인·외국인 구분이 없습니다. · 외국인 카드 소비는 2020년부터, 그래프의 어두운 띠는 코로나 기간(2020~2023)입니다.<br>출처: 한국관광 데이터랩 업종별 관광 소비·읍면동 성·연령 구성비·업종별 연령 구성비, 제주관광공사 외국인 카드 소비(모두 2020.01 – 2026.10만 사용)·외식 가격·입도객</div>';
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
    var off = function (what, api) { return '<div class="empty"><b>' + (why || what) + '</b></div>'; };
    return [
      P.kpi('wallet', s.ko + ' 관광 소비 · 기간 평균', '--', '억 원', '카드 결제 기준', true),
      P.kpi('chart', s.ko + ' 내국인 소비, 물가 빼면', '--', '', '고른 기간 처음 → 끝', true),
      P.kpi('users', s.ko + ' 1인당 관광 소비', '--', '만 원', '관광 소비 ÷ 입도객', true),
      P.kpi('up', s.ko + ' 가장 많이 쓰는 업종', '--', '', '업종별 소비 비중', true),
      { col: 12, row: '2', html: function () { return P.head(s.ko + ' 달마다 관광 소비', '') + off('서버를 켜면 계절 달마다 관광 소비 그래프가 나옵니다', '/api/spending/tour/industry/monthly'); } },
      { col: 6, row: '3', html: function () { return P.head('어디에 쓰나? — ' + s.ko, '') + off('서버를 켜면 업종 비중 그래프가 나옵니다', '/api/spending/season'); } },
      { col: 6, row: '3', html: function () { return P.head('어느 나라 관광객이 어디에 쓰나? — ' + s.ko, '') + off('서버를 켜면 나라별 국기 카드가 나옵니다', '/api/spending/season/country'); } }
    ];
  }

  // AI 인사이트 = 상단 검색창 드롭다운 한 곳에서만 (2026-12-21 아래쪽 타일에서 옮김 · search.js 드롭다운 모드)
  //   검색창을 누르면 예시 질문 · 인사이트 생성 · 답(핵심 | 근거 데이터 | 제안)이 펼쳐짐 · 질문은 고른 기간으로
  if (window.JejuSearch) JejuSearch.use({
    dropdown: function (ko) { return JejuCharts.live('ai', function () { return JejuCharts.aiPanel('what', ko, AIQ(ko)); }); },
    ask: function (q, ko) { JejuCharts.askAI('what', ko, q); }
  });

  JejuSub.page('spend', { load: function (k) { return load(k).then(JejuDom.plain); }, tiles: tiles, long: true });
})();
