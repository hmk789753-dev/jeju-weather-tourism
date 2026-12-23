/* ─────────────────────────────────────────────────────────────
   기관 브리핑 (briefing.html) — 제주관광공사 · 도 관광 부서용 '다음 3개월 홍보 · 분산 계획' (담당: 홍미경, 2026-12-23)
   · 기획서 주 사용자의 일 = 비수기 대책 · 홍보 시기와 소재 · 지역 분산 · 기상 악화 대응 → 문구도 이 네 가지로 (12-23 수정, 현장 인력 배치 문구 뺌)
   · 화면: 숫자 카드 4 → ① 홍보 시기(1년 흐름 속 다음 3개월 · 몰릴 곳 · 성수기 분산 안내) + ② 축제 · 행사 적기(추천 달 · 1년 달력)
           → (아래로 스크롤) ④ 외국인 시장 · 홍보 언어 ⑤ 요일별 붐빔 · 평일 상품 ⑥ 야간 관광 상품 ⑦ 30일 붐빌 곳 · 분산 안내
   · 데이터: /api/briefing (backend/app/routers/briefing.py — 예측 · 평소 대비 붐빔 · 평년 날씨 · 행사 적합도 계산)
             /api/season/spots (계절별 검색 상위 관광지 → '사람이 몰릴 곳')
   · 계절 버튼: 아래 1년 달력에서 그 계절의 달을 강조 (브리핑 숫자는 계절과 상관없이 '오늘 기준 다음 3개월')
   · 한산한 달 = 비수기 홍보 집중, 붐비는 달 = 분산 안내 (평소 대비 붐빔 %로 판단)
   · 서버가 꺼져 있으면 data 가 null → 안내 문구만 (예시값 저장본에 /api/briefing 이 들어가면 그 값으로 그려짐)
   ───────────────────────────────────────────────────────────── */
