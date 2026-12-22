/* 다음 3개월 입도객 예측 (메인) — 2026-12-21 홍미경
   · 히어로의 계절 칩 옆 [다음 3개월 예측] 버튼 → 가운데에 예측 상자가 열림
   · 오늘 기준 다음 달부터 3개월 (2026-12-22): 입도객 통계가 늦게 나와 DB 마지막 달 ~ 이번 달은 '통계 발표 전'(pending) 줄로 따로
   · 달별 카드 3장: 전체 예측 · 작년 같은 달 대비 · 정확도(%) · 80% 범위 + 내국인 · 외국인
   · 아래 차트: 최근 12개월 실제(선) + 지난 예측(점) + 앞으로 3개월 예측(점선 · 범위 띠). 전체/내국인/외국인 바꾸기
   · 데이터: /api/forecast/visitors (백엔드 routers/forecast.py — 층 구조 · ORM 본보기)
       정확도 = 100 − 최근 12개월을 같은 거리(1·2·3개월 앞)에서 예측해 본 평균 오차(%)
   · 날씨(2026-12-22): 카드 아래 평년 날씨 · 이미 시작된 달의 실제 날씨(기상청 ASOS) · 기상청 3개월 전망 · 날씨 시나리오(d.weather)
   · 서버가 꺼져 있거나 오류가 나면 forecast_example.js 의 예시값(저장해 둔 실제 응답)을 '예시값' 표시와 함께 보여 줌 (2026-12-22 팀 결정: 오류 때는 예시값)
     예시 파일도 없으면 안내만 보여 줌 */
