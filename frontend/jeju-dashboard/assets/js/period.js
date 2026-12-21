/* ─────────────────────────────────────────────────────────────
   분석 기간 달력 (모든 페이지 상단 바, 계절 버튼 옆)
   · 자료 기간: 2020-01 ~ 2026-10, 월별만 (2026-12-21 팀 규칙 · 강사 피드백 '월 단위로만') — 일(날짜) 선택 없음
   · 메인(index.html)  : 연도 달력 — 시작 연도 → 끝 연도 (계절연도, 2023 = 2023.03 ~ 2024.02)
   · 메뉴 4개 페이지   : 탭 2개 (2026-12-21 홍미경: 월별 탭 위에 일별 탭 추가)
       [월별] (기본) 시작 달 → 끝 달 (‹ › 로 연도 이동)
       [일별] 시작일 → 종료일. 자료는 월별이라 계산은 그 날짜가 속한 달로 (picked 는 월별 탭과 같은 모양)
              고른 날짜는 days = { a: '2025-07-08', b: '2025-09-20' } 로 버튼 글자에만 씀
       picked = 고른 달 그대로 { a: '2024-03', b: '2025-02' } (언제 왐서·어디 감나는 이 달만 계산)
       range  = 계절 단위·최소 1년으로 맞춘 계산 기간 (다른 페이지·api.js 자동 기간)
   · 주소에 ?from=&to= (계산 기간) + m1·m2 (고른 달) + d1·d2 (일별 탭에서 고른 날짜) → 메뉴로 이동해도 유지. 없으면 기본 '최근 3년'(2023.03 ~ 2026.02)
   · API 에 붙이는 일은 api.js 가 함 (JejuPeriod.range 를 보고 start·end 를 자동으로 붙임)
   · 적용하면 페이지를 새로 불러옴. 이때 첫 등장 애니메이션은 짧게
   · 코로나 = 2020-01 ~ 2023-12 (팀 결정) → 빠른 선택에 '코로나 기간'
   ───────────────────────────────────────────────────────────── */