(function () {
  var P = JejuSub.parts, use = P.use, fmt = P.fmt, f1 = P.f1, sgn = P.sgn;
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); };
  var M = function (ym) { return +ym.slice(5) + '월'; };
  var YM = function (ym) { return ym.slice(0, 4) + '.' + ym.slice(5); };
  var RISK_ICON = { wind: 'wave', rain: 'rain', heat: 'sun', cold: 'snow' };
  var KIND = { outdoor: '야외', indoor: '실내 · 야간', busy: '이미 붐빔' };

  // 상단 바: 이 페이지 버튼을 '지금 페이지'로 표시
  var me = document.querySelector('.brief-link');
  if (me) me.setAttribute('aria-current', 'page');

  var cache = null;
  function load() {
    if (cache) return cache;
    cache = JejuAPI.get('/api/briefing').then(function (b) {
      // 다음 3개월에 나오는 계절마다 검색 상위 3곳 (겨울 · 봄 …)
      var seasons = b.months.map(function (m) { return m.season; }).filter(function (s, i, a) { return a.indexOf(s) === i; });
      return Promise.all(seasons.map(function (ko) {
        return JejuAPI.get('/api/season/spots', { season: ko, limit: 3 })
          .then(function (r) { return r.seasons[ko].top; }, function () { return []; });
      })).then(function (tops) {
        b.spots = {};
        seasons.forEach(function (ko, i) { b.spots[ko] = tops[i]; });
        return b;
      });
    });
    cache.catch(function () { cache = null; });   // 실패하면 다음에 다시 시도
    return cache;
  }

  /* ── 숫자 카드 4개 ── */
  function kpis(b) {
    var ms = b.months, sum = ms.reduce(function (a, m) { return a + m.predicted; }, 0);
    var acc = ms.map(function (m) { return m.accuracy_pct; });
    var top = ms.slice().sort(function (a, c) { return c.vs_usual_pct - a.vs_usual_pct; })[0];
    var low = ms.slice().sort(function (a, c) { return a.vs_usual_pct - c.vs_usual_pct; })[0];
    var quiet = low.level === '한산', focus = quiet ? low : top;   // 한산한 달이 있으면 비수기 홍보, 없으면 가장 붐비는 달 분산 안내
    var risky = ms.filter(function (m) { return m.risks.length; });
    var kinds = []; risky.forEach(function (m) { m.risks.forEach(function (r) { if (kinds.indexOf(r.label.split(' (')[0]) < 0) kinds.push(r.label.split(' (')[0]); }); });
    var pick = b.festival_pick;
    return [
      P.kpi('users', '다음 3개월 입도객 (예측)', f1(sum / 10000), '만 명',
        YM(ms[0].year_month) + ' – ' + YM(ms[ms.length - 1].year_month) + ' · 정확도 ' + Math.round(Math.min.apply(null, acc)) + '~' + Math.round(Math.max.apply(null, acc)) + '%'),
      P.kpi(quiet ? 'flag' : 'up', quiet ? '홍보 집중 달 (가장 한산)' : '분산 안내 달 (가장 붐빔)', M(focus.year_month), esc(focus.level),
        '하루 ' + fmt(focus.daily_avg) + '명 · 평소 대비 ' + sgn(focus.vs_usual_pct) + '% → ' + (quiet ? '비수기 홍보' : '분산 안내')),
      P.kpi('info', '날씨 위험', risky.length ? esc(kinds.join(' · ')) : '없음', '',
        risky.length ? risky.map(function (m) { return M(m.year_month); }).join(' · ') + ' 평년 기준 · 결항 · 실내 관광지 안내 준비' : '다음 3개월 평년 날씨 무난'),
      P.kpi('cal', '행사 추천 달', pick ? M(pick.year_month) : '없음', pick ? esc(KIND[pick.kind]) : '',
        pick ? '관광객 ' + sgn(pick.crowd_pct) + '% · 비 ' + f1(pick.rain_days) + '일 · ' + f1(pick.temp_c) + '℃' : '다음 3개월은 이미 붐비는 달')
    ];
  }

  /* ── ① 홍보 시기 — 1년 흐름 속 다음 3개월 (2026-12-23 선 그래프로) ──
     · 얇은 흰 선 = 평소(최근 3년) 1~12월 하루 평균 · 굵은 선 + 띠 = 다음 3개월 예측과 범위(10번 중 8번)
     · 점선 = 1년 하루 평균, 세로 표시 = 성수기 시작 · 분산 안내 준비 마감
     · 선은 SVG(viewBox, 가로세로 늘림 + non-scaling-stroke), 글자 · 점은 % 위치의 HTML (main.js 월별 곡선과 같은 방식) */
  var DAYS = function (ym) { return new Date(+ym.slice(0, 4), +ym.slice(5), 0).getDate(); };
  function opsChart(b) {
    var cal = b.festival_calendar, U = b.usual_daily;
    var usual = cal.map(function (c) { return U * (1 + c.crowd_pct / 100); });
    var fc = b.months.map(function (m) {
      var d = DAYS(m.year_month);
      return { m: +m.year_month.slice(5), v: m.daily_avg, lo: m.low / d, hi: m.high / d, x: m };
    });
    var all = usual.concat(fc.map(function (p) { return p.lo; }), fc.map(function (p) { return p.hi; }));
    var mn = Math.min.apply(null, all), mx = Math.max.apply(null, all), pad = (mx - mn) * 0.12;
    var lo = mn - pad, hi = mx + pad;
    var X = function (m) { return (m - 0.5) / 12 * 100; };                 // %
    var Y = function (v) { return (1 - (v - lo) / (hi - lo)) * 100; };      // % (위 = 많음)
    var pts = function (arr) { return arr.map(function (p) { return (X(p[0]) * 12) + ',' + (Y(p[1]) * 3); }).join(' '); };   // viewBox 1200×300
    var usualPts = pts(usual.map(function (v, k) { return [k + 1, v]; }));
    var fcPts = pts(fc.map(function (p) { return [p.m, p.v]; }));
    var band = pts(fc.map(function (p) { return [p.m, p.hi]; }).concat(fc.slice().reverse().map(function (p) { return [p.m, p.lo]; })));
    // 눈금 3개 (만 명 단위로 깔끔한 값)
    var step = (hi - lo) > 9000 ? 5000 : 2500, ticks = [];
    for (var t = Math.ceil(lo / step) * step; t <= hi; t += step) ticks.push(t);
    var grid = ticks.map(function (t) { return '<span class="g" style="top:' + Y(t) + '%"><i>' + f1(t / 10000) + '만</i></span>'; }).join('');
    var avgLine = '<span class="avg" style="top:' + Y(U) + '%"><i>1년 평균 ' + fmt(U) + '</i></span>';
    var marks = '';
    if (b.peak) {
      var pm = +b.peak.year_month.slice(5), pr = +b.peak.prepare_by.slice(5);
      marks += '<span class="mk pk" style="left:' + X(pm) + '%"><b>' + pm + '월 성수기 시작</b></span>';
      if (pr !== pm) marks += '<span class="mk pr" style="left:' + X(pr) + '%"><b>' + pr + '월까지 분산 안내 준비</b></span>';
    }
    var dots = fc.map(function (p) {
      return '<span class="dt" style="left:' + X(p.m) + '%;top:' + Y(p.v) + '%"><i>' + f1(p.v / 10000) + '만</i></span>';
    }).join('');
    // 마우스를 올리면 그 달 숫자 (달마다 세로 칸 = 점보다 넓은 자리)
    var hits = cal.map(function (c, k) {
      var f = fc.filter(function (p) { return p.m === c.month; })[0];
      var tip = '<b>' + c.month + '월</b>평소 하루 ' + fmt(usual[k]) + '명 (1년 평균 ' + sgn(c.crowd_pct) + '%)' +
        (f ? '<br><u>예측 ' + YM(f.x.year_month) + '</u> 하루 ' + fmt(f.v) + '명 · 평소 대비 ' + sgn(f.x.vs_usual_pct) + '%<br>범위 ' + fmt(f.lo) + ' ~ ' + fmt(f.hi) + '명' : '');
      return '<span class="hit' + (k > 8 ? ' r' : '') + '" style="left:' + (k / 12 * 100) + '%"><span class="tip">' + tip + '</span></span>';
    }).join('');
    var axis = cal.map(function (c) {
      var on = fc.some(function (p) { return p.m === c.month; });
      return '<span' + (on ? ' class="on"' : '') + ' style="left:' + X(c.month) + '%">' + c.month + '월</span>';
    }).join('');
    return '<div class="bf-chart">' +
      '<div class="plot">' + grid + avgLine +
        '<svg viewBox="0 0 1200 300" preserveAspectRatio="none" aria-hidden="true">' +
          '<polygon class="band" points="' + band + '"/>' +
          '<polyline class="usual" points="' + usualPts + '"/>' +
          '<polyline class="fc" points="' + fcPts + '"/></svg>' +
        marks + dots + hits + '</div>' +
      '<div class="ax">' + axis + '</div></div>';
  }

  function opsTile(b) {
    var cards = b.months.map(function (m) {
      var lv = m.level === '붐빔' ? 'hi' : m.level === '한산' ? 'lo' : 'mid';
      var risks = m.risks.map(function (r) { return '<span class="ri" title="' + esc(r.label) + '">' + use(RISK_ICON[r.kind] || 'info') + '</span>'; }).join('');
      // 몰릴 곳: 관광공사 집중률 예측(앞으로 30일)과 겹치는 달은 예측, 아니면 같은 계절 인기관광지 (2026-12-23)
      var cm = b.crowd && b.crowd.months.filter(function (x) { return x.year_month === m.year_month; })[0];
      var sp = cm ? { name: cm.top[0].name, pred: true, tip: M(m.year_month) + ' 1~' + +cm.until.slice(8) + '일 붐빔 예측: ' + cm.top.map(function (t) { return t.name + ' ' + Math.round(t.avg_rate); }).join(' · ') }
                  : (b.spots[m.season] || [])[0];
      var tip = m.risks.map(function (r) { return r.label; }).concat(m.festival ? [m.festival.label] : []).join(' · ');
      return '<div class="bf-card" title="' + esc(tip) + '">' +
        '<div class="t"><b>' + M(m.year_month) + '</b><span class="bf-lv lv-' + lv + '">' + esc(m.level) + ' ' + sgn(m.vs_usual_pct) + '%</span></div>' +
        '<div class="n">하루 <strong>' + fmt(m.daily_avg) + '</strong>명</div>' +
        '<div class="i">' + risks + (m.festival ? '<span class="fe k-' + m.festival.kind + '">' + esc(KIND[m.festival.kind]) + '</span>' : '') + '</div>' +
        (sp ? '<div class="s"' + (sp.tip ? ' title="' + esc(sp.tip) + '"' : '') + '>' + use('pin') + esc(sp.name) + ' 외 몰림' + (sp.pred ? '<em>예측</em>' : '') + '</div>' : '') +
      '</div>';
    }).join('');
    // 아래 한 줄: 한산한 달 → 비수기 홍보, 다가오는 성수기 → 분산 안내 준비 마감
    var pk = b.peak, lows = b.months.filter(function (m) { return m.level === '한산'; });
    var lowTxt = lows.length ? '<b>' + lows.map(function (m) { return M(m.year_month); }).join(' · ') + ' 한산</b> → 비수기 상품 · 할인 홍보' : '';
    var pkTxt = pk ? '<b>' + M(pk.year_month) + ' 성수기</b> (' + sgn(pk.crowd_pct) + '%) → 분산 안내는 <b>' + M(pk.prepare_by) + '까지</b> 준비' : '';
    var prepTip = '비수기 홍보 = 평소보다 한산한 달에 상품 · 할인 홍보를 모음. 분산 안내 = 성수기에 덜 붐비는 관광지 · 평일 상품을 VisitJeju · 안내소에서 함께 알림 (성수기 2개월 전까지 준비).';
    var prep = lowTxt || pkTxt ? '<div class="bf-prep" title="' + esc(prepTip) + '">' + use('arrow') + '<span>' + [lowTxt, pkTxt].filter(Boolean).join(' · ') + '</span></div>' : '';
    return { col: 7, row: '2 / 4', cls: 'bf-ops', html: function () {
      return P.head('① 홍보 시기 — 1년 흐름 속 다음 3개월', '하루 평균 입도객 · 마우스를 올리면 숫자') +
        '<div class="bf-lgd"><span class="u"><i></i>평소 (' + esc(b.usual_years) + ')</span><span class="f"><i></i>예측 ' + esc(YM(b.months[0].year_month)) + ' – ' + esc(YM(b.months[b.months.length - 1].year_month)) + '</span><span class="b"><i></i>예측 범위 (10번 중 8번)</span><span class="a"><i></i>1년 평균</span></div>' +
        opsChart(b) + '<div class="bf-cards">' + cards + '</div>' + prep;
    } };
  }

  /* ── ② 축제 · 행사 적기 ── */
  function festTile(b, s) {
    var p = b.festival_pick, cal = b.festival_calendar;
    var next = b.months.map(function (m) { return +m.year_month.slice(5); });
    var lim = Math.max.apply(null, cal.map(function (c) { return Math.abs(c.crowd_pct); })) || 1;
    var box = p ? '<div class="bf-pick">' +
      '<small>다음 3개월 중 추천</small>' +
      '<div class="bf-big">' + M(p.year_month) + '<i>' + esc(KIND[p.kind]) + ' 행사</i></div>' +
      '<div class="bf-kv"><div><b>' + sgn(p.crowd_pct) + '%</b>관광객 (연평균 대비)</div><div><b>' + f1(p.rain_days) + '일</b>비 온 날</div><div><b>' + f1(p.temp_c) + '℃</b>평균 기온</div></div>' +
      '</div>' : '<div class="bf-pick"><small>다음 3개월은 이미 붐비는 달 — 행사로 분산할 필요가 적음</small></div>';
    var cols = cal.map(function (c) {
      var h = Math.abs(c.crowd_pct) / lim * 50;
      var on = s.months.indexOf(c.month) > -1, nx = next.indexOf(c.month) > -1;
      return '<div class="bf-c k-' + c.kind + (on ? ' on' : '') + (nx ? ' nx' : '') + '" title="' + c.month + '월 · ' + esc(c.label) + ' · 관광객 ' + sgn(c.crowd_pct) + '% · 비 ' + f1(c.rain_days) + '일 · ' + f1(c.temp_c) + '℃">' +
        '<span class="bar"><i style="' + (c.crowd_pct >= 0 ? 'bottom:50%' : 'top:50%') + ';height:' + h + '%"></i></span>' +
        '<b>' + c.month + '</b></div>';
    }).join('');
    return { col: 5, row: '2 / 4', cls: 'bf-fest', html: function () {
      return P.head('② 축제 · 행사 적기 — 분산 효과 + 날씨', '최근 3년 · 계절 버튼 = 그 계절 달 강조') + box +
        '<div class="bf-cal">' + cols + '</div>' +
        '<div class="bf-lg"><span class="k-outdoor"><i></i>야외 추천</span><span class="k-indoor"><i></i>실내 · 야간</span><span class="k-busy"><i></i>이미 붐빔</span><span class="nxl"><i></i>다음 3개월</span></div>' +
        '<p class="bf-rule">막대 = 그 달 관광객이 1년 평균보다 많은(위) · 적은(아래) 정도. 적은 달에 행사를 열면 관광객이 분산됩니다. 야외 = 비 온 날 11.5일 미만 · 10~25℃ · 폭염 1일 미만.</p>';
    } };
  }

  /* ── ④ 외국인 시장 · 홍보 언어 ── */
  function foreignTile(b) {
    var f = b.foreign;
    var rows = f.months.map(function (m) {
      var top = m.top_countries.slice(0, 3).map(function (c) { return esc(c.country) + ' ' + Math.round(c.share_pct) + '%'; }).join(' · ');
      return '<div class="bf-line"><b>' + M(m.year_month) + '</b><span>하루 <strong>' + fmt(m.daily_avg) + '</strong>명 · 전체의 ' + f1(m.share_of_total_pct) + '%' +
        (m.yoy_pct == null ? '' : ' · 작년 ' + sgn(m.yoy_pct) + '%') + '<em>' + top + '</em></span></div>';
    }).join('');
    var langs = f.languages.slice(0, 5).map(function (l, i) { return { n: l.language, v: l.share_pct, label: f1(l.share_pct), on: i === 0 }; });
    return { col: 4, row: '4', cls: 'bf-more', html: function () {
      return P.head('④ 외국인 시장 · 홍보 언어', '같은 달 최근 3년 국적 비중') + rows +
        '<div class="bf-sub">홍보 · 안내 언어 (다음 3개월 외국인 중 %)</div>' + P.hbars(langs, Math.max.apply(null, langs.map(function (l) { return l.v; })), '%') +
        '<p class="bf-rule">해외 홍보 · VisitJeju 외국어 콘텐츠 · 관광안내소 외국어 안내를 이 비중에 맞추세요. 국적 \'기타\'는 영어로 셈.</p>';
    } };
  }

  /* ── ⑤ 요일별 붐빔 · 평일 상품 ── */
  function weekTile(b) {
    var w = b.weekdays, lim = Math.max.apply(null, w.overall.map(function (x) { return Math.abs(x.pct); })) || 1;
    var cols = w.overall.map(function (x) {
      var h = Math.abs(x.pct) / lim * 48, wk = x.weekday === '토' || x.weekday === '일' || x.weekday === '금';
      return '<div class="bf-w' + (wk ? ' we' : '') + (x.pct >= 0 ? ' up' : ' dn') + '" title="' + x.weekday + '요일 하루 평균 ' + fmt(x.avg) + '명">' +
        '<em>' + sgn(x.pct) + '%</em><span class="bar"><i style="' + (x.pct >= 0 ? 'bottom:50%' : 'top:50%') + ';height:' + h + '%"></i></span><b>' + x.weekday + '</b></div>';
    }).join('');
    var lines = w.months.map(function (m) {
      return '<div class="bf-line"><b>' + M(m.year_month) + '</b><span>가장 붐빔 <strong>' + m.busiest + '</strong> ' + sgn(m.busiest_pct) + '% · 가장 한산 <strong>' + m.quietest + '</strong> ' + sgn(m.quietest_pct) + '%</span></div>';
    }).join('');
    return { col: 4, row: '4', cls: 'bf-more', html: function () {
      return P.head('⑤ 요일별 붐빔 · 평일 상품', '같은 달 최근 3년 ' + w.days + '일 · 하루 평균 대비') +
        '<div class="bf-week">' + cols + '</div>' + lines +
        '<p class="bf-rule">금 · 토 · 일이 월 ~ 목보다 <b>' + (w.weekend_gap_pct == null ? '--' : sgn(w.weekend_gap_pct)) + '%p</b> 붐빔 → 한산한 평일에 맞춘 평일 상품 · 할인을 홍보하고, 주말은 덜 붐비는 곳을 함께 안내하세요. (입도객 = 그날 제주에 들어온 사람)</p>';
    } };
  }

  /* ── ⑥ 야간 관광 상품 ── */
  function nightTile(b) {
    var n = b.night;
    var lines = n.months.map(function (m) {
      return '<div class="bf-line"><b>' + M(m.year_month) + '</b><span>야간 방문객 1년 평균 대비 <strong>' + (m.vs_year_pct == null ? '--' : sgn(m.vs_year_pct) + '%') + '</strong>' +
        ' · 관광객 소비 중 야간 ' + (m.spending_ratio_pct == null ? '--' : f1(m.spending_ratio_pct) + '%') + '</span></div>';
    }).join('');
    var reg = ['내국인', '외국인'].filter(function (k) { return n.regions[k]; }).map(function (k) {
      return '<div class="bf-kvl"><small>' + k + ' 야간 방문 많은 동네</small><span>' + n.regions[k].map(function (r) { return esc(r.region_name) + ' <em>' + Math.round(r.night_ratio_pct) + '%</em>'; }).join(' · ') + '</span></div>';
    }).join('');
    var indoor = b.months.filter(function (m) { return m.festival && m.festival.kind === 'indoor'; }).map(function (m) { return M(m.year_month); });
    var places = n.places.map(function (p) { return '<span class="bf-tag">' + use('pin') + esc(p.name) + '</span>'; }).join('');
    return { col: 4, row: '4', cls: 'bf-more', html: function () {
      return P.head('⑥ 야간 관광 상품', '동네 · 장소 기간 ' + esc(n.regions_period || '')) + lines + reg +
        '<div class="bf-sub">' + (indoor.length ? indoor.join(' · ') + ' 실내 · 야간 행사 후보 장소' : '야간 인기 장소 (숙박 제외)') + '</div>' +
        '<div class="bf-tags">' + places + '</div>' +
        '<p class="bf-rule">야간 상품 · 행사 소재로 쓰세요. 관광객 소비의 약 ' + (n.spending_ratio_year_pct == null ? '--' : Math.round(n.spending_ratio_year_pct)) + '%가 밤에 일어납니다. 동네 % = 그 동네 방문 중 야간 비율.</p>';
    } };
  }

  /* ── ⑦ 앞으로 30일 붐빌 곳 · 분산 안내 (한국관광공사 관광지 집중률 예측, 2026-12-23) ──
     칸 = 하루, 진할수록 그 관광지가 가장 붐빌 때(100)에 가까움 (한 가지 색의 진하기 = 크기, 40 이하는 가장 옅게). 80 이상은 테두리로 표시 */
  var WD = ['일', '월', '화', '수', '목', '금', '토'];
  function crowdTile(b) {
    var c = b.crowd;
    var head = c.dates.map(function (d, i) {
      var dt = new Date(d + 'T00:00:00'), day = dt.getDate(), we = dt.getDay() === 0 || dt.getDay() === 6;
      return '<span class="' + (we ? 'we' : '') + '">' + (i === 0 || day === 1 ? (dt.getMonth() + 1) + '/' + day : day) + '</span>';
    }).join('');
    var rows = c.spots.map(function (p) {
      var cells = p.rates.map(function (v, i) {
        var d = c.dates[i], dt = new Date(d + 'T00:00:00');
        return v == null ? '<i class="na"></i>' : '<i class="' + (v >= 80 ? 'hi' : '') + '" style="--a:' + (0.06 + 0.9 * Math.max(0, Math.min(1, (v - 40) / 60))).toFixed(2) + '"' +
          ' title="' + esc(p.name) + ' ' + (dt.getMonth() + 1) + '/' + dt.getDate() + '(' + WD[dt.getDay()] + ') 집중률 ' + Math.round(v) + '"></i>';
      }).join('');
      return '<div class="r"><b title="' + esc(p.api_name) + '">' + esc(p.name) + '<small>' + esc(p.city) + '</small></b><div class="c">' + cells + '</div>' +
        '<span class="k"><strong>' + p.busy_days + '일</strong> 붐빔 · 최고 ' + +p.peak_date.slice(5, 7) + '/' + +p.peak_date.slice(8) + '</span></div>';
    }).join('');
    return { col: 12, row: '5', cls: 'bf-crowd', html: function () {
      return P.head('⑦ 30일 붐빌 곳 · 분산 안내', '관광공사 예측 ' + esc(c.start.slice(5).replace('-', '.')) + ' ~ ' + esc(c.end.slice(5).replace('-', '.')) + ' · 인기관광지 ' + c.matched + '곳 중') +
        '<div class="bf-heat"><div class="r h"><b></b><div class="c">' + head + '</div><span class="k"></span></div>' + rows + '</div>' +
        '<div class="bf-hl"><span>40 이하</span><i></i><span>100 = 그 관광지가 가장 붐빌 때</span><em><i class="hi"></i>80 이상 = 붐비는 날</em></div>' +
        '<p class="bf-rule">붐비는 날이 많은 곳은 VisitJeju · 관광안내소에서 혼잡한 날짜를 미리 알리고, 근처 한산한 관광지를 함께 추천해 나누세요. 집중률은 관광지마다 자기 최고 붐빔 대비 값이라 관광지끼리 방문객 수를 비교하는 숫자는 아닙니다. 출처: 한국관광공사 관광지 집중률 방문자 추이 예측.</p>';
    } };
  }

  function offline() {
    return [{ col: 12, row: '1 / 4', html: function () {
      return '<div class="empty"><b>서버에 연결되지 않아 브리핑을 만들 수 없습니다</b><span>잠시 뒤 다시 시도해 주세요.</span></div>';
    } }];
  }

  JejuSub.page('briefing', {
    load: load,
    long: true,   // 첫 화면(1~3줄)은 그대로, ④ ⑤ ⑥ ⑦ 은 유리 박스 안에서 아래로 스크롤
    tiles: function (s, b) {
      if (!b) return offline();
      var meta = document.getElementById('briefMeta');
      if (meta) meta.innerHTML = '오늘 ' + esc(b.today.replace(/-/g, '.')) + ' 기준 다음 3개월<br>자료 ' + esc(YM(b.base_month)) + '까지 · 평소 = ' + esc(b.usual_years) + ' 하루 평균';
      var t = kpis(b).concat([opsTile(b), festTile(b, s)]);
      if (b.foreign) t.push(foreignTile(b));
      if (b.weekdays) t.push(weekTile(b));
      if (b.night) t.push(nightTile(b));
      if (b.crowd && b.crowd.spots.length) t.push(crowdTile(b));
      return t;
    }
  });
})();
