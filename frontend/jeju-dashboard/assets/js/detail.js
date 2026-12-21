/* 메인 오른쪽 카드를 누르면 자세한 내용 — 2026-12-21 홍미경
   · 큰 카드(제주 · 계절 평균): 날씨 영향 · 달별 구성 · 연도별 추이
   · 관광지 카드(검색 Top 3): 그 장소의 계절별 · 연령대별 순위, 해수욕장이면 이용객
   · 데스크톱: 카드 왼쪽에 유리 상자 하나로 열림 (한 번에 하나) / 모바일: 누른 카드 바로 아래에 펼쳐짐
   · 관광지 카드에 어떤 장소가 들어 있는지는 main.js 가 카드의 data-name · data-kind 로 알려 줌
   · 큰 카드의 달별 숫자는 main.js 가 계산한 값(JejuMain.ready)을 그대로 씀
   · 데이터 (API 호출은 JejuAPI.get 으로만, 기간 달력 기간은 api.js 가 자동으로 붙임)
       /api/season/weather-impact                 그 계절 비 · 많은 비 · 강풍 · 폭염 날 입도객 차이
       /api/season/summary (2018~ 전체)           그 계절 연도별 하루 평균 입도객 · 코로나 전 대비
       /api/season/spots (limit 30)               계절별 검색 순위 · 검색 수 · 계절 집중도(lift) · 코로나 전 순위
       /api/season/spots (age_group, limit 30)    연령대별 이 계절 순위
       /api/region/beaches · beaches/yearly       해수욕장이면 시설 · 연간 이용객 */