window.JejuPeriod = (function () {
  var FIRST = '2020-01', LAST = '2026-10', DATA_FIRST = '2020-01', DATA_LAST = '2026-10';
  var Y_FIRST = 2020, Y_LAST = 2026;
  var DAY_FIRST = '2020-01-01', DAY_LAST = '2026-10-31';
  var WEEK = ['일', '월', '화', '수', '목', '금', '토'];
  var DEFAULT = { start: '2023-03', end: '2026-02' };   // 팀 API 기본 '최근 3년'과 같음
  var MODE = document.body.dataset.page === 'main' ? 'year' : 'month';
  // y = 연도 달력용 계절연도, m = 월 달력용 달
  var PRESETS = [
    { label: '최근 3년 (기본)', y: [2023, 2025], m: ['2023-03', '2026-02'] },
    { label: '코로나 기간 (2020–2023)', y: [2020, 2023], m: ['2020-01', '2023-12'] },
    { label: '전체', y: [2020, 2026], m: ['2020-01', '2026-10'] }
  ];

  /* ── 날짜 글자 계산 ('2025-06', '2025-06-15') ── */
  var pad = function (n) { return (n < 10 ? '0' : '') + n; };
  var ym = function (y, m) { return y + '-' + pad(m); };
  var Y = function (s) { return +s.slice(0, 4); }, M = function (s) { return +s.slice(5, 7); };
  var add = function (s, n) { var k = Y(s) * 12 + M(s) - 1 + n; return ym(Math.floor(k / 12), k % 12 + 1); };
  var count = function (a, b) { return (Y(b) * 12 + M(b)) - (Y(a) * 12 + M(a)) + 1; };
  var dot = function (s) { return s.split('-').join('.'); };
  var lastDay = function (s) { return new Date(Y(s), M(s), 0).getDate(); };            // 그 달의 마지막 날
  var endDay = function (s) { var d = s + '-' + pad(lastDay(s)); return d > DAY_LAST ? DAY_LAST : d; };
  var days = function (a, b) { return Math.round((new Date(b) - new Date(a)) / 864e5) + 1; };
  var validDay = function (s) { return /^\d{4}-\d{2}-\d{2}$/.test(s || '') && s >= DAY_FIRST && s <= DAY_LAST; };
  var validYm = function (s) { return /^\d{4}-(0[1-9]|1[0-2])$/.test(s || ''); };
  var inData = function (s) { return validYm(s) && s >= DATA_FIRST && s <= DATA_LAST; };
  var seasonYear = function (s) { return M(s) <= 2 ? Y(s) - 1 : Y(s); };

  function seasonStart(s) { var m = M(s); return m <= 2 ? ym(Y(s) - 1, 12) : ym(Y(s), m - (m - 3) % 3); }
  function seasonEnd(s) { var m = M(s); return m === 12 ? ym(Y(s) + 1, 2) : m <= 2 ? ym(Y(s), 2) : ym(Y(s), m + 2 - (m - 3) % 3); }

  // 고른 두 달 → 계절 단위 · 자료 범위 안 · 최소 12개월로 맞춘 계산 기간
  function normalize(a, b) {
    if (a > b) { var t = a; a = b; b = t; }
    var s = seasonStart(a), e = seasonEnd(b);
    if (s < FIRST) s = FIRST;
    if (e > LAST) e = LAST;
    if (count(s, e) < 12) {
      e = add(s, 11);
      if (e > LAST) { e = LAST; s = add(e, -11); }
    }
    return { start: s, end: e };
  }
  // 연도 두 개(계절연도) → 계산 기간: 2018 = 2018.03 ~ 2019.02
  var fromYears = function (y1, y2) { return normalize(ym(Math.min(y1, y2), 3), ym(Math.max(y1, y2) + 1, 2)); };
  var same = function (a, b) { return a && b && a.start === b.start && a.end === b.end; };

  /* ── 기간을 적용해서 다시 연 페이지는 긴 첫 등장 애니메이션(1.5~3.5초) 대신
        계절 버튼을 누를 때의 짧은 전환(약 0.5초)으로 → 적용 후 바로 보이게 ── */
  var SKIP_INTRO = 'jeju-period-applied';
  try {
    if (sessionStorage.getItem(SKIP_INTRO)) {
      sessionStorage.removeItem(SKIP_INTRO);
      var stage = document.getElementById('stage');
      if (stage) { stage.classList.remove('intro'); stage.classList.add('swap'); }
    }
  } catch (e) { /* 저장소를 못 쓰는 브라우저면 그대로 */ }

  /* ── 주소에서 읽기: range(계산 기간, 기본과 같으면 null) · picked(고른 달, 없으면 null) ── */
  var q = new URLSearchParams(location.search);
  var range = null, picked = null, pickedDays = null;
  if (validYm(q.get('from')) && validYm(q.get('to'))) range = normalize(q.get('from'), q.get('to'));
  if (MODE === 'month' && inData(q.get('m1')) && inData(q.get('m2')) && q.get('m1') <= q.get('m2')) {
    picked = { a: q.get('m1'), b: q.get('m2') };
    // 고른 달과 계산 기간이 서로 맞지 않으면(주소를 손으로 고친 경우 등) 고른 달은 버림
    if (!same(normalize(picked.a, picked.b), range || DEFAULT)) picked = null;
  }
  // 일별 탭에서 고른 날짜: 고른 달과 맞을 때만
  if (picked && validDay(q.get('d1')) && validDay(q.get('d2')) && q.get('d1') <= q.get('d2') &&
      q.get('d1').slice(0, 7) === picked.a && q.get('d2').slice(0, 7) === picked.b) pickedDays = { a: q.get('d1'), b: q.get('d2') };
  if (same(range, DEFAULT)) range = null;
  var cur = function () { return range || DEFAULT; };

  function monthLabel(r) { return dot(r.start) + ' – ' + dot(r.end > DATA_LAST ? DATA_LAST : r.end); }
  function yearLabel(r) {
    var a = seasonYear(r.start), b = seasonYear(r.end);
    // 마지막 해만 고르면 1년을 채우려고 앞 해 겨울이 붙음(2025.12~2026.11) → 고른 해로 보여 주고 자료 끝 달을 알림
    if (r.end === LAST && count(r.start, r.end) === 12 && M(r.start) !== 3) return b + '년 (자료 ' + M(DATA_LAST) + '월까지)';
    return a === b ? a + '년' : a + ' – ' + b + '년';
  }
  // 상단 버튼 글자
  function label() {
    if (MODE === 'year') return yearLabel(cur());
    if (pickedDays) return dot(pickedDays.a.slice(2)) + ' – ' + dot(pickedDays.b.slice(2));   // 버튼이 길어져 로고 글자가 줄바꿈되지 않게 '25.07.08'
    return picked ? monthLabel({ start: picked.a, end: picked.b }) : monthLabel(cur());
  }
  // 화면 문구용: '최근 3년' 또는 '2018–2019년' / '2018.03–2020.02'
  function text() {
    if (!range) return '최근 3년';
    return (MODE === 'year' ? yearLabel(range) : monthLabel(picked ? { start: picked.a, end: picked.b } : range)).replace(' – ', '–');
  }
  // 메뉴 링크에 붙일 주소 조각
  function query() {
    return (range ? '&from=' + range.start + '&to=' + range.end : '') + (picked ? '&m1=' + picked.a + '&m2=' + picked.b : '') +
      (pickedDays ? '&d1=' + pickedDays.a + '&d2=' + pickedDays.b : '');
  }

  function go(r, d, dd) {   // dd: 일별 탭에서 고른 날짜 (월별이면 없음)
    var p = new URLSearchParams(location.search);
    ['from', 'to', 'd1', 'd2', 'm1', 'm2'].forEach(function (k) { p.delete(k); });
    if (r && !same(r, DEFAULT)) { p.set('from', r.start); p.set('to', r.end); }
    if (d && !(same(r, DEFAULT) && d.a === DEFAULT.start && d.b === DEFAULT.end)) { p.set('m1', d.a); p.set('m2', d.b); }
    if (d && dd) { p.set('m1', d.a); p.set('m2', d.b); p.set('d1', dd.a); p.set('d2', dd.b); }
    var season = window.JejuApp && JejuApp.season;
    if (season) p.set('season', season);
    var s = p.toString();
    try { sessionStorage.setItem(SKIP_INTRO, '1'); } catch (e) { /* 저장 못 하면 그냥 처음 애니메이션 */ }
    location.href = location.pathname + (s ? '?' + s : '');
  }

  /* ── 달력 화면 ── */
  function mount() {
    var host = document.getElementById('period');
    if (!host) return;
    host.classList.add(MODE);
    host.innerHTML =
      '<button type="button" class="period-btn" aria-haspopup="dialog" aria-expanded="false" title="분석 기간 고르기">' +
        '<svg class="ic"><use href="#i-cal"/></svg><span class="pl"></span><svg class="ic chev"><use href="#i-chev"/></svg></button>' +
      // .card 를 쓰지 않음: 메인의 '.intro .card' 등장 애니메이션(0.9초 늦게 나타남)이 달력에도 걸려서
      '<div class="period-pop" role="dialog" aria-label="분석 기간 고르기" hidden></div>';
    var btn = host.querySelector('.period-btn'), pop = host.querySelector('.period-pop');
    btn.querySelector('.pl').textContent = label();

    // 고르는 중인 값: 연도 달력이면 연도(숫자), 월별 탭이면 달('2025-07'), 일별 탭이면 날짜('2025-07-08'). b 가 null 이면 끝을 고르는 중
    // tab: 'month'(월별, 기본) | 'day'(일별) · view: 월별 탭에서 보고 있는 해(숫자) · dview: 일별 탭에서 보고 있는 달 · menu: 일별 탭 연·월 목록
    var sel, hover, view, dview, menu, tab;

    function reset() {
      var r = cur();
      hover = null; menu = null;
      if (MODE === 'year') { sel = { a: seasonYear(r.start), b: seasonYear(r.end) }; view = null; return; }
      tab = pickedDays ? 'day' : 'month';
      if (pickedDays) sel = { a: pickedDays.a, b: pickedDays.b };
      else sel = picked ? { a: picked.a, b: picked.b } : { a: r.start, b: r.end > DATA_LAST ? DATA_LAST : r.end };
      syncView();
    }
    function syncView() {
      var b = String(sel.b != null ? sel.b : sel.a).slice(0, 7);
      view = Y(b); dview = b;
    }
    // 탭을 바꾸면 지금 고른 기간을 그대로 옮김 (달 ↔ 그 달 1일 ~ 마지막 날)
    function switchTab(t) {
      if (t === tab) return;
      var a = sel.a, b = sel.b != null ? sel.b : sel.a;
      sel = t === 'day' ? { a: a.slice(0, 7) + '-01', b: endDay(b.slice(0, 7)) } : { a: a.slice(0, 7), b: b.slice(0, 7) };
      tab = t; hover = null; menu = null; syncView();
    }
    // 지금 고른 값(끝을 고르는 중이면 마우스가 올라간 곳까지)으로 계산한 기간
    // 일별 탭: a·b 는 날짜, ma·mb 는 그 날짜가 속한 달 (계산은 달로)
    function preview() {
      var b = sel.b != null ? sel.b : (hover != null ? hover : sel.a);
      if (MODE === 'year') return fromYears(sel.a, b);
      var x = sel.a < b ? [sel.a, b] : [b, sel.a], ma = x[0].slice(0, 7), mb = x[1].slice(0, 7);
      return { r: normalize(ma, mb), a: x[0], b: x[1], ma: ma, mb: mb };
    }

    function cell(cls, attr, txt, off) {
      return '<button type="button" class="pp-c' + cls + '" ' + attr + (off ? ' disabled' : '') + '>' + txt + '</button>';
    }

    function renderYear() {
      var r = preview(), lo = Math.min(sel.a, sel.b != null ? sel.b : (hover != null ? hover : sel.a)), hi = Math.max(sel.a, sel.b != null ? sel.b : (hover != null ? hover : sel.a));
      var g = '<div class="pp-title">연도 고르기 <small>계절연도 · 봄(3월) ~ 이듬해 겨울(2월)</small></div><div class="pp-grid years">';
      for (var y = Y_FIRST; y <= Y_LAST; y++) {
        g += cell((y >= lo && y <= hi ? ' in' : '') + (y === lo ? ' s' : '') + (y === hi ? ' e' : '') + (y === sel.a || y === sel.b ? ' picked' : ''), 'data-pick="' + y + '"', y);
      }
      return { grid: g + '</div>', sum: '<b>' + yearLabel(r) + '</b><span>계산 기간 ' + monthLabel(r) + ' · ' +
        (sel.b == null ? '끝 연도를 누르세요' : '연도를 누르면 다시 고릅니다') + '</span>', r: r };
    }

    function renderMonth() {
      var p = preview();
      var head = '<div class="pp-head">' +
        '<button type="button" class="pp-nav" data-y="-1" aria-label="이전 해"' + (view <= Y_FIRST ? ' disabled' : '') + '>‹</button>' +
        '<span class="pp-ym"><b>' + view + '년</b></span>' +
        '<button type="button" class="pp-nav" data-y="1" aria-label="다음 해"' + (view >= Y_LAST ? ' disabled' : '') + '>›</button></div>';
      var g = '<div class="pp-grid months range">';
      for (var m = 1; m <= 12; m++) {
        var k = ym(view, m);
        g += cell((k >= p.a && k <= p.b ? ' in' : '') + (k === p.a ? ' s' : '') + (k === p.b ? ' e' : '') + (k === sel.a || k === sel.b ? ' picked' : ''),
          'data-pick="' + k + '"', m + '월', k < DATA_FIRST || k > DATA_LAST);
      }
      g += '</div>';
      return { head: head, grid: g, r: p.r, sum: '<b>' + dot(p.a) + ' – ' + dot(p.b) + '</b><span>' + count(p.a, p.b) + '개월 · ' +
        (sel.b == null ? '끝 달을 누르세요 (다른 해는 ‹ ›)' : '달을 누르면 다시 고릅니다') + '</span>' };
    }

    // 일별 탭: 연·월을 고르고(‹ › 또는 연·월 글자) 시작일 → 종료일
    function renderDay() {
      var p = preview(), vy = Y(dview), vm = M(dview);
      var head = '<div class="pp-head">' +
        '<button type="button" class="pp-nav" data-m="-1" aria-label="이전 달"' + (dview <= DATA_FIRST ? ' disabled' : '') + '>‹</button>' +
        '<span class="pp-ym"><button type="button" class="pp-year" data-menu="year" aria-expanded="' + (menu === 'year') + '">' + vy + '년 <svg class="ic"><use href="#i-chev"/></svg></button>' +
        '<button type="button" class="pp-year" data-menu="month" aria-expanded="' + (menu === 'month') + '">' + vm + '월 <svg class="ic"><use href="#i-chev"/></svg></button></span>' +
        '<button type="button" class="pp-nav" data-m="1" aria-label="다음 달"' + (dview >= DATA_LAST ? ' disabled' : '') + '>›</button></div>';
      var g;
      if (menu === 'year') {
        g = '<div class="pp-grid years">';
        for (var y = Y_FIRST; y <= Y_LAST; y++) g += cell(y === vy ? ' on' : '', 'data-year="' + y + '"', y + '년');
        g += '</div>';
      } else if (menu === 'month') {
        g = '<div class="pp-grid months">';
        for (var m = 1; m <= 12; m++) { var k = ym(vy, m); g += cell(m === vm ? ' on' : '', 'data-month="' + k + '"', m + '월', k < DATA_FIRST || k > DATA_LAST); }
        g += '</div>';
      } else {
        g = '<div class="pp-week">' + WEEK.map(function (w) { return '<span>' + w + '</span>'; }).join('') + '</div><div class="pp-grid days">';
        var first = new Date(vy, vm - 1, 1).getDay(), n = lastDay(dview);
        for (var i = 0; i < first; i++) g += '<span></span>';
        for (var d = 1; d <= n; d++) {
          var day = dview + '-' + pad(d), wd = (first + d - 1) % 7;
          g += cell((day >= p.a && day <= p.b ? ' in' : '') + (day === p.a ? ' s' : '') + (day === p.b ? ' e' : '') + (day === sel.a || day === sel.b ? ' picked' : '') +
            (wd === 0 ? ' sun' : wd === 6 ? ' sat' : ''), 'data-pick="' + day + '"', d, day < DAY_FIRST || day > DAY_LAST);
        }
        g += '</div>';
      }
      return { head: head, grid: g, r: p.r, sum: '<b>' + dot(p.a) + ' – ' + dot(p.b) + '</b><span>' + days(p.a, p.b) + '일 · ' +
        (sel.b == null ? '종료일을 누르세요 (다른 달은 ‹ › 또는 연·월을 눌러 이동)' : '날짜를 누르면 다시 고릅니다') + '</span>' +
        '<span class="pp-calc">계산은 달 단위 <b>' + dot(p.ma) + ' – ' + dot(p.mb) + '</b></span>' };
    }

    function render() {
      var v = MODE === 'year' ? renderYear() : tab === 'day' ? renderDay() : renderMonth();
      var tabs = MODE === 'year' ? '' : '<div class="pp-tabs" role="tablist">' +
        [['month', '월별'], ['day', '일별']].map(function (t) {
          return '<button type="button" role="tab" data-tab="' + t[0] + '" aria-selected="' + (tab === t[0]) + '"' + (tab === t[0] ? ' class="on"' : '') + '>' + t[1] + '</button>';
        }).join('') + '</div>';
      pop.innerHTML = tabs + (v.head || '') + v.grid +
        '<div class="pp-sum">' + v.sum + '</div>' +
        '<p class="pp-note">' + (MODE === 'year'
          ? '연도 하나 = 그해 봄(3월)부터 이듬해 겨울(2월)까지 · 자료 2020.01 – 2026.10 · 코로나 2020–2023. 달 단위는 메뉴 페이지(언제 왐서 등)의 월 달력에서 고를 수 있어요.'
          : tab === 'day'
            ? '자료는 월별(2020.01 – 2026.10)이라 고른 날짜가 속한 달의 자료로 계산해요 · 코로나 2020–2023.'
            : '자료는 월별(2020.01 – 2026.10)만 있어요 · 코로나 2020–2023. 고른 달 안의 자료만 써요.') + '</p>' +
        '<div class="pp-pre">' + PRESETS.map(function (p, i) {
          var on = MODE === 'year' ? same(fromYears(p.y[0], p.y[1]), v.r) : sel.b != null && sel.a.slice(0, 7) === p.m[0] && sel.b.slice(0, 7) === p.m[1];
          return '<button type="button" data-pre="' + i + '"' + (on ? ' class="on"' : '') + '>' + p.label + '</button>';
        }).join('') + '</div>' +
        '<div class="pp-act"><button type="button" class="pp-cancel">닫기</button>' +
        '<button type="button" class="pp-ok"' + (sel.b != null ? '' : ' disabled') + '>적용</button></div>';
    }

    function open(v) {
      pop.hidden = !v;
      btn.setAttribute('aria-expanded', v);
      host.classList.toggle('open', v);
      if (v) { reset(); render(); }
    }

    btn.addEventListener('click', function () { open(pop.hidden); });
    pop.addEventListener('click', function (e) {
      var t = e.target.closest('button');
      if (!t || t.disabled) return;
      var ds = t.dataset;
      if (ds.tab) { switchTab(ds.tab); }
      else if (ds.y) { view = Math.min(Y_LAST, Math.max(Y_FIRST, view + +ds.y)); }
      else if (ds.m) { dview = add(dview, +ds.m); menu = null; }
      else if (ds.menu) { menu = menu === ds.menu ? null : ds.menu; }
      else if (ds.year) { dview = ym(+ds.year, M(dview)); if (dview > DATA_LAST) dview = DATA_LAST; if (dview < DATA_FIRST) dview = DATA_FIRST; menu = 'month'; }
      else if (ds.month) { dview = ds.month; menu = null; }
      else if (ds.pick) {
        var v = MODE === 'year' ? +ds.pick : ds.pick;
        if (sel.b != null) sel = { a: v, b: null };                    // 새로 고르기 시작
        else { sel = sel.a <= v ? { a: sel.a, b: v } : { a: v, b: sel.a }; hover = null; }   // 끝
      }
      else if (ds.pre) {
        var pre = PRESETS[+ds.pre];
        if (MODE === 'year') sel = { a: pre.y[0], b: pre.y[1] };
        else if (tab === 'day') { sel = { a: pre.m[0] + '-01', b: endDay(pre.m[1]) }; menu = null; syncView(); }
        else { sel = { a: pre.m[0], b: pre.m[1] }; syncView(); }
      }
      else if (t.classList.contains('pp-cancel')) { open(false); btn.focus(); return; }
      else if (t.classList.contains('pp-ok')) {
        if (MODE === 'year') go(preview(), null);
        else if (tab === 'day') { var pd = preview(); go(pd.r, { a: pd.ma, b: pd.mb }, { a: pd.a, b: pd.b }); }
        else { var p = preview(); go(p.r, { a: p.a, b: p.b }); }
        return;
      }
      render();
    });
    // 끝을 고르는 동안 마우스를 올린 곳까지 미리 보여 줌
    pop.addEventListener('mouseover', function (e) {
      var t = e.target.closest('[data-pick]');
      if (sel.b != null || !t) return;
      var v = MODE === 'year' ? +t.dataset.pick : t.dataset.pick;
      if (v !== hover) { hover = v; render(); }
    });
    // 바깥을 누르면 닫힘 (composedPath: 달력 안 버튼은 누르는 순간 다시 그려져서 e.target 이 화면에서 빠지기 때문)
    document.addEventListener('click', function (e) { if (!pop.hidden && e.composedPath().indexOf(host) < 0) open(false); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !pop.hidden) { open(false); btn.focus(); } });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mount); else mount();

  return {
    get range() { return range; },     // null = 기본(최근 3년), 아니면 { start: '2018-03', end: '2020-02' } (계산 기간)
    get picked() { return picked; },   // 고른 달 { a: '2024-03', b: '2025-02' } 또는 null (일별 탭이면 그 날짜가 속한 달)
    get days() { return pickedDays; }, // 일별 탭에서 고른 날짜 { a: '2025-07-08', b: '2025-09-20' } 또는 null
    DEFAULT: DEFAULT,
    FIRST: FIRST, LAST: LAST,          // 자료 전체 기간 (2020-01 ~ 2026-10)
    mode: MODE,
    label: label,
    text: text,
    query: query
  };
})();