(function () {
  var hero = document.querySelector('.hero');
  if (!hero) return;

  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };
  var man = function (n) { return (n / 10000).toFixed(1) + '만'; };
  var mon = function (ym) { return +ym.slice(5) + '월'; };
  var ymText = function (ym) { return ym.slice(0, 4) + '년 ' + mon(ym); };
  var pct = function (v) { return v == null ? '--' : (v > 0 ? '+' : '') + v.toFixed(1) + '%'; };
  var SEASON_KEY = { 봄: 'spring', 여름: 'summer', 가을: 'autumn', 겨울: 'winter' };

  /* ── 버튼 (계절 칩 옆) ── */
  var chip = hero.querySelector('.chip');
  var btn = document.createElement('button');
  btn.type = 'button'; btn.className = 'fc-open';
  btn.setAttribute('aria-haspopup', 'dialog');
  btn.innerHTML = '<svg class="ic"><use href="#i-chart"/></svg>다음 3개월 예측<svg class="ic"><use href="#i-arrow"/></svg>';
  var row = document.createElement('div');
  row.className = 'hero-top';
  chip.parentNode.insertBefore(row, chip);
  row.appendChild(chip); row.appendChild(btn);

  /* ── 상자 ── */
  var wrap = document.createElement('div');
  wrap.className = 'fc-wrap'; wrap.hidden = true;
  wrap.innerHTML = '<section class="fc-box" role="dialog" aria-modal="true" aria-labelledby="fcTitle"><button type="button" class="fc-x" aria-label="닫기">×</button><div class="fc-body"></div></section>';
  document.body.appendChild(wrap);
  var body = wrap.querySelector('.fc-body');
  var data = null, loading = null, kind = 0, demo = false;   // demo: 예시값으로 그리는 중   // kind: 차트에 그릴 구분 (0 전체 · 1 내국인 · 2 외국인)

  function open() {
    wrap.hidden = false; btn.setAttribute('aria-expanded', 'true');
    document.documentElement.classList.add('fc-lock');
    if (data) draw(); else load();
    wrap.querySelector('.fc-x').focus();
  }
  function close() {
    if (wrap.hidden) return;
    wrap.hidden = true; btn.setAttribute('aria-expanded', 'false');
    document.documentElement.classList.remove('fc-lock');
    btn.focus();
  }
  btn.addEventListener('click', open);
  wrap.addEventListener('click', function (e) {
    if (e.target === wrap || e.target.closest('.fc-x')) close();
    var k = e.target.closest('[data-kind]');
    if (k) { kind = +k.dataset.kind; draw(); }
  });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') close(); });

  function load() {
    body.innerHTML = '<h3 id="fcTitle">다음 3개월 입도객 예측</h3><p class="fc-msg"><span class="sd-spin"></span>최근 자료로 예측을 계산하는 중…</p>';
    if (loading) return;
    loading = JejuAPI.get('/api/forecast/visitors', { ahead: 3 }).then(function (d) {
      data = d; loading = null; if (!wrap.hidden) draw();
    }, function (err) {
      loading = null;
      if (window.JEJU_FORECAST_EXAMPLE) {   // 오류 때는 예시값 (화면에 '예시값' 표시)
        console.warn('[forecast] API 연결 실패 → forecast_example.js 예시값으로 그림', err);
        data = window.JEJU_FORECAST_EXAMPLE; demo = true;
        if (!wrap.hidden) draw();
        return;
      }
      body.innerHTML = '<h3 id="fcTitle">다음 3개월 입도객 예측</h3><p class="fc-msg"><b>예측을 불러오지 못했습니다.</b> ' +
        esc(err && err.detail ? err.detail : '백엔드 서버(127.0.0.1:8000)를 켜면 예측이 나옵니다.') + '</p><code class="fc-code">/api/forecast/visitors</code>';
    });
  }

  /* ── 그리기 ── */
  function accBar(a) {
    return '<span class="fc-acc"><span>정확도</span><b>' + a.toFixed(1) + '%</b><i><b style="width:' + Math.max(0, Math.min(100, (a - 50) * 2)) + '%"></b></i></span>';
  }
  function yoy(m) {
    if (m.yoy_pct == null) return '';
    return '<span class="fc-yoy ' + (m.yoy_pct >= 0 ? 'up' : 'down') + '">작년 ' + mon(m.year_month) + '보다 ' + pct(m.yoy_pct) + '</span>';
  }

  /* 날씨 칸 — 평년 · 실제(이미 시작된 달) · 기상청 전망 · 시나리오 */
  function wxLine(w) {
    return (w.temp_c == null ? '' : w.temp_c.toFixed(1) + '℃ · ') + '비 ' + w.rain_days.toFixed(1) + '일 · ' + Math.round(w.rain_mm) + 'mm';
  }
  function wx(ym, total) {
    var W = data.weather && data.weather.months.filter(function (w) { return w.year_month === ym; })[0];
    if (!W) return '';
    var NAME = { rainy: '비 온 날 많았음', strong_wind: '강풍', heat: '폭염' };
    var h = '<div class="fc-wx"><div class="fc-wxr"><span>평년</span><b>' + wxLine(W.normal) + '</b></div>';
    var o = W.observed;
    if (o) {
      var hap = (W.happened || []).filter(function (n) { return W.scenarios.some(function (s) { return s.condition === n; }); });
      h += '<div class="fc-wxr obs"><span>' + (o.complete ? '실제' : '실제 1~' + o.days + '일') + '</span><b>' + wxLine(o) + '</b>' +
        (o.complete ? (hap.length ? hap.map(function (n) { return '<em class="down">' + NAME[n] + '</em>'; }).join('') : '<em>평소 날씨</em>') : '') + '</div>';
    }
    var ol = W.outlook;   // 기상청 3개월 전망 (kma_outlook.json 에 적었을 때만 보임)
    if (ol) h += '<div class="fc-wxr"><span>기상청 전망</span><b>' +
      (ol.temp ? '기온 ' + esc(ol.temp) + ' ' + ol.temp_prob[ol.temp] + '%' : '') + (ol.temp && ol.rain ? ' · ' : '') +
      (ol.rain ? '강수 ' + esc(ol.rain) + ' ' + ol.rain_prob[ol.rain] + '%' : '') + '</b></div>';
    if (W.scenarios.length) {
      h += '<ul class="fc-scn">' + W.scenarios.map(function (s) {
        return '<li title="' + esc(s.label) + ' — 2024년 이후 그런 달 ' + s.effect_months + '번의 평균 효과"><span>' + esc(s.short) + '이면</span><b>' + man(s.predicted) + '</b><em class="' +
          (s.effect_pct >= 0 ? 'up' : 'down') + '">' + pct(s.effect_pct) + '</em><small>' + esc(s.chance) + '</small></li>';
      }).join('') + '</ul>';
    }
    if (W.adjusted != null && W.adjusted !== total.predicted) {
      h += '<div class="fc-wxr adj"><span>실제 날씨 반영</span><b>' + man(W.adjusted) + '</b></div>';
    }
    return h + '</div>';
  }

  // 카드 = 오늘 기준 다음 달부터 (pending 이 아닌 달)
  function cardIdx() {
    return data.items[0].months.map(function (m, i) { return m.pending ? -1 : i; }).filter(function (i) { return i >= 0; });
  }
  function card(i) {
    var t = data.items[0].months[i], dom = data.items[1].months[i], fo = data.items[2].months[i];
    var sub = function (name, m) {
      return '<li><span>' + name + '</span><b>' + man(m.predicted) + '</b><em class="' + (m.yoy_pct >= 0 ? 'up' : 'down') + '">' + pct(m.yoy_pct) +
        '</em><small>정확도 ' + m.accuracy_pct.toFixed(1) + '%</small></li>';
    };
    return '<article class="fc-card" data-s="' + SEASON_KEY[t.season] + '">' +
      '<div class="fc-tag"><span>' + (t.months_from_now === 1 ? '다음 달' : t.months_from_now + '개월 뒤') + '</span><span class="fc-season">' + t.season + '</span></div>' +
      '<div class="fc-ym">' + ymText(t.year_month) + '</div>' +
      '<div class="fc-big">' + man(t.predicted) + '<small>명</small></div>' +
      yoy(t) + accBar(t.accuracy_pct) +
      '<div class="fc-range">80% 확률로 <b>' + man(t.low) + ' ~ ' + man(t.high) + '</b></div>' +
      '<ul class="fc-sub">' + sub('내국인', dom) + sub('외국인', fo) + '</ul>' + wx(t.year_month, t) + '</article>';
  }

  // 최근 12개월 실제 + 지난 1개월 앞 예측 + 앞으로 3개월 예측(범위)
  function chart(item) {
    var past = item.months[0].backtest, fut = item.months;
    var W = 760, H = 190, L = 46, R = 34, T = 14, B = 30;
    var all = past.map(function (r) { return r.actual; }).concat(past.map(function (r) { return r.predicted; }), fut.map(function (m) { return m.low; }), fut.map(function (m) { return m.high; }));
    var lo = Math.min.apply(null, all), hi = Math.max.apply(null, all), pad = (hi - lo) * 0.12;
    lo -= pad; hi += pad;
    var n = past.length + fut.length;
    var x = function (i) { return L + (W - L - R) * i / (n - 1); };
    var y = function (v) { return T + (H - T - B) * (1 - (v - lo) / (hi - lo)); };
    var pts = function (arr, off, key) { return arr.map(function (r, i) { return x(i + off).toFixed(1) + ',' + y(r[key]).toFixed(1); }).join(' '); };
    var g = '';
    // 가로 눈금 4개
    for (var k = 0; k <= 3; k++) {
      var v = lo + (hi - lo) * k / 3;
      g += '<line class="fc-grid" x1="' + L + '" x2="' + (W - R) + '" y1="' + y(v) + '" y2="' + y(v) + '"/><text class="fc-axis" x="' + (L - 6) + '" y="' + (y(v) + 4) + '" text-anchor="end">' + man(v) + '</text>';
    }
    // 예측 구간 배경 + 범위 띠
    var x0 = x(past.length - 1);
    g += '<rect class="fc-zone" x="' + x0 + '" y="' + T + '" width="' + (W - R - x0) + '" height="' + (H - T - B) + '"/>';
    var last = past[past.length - 1];
    var band = [x0 + ',' + y(last.actual)].concat(fut.map(function (m, i) { return x(past.length + i) + ',' + y(m.high); }))
      .concat(fut.slice().reverse().map(function (m, i) { return x(past.length + fut.length - 1 - i) + ',' + y(m.low); })).join(' ');
    g += '<polygon class="fc-band" points="' + band + '"/>';
    g += '<polyline class="fc-actual" points="' + pts(past, 0, 'actual') + '"/>';
    g += '<polyline class="fc-pred" points="' + x0 + ',' + y(last.actual) + ' ' + pts(fut, past.length, 'predicted') + '"/>';
    past.forEach(function (r, i) {
      g += '<circle class="fc-old" cx="' + x(i) + '" cy="' + y(r.predicted) + '" r="3"><title>' + ymText(r.year_month) + ' 예측 ' + man(r.predicted) + ' · 실제 ' + man(r.actual) + ' (오차 ' + pct(r.error_pct) + ')</title></circle>';
      g += '<circle class="fc-dot" cx="' + x(i) + '" cy="' + y(r.actual) + '" r="3.2"><title>' + ymText(r.year_month) + ' 실제 ' + man(r.actual) + '</title></circle>';
    });
    fut.forEach(function (m, i) {
      var cx = x(past.length + i), cy = y(m.predicted);
      g += '<circle class="fc-next" cx="' + cx + '" cy="' + cy + '" r="5"><title>' + ymText(m.year_month) + ' 예측 ' + man(m.predicted) + ' (80% 범위 ' + man(m.low) + '~' + man(m.high) + ')</title></circle>';
      g += '<text class="fc-lbl" x="' + cx + '" y="' + (cy - 11) + '" text-anchor="middle">' + man(m.predicted) + '</text>';
    });
    past.concat(fut).forEach(function (r, i) {
      if (i % 2 && i < past.length) return;   // 지난 달 글자는 한 칸 건너
      g += '<text class="fc-axis' + (i >= past.length ? ' fut' : '') + '" x="' + x(i) + '" y="' + (H - 9) + '" text-anchor="middle">' + (r.year_month.slice(5) === '01' ? r.year_month.slice(2, 4) + '.' : '') + mon(r.year_month) + '</text>';
    });
    g += '<text class="fc-axis fut" x="' + ((x0 + W - R) / 2) + '" y="' + (T + 12) + '" text-anchor="middle">예측</text>';
    return '<svg class="fc-chart" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + esc(item.visitor_type) + ' 최근 12개월 실제와 앞으로 3개월 예측">' + g + '</svg>';
  }

  // 통계 발표 전 달 (DB 마지막 달 ~ 이번 달) — 예측값이라 카드와 따로 한 줄
  function pendingLine() {
    var ms = data.items[0].months.filter(function (m) { return m.pending; });
    if (!ms.length) return '';
    return '<div class="fc-pend"><b>통계 발표 전</b>' + ms.map(function (m) {
      return '<span>' + ymText(m.year_month) + ' <em>' + man(m.predicted) + '</em> 예측</span>';
    }).join('') + '<small>입도객 통계가 2개월쯤 늦게 나와 아직 실제 값이 없어요</small></div>';
  }

  function draw() {
    var d = data, item = d.items[kind], m1 = d.target_months[0], m3 = d.target_months[d.target_months.length - 1];
    var td = d.today.slice(5).replace('-', '.');
    var tabs = d.items.map(function (it, i) {
      return '<button type="button" data-kind="' + i + '"' + (i === kind ? ' class="on" aria-pressed="true"' : ' aria-pressed="false"') + '>' + esc(it.visitor_type) + '</button>';
    }).join('');
    body.innerHTML =
      (demo ? '<p class="fc-demo"><b>예시값</b>서버에 연결되지 않아 ' + d.today.replace(/-/g, '.') + '에 저장해 둔 예측을 보여 줍니다 · backend 서버를 켜고 새로고침하면 오늘 기준으로 다시 계산돼요</p>' : '') +
      '<small class="fc-kicker">' + (demo ? '예시값 · ' : '') + '오늘(' + td + ') 기준 · ' + d.base_month.replace('-', '.') + '까지 자료로 계산 · 통계 예측</small>' +
      '<h3 id="fcTitle">다음 3개월 입도객 예측 <span>' + m1.replace('-', '.') + ' – ' + m3.replace('-', '.') + '</span></h3>' +
      pendingLine() +
      '<div class="fc-cards">' + cardIdx().map(card).join('') + '</div>' +
      '<div class="fc-chead"><b>최근 12개월 실제 · 통계 발표 전 + 앞으로 3개월 예측</b><span class="fc-seg" role="group" aria-label="구분">' + tabs + '</span></div>' +
      chart(item) +
      '<div class="fc-legend"><span><i class="l-act"></i>실제</span><span><i class="l-old"></i>그 달을 한 달 전에 예측했던 값</span><span><i class="l-pred"></i>예측</span><span><i class="l-band"></i>80% 범위</span></div>' +
      '<p class="fc-note"><b>읽는 법</b> · 오늘 기준 다음 달부터 3개월. 입도객 통계가 늦게 나와 실제로는 마지막 자료(' + d.base_month.replace('-', '.') + ')에서 ' +
      d.items[0].months[cardIdx()[0]].months_ahead + '~' + d.items[0].months[cardIdx()[cardIdx().length - 1]].months_ahead + '개월 뒤를 예측합니다. ' +
      '· 정확도 = 100 − 최근 12개월을 같은 방법·같은 거리로 예측해 본 평균 오차. 멀리 볼수록 낮아집니다. ' +
      '· 80% 범위 = 실제 값이 10번 중 8번 들어간 폭. ' +
      '· 방법: ' + d.items.map(function (it) { return it.visitor_type + ' ' + esc(it.method); }).join(', ') + ' (따로 예측해서 내국인 + 외국인이 전체와 조금 다를 수 있음). ' +
      '· 실제 자료가 아니라 통계로 계산한 값이며, 새 달 자료가 들어오면 자동으로 다시 계산됩니다.' +
      (d.weather ? ' <b>날씨</b> · 평년 = 최근 10년 같은 달 평균(관측소 4곳), 실제 = 기상청 관측(ASOS). ' +
        '시나리오 = 그런 날씨였던 달에 전체 입도객이 평소보다 달랐던 만큼(' + esc(d.weather.effect_basis || '') + ')을 예측에 곱한 참고값 — 효과가 1~2%로 작아 80% 범위 안입니다. ' +
        '10년 중 절반 넘게 그랬던 날씨(겨울 강풍 등)는 그 달의 보통이라 뺐습니다.' : '') + '</p>';
  }
})();