(function () {
  var D = JEJU;
  var rail = document.querySelector('.rail');
  if (!rail) return;
  var LIMIT = 30;                                         // 이 순위 안에 없으면 '30위 밖'
  var AGES = ['20대', '30대', '40대', '50대', '60대이상'];
  var ORDER = ['spring', 'summer', 'autumn', 'winter'];

  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };
  var man = function (n) { return (n / 10000).toFixed(1) + '만'; };
  var mobile = function () { return matchMedia('(max-width:860px)').matches; };

  var box = document.createElement('section');
  box.className = 'spot-detail'; box.hidden = true;
  box.setAttribute('aria-live', 'polite');
  rail.parentNode.insertBefore(box, rail.nextSibling);
  var openCard = null, seq = 0;

  // 카드를 버튼처럼: 클릭 · Enter · Space
  rail.querySelectorAll('.card.big, .card.row').forEach(function (card) {
    card.setAttribute('role', 'button'); card.setAttribute('tabindex', '0'); card.setAttribute('aria-expanded', 'false');
    card.addEventListener('click', function () { toggle(card); });
    card.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); toggle(card); } });
  });
  box.addEventListener('click', function (e) { if (e.target.closest('.sd-x')) close(); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') close(); });
  document.addEventListener('click', function (e) { if (openCard && !box.contains(e.target) && !rail.contains(e.target)) close(); });
  // 계절을 바꾸면 카드 내용이 바뀌므로 닫음
  JejuApp.onSeason(function () { close(); });

  function toggle(card) { if (openCard === card) close(); else open(card); }

  function close() {
    if (!openCard) return;
    openCard.classList.remove('on'); openCard.setAttribute('aria-expanded', 'false');
    openCard = null; box.hidden = true; seq++;
  }

  function open(card) {
    if (openCard) { openCard.classList.remove('on'); openCard.setAttribute('aria-expanded', 'false'); }
    openCard = card; card.classList.add('on'); card.setAttribute('aria-expanded', 'true');
    // 모바일은 누른 카드 바로 아래, 데스크톱은 오른쪽 카드 줄 옆
    if (mobile()) card.parentNode.insertBefore(box, card.nextSibling);
    else if (box.parentNode !== rail.parentNode) rail.parentNode.insertBefore(box, rail.nextSibling);
    box.hidden = false;
    if (card.classList.contains('big')) { openSeason(card); return; }

    var d = card.dataset, s = D.seasons[JejuApp.season], my = ++seq;
    var head = '<button type="button" class="sd-x" aria-label="닫기">×</button>' +
      '<small>' + esc(card.querySelector('small').textContent) + (d.kind ? ' · ' + esc(d.kind) : '') + '</small>' +
      '<h3>' + esc(card.querySelector('strong').textContent) + '</h3>';
    if (!d.name) {
      box.innerHTML = head + '<p class="sd-msg">서버에 연결되지 않아 예시값을 보여 주는 중이라 자세한 내용이 없습니다. backend 서버를 켜고 새로고침하세요.</p>';
      return;
    }
    box.innerHTML = head + '<p class="sd-msg"><span class="sd-spin"></span>' + esc(d.name) + ' 자료를 불러오는 중…</p>';
    load(d.name, s.ko).then(function (x) { if (my === seq) box.innerHTML = head + render(d, s, x); },
      function () { if (my === seq) box.innerHTML = head + '<p class="sd-msg">자료를 불러오지 못했습니다. 잠시 뒤 다시 눌러 주세요.</p>'; });
  }

  /* ══ 큰 카드: 제주 · 계절 평균 ══ */
  function openSeason(card) {
    var key = JejuApp.season, s = D.seasons[key], my = ++seq;
    var head = '<button type="button" class="sd-x" aria-label="닫기">×</button>' +
      '<small>' + esc(card.querySelector('#kLabel').textContent) + ' · ' + esc(JejuPeriod.range ? JejuPeriod.text() : '최근 3년') + '</small>' +
      '<h3>' + s.ko + ' 자세히 보기</h3>';
    box.innerHTML = head + '<p class="sd-msg"><span class="sd-spin"></span>' + s.ko + ' 자료를 불러오는 중…</p>';
    JejuMain.ready.then(function (B) {
      if (!B.live) throw new Error('demo');
      return Promise.all([
        B,
        JejuAPI.get('/api/season/weather-impact', { season: s.ko }).then(null, function () { return null; }),
        // 연도별 추이는 고른 기간과 상관없이 전체를 받고, 고른 기간만 강조
        JejuAPI.get('/api/season/summary', { season: s.ko, start: JejuPeriod.FIRST, end: JejuPeriod.LAST }).then(null, function () { return null; })
      ]);
    }).then(function (r) {
      if (my === seq) box.innerHTML = head + weatherPart(s, r[1]) + monthPart(s, r[0]) + yearPart(key, s, r[0], r[2]);
    }, function (e) {
      if (my !== seq) return;
      box.innerHTML = head + '<p class="sd-msg">' + (e && e.message === 'demo'
        ? '서버에 연결되지 않아 예시값을 보여 주는 중이라 자세한 내용이 없습니다. backend 서버를 켜고 새로고침하세요.'
        : '자료를 불러오지 못했습니다. 잠시 뒤 다시 눌러 주세요.') + '</p>';
    });
  }

  // ① 날씨 영향: 같은 연·월·요일 평균과 비교해 그런 날 입도객이 몇 % 다른지
  function weatherPart(s, w) {
    var h = '<h4>' + s.ko + ' 날씨 영향 <small>그런 날 입도객, 다른 날보다</small></h4>';
    if (!w || !w.conditions || !w.conditions.length) return h + '<p class="sd-msg">자료를 불러오지 못했습니다.</p>';
    // 그 계절에 그런 날이 하루도 없으면(예: 겨울 폭염) difference_pct 가 null → '없음'
    var max = Math.max.apply(null, w.conditions.map(function (c) { return c.difference_pct == null ? 0 : Math.abs(c.difference_pct); })) || 1;
    h += '<div class="sd-diverge">' + w.conditions.map(function (c) {
      var v = c.difference_pct, few = c.days < 10;
      if (v == null) return '<div class="few"><span>' + esc(c.label.replace(/\s*\(.*\)$/, '')) + ' <small>' + c.days + '일</small></span><i></i><em>없음</em></div>';
      var wd = Math.abs(v) / max * 50;
      return '<div' + (few ? ' class="few"' : '') + '><span>' + esc(c.label.replace(/\s*\(.*\)$/, '')) + ' <small>' + c.days + '일</small></span>' +
        '<i><b class="' + (v < 0 ? 'neg' : 'pos') + '" style="width:' + wd + '%"></b></i>' +
        '<em>' + (v > 0 ? '+' : '') + v.toFixed(1) + '%</em></div>';
    }).join('') + '</div>';
    var worst = w.conditions.filter(function (c) { return c.days >= 10 && c.difference_pct != null; }).sort(function (a, b) { return a.difference_pct - b.difference_pct; })[0];
    h += '<p class="sd-fine">' + (worst && worst.difference_pct < 0 ? '<b>' + esc(worst.label.replace(/\s*\(.*\)$/, '')) + '</b>에 가장 많이 줄어요 · ' : '') +
      '같은 연·월·요일 평균과 비교 · 비 1mm↑ · 많은 비 30mm↑ · 강풍 20m/s↑ · 폭염 33℃↑ · 흐린 줄은 10일 미만(참고만)</p>';
    return h;
  }

  // ② 달별 구성: 그 계절 3개월의 월평균 입도객(내국인 · 외국인)과 연안 · 비연안 방문자
  function monthPart(s, B) {
    var M = B.M, ms = s.months, max = Math.max.apply(null, ms.map(function (m) { return M.tot[m - 1] || 0; })) || 1;
    var h = '<h4>' + s.ko + ' 달별 구성 <small>월평균 입도객</small></h4><div class="sd-stack">' + ms.map(function (m) {
      var t = M.tot[m - 1], f = M.fgn[m - 1];
      if (!(t > 0)) return '<div><span>' + m + '월</span><i></i><em>--</em></div>';
      return '<div><span>' + m + '월</span><i style="width:' + (t / max * 100) + '%"><b class="dom" style="flex:' + (t - f) + '"></b><b class="fgn" style="flex:' + f + '"></b></i>' +
        '<em>' + man(t) + ' <small>외국인 ' + (f / t * 100).toFixed(1) + '%</small></em></div>';
    }).join('') + '</div>';
    // 연안 · 비연안은 달마다 비율이 거의 같아서 한 줄로: 가장 많은 달만 짚음
    var cm = ms.filter(function (m) { return M.coastal[m - 1] > 0; }).sort(function (a, b) { return M.coastal[b - 1] - M.coastal[a - 1]; })[0];
    h += '<p class="sd-legend"><span class="dom"></span>내국인 <span class="fgn"></span>외국인' +
      (cm ? ' · 연안 방문자 최다 ' + cm + '월(' + Math.round(M.coastal[cm - 1] / 10000).toLocaleString('ko-KR') + '만)' : '') + '</p>';
    return h;
  }

  // ③ 연도별 추이: 2018~ 그 계절 하루 평균 입도객, 코로나 전 대비
  function yearPart(key, s, B, rows) {
    var h = '<h4>' + s.ko + ' 연도별 추이 <small>하루 평균 입도객</small></h4>';
    if (!rows || !rows.length) return h + '<p class="sd-msg">자료를 불러오지 못했습니다.</p>';
    // 고른 기간 안에 그 해의 이 계절 첫 달이 들어 있으면 강조 (기본은 최근 3년 연도)
    var r = JejuPeriod.range, first = s.months[0];
    var inRange = function (y) {
      var ym = y + '-' + (first < 10 ? '0' : '') + first;
      return r ? ym >= r.start && ym <= r.end : y >= B.recent[0] && y <= B.recent[1];
    };
    var picked = rows.filter(function (x) { return inRange(x.season_year); }).map(function (x) { return x.season_year; });
    var max = Math.max.apply(null, rows.map(function (x) { return x.per_day; })) || 1, base = key === 'winter' ? 2018 : 2019;
    var full = rows.filter(function (x) { return !x.is_partial; }), last = full[full.length - 1];
    if (last) h += '<p class="sd-note sd-top">' + last.season_year + ' ' + s.ko + ' 하루 평균 <b>' + last.per_day.toLocaleString('ko-KR') + '명</b> — 코로나 전(' + base + ' ' + s.ko + ') 대비 <b>' + (100 + last.vs_2019_pct).toFixed(1) + '%</b>' +
      (last.vs_prev_pct != null ? ', 전년보다 ' + (last.vs_prev_pct > 0 ? '+' : '') + last.vs_prev_pct.toFixed(1) + '%' : '') + '</p>';
    h += '<div class="sd-cols sd-years">' + rows.map(function (x) {
      var on = inRange(x.season_year);
      return '<div class="' + (on ? 'on' : '') + (x.season_year === base ? ' base' : '') + '"><em>' + (x.per_day / 10000).toFixed(1) + (x.is_partial ? '*' : '') + '</em>' +
        '<i><b style="height:' + (x.per_day / max * 100) + '%"></b></i><span>' + String(x.season_year).slice(2) + '</span></div>';
    }).join('') + '</div>';
    h += '<p class="sd-fine">만 명 · 색 막대 = 고른 기간(' + (picked.length ? picked[0] + (picked.length > 1 ? '–' + picked[picked.length - 1] : '') : '해당 없음') + ') · 테두리 = 코로나 전' + (key === 'winter' ? ' · 겨울은 12월이 든 해' : '') +
      (rows.some(function (x) { return x.is_partial; }) ? ' · * 자료가 덜 찬 해' : '') + '</p>';
    return h;
  }

  /* ══ 관광지 카드 ══ */
  /* ── 데이터 모으기 ── */
  function find(list, name) {
    for (var i = 0; i < list.length; i++) if (list[i].name === name) return { rank: i + 1, t: list[i] };
    return null;
  }
  function beachName(name) { return /해수욕장$/.test(name) ? name.replace(/해수욕장$/, '') : null; }

  function load(name, ko) {
    var bn = beachName(name);
    return Promise.all([
      JejuAPI.get('/api/season/spots', { limit: LIMIT }),
      Promise.all(AGES.map(function (a) {
        return JejuAPI.get('/api/season/spots', { season: ko, age_group: a, limit: LIMIT }).then(function (r) { return find(r.seasons[ko].top, name); }, function () { return undefined; });
      })),
      bn ? Promise.all([JejuAPI.get('/api/region/beaches'), JejuAPI.get('/api/region/beaches/yearly', { beach_name: bn })]).then(null, function () { return null; }) : null
    ]).then(function (r) {
      var all = r[0].seasons, bySeason = {};
      ORDER.forEach(function (k) { var ko2 = D.seasons[k].ko; bySeason[k] = all[ko2] ? find(all[ko2].top, name) : null; });
      var beach = null;
      if (r[2]) {
        var info = r[2][0].filter(function (b) { return b.beach_name === bn; })[0];
        beach = { info: info, years: r[2][1].filter(function (y) { return y.visitors != null && !y.is_missing; }) };
      }
      return { seasons: bySeason, ages: r[1], beach: beach };
    });
  }

  /* ── 그리기 ── */
  function render(d, s, x) {
    var key = JejuApp.season, cur = x.seasons[key];
    var period = JejuPeriod.range ? JejuPeriod.text() : '최근 3년';
    var max = Math.max.apply(null, ORDER.map(function (k) { return x.seasons[k] ? x.seasons[k].t.search : 0; })) || 1;
    var best = ORDER.filter(function (k) { return x.seasons[k]; }).sort(function (a, b) { return x.seasons[b].t.search - x.seasons[a].t.search; })[0];

    var h = '<h4>계절별 검색 <small>' + esc(period) + ' · 내비 검색 수</small></h4><div class="sd-bars">' +
      ORDER.map(function (k) {
        var v = x.seasons[k], ko = D.seasons[k].ko;
        return '<div class="sd-bar' + (k === key ? ' cur' : '') + '"><span>' + ko + '</span>' +
          '<i><b style="width:' + (v ? v.t.search / max * 100 : 0) + '%"></b></i>' +
          '<em>' + (v ? v.rank + '위 · ' + man(v.t.search) : LIMIT + '위 밖') + '</em></div>';
      }).join('') + '</div>';
    if (best) h += '<p class="sd-note">가장 많이 찾는 계절은 <b>' + D.seasons[best].ko + '</b>' + (best === key ? ' (지금 고른 계절)' : '') + '</p>';

    if (cur) {
      var t = cur.t, lift = t.lift, items = [];
      if (lift != null) items.push(s.ko + ' 집중도 <b>' + lift.toFixed(2) + '배</b> <small>(1 = 4계절 평균)</small> — ' + (lift >= 1.5 ? s.ko + '에 특히 많이 찾는 곳' : lift >= 1.1 ? s.ko + '에 조금 더 찾는 곳' : lift <= .9 ? '다른 계절에 더 많이 찾는 곳' : '4계절 내내 비슷하게 찾는 곳'));
      // 고른 기간이 코로나 전(2020.02까지)이면 코로나 전과 비교하는 줄은 뺌
      var preCovid = JejuPeriod.range && JejuPeriod.range.end <= '2020-02';
      if (preCovid) { /* 비교 안 함 */ } else if (t.rank_2019) {
        var diff = t.rank_2019 - cur.rank;
        items.push('코로나 전(' + (key === 'winter' ? '2018' : '2019') + ' ' + s.ko + ') <b>' + t.rank_2019 + '위</b> → 지금 <b>' + cur.rank + '위</b>' + (diff ? ' (' + (diff > 0 ? '▲' : '▼') + Math.abs(diff) + ')' : ' (그대로)'));
      } else {
        items.push('코로나 전 같은 계절에는 상위권 밖 → <b>새로 뜬 곳</b>');
      }
      h += '<h4>' + s.ko + ' 특징</h4><ul class="sd-list">' + items.map(function (i) { return '<li>' + i + '</li>'; }).join('') + '</ul>';
    }

    h += '<h4>연령대별 ' + s.ko + ' 순위</h4><div class="sd-ages">' + AGES.map(function (a, i) {
      var v = x.ages[i];
      return '<div><span>' + a.replace('이상', '+') + '</span><b>' + (v === undefined ? '--' : v ? v.rank + '위' : LIMIT + '위 밖') + '</b></div>';
    }).join('') + '</div>';

    if (x.beach && x.beach.years.length) {
      var ys = x.beach.years, ymax = Math.max.apply(null, ys.map(function (y) { return y.visitors; })) || 1, info = x.beach.info;
      h += '<h4>해수욕장 이용객 <small>연간 · 개장 기간</small></h4><div class="sd-cols">' + ys.map(function (y) {
        return '<div><em>' + man(y.visitors) + (y.is_approx ? '*' : '') + '</em><i><b style="height:' + (y.visitors / ymax * 100) + '%"></b></i><span>' + y.year + '</span></div>';
      }).join('') + '</div>';
      if (info) h += '<p class="sd-note">백사장 ' + info.sand_length_m.toLocaleString('ko-KR') + 'm · 주차 ' + info.parking_spaces + '면 · 샤워장 ' + info.shower_count + '곳 · 화장실 ' + info.toilet_count + '곳</p>';
    }

    h += '<a class="sd-map" href="https://map.kakao.com/?q=' + encodeURIComponent(d.name) + '" target="_blank" rel="noopener">카카오맵에서 위치 보기 ↗</a>';
    return h;
  }
})();
