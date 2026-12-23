/* ─────────────────────────────────────────────────────────────
   누게 오맨 (who.html) — 누가 제주에 오나 (담당: 김경철)
   · 화면: 숫자 카드 4 → 어디서 제주로 오나(지도) → 계절 달 방문 막대(계절 버튼에 따라 바뀜, 뭐에 쓰젠과 같은 모양) + 누가 오나 원그래프 → 한눈에 (유리 박스 안 스크롤) · AI 인사이트는 상단 검색창 드롭다운
   · 데이터: 팀 백엔드 (backend/app/routers/season.py, 명세 docs/04_API_명세.md '계절' 절)
       /api/visitors/season/trend     계절연도 × 계절 하루 평균 입도객 (내국인·외국인)
       /api/visitors/season/segments  집단별 계절 비중 (방문 목적·여행 형태·연령 / 외국인 국적 country / 내국인 출발 권역 origin)
       /api/visitors/season/national  전국과 비교한 제주 (관광수요 지수: 이동거리·다양성. 자원수요는 뭐에 쓰젠 '한눈에'에서 씀)
       /api/spending/season/country   지도에서 나라를 누르면 여는 창: 외국인 카드 소비 비중·업종·결제 1건 평균 (누를 때만 부름)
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
      ].concat(countryCalls, [JejuAPI.get('/api/visitors/season/national', { start: R.start, end: R.end }).catch(function () { return null; }), countryAll])).then(function (r) {
        var country = {};
        kos.forEach(function (x, k) { country[x.ko] = { year: x.sp.now.season_year, y0: x.sp.base.season_year, base: r[5 + k * 2], now: r[6 + k * 2] }; });
        return { trend: trend, seg: { purpose: r[0], travel_type: r[1], age: r[2] }, origin: r[3], monthly: r[4], country: country, national: r[r.length - 2], countryAll: r[r.length - 1] };
      });
    });
  }

  // 고른 기간에 자료가 없을 때 쓰는 문구 (두 탭 공통) · none(글, 이유) = 빈 칸
  var NODATA = '해당 기간의 데이터는 없습니다';
  var none = function (t, why) { why = String(why || '').replace(/(\s*·\s*)?\/api\/\S*/g, ''); return '<div class="empty"><b>' + t + '</b>' + (why ? '<code>' + why + '</code>' : '') + '</div>'; };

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
        if (!window.JEJU_MAP) return P.head('어디서 제주로 오나? — ' + ko, '') + P.empty('지도를 불러오지 못했습니다');
        var dom = org.map(function (o) {
          var at = REGION_AT[o.name] || {};
          return { name: o.name, lon: at.lon, lat: at.lat, bend: at.bend, dx: at.dx, dy: at.dy, anchor: at.anchor, share: o.share[ko],
            tip: o.name + ' → 제주 · ' + ko + '\n내국인 관광객 중 ' + P.f1(o.share[ko]) + '% (' + PT() + ')\n4계절 평균 ' + P.f1(o.mean) + '% · 이 계절은 평소의 ' + Math.round(o.rel(ko)) + '%' };
        }).filter(function (r) { return r.lon != null; });
        var fr = crow.map(function (c) {
          var dd = c.b - c.a;
          return { name: c.name, key: c.name, share: c.p, sub: pair ? pp(dd) : '', up: dd >= 0,
            tip: c.name + ' → 제주 · ' + ko + '\n외국인 입도객 중 ' + P.f1(c.p) + '% (' + PT() + ' ' + ko + ' 평균)' +
              (pair ? '\n' + by + ' ' + ko + ' ' + P.f1(c.a) + '% → ' + cy + ' ' + ko + ' ' + P.f1(c.b) + '% (' + pp(dd) + ')' : '') + restTip(c) + '\n\n(누르면 쓰는 돈 비중)' };
        });
        return P.head('어디서 제주로 오나? — ' + ko, '화살표 굵기 = 비중 · 나라를 누르면 쓰는 돈 비중이 나옵니다') +
          C.legend([['sw', '내국인 출발 권역 · 내국인 관광객 중 비중 (' + (org.length ? PT() : NODATA) + ')', '#fff'], ['sw', '외국인 국적 · 외국인 입도객 중 비중 (' + (crow.length ? PT() : NODATA) + ')', 'var(--accent)']]) +
          C.flowMap(window.JEJU_MAP, dom, fr) +
          '<div class="jc-how">' + (pair ? '국기 옆 작은 숫자 = 고른 기간의 처음 → 끝(' + by + ' → ' + cy + ' ' + ko + ') 비중 변화' : '기간 안에 ' + ko + '이 하나뿐이라 처음 → 끝 변화는 표시하지 않음') + (sp.warn ? ' · <b>' + sp.warn + '</b>' : '') + '. 내국인 출발 권역은 통신 기반 방문 건수라 사람 수가 아니라 비중으로만 봅니다. 화살표에 마우스를 올리면 자세한 수치.</div>' +
          C.table(['구분', '출발', ko + ' 비중 (기간 평균)', '비교'],
            org.map(function (o) { return ['내국인', o.name, P.f1(o.share[ko]) + '%', '계절 평균 ' + P.f1(o.mean) + '%']; })
              .concat(crow.map(function (c) { return ['외국인', c.name + (c.small ? ' (' + restList(c) + ')' : ''), P.f1(c.p) + '%', pair ? by + ' ' + P.f1(c.a) + '% → ' + cy + ' ' + P.f1(c.b) + '% (' + pp(c.b - c.a) + ')' : '--']; })));
      } };
  }

  /* ── 나라 창: 지도에서 나라를 누르면 '오는 사람 비중'과 '쓰는 돈 비중'을 나란히 (2026-12-23 김경철) ──
     모양은 어디 감나의 지역 창과 같게 · 나라 목록이 지도 오른쪽이라 창은 왼쪽에서 열림(연 채로 다른 나라를 누를 수 있게)
     소비 = 카드 발급 국가 기준이고 간편결제가 빠져 있어 1인당 소비로 바꾸지 않음 */
  var CTY = (function () {
    var box = null, open = null, ctx = null;   // open = 열린 나라 · ctx = 지금 화면의 { ko, rows(지도에 그린 나라) }
    function make() {
      var css = document.createElement('style');
      css.textContent = '.who-dw{position:absolute;z-index:30;left:calc(38*var(--u));top:calc(262*var(--u));bottom:calc(46*var(--u));width:calc(390*var(--u));padding:calc(20*var(--u));overflow:auto;border-radius:calc(24*var(--u));' +
        'transform:translateX(calc(-440*var(--u)));opacity:0;visibility:hidden;transition:transform .45s var(--e-out),opacity .3s,visibility 0s .45s;display:flex;flex-direction:column;gap:calc(14*var(--u))}' +
        '.who-dw.card{background:linear-gradient(180deg,rgba(14,38,56,.94),rgba(10,28,42,.96));animation:none}.who-dw.card::before,.who-dw.card::after{display:none}' +
        '.who-dw.card.open{transform:none;opacity:1;visibility:visible;transition:transform .45s var(--e-out),opacity .3s}' +
        '.who-dw .x{position:absolute;top:calc(10*var(--u));right:calc(14*var(--u));border:0;background:none;color:#fff;font-size:calc(22*var(--u));cursor:pointer}' +
        '.who-dw h2{margin:0;font-size:calc(22*var(--u));font-weight:600;display:flex;align-items:center;gap:calc(10*var(--u))}.who-dw h2 svg{width:calc(36*var(--u));height:calc(24*var(--u))}' +
        '.who-dw h3{margin:0 0 calc(10*var(--u));font-size:calc(15*var(--u));font-weight:600}.who-dw .key{font-size:calc(14*var(--u));line-height:1.55}.who-dw .empty{min-height:0}' +
        '.who-dw .jc-ib .r{grid-template-columns:calc(92*var(--u)) 1fr calc(58*var(--u))}' +
        '[data-cty]{cursor:pointer;outline:none}rect[data-cty]{rx:8px}rect[data-cty]:hover,rect[data-cty]:focus-visible{fill:rgba(255,255,255,.08)!important}rect[data-cty].on{fill:rgba(255,255,255,.18)!important}' +
        '@media (max-width:860px){.who-dw{position:fixed;left:calc(12*var(--u));right:calc(12*var(--u));top:auto;bottom:calc(90*var(--u));width:auto;max-height:70vh;transform:translateY(110%)}}' +
        '@media (prefers-reduced-motion:reduce){.who-dw,.who-dw.card.open{transition:none}}';
      document.head.appendChild(css);
      box = document.createElement('aside'); box.className = 'card who-dw'; box.setAttribute('aria-label', '나라별 방문·소비');
      document.querySelector('.ui').appendChild(box);
    }
    function mark() { document.querySelectorAll('rect[data-cty]').forEach(function (r) { r.classList.toggle('on', r.dataset.cty === open); }); }
    function close() { if (!open) return; open = null; box.classList.remove('open'); mark(); }
    // 소비: 지도에 이름이 나온 나라는 그대로, '그 외 나라'는 지도에 없는 나라를 모두 합침 (방문 비중과 같은 묶음)
    function spend(d, name, ko) {
      var named = ctx.rows.map(function (r) { return r.name; }).filter(function (n) { return n !== '그 외 나라'; });
      var xs = d.items.filter(function (i) { return name === '그 외 나라' ? named.indexOf(i.country) < 0 : i.country === name; }).filter(function (i) { return i.spending_krw[ko]; });
      if (!xs.length) return null;
      var v = 0, n = 0, share = 0, ind = {};
      xs.forEach(function (i) {
        var w = i.spending_krw[ko]; v += w; share += i.share_pct[ko] || 0; if (i.per_use_krw[ko]) n += w / i.per_use_krw[ko];
        d.industries.forEach(function (k) { ind[k] = (ind[k] || 0) + w * (i.industry_share_pct[k][ko] || 0) / 100; });
      });
      return { share: share, perUse: n ? v / n : null, ind: d.industries.map(function (k) { return { n: k, v: ind[k] / v * 100 }; }).filter(function (x) { return x.v >= 0.05; }).sort(function (a, b) { return b.v - a.v; }) };
    }
    function bars(rows) {
      var mx = Math.max.apply(null, rows.map(function (r) { return r.v; })) || 1;
      return '<div class="jc-ib">' + rows.map(function (r, j) {
        return '<div class="r"><span class="n">' + JejuCharts.esc(r.n) + '</span><div class="tr"><i style="width:' + (r.v / mx * 100) + '%;background:' + (r.c || 'rgba(255,255,255,.55)') + ';animation-delay:' + (j * 60) + 'ms"></i></div><div class="v">' + P.f1(r.v) + '%</div></div>';
      }).join('') + '</div>';
    }
    function draw(body) {
      JejuDom.set(box, '<button type="button" class="x" data-ctyx aria-label="닫기">×</button><h2><svg viewBox="0 0 36 24">' + JejuCharts.flag(open, 1, 1, 34, 22) + '</svg>' + JejuCharts.esc(open) + '</h2>' +
        '<div class="jc-how">' + ctx.ko + ' · ' + PT() + '</div>' + body);
    }
    function render() {
      var name = open, ko = ctx.ko, R = JejuCharts.span.range(), row = ctx.rows.filter(function (r) { return r.name === name; })[0];
      if (!row) return close();   // 계절을 바꿔 지도에서 빠진 나라
      var still = function () { return open === name && ctx.ko === ko; };
      draw('<div class="jc-how">불러오는 중…</div>');
      JejuAPI.get('/api/spending/season/country', { start: R.start, end: R.end }).then(function (d) {
        if (!still()) return;
        var s = spend(d, name, ko);
        if (!s) return draw('<div><h3>오는 사람</h3>' + bars([{ n: '방문 비중', v: row.p, c: '#fff' }]) + '</div>' + none('이 나라의 카드 소비 자료가 없습니다'));
        var tiny = s.share < 0.1;   // 결제가 몇 건뿐이면 1건 평균·업종 비중이 뜻이 없어 숨김 (예: 코로나 때 태국)
        var gap = Math.round((s.share - row.p) * 10) / 10;
        draw('<div><h3>오는 사람과 쓰는 돈</h3>' + bars([{ n: '오는 사람', v: row.p, c: '#fff' }, { n: '쓰는 돈', v: s.share, c: 'var(--accent)' }]) + '</div>' +
          '<div class="key">' + (Math.abs(gap) < 0.5 ? '오는 사람과 쓰는 돈의 비중이 <b>비슷해요</b>' : '쓰는 돈 비중이 오는 사람 비중보다 <b>' + P.f1(Math.abs(gap)) + '%p ' + (gap > 0 ? '높아요' : '낮아요') + '</b>') +
          (s.perUse && !tiny ? '<br>카드 결제 1건 평균 <b>' + P.f1(s.perUse / 1e4) + '만 원</b>' : '') + '</div>' +
          (tiny ? '<div class="jc-how">카드 소비가 거의 없어(0.1% 미만) 어디에 쓰는지는 표시하지 않습니다.</div>' : '<div><h3>어디에 쓰나</h3>' + bars(s.ind) + '</div>') +
          '<div class="jc-how">오는 사람 = 외국인 입도객 중 국적 비중 · 쓰는 돈 = 외국인 카드 소비 중 카드 발급 국가 비중. 알리페이·위챗페이 같은 간편결제가 빠져 있어' + (name === '중국' ? ' <b>중국은 실제보다 작게 나옵니다.</b>' : ' 중국 몫은 실제보다 작고 다른 나라 몫은 크게 나올 수 있습니다.') +
          (R.start <= '2023-12' ? ' 코로나 기간(2020~2023)이 들어 있어 비중이 튈 수 있습니다.' : '') + '</div>');
      }, function () { if (still()) draw(none(NODATA)); });
    }
    function pick(name) {
      if (!ctx) return;
      if (open === name) return close();
      if (!box) make();
      open = name; mark(); render();
      requestAnimationFrame(function () { if (open) box.classList.add('open'); });
    }
    document.addEventListener('click', function (e) {
      var c = e.target.closest('[data-cty]');
      if (c) pick(c.dataset.cty);
      else if (open && (e.target.closest('[data-ctyx]') || (!e.target.closest('.who-dw') && e.target.closest('.panel')))) close();
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') return close();
      var c = (e.key === 'Enter' || e.key === ' ') && e.target.closest && e.target.closest('[data-cty]');
      if (c) { e.preventDefault(); pick(c.dataset.cty); }
    });
    return {
      close: close,
      // 계절을 바꿔 화면을 다시 그릴 때: 열려 있으면 같은 나라를 새 계절로
      use: function (ko, rows) { ctx = { ko: ko, rows: rows }; if (open) { render(); setTimeout(mark, 0); } }
    };
  })();

  /* ── API 데이터로 그리기 ── */
  function tiles(s, d) {
    if (!d) { CTY.close(); return fallback(s); }
    var ko = s.ko, C = JejuCharts, st = C.state;
    var sp = C.span(d.trend, ko);   // 비교 짝: 기간 처음 → 끝 (하나뿐이면 비교 없음)
    if (!sp) CTY.close(); else CTY.use(ko, foreignRows(d, ko));   // 나라 창이 쓸 이 계절의 나라 목록
    if (!sp) return noData(s, '고른 기간(' + PT() + ')에 석 달이 다 찬 ' + ko + '이 없습니다');   // 예: 2025.12~2026.11 의 가을은 자료가 10월까지라 미완료
    var lp = sp.now, b0 = sp.base;   // b0 = 비교 기준 계절
    var cs = countries(d, ko).filter(function (c) { return c.name !== '그 외 나라'; });
    var grow = d.country[ko] ? cs.slice().sort(function (x, y) { return (y.b - y.a) - (x.b - x.a); })[0] : null;
    var warn = sp.short ? ' · ' + sp.short : '';   // 숫자 카드는 짧게 (긴 설명은 지도 설명에)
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
            }), { center: [top ? Math.round(top.share_pct[ko]) + '%' : '', top ? top.name : ''], sel: top ? top.name : null, w: 500, h: 250 });   // 가장 큰 조각만 두껍고 밝게 (뭐에 쓰젠 나라 원그래프와 같은 모양, 12-23)
        });
      } }
    ];
    return first.concat(more(ko, d, { lp: lp, b0: b0, sp: sp, grow: grow, org: org, months: months }));
  }

  /* ── 전국과 비교한 제주 (2026-12-23 김경철, /api/visitors/season/national) ──
     줄마다 지수 하나: 흰 동그라미 = 전국평균, 강조색 = 제주 · 오른쪽 = 차이와 고른 기간의 처음 → 끝 변화 */
  var NAT = {
    '관광 이동거리': ['얼마나 멀리서 오나', '높을수록 먼 곳에서 많이 옴'],
    '관광 다양성': ['얼마나 다양한 사람이 오나', '연령대·외국인 국적 등을 합친 지수']
  };
  (function () {
    var css = document.createElement('style');
    css.textContent = '.who-nat{display:flex;flex-direction:column;gap:calc(20*var(--u));margin:calc(14*var(--u)) 0 calc(16*var(--u))}' +
      '.who-nat .r{display:grid;grid-template-columns:calc(270*var(--u)) 1fr calc(130*var(--u)) calc(300*var(--u));gap:calc(24*var(--u));align-items:center}' +
      '.who-nat .q{font-size:calc(15*var(--u));font-weight:600}.who-nat small{display:block;margin-top:calc(3*var(--u));font-size:calc(12*var(--u));font-weight:400;color:rgba(255,255,255,.72)}' +
      '.who-nat .t{position:relative;height:calc(50*var(--u))}.who-nat .t:before{content:"";position:absolute;left:0;right:0;top:50%;height:1px;background:rgba(255,255,255,.28)}' +
      '.who-nat .t i{position:absolute;top:50%;height:calc(4*var(--u));margin-top:calc(-2*var(--u));background:rgba(255,255,255,.5)}' +
      '.who-nat .t b{position:absolute;top:50%;width:calc(14*var(--u));height:calc(14*var(--u));margin:calc(-7*var(--u)) 0 0 calc(-7*var(--u));border-radius:50%;background:#fff}.who-nat .t b.j{background:var(--accent);box-shadow:0 0 0 calc(3*var(--u)) rgba(255,255,255,.25)}' +
      '.who-nat .t span{position:absolute;transform:translateX(-50%);white-space:nowrap;font-size:calc(12*var(--u));color:rgba(255,255,255,.8)}.who-nat .t span.j{top:0;color:#fff;font-weight:700}.who-nat .t span.n{bottom:0}' +
      '.who-nat .d{font-size:calc(22*var(--u));font-weight:600}.who-nat .c{font-size:calc(13*var(--u));line-height:1.5}' +
      '@media (max-width:860px){.who-nat .r{grid-template-columns:1fr calc(110*var(--u));gap:calc(6*var(--u)) calc(12*var(--u))}.who-nat .t{grid-column:1 / -1;grid-row:2;margin:0 calc(24*var(--u))}.who-nat .c{grid-column:1 / -1}}';
    document.head.appendChild(css);
  })();
  function nationalTile(ko, n, sp) {
    var C = JejuCharts, sg = function (v) { return (v > 0 ? '+' : v < 0 ? '−' : '') + P.f1(Math.abs(v)); };
    var xs = n ? n.items.filter(function (i) { return NAT[i.name] && i.diff[ko] != null; }) : [];
    var head = P.head('전국과 비교한 제주 — ' + ko, '관광수요 지수 · ' + PT() + ' ' + ko + (xs.length ? '(자료 ' + n.months_per_season[ko] + '개월)' : '') + ' 평균');
    if (!xs.length) return head + none(NODATA);
    var all = xs.reduce(function (a, i) { return a.concat([i.jeju[ko], i.national[ko]]); }, []);
    var lo = Math.min.apply(null, all) - 3, hi = Math.max.apply(null, all) + 3, X = function (v) { return (v - lo) / (hi - lo) * 100; };
    var at = function (i, y) { return i.trend.filter(function (t) { return t.season === ko && t.season_year === y && t.is_complete; })[0]; };
    var rows = xs.map(function (i) {
      var j = i.jeju[ko], v = i.national[ko], d = i.diff[ko], a = sp.base && at(i, sp.base.season_year), b = at(i, sp.now.season_year), t = NAT[i.name];
      // 처음 → 끝: 전국과의 차이가 벌어졌나 (부호가 바뀌면 그대로 숫자만)
      var w = a && b ? Math.abs(b.diff) - Math.abs(a.diff) : 0;
      var ch = a && b ? a.season_year + ' ' + sg(a.diff) + ' → ' + b.season_year + ' <b>' + sg(b.diff) + '</b><br>' +
        (a.diff * b.diff < 0 ? '전국보다 ' + (b.diff > 0 ? '높아졌어요' : '낮아졌어요') : Math.abs(w) < 0.5 ? '전국과의 차이가 비슷해요' : '전국과의 차이가 ' + (w > 0 ? '벌어졌어요' : '줄었어요')) : '';
      return { i: i, ch: ch, html: '<div class="r" data-tip="' + C.esc(i.name + ' 지수 · ' + ko + '\n제주 ' + P.f1(j) + ' · 전국평균 ' + P.f1(v) + '\n차이 ' + sg(d)) + '"><div class="q">' + t[0] + '<small>' + i.name + ' · ' + t[1] + '</small></div>' +
        '<div class="t"><i style="left:' + X(Math.min(j, v)) + '%;width:' + Math.abs(X(j) - X(v)) + '%"></i><b style="left:' + X(v) + '%"></b><b class="j" style="left:' + X(j) + '%"></b>' +
        '<span class="j" style="left:' + X(j) + '%">제주 ' + P.f1(j) + '</span><span class="n" style="left:' + X(v) + '%">전국 ' + P.f1(v) + '</span></div>' +
        '<div class="d" style="color:' + (Math.abs(d) < 0.5 ? '#fff' : d > 0 ? C.UP : C.DOWN) + '">' + sg(d) + '<small>' + (Math.abs(d) < 0.5 ? '전국과 비슷' : d > 0 ? '전국보다 높음' : '전국보다 낮음') + '</small></div><div class="c">' + ch + '</div></div>' };
    });
    return head + C.legend([['sw', '제주', 'var(--accent)'], ['sw', '전국평균', '#fff']]) + '<div class="who-nat">' + rows.map(function (r) { return r.html; }).join('') + '</div>' +
      '<div class="jc-how">데이터랩이 여러 자료를 합쳐 만든 <b>지수</b>입니다. 사람 수·금액·km가 아니며, 지수끼리 크기를 비교하지 않고 전국평균과의 차이만 봅니다.' +
      (sp.base ? ' 오른쪽 = 고른 기간의 처음 → 끝(' + sp.base.season_year + ' → ' + sp.now.season_year + ' ' + ko + ') 차이 변화' + (sp.warn ? ' · <b>' + sp.warn + '</b>' : '') + '.' : ' 기간 안에 ' + ko + '이 하나뿐이라 처음 → 끝 변화는 표시하지 않습니다.') + '</div>' +
      C.table(['지수', '계절', '제주', '전국평균', '차이'], xs.reduce(function (a, i) {
        return a.concat(i.trend.filter(function (t) { return t.season === ko; }).map(function (t) { return [i.name, t.season_year + ' ' + ko + (t.is_complete ? '' : ' (' + t.months + '개월)'), P.f1(t.jeju), P.f1(t.national), sg(t.diff)]; }));
      }, []));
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
      { col: 12, row: '4', cls: 'more', html: function () { return nationalTile(ko, d.national, x.sp); } },
      { col: 12, row: '5', cls: 'more', html: function () {
        var li = [
          mN && mA ? (+mN.year_month.slice(0, 4)) + '년 ' + (+mN.year_month.slice(5)) + '월 내국인 <b>' + man(mN.domestic_visitors) + '</b>명(' + mA.year_month.slice(0, 4) + '년 같은 달 ' + man(mA.domestic_visitors) + '), 외국인 <b>' + man(mN.foreign_visitors) + '</b>명(' + mA.year_month.slice(0, 4) + '년 ' + man(mA.foreign_visitors) + ')' : '',
          x.b0 && x.grow && '외국인 비율 ' + x.sp.by + ' ' + P.f1(x.b0.foreign_ratio_pct) + '% → ' + x.lp.season_year + ' <b>' + P.f1(x.lp.foreign_ratio_pct) + '%</b>. 가장 늘어난 국적은 <b>' + x.grow.name + '</b> (' + pp(x.grow.b - x.grow.a) + ')',
          org.length && '내국인 관광객의 <b>' + P.f1(org[0].share[ko]) + '%</b>가 ' + org[0].name + '. ' + ko + '에 평소보다 많이 오는 권역은 <b>' + relTop.name + '</b>',
          segTop.length && ko + '에 가장 많은 집단 — ' + segTop.join(', ')
        ].filter(Boolean);
        return P.head('한눈에 — ' + ko, '위 그래프 숫자 요약') + '<ul class="jc-sum">' + li.map(function (t) { return '<li>' + t + '</li>'; }).join('') + '</ul>';
      } },
      { col: 12, row: '6', cls: 'more', html: function () {
        return '<div class="jc-note"><b>해석할 때 주의</b> · 입도객 수 기준이며 원인을 단정하지 않습니다. · 겨울은 12월 + 다음 해 1·2월, 연도는 12월이 속한 해입니다. · 비교는 고른 기간(' + PT() + ') 안에서 석 달이 다 찬 처음 계절 → 마지막 계절입니다(그 계절이 하나뿐이면 비교하지 않고, 기간 밖 자료는 쓰지 않음). 두 해 이상 떨어지면 연평균 증감률을 함께 적습니다. 옅은 막대는 코로나 기간(2020~2023)이며, 비교 기준이 그 안이면 숫자 카드에 표시합니다. · 출발 권역은 통신 기반 방문 건수(사람 수 아님)입니다. · 자료는 2020.01 – 2026.10만 씁니다. · 출발 권역·원그래프 비중은 고른 기간(' + PT() + ')의 해당 계절 합계 기준입니다.<br>출처: 제주관광공사 입도객(국적·목적·형태·연령·거주지) · 지도: 통계청 2013 행정구역 경계(southkorea-maps, 단순화)</div>';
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
    var off = function (what, api) { return '<div class="empty"><b>' + (why || what) + '</b></div>'; };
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

  JejuSub.page('who', { load: function (k) { return load(k).then(JejuDom.plain); }, tiles: tiles, long: true });
})();
