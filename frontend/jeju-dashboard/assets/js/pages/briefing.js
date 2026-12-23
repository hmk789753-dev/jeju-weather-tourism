/* ─────────────────────────────────────────────────────────────
   기관 브리핑 (briefing.html) — 제주관광공사 · 도 관광 부서용 '다음 3개월 홍보 · 분산 계획' (담당: 홍미경, 2026-12-23)
   · 기획서 주 사용자의 일 = 비수기 대책 · 홍보 시기와 소재 · 지역 분산 · 기상 악화 대응 → 문구도 이 네 가지로 (12-23 수정, 현장 인력 배치 문구 뺌)
   · 화면: 숫자 카드 4 → ① 홍보 시기(1년 흐름 속 다음 3개월 · 몰릴 곳 · 성수기 분산 안내)
           + ② 선택한 달 살펴보기: ①에서 달을 누르면 오른쪽이 그 달로 바뀜 — 탭 [행사 적기 · 누가 오나 · 뜨는 관광지 · 날씨 달력]
           → (아래로 스크롤, 중요한 순) ③ 30일 붐빌 곳 · 분산 안내 ④ 외국인 시장 · 홍보 언어 ⑤ 야간 관광 상품 ⑥ 요일별 붐빔 · 평일 상품
   · 데이터: /api/briefing (backend/app/routers/briefing.py — 예측 · 평소 대비 붐빔 · 평년 날씨 · 행사 적합도 계산)
             /api/briefing/months (② 1~12월 누가 오나 · 뜨는 관광지 · 날씨 달력, 한 번에 받아 두고 달을 누르면 바로 바꿈)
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
      var detail = JejuAPI.get('/api/briefing/months').then(null, function () { return null; });
      return Promise.all(seasons.map(function (ko) {
        return JejuAPI.get('/api/season/spots', { season: ko, limit: 3 })
          .then(function (r) { return r.seasons[ko].top; }, function () { return []; });
      }).concat([detail])).then(function (tops) {
        b.detail = tops.pop();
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
     · 얇은 흰 선 = 평소(최근 3년) 1~12월 하루 평균 · 굵은 선 + 띠 = 다음 3개월 예측과 예상 범위(최근 12번 시험 중 9번)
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
      return '<span class="hit' + (k > 8 ? ' r' : '') + (c.month === ui.m ? ' sel' : '') + '" data-month="' + c.month + '" role="button" tabindex="0" aria-label="' + c.month + '월 살펴보기"' +
        ' style="left:' + (k / 12 * 100) + '%"><span class="tip">' + tip + '</span></span>';
    }).join('');
    var axis = cal.map(function (c) {
      var on = fc.some(function (p) { return p.m === c.month; });
      return '<span class="' + (on ? 'on' : '') + (c.month === ui.m ? ' sel' : '') + '" data-month="' + c.month + '" style="left:' + X(c.month) + '%">' + c.month + '월</span>';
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
      var mm = +m.year_month.slice(5);
      return '<div class="bf-card' + (mm === ui.m ? ' sel' : '') + '" data-month="' + mm + '" role="button" tabindex="0" title="' + esc(tip) + '">' +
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
      return P.head('① 홍보 시기 — 1년 흐름 속 다음 3개월', '하루 평균 입도객 · 달을 누르면 ②가 그 달로') +
        '<div class="bf-lgd"><span class="u"><i></i>평소 (' + esc(b.usual_years) + ')</span><span class="f"><i></i>예측 ' + esc(YM(b.months[0].year_month)) + ' – ' + esc(YM(b.months[b.months.length - 1].year_month)) + '</span><span class="b"><i></i>예상 범위 (최근 12번 중 9번)</span><span class="a"><i></i>1년 평균</span></div>' +
        opsChart(b) + '<div class="bf-cards">' + cards + '</div>' + prep;
    } };
  }

  /* ── ② 선택한 달 살펴보기 (2026-12-23) ──
     · ①의 달(그래프 칸 · 축 · 아래 카드)이나 ② 막대를 누르면 ui.m 이 바뀌고 이 칸만 다시 그림 (나머지 표는 그대로)
     · 탭 4개: 행사 적기(비수기 대책) · 누가 오나(홍보 대상) · 뜨는 관광지(홍보 소재) · 날씨 달력(행사 날짜 · 기상 대응)
     · 행사 적기 외 3개는 /api/briefing/months (최근 3년 같은 달, 날씨는 최근 10년). 못 받으면 탭이 꺼짐 */
  var TABS = [['fest', '행사 적기'], ['who', '누가 오나'], ['spots', '뜨는 관광지'], ['wx', '날씨 달력']];
  var ui = { m: null, tab: 'fest' };          // 고른 달(1~12) · 탭 — 계절을 바꿔 다시 그려도 유지
  var last = { b: null, s: null };
  var pp = function (v) { return (v > 0 ? '+' : v < 0 ? '−' : '±') + f1(Math.abs(v)) + '%p'; };
  var dTag = function (v, unit) {             // 1년 평균과의 차이 꼬리표 (+ 는 강조, − 는 흐리게)
    if (v == null) return '<em class="dv"></em>';
    var t = unit === '%p' ? pp(v) : (v > 0 ? '+' : v < 0 ? '−' : '±') + Math.abs(v) + '%';
    return '<em class="dv' + (v > 0 ? ' up' : '') + '">' + t + '</em>';
  };
  function setHTML(el, h) { JejuDom.set(el, h); }   // 화면 넣기는 dom.js 로만 (#37)

  function sideTile(b, s) {
    return { col: 5, row: '2 / 4', cls: 'bf-fest bf-side', html: function () { return sideHtml(b, s); } };
  }
  function sideHtml(b, s) {
    var m = ui.m, d = b.detail && b.detail.months[m - 1];
    var tabs = '<div class="bf-tabs" role="tablist">' + TABS.map(function (t) {
      var off = t[0] !== 'fest' && !d;
      return '<button type="button" role="tab" class="bf-tab' + (t[0] === ui.tab ? ' on' : '') + '" data-tab="' + t[0] + '" aria-selected="' + (t[0] === ui.tab) + '"' +
        (off ? ' disabled title="자료를 받지 못했습니다"' : '') + '>' + t[1] + '</button>';
    }).join('') + '</div>';
    var tab = d ? ui.tab : 'fest';
    var body = tab === 'who' ? whoBody(m, d, b.detail) : tab === 'spots' ? spotsBody(m, d, b.detail) : tab === 'wx' ? wxBody(m, d, b.detail, b.festival_calendar) : festBody(b, s, m);
    return P.head('② ' + m + '월 살펴보기', '①에서 달을 누르면 바뀜') + tabs + '<div class="bf-body">' + body + '</div>';
  }

  // 탭 1: 행사 적기 — 고른 달의 행사 적합도 + 1년 12달 막대 (막대를 눌러도 달이 바뀜)
  function festBody(b, s, m) {
    var p = b.festival_pick, cal = b.festival_calendar, c = cal[m - 1];
    var next = b.months.map(function (x) { return +x.year_month.slice(5); });
    var lim = Math.max.apply(null, cal.map(function (x) { return Math.abs(x.crowd_pct); })) || 1;
    var alt = p && +p.year_month.slice(5) !== m ? '<small class="alt">다음 3개월 중 추천은 <b>' + M(p.year_month) + ' ' + esc(KIND[p.kind]) + '</b></small>' : '';
    var box = '<div class="bf-pick">' +
      '<small>' + (next.indexOf(m) > -1 ? '다음 3개월 · ' : '') + '평소(최근 3년) 기준</small>' +
      '<div class="bf-big">' + m + '월<i>' + esc(KIND[c.kind]) + (c.kind === 'busy' ? '' : ' 행사') + '</i></div>' +
      '<div class="bf-kv"><div><b>' + sgn(c.crowd_pct) + '%</b>관광객 (연평균 대비)</div><div><b>' + f1(c.rain_days) + '일</b>비 온 날</div><div><b>' + f1(c.temp_c) + '℃</b>평균 기온</div></div>' + alt +
      '</div>';
    var cols = cal.map(function (x) {
      var h = Math.abs(x.crowd_pct) / lim * 50;
      var on = s.months.indexOf(x.month) > -1, nx = next.indexOf(x.month) > -1;
      return '<div class="bf-c k-' + x.kind + (on ? ' on' : '') + (nx ? ' nx' : '') + (x.month === m ? ' sel' : '') + '" data-month="' + x.month + '"' +
        ' title="' + x.month + '월 · ' + esc(x.label) + ' · 관광객 ' + sgn(x.crowd_pct) + '% · 비 ' + f1(x.rain_days) + '일 · ' + f1(x.temp_c) + '℃">' +
        '<span class="bar"><i style="' + (x.crowd_pct >= 0 ? 'bottom:50%' : 'top:50%') + ';height:' + h + '%"></i></span>' +
        '<b>' + x.month + '</b></div>';
    }).join('');
    return box + '<div class="bf-cal">' + cols + '</div>' +
      '<div class="bf-lg"><span class="k-outdoor"><i></i>야외 추천</span><span class="k-indoor"><i></i>실내 · 야간</span><span class="k-busy"><i></i>이미 붐빔</span><span class="nxl"><i></i>다음 3개월</span></div>' +
      '<p class="bf-rule">막대 = 관광객이 1년 평균보다 많은(위) · 적은(아래) 정도. 적은 달에 행사를 열면 관광객이 분산됩니다. 야외 = 비 온 날 11.5일 미만 · 10~25℃ · 폭염 1일 미만.</p>';
  }

  // 한 줄 막대: 이름 · 비중 막대 · % · 1년 평균과의 차이
  function shareRows(rows, max) {
    return '<div class="bf-sh">' + rows.map(function (r) {
      return '<div class="r"><span class="n">' + esc(r.name) + '</span><span class="tr"><i style="width:' + Math.max(2, r.share_pct / max * 100) + '%"></i></span>' +
        '<span class="v">' + f1(r.share_pct) + '%</span>' + dTag(r.vs_year_pp, '%p') + '</div>';
    }).join('') + '</div>';
  }

  // 탭 2: 누가 오나 — 홍보 대상 (목적 · 연령 · 거주지 · 외국인 시장)
  function whoBody(m, d, all) {
    var w = d.who;
    var ind = w.types.filter(function (t) { return t.name === '개별여행'; })[0];
    var ages = Math.max.apply(null, w.ages.map(function (a) { return a.share_pct; })) || 1;
    var ageCols = w.ages.map(function (a) {
      return '<div class="c' + (a.vs_year_pp >= 1 ? ' up' : '') + '" title="' + esc(a.name) + ' ' + f1(a.share_pct) + '% · 1년 평균 대비 ' + pp(a.vs_year_pp) + '">' +
        '<em>' + pp(a.vs_year_pp).replace('%p', '') + '</em><span class="bar"><i style="height:' + a.share_pct / ages * 100 + '%"></i></span><b>' + esc(a.name) + '</b></div>';
    }).join('');
    var ups = w.purposes.concat(w.ages).filter(function (x) { return x.vs_year_pp >= 1; })
      .sort(function (a, c) { return c.vs_year_pp - a.vs_year_pp; }).slice(0, 2);
    var so = ups.length ? m + '월은 1년 평균보다 <b>' + ups.map(function (x) { return esc(x.name) + '(' + pp(x.vs_year_pp) + ')'; }).join(' · ') + '</b> 비중이 높아요 → 이 층을 겨냥한 상품 · 채널로 홍보하세요.'
                        : m + '월은 방문객 구성이 1년 평균과 비슷해요.';
    return '<div class="bf-sub">내국인 방문 목적' + (ind ? ' <small>개별여행 ' + Math.round(ind.share_pct) + '%</small>' : '') + '</div>' +
      shareRows(w.purposes, Math.max.apply(null, w.purposes.map(function (r) { return r.share_pct; })) || 1) +
      '<div class="bf-sub">연령대 <small>막대 = 비중 · 숫자 = 1년 평균과 차이(%p)</small></div><div class="bf-age">' + ageCols + '</div>' +
      '<div class="bf-kvl"><small>어디서 오나 (거주 시도)</small><span>' + w.origins.map(function (o) { return esc(o.name) + ' <em>' + Math.round(o.share_pct) + '%</em>'; }).join(' · ') + '</span></div>' +
      '<div class="bf-kvl"><small>외국인 국적 비중 (최근 3년 같은 달)</small><span>' + w.countries.map(function (c) {
        return esc(c.name) + ' <em>' + Math.round(c.share_pct) + '%</em>';
      }).join(' · ') + '</span></div>' +
      '<p class="bf-rule bf-so">' + so + ' <span>최근 ' + esc(all.years) + ' 같은 달. 거주지는 통신 기반 방문 건수.</span></p>';
  }

  // 탭 3: 뜨는 관광지 — 홍보 소재 (관광객 검색 상위 + 그 달에 특히 찾는 정도)
  function spotsBody(m, d, all) {
    var sp = d.spots, max = Math.max.apply(null, sp.map(function (x) { return x.share_pct; })) || 1;
    var rows = sp.map(function (x, k) {
      return '<div class="r' + (x.vs_year_pct >= 20 ? ' hot' : '') + '"><span class="n"><i>' + (k + 1) + '</i>' + esc(x.name) + '</span>' +
        '<span class="tr"><i style="width:' + Math.max(2, x.share_pct / max * 100) + '%"></i></span><span class="v">' + f1(x.share_pct) + '%</span>' + dTag(x.vs_year_pct, '%') + '</div>';
    }).join('');
    var hot = sp.filter(function (x) { return x.vs_year_pct >= 20; }).sort(function (a, c) { return c.vs_year_pct - a.vs_year_pct; }).slice(0, 3);
    var so = hot.length ? m + '월에 특히 많이 찾는 곳: <b>' + hot.map(function (x) { return esc(x.name) + '(+' + x.vs_year_pct + '%)'; }).join(' · ') + '</b> → 이 달 홍보 소재로 쓰세요.'
                        : m + '월은 1년 내내 인기 있는 곳이 상위예요. 계절 소재보다 대표 관광지 중심으로 홍보하세요.';
    return '<div class="bf-sub">관광객 내비 검색 상위 ' + sp.length + '곳 <small>% = 그 달 검색 중 비중 · 꼬리표 = 1년 평균보다 그 달에 더 찾는 정도</small></div>' +
      '<div class="bf-sh bf-spot">' + rows + '</div>' +
      '<p class="bf-rule bf-so">' + so + ' <span>최근 ' + esc(all.years) + ' 같은 달 · 숙박 · 교통 · 면세점 제외.</span></p>';
  }

  // 탭 4: 날씨 달력 — 상순 · 중순 · 하순별 비 · 강풍 · 폭염 (행사 날짜 · 기상 대응)
  function wxBody(m, d, all, cal) {
    // 그 달이 '행사 적기' 탭에서 야외 추천일 때만 야외라고 말함 — 두 탭이 다른 말을 하지 않게 (2026-12-23 강사 피드백)
    var ok = !!(cal && cal[m - 1] && cal[m - 1].kind === 'outdoor');
    var bar = function (label, v) { return '<div class="w"><small>' + label + '</small><span class="tr"><i style="width:' + Math.max(1, v) + '%"></i></span><b>' + v + '%</b></div>'; };
    var cols = d.weather.map(function (p) {
      var best = p.part === d.weather_best, nm = p.part.split(' ');
      return '<div class="pt' + (best ? ' best' : '') + '"><div class="h"><b>' + esc(nm[0]) + '</b><small>' + esc(nm.slice(1).join(' ')) + '</small>' +
        (best ? '<em>' + (ok ? '행사 후보' : '날씨가 나은 때') + '</em>' : '') + '</div><div class="t">' + (p.temp_c == null ? '--' : f1(p.temp_c)) + '<small>℃ 평균</small></div>' +
        bar('비 온 날', p.rain_pct) + bar('강풍 날', p.wind_pct) + bar('폭염 날', p.heat_pct) + '</div>';
    }).join('');
    var sum = function (p) { return p.rain_pct + p.wind_pct + p.heat_pct; };
    var bw = d.weather.filter(function (p) { return p.part === d.weather_best; })[0];
    var worst = d.weather.slice().sort(function (a, c) { return sum(c) - sum(a); })[0];
    var so = bw ? m + '월은 <b>' + esc(bw.part.split(' ')[0]) + '</b>이 비 · 강풍 · 폭염을 합쳐 가장 적어요 (비 ' + bw.rain_pct + '% · 강풍 ' + bw.wind_pct + '%)' + (ok ? ' → 야외 행사 · 체험 일정 후보.' : '. 이 달은 실내 · 야간 행사나 분산 안내가 먼저예요.') +
      (worst && worst !== bw ? ' ' + esc(worst.part.split(' ')[0]) + '은 날씨가 가장 나빠 실내 관광지 · 날씨 대비 안내를 함께 준비하세요.' : '') : '';
    return '<div class="bf-sub">' + m + '월 상순 · 중순 · 하순 <small>최근 ' + esc(all.weather_years) + ' · 관측소 4곳 · 그런 날이었던 비율</small></div>' +
      '<div class="bf-wx">' + cols + '</div>' +
      '<p class="bf-rule bf-so">' + so + ' <span>비 = 0.1mm 이상, 강풍 = 순간풍속 20m/s 이상(강풍주의보 기준), 폭염 = 최고 33℃ 이상.</span></p>';
  }

  // 달 고르기 · 탭 바꾸기 — 문서에 한 번만 달아 두고(다시 그려도 그대로) 브리핑 칸 안에서만 반응
  function markSel() {
    document.querySelectorAll('#tiles [data-month]').forEach(function (el) { el.classList.toggle('sel', +el.dataset.month === ui.m); });
  }
  function redrawSide() {
    var el = document.querySelector('#tiles .tile.bf-side');
    if (el && last.b) setHTML(el, sideHtml(last.b, last.s));
  }
  function pickMonth(m, from) {
    if (!last.b || !m || m === ui.m) return;
    ui.m = m; markSel(); redrawSide();
    var side = document.querySelector('#tiles .tile.bf-side');   // 모바일: 아래에 있는 ② 로 내려 보여 줌
    if (side && window.innerWidth <= 860 && !side.contains(from)) side.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }
  document.addEventListener('click', function (e) {
    var t = e.target.closest ? e.target.closest('#tiles [data-tab], #tiles [data-month]') : null;
    if (!t) return;
    if (t.dataset.tab) { if (!t.disabled && t.dataset.tab !== ui.tab) { ui.tab = t.dataset.tab; redrawSide(); } return; }
    pickMonth(+t.dataset.month, t);
  });
  document.addEventListener('keydown', function (e) {
    if ((e.key === 'Enter' || e.key === ' ') && e.target.matches && e.target.matches('#tiles [data-month][role=button]')) {
      e.preventDefault(); pickMonth(+e.target.dataset.month, e.target);
    }
  });

  /* ── ④ 외국인 시장 · 홍보 언어 ── */
  function foreignTile(b) {
    var f = b.foreign;
    var rows = f.months.map(function (m) {
      var top = m.top_countries.slice(0, 3).map(function (c) { return esc(c.country) + ' ' + Math.round(c.share_pct) + '%'; }).join(' · ');
      return '<div class="bf-line"><b>' + M(m.year_month) + '</b><span>하루 <strong>' + fmt(m.daily_avg) + '</strong>명 · 전체의 ' + f1(m.share_of_total_pct) + '%' +
        (m.yoy_pct == null ? '' : ' · 작년 ' + sgn(m.yoy_pct) + '%') + '<em>' + top + '</em></span></div>';
    }).join('');
    var langs = f.languages.slice(0, 5).map(function (l, i) { return { n: l.language, v: l.share_pct, label: f1(l.share_pct), on: i === 0 }; });
    return { col: 4, row: '5', cls: 'bf-more', html: function () {
      return P.head(no.foreign + ' 외국인 시장 · 홍보 언어', '같은 달 최근 3년 국적 비중') + rows +
        '<div class="bf-sub">홍보 · 안내 언어 (다음 3개월 외국인 중 %)</div>' + P.hbars(langs, Math.max.apply(null, langs.map(function (l) { return l.v; })), '%') +
        '<p class="bf-rule">해외 홍보 · VisitJeju 외국어 콘텐츠 · 관광안내소 외국어 안내를 이 비중에 맞추세요. 국적 \'기타\'는 영어로 셈.</p>';
    } };
  }

  /* ── ⑥ 요일별 붐빔 · 평일 상품 (중요도가 가장 낮아 맨 끝) ── */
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
    return { col: 4, row: '5', cls: 'bf-more', html: function () {
      return P.head(no.week + ' 요일별 붐빔 · 평일 상품', '같은 달 최근 3년 ' + w.days + '일 · 하루 평균 대비') +
        '<div class="bf-week">' + cols + '</div>' + lines +
        '<p class="bf-rule">금 · 토 · 일이 월 ~ 목보다 <b>' + (w.weekend_gap_pct == null ? '--' : sgn(w.weekend_gap_pct)) + '%p</b> 붐빔 → 한산한 평일에 맞춘 평일 상품 · 할인을 홍보하고, 주말은 덜 붐비는 곳을 함께 안내하세요. (입도객 = 그날 제주에 들어온 사람)</p>';
    } };
  }

  /* ── ⑤ 야간 관광 상품 ── */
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
    return { col: 4, row: '5', cls: 'bf-more', html: function () {
      return P.head(no.night + ' 야간 관광 상품', '동네 · 장소 기간 ' + esc(n.regions_period || '')) + lines + reg +
        '<div class="bf-sub">' + (indoor.length ? indoor.join(' · ') + ' 실내 · 야간 행사 후보 장소' : '야간 인기 장소 (숙박 제외)') + '</div>' +
        '<div class="bf-tags">' + places + '</div>' +
        '<p class="bf-rule">야간 상품 · 행사 소재로 쓰세요. 관광객 소비의 약 ' + (n.spending_ratio_year_pct == null ? '--' : Math.round(n.spending_ratio_year_pct)) + '%가 밤에 일어납니다. 동네 % = 그 동네 방문 중 야간 비율.</p>';
    } };
  }

  /* ── ③ 30일 붐빌 곳 · 분산 안내 (한국관광공사 관광지 집중률 예측, 2026-12-23) ──
     칸 = 하루, 4단계 (70 미만 · 70대 · 80대 · 90 이상). 한산할수록 어둡게, 붐빌수록 진한 강조색 — 유리 배경 위에서도 보이게 (12-23 진하게). 80 이상(붐비는 날)은 흰 테두리 */
  var LV = function (v) { return v >= 90 ? 3 : v >= 80 ? 2 : v >= 70 ? 1 : 0; };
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
        return v == null ? '<i class="na"></i>' : '<i class="l' + LV(v) + '"' +
          ' title="' + esc(p.name) + ' ' + (dt.getMonth() + 1) + '/' + dt.getDate() + '(' + WD[dt.getDay()] + ') 집중률 ' + Math.round(v) + '"></i>';
      }).join('');
      return '<div class="r"><b title="' + esc(p.api_name) + '">' + esc(p.name) + '<small>' + esc(p.city) + '</small></b><div class="c">' + cells + '</div>' +
        '<span class="k"><strong>' + p.busy_days + '일</strong> 붐빔 · 최고 ' + +p.peak_date.slice(5, 7) + '/' + +p.peak_date.slice(8) + '</span></div>';
    }).join('');
    return { col: 12, row: '4', cls: 'bf-crowd', html: function () {
      return P.head(no.crowd + ' 30일 붐빌 곳 · 분산 안내', '관광공사 예측 ' + esc(c.start.slice(5).replace('-', '.')) + ' ~ ' + esc(c.end.slice(5).replace('-', '.')) + ' · 인기관광지 ' + c.matched + '곳 중') +
        '<div class="bf-heat"><div class="r h"><b></b><div class="c">' + head + '</div><span class="k"></span></div>' + rows + '</div>' +
        '<div class="bf-hl"><span><i class="l0"></i>70 미만</span><span><i class="l1"></i>70대</span><span><i class="l2"></i>80대</span><span><i class="l3"></i>90 이상</span>' +
          '<em>100 = 그 관광지가 가장 붐빌 때 · 흰 테두리(80 이상) = 붐비는 날</em></div>' +
        '<p class="bf-rule">붐비는 날이 많은 곳은 VisitJeju · 관광안내소에서 혼잡한 날짜를 미리 알리고, 근처 한산한 관광지를 함께 추천해 나누세요. 집중률은 관광지마다 자기 최고 붐빔 대비 값이라 관광지끼리 방문객 수를 비교하는 숫자는 아닙니다. 출처: 한국관광공사 관광지 집중률 방문자 추이 예측.</p>';
    } };
  }

  var NUM = ['①', '②', '③', '④', '⑤', '⑥'], no = {};   // ③ 부터는 실제로 보이는 칸 순서대로 (관광공사 API 가 실패하면 ③ 칸이 빠짐)

  function offline() {
    return [{ col: 12, row: '1 / 4', html: function () {
      return '<div class="empty"><b>지금은 브리핑을 만들 수 없습니다</b><span>서버가 꺼져 있거나 예측에 필요한 자료가 부족합니다. 잠시 뒤 다시 시도해 주세요.</span></div>';
    } }];
  }

  JejuSub.page('briefing', {
    load: load,
    long: true,   // 첫 화면(1~3줄)은 그대로, ③(4줄) ④ ⑤ ⑥(5줄)은 유리 박스 안에서 아래로 스크롤
    tiles: function (s, b) {
      if (!b) return offline();
      var meta = document.getElementById('briefMeta');
      if (meta) setHTML(meta, '오늘 ' + esc(b.today.replace(/-/g, '.')) + ' 기준 다음 3개월<br>자료 ' + esc(YM(b.base_month)) + '까지 · 평소 = ' + esc(b.usual_years) + ' 하루 평균');
      if (ui.m == null) ui.m = +b.months[0].year_month.slice(5);   // 처음엔 다음 달
      last.b = b; last.s = s;
      var t = kpis(b).concat([opsTile(b), sideTile(b, s)]), k = 2;
      var add = function (key, ok, make) { if (ok) { no[key] = NUM[k++]; t.push(make(b)); } };   // 빠진 칸이 있어도 번호가 건너뛰지 않게
      add('crowd', b.crowd && b.crowd.spots.length, crowdTile);
      add('foreign', b.foreign, foreignTile);
      add('night', b.night, nightTile);
      add('week', b.weekdays, weekTile);
      return t;
    }
  });
})();
