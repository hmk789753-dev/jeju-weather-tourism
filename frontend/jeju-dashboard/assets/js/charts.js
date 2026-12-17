/* ─────────────────────────────────────────────────────────────
   누게 오맨 · 무에 쓰젠 — 아래로 스크롤하는 자세한 분석용 차트 부품 (김경철)
   · 원래 화면: frontend/who_what/index.html. 이 파일은 유리 디자인에 맞춰 색만 다시 칠한 것
   · 색: 흰색(강조) · 반투명 흰색(나머지) · 계절 강조색 var(--accent)(2019 비교·선택한 것)
   · 모든 차트는 SVG 글자열을 돌려줌 → 타일 html 안에 그대로 넣음
   · 마우스를 올리면 data-tip 글자를 보여 줌 (.jc-tip)
   · 고르기 버튼(JejuCharts.chips) → JejuCharts.state[키] 를 바꾸고 같은 키의 live 영역만 다시 그림
   ───────────────────────────────────────────────────────────── */
window.JejuCharts = (function () {
  var W = '#fff', DIM = 'rgba(255,255,255,.38)', GRID = 'rgba(255,255,255,.14)', AX = 'rgba(255,255,255,.45)';
  var T2 = 'rgba(255,255,255,.78)', T3 = 'rgba(255,255,255,.6)', ACC = 'var(--accent)', INK = '#0a2233';
  var UP = '#9af0b8', DOWN = '#ffb3a3';   // 늘었다(연한 초록) · 줄었다(연한 주황빨강) — 어두운 유리 위에서 읽히는 밝은 색
  var SEASONS = ['봄', '여름', '가을', '겨울'];
  var SEASON_MONTHS = { 봄: [3, 4, 5], 여름: [6, 7, 8], 가을: [9, 10, 11], 겨울: [12, 1, 2] };

  /* ── 작은 도구 ── */
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function tip(t) { return 'data-tip="' + esc(t) + '"'; }
  function n0(v) { return v == null ? '--' : Math.round(v).toLocaleString('ko-KR'); }
  function pct(v) { if (v == null) return '--'; v = Math.round(v * 10) / 10 || 0; return (v > 0 ? '+' : '') + v.toFixed(1) + '%'; }
  function pp(v) { if (v == null) return '--'; v = Math.round(v * 10) / 10 || 0; return (v > 0 ? '+' : '') + v.toFixed(1) + '%p'; }
  function nice(min, max, n) {
    var span = max - min || 1, s0 = span / (n || 4), mag = Math.pow(10, Math.floor(Math.log10(s0))), f = s0 / mag;
    var step = (f < 1.5 ? 1 : f < 3 ? 2 : f < 7 ? 5 : 10) * mag, t = [];
    for (var v = Math.ceil(min / step) * step; v <= max + 1e-9; v += step) t.push(+v.toFixed(10));
    return t;
  }
  // 막대: 기준선(yb)에서 값 끝(ye)까지, 값 끝만 둥글게
  function rbar(x, yb, ye, w, r) {
    var h = Math.abs(ye - yb); if (h < 0.5) return 'M' + x + ',' + yb + 'h' + w;
    r = Math.min(r || 4, w / 2, h); var k = ye < yb ? 1 : -1;
    return 'M' + x + ',' + yb + 'V' + (ye + k * r) + 'Q' + x + ',' + ye + ' ' + (x + r) + ',' + ye + 'H' + (x + w - r) + 'Q' + (x + w) + ',' + ye + ' ' + (x + w) + ',' + (ye + k * r) + 'V' + yb + 'Z';
  }
  function svg(w, h) { return '<svg class="jc" viewBox="0 0 ' + w + ' ' + h + '" role="img">'; }
  function text(x, y, s, o) {
    o = o || {};
    return '<text x="' + x + '" y="' + y + '" text-anchor="' + (o.a || 'middle') + '" font-size="' + (o.fs || 12) + '" font-weight="' + (o.fw || 400) + '" style="fill:' + (o.c || W) + '"' + (o.pe ? ' pointer-events="none"' : '') + '>' + s + '</text>';
  }
  function line(x1, x2, y1, y2, c, sw, dash) { return '<line x1="' + x1 + '" x2="' + x2 + '" y1="' + y1 + '" y2="' + y2 + '" style="stroke:' + c + '" stroke-width="' + (sw || 1) + '"' + (dash ? ' stroke-dasharray="' + dash + '"' : '') + '/>'; }
  function gridY(L, R, w, ticks, Y, fmt) {
    return ticks.map(function (t) { var y = Y(t); return line(L, w - R, y, y, t ? GRID : AX) + text(L - 6, y + 4, fmt(t), { a: 'end', fs: 11, c: T3 }); }).join('');
  }

  /* ── 범례 · 읽는 법 · 고르기 버튼 · 표 ── */
  // items: [['sw', '글자', '색'], ['mk', '2019'], ['dash', '...'], ['ring', '...'], ['open', '...']]
  function legend(items) {
    return '<div class="jc-lg">' + items.map(function (it) {
      return '<span><i class="' + it[0] + '"' + (it[2] ? ' style="background:' + it[2] + '"' : '') + '></i>' + it[1] + '</span>';
    }).join('') + '</div>';
  }
  function how(t) { return '<div class="jc-how"><b>읽는 법</b> · ' + t + '</div>'; }
  function chips(key, list, on) {
    return '<div class="jc-chips">' + list.map(function (x) {
      return '<button type="button" class="' + (String(x[0]) === String(on) ? 'on' : '') + '" data-jc="' + key + '" data-v="' + esc(x[0]) + '">' + x[1] + '</button>';
    }).join('') + '</div>';
  }
  function table(head, rows) {
    return '<details class="jc-t"><summary>근거 데이터 표 보기</summary><div class="wrap"><table><tr>' + head.map(function (h) { return '<th>' + h + '</th>'; }).join('') + '</tr>' +
      rows.map(function (r) { return '<tr>' + r.map(function (c) { return '<td>' + c + '</td>'; }).join('') + '</tr>'; }).join('') + '</table></div></details>';
  }

  /* ── 고른 값(state) + 다시 그릴 영역(live) ── */
  var state = {}, lives = {};
  function live(id, fn) { lives[id] = fn; return '<div data-live="' + id + '" style="display:contents">' + fn() + '</div>'; }
  // id 와 'id:무엇' 으로 등록한 영역을 모두 다시 그림 (예: 'dim' 버튼 → 'dim', 'dim:spread')
  function redraw(id) {
    Object.keys(lives).forEach(function (k) {
      if (k !== id && k.indexOf(id + ':') !== 0) return;
      var el = document.querySelector('[data-live="' + k + '"]'); if (el) el.innerHTML = lives[k]();
    });
  }
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-jc]'); if (!b) return;
    state[b.dataset.jc] = b.dataset.v;
    redraw(b.dataset.jc);
  });
  // 고른 뒤에야 부르는 API: 처음엔 null(불러오는 중) → 받으면 그 live 영역을 다시 그림
  var got = {};
  function lazy(id, path, params) {
    var k = path + JSON.stringify(params || {});
    if (got[k]) return got[k];
    JejuAPI.get(path, params).then(function (d) { got[k] = d; redraw(id); }, function () { got[k] = { error: true }; redraw(id); });
    return null;
  }

  /* ── 마우스를 올렸을 때 수치 ── */
  var tipEl = document.createElement('div'); tipEl.className = 'jc-tip'; document.body.appendChild(tipEl);
  document.addEventListener('mousemove', function (e) {
    var h = e.target.closest && e.target.closest('[data-tip]');
    if (!h) { tipEl.style.display = 'none'; return; }
    tipEl.innerHTML = esc(h.getAttribute('data-tip')).replace(/\n/g, '<br>');
    tipEl.style.display = 'block';
    var x = Math.min(e.clientX + 14, innerWidth - tipEl.offsetWidth - 8);
    var y = e.clientY + 16 + tipEl.offsetHeight > innerHeight ? e.clientY - tipEl.offsetHeight - 10 : e.clientY + 16;
    tipEl.style.left = x + 'px'; tipEl.style.top = y + 'px';
  });

  /* ── 1. 묶음 막대: 계절(가로) × 집단(막대) · m = 2019 표식 · ref = 기준선(25%) ──
     cats: [{label, sel}] · series: [{name, col}] · series[i].vals[k] = {v, m, tip} */
  function groupBars(cats, series, o) {
    o = o || {};
    var w = o.w || 600, h = o.h || 250, fmt = o.fmt || function (v) { return v.toFixed(0); }, unit = o.unit || '';
    var L = 40, R = o.ref != null ? 40 : 10, T = 22, B = 30, ih = h - T - B, cw = (w - L - R) / cats.length;
    var vals = []; series.forEach(function (s) { s.vals.forEach(function (d) { if (d) { if (d.v != null) vals.push(d.v); if (d.m != null) vals.push(d.m); } }); });
    var M = Math.max.apply(null, vals.concat([o.ref || 0])) * 1.14, Y = function (v) { return T + ih - v / M * ih; };
    var g = svg(w, h);
    cats.forEach(function (c, i) { if (c.sel) g += '<rect x="' + (L + i * cw + 3) + '" y="4" width="' + (cw - 6) + '" height="' + (h - 6) + '" rx="10" style="fill:rgba(255,255,255,.08)"/>'; });
    g += gridY(L, R, w, nice(0, M, 4), Y, function (t) { return fmt(t) + unit; });
    if (o.ref != null) { var yr = Y(o.ref); g += line(L, w - R, yr, yr, ACC, 1.5, '5 4') + text(w - R + 5, yr + 4, fmt(o.ref) + unit, { a: 'start', fs: 11, c: ACC }); }
    var n = series.length, gap = 4, bw = Math.min(44, (cw * 0.72 - gap * (n - 1)) / n);
    cats.forEach(function (c, i) {
      var x0 = L + i * cw + (cw - n * bw - gap * (n - 1)) / 2, cx = L + i * cw + cw / 2;
      series.forEach(function (s, k) {
        var d = s.vals[i]; if (!d || d.v == null) return;
        var x = x0 + k * (bw + gap), y = Y(d.v);
        g += '<path class="hit" d="' + rbar(x, Y(0), y, bw) + '" style="fill:' + (d.col || s.col) + '" ' + tip(d.tip) + '/>';
        var top = y;
        if (d.m != null) {
          var ym = Y(d.m); top = Math.min(top, ym);
          g += line(x - 4, x + bw + 4, ym, ym, 'rgba(6,22,34,.6)', 6) + line(x - 4, x + bw + 4, ym, ym, ACC, 3);
        }
        /* 값은 막대 안쪽 위에 둔다: 위에 두면 2019 표식 위에 앉아 2019 값처럼 읽힌다 */
        if (Y(0) - y > 22) g += text(x + bw / 2, y + 15, fmt(d.v), { fs: 11.5, fw: 700, c: 'rgba(6,22,34,.85)' });
        else g += text(x + bw / 2, top - 6, fmt(d.v), { fs: 11.5, fw: c.sel ? 700 : 500 });
      });
      g += text(cx, h - 9, c.label, { fs: 13, fw: c.sel ? 700 : 400, c: c.sel ? W : T2 });
    });
    return g + '</svg>';
  }

  /* ── 2. 연도별 막대 (한 계절): xs = 연도 배열, get(y) → {v, open, tip} · 점선 = 2019 ── */
  function yearBars(xs, get, o) {
    o = o || {};
    var w = o.w || 600, h = o.h || 230, fmt = o.fmt || function (v) { return v.toFixed(1); };
    var L = 40, R = 8, T = 22, B = 24, ih = h - T - B, bw0 = (w - L - R) / xs.length;
    var pts = xs.map(function (x) { return get(x); }), vals = pts.filter(Boolean).map(function (p) { return p.v; });
    var M = Math.max.apply(null, vals) * 1.15, Y = function (v) { return T + ih - v / M * ih; };
    var g = svg(w, h);
    var ci = []; xs.forEach(function (y, i) { if (y >= 2020 && y <= 2022) ci.push(i); });
    if (ci.length) g += '<rect x="' + (L + ci[0] * bw0) + '" y="' + (T - 8) + '" width="' + (ci.length * bw0) + '" height="' + (ih + 8) + '" style="fill:rgba(255,255,255,.06)"/>' + text(L + (ci[0] + ci.length / 2) * bw0, T + 4, '코로나', { fs: 10.5, c: T3 });
    g += gridY(L, R, w, nice(0, M, 3), Y, fmt);
    var lastI = -1; pts.forEach(function (p, i) { if (p && !p.open) lastI = i; });
    xs.forEach(function (x, i) {
      var p = pts[i], bx = L + i * bw0 + bw0 * 0.18, ww = bw0 * 0.64;
      g += text(bx + ww / 2, h - 6, "'" + String(x).slice(2), { fs: 11, c: i === lastI ? W : T3, fw: i === lastI ? 700 : 400 });
      if (!p) return;
      var col = i === lastI ? W : DIM;
      g += p.open ? '<path class="hit" d="' + rbar(bx + 1, Y(0), Y(p.v) + 1, ww - 2) + '" style="fill:none;stroke:rgba(255,255,255,.75)" stroke-dasharray="3 3" ' + tip(p.tip) + '/>'
        : '<path class="hit" d="' + rbar(bx, Y(0), Y(p.v), ww) + '" style="fill:' + col + '" ' + tip(p.tip) + '/>';
    });
    var ref = get(2019);
    if (ref && !ref.open) { var yr = Y(ref.v); g += line(L, w - R, yr, yr, ACC, 1.5, '5 4') + text(L + xs.indexOf(2019) * bw0 + bw0 / 2, yr - 5, '2019', { fs: 11, fw: 700, c: ACC }); }
    if (lastI >= 0) g += text(L + lastI * bw0 + bw0 / 2, Y(pts[lastI].v) - 6, fmt(pts[lastI].v), { fs: 12, fw: 700 });
    return g + '</svg>';
  }

  /* ── 3. 달마다 막대: 고른 해의 1~12월 · 2019 같은 달 표식 · 아래 = 2019 대비 ── */
  function monthYears(rows) {
    var by = {};
    rows.forEach(function (r) { var y = +r.year_month.slice(0, 4), m = +r.year_month.slice(5); (by[y] = by[y] || [null, null, null, null, null, null, null, null, null, null, null, null])[m - 1] = r; });
    var years = Object.keys(by).map(Number).sort(function (a, b) { return a - b; });
    var full = years.filter(function (y) { return by[y].every(function (r) { return r && r.daily_avg_visitors != null; }); });
    return { by: by, years: years, lastFull: full[full.length - 1] };
  }
  function monthBars(rows, year, season, o) {
    o = o || {};
    var my = monthYears(rows), cur = my.by[year] || [], base = my.by[2019] || [];
    var w = o.w || 1180, h = o.h || 270, L = 44, R = 8, T = 22, B = 50, ih = h - T - B, cw = (w - L - R) / 12, bw = Math.min(56, cw * 0.6);
    var vals = cur.concat(base).filter(function (r) { return r && r.daily_avg_visitors != null; }).map(function (r) { return r.daily_avg_visitors; });
    var M = Math.max.apply(null, vals) * 1.12, Y = function (v) { return T + ih - v / M * ih; }, sel = SEASON_MONTHS[season] || [];
    var g = svg(w, h);
    sel.forEach(function (m) { g += '<rect x="' + (L + (m - 1) * cw + 2) + '" y="4" width="' + (cw - 4) + '" height="' + (h - 6) + '" rx="10" style="fill:rgba(255,255,255,.08)"/>'; });
    g += gridY(L, R, w, nice(0, M, 4), Y, function (t) { return (t / 1e4).toFixed(0) + '만'; });
    for (var m = 1; m <= 12; m++) {
      var r = cur[m - 1], b = base[m - 1], cx = L + (m - 0.5) * cw, x = cx - bw / 2, on = sel.indexOf(m) >= 0;
      g += text(cx, h - 28, m + '월', { fs: 12.5, fw: on ? 700 : 400, c: on ? W : T2 });
      if (!r || r.daily_avg_visitors == null) { g += text(cx, Y(0) - 6, '자료 없음', { fs: 10.5, c: T3 }); continue; }
      var v = r.daily_avg_visitors, chg = b && b.daily_avg_visitors && year !== 2019 ? (v / b.daily_avg_visitors - 1) * 100 : null;
      g += '<path class="hit" d="' + rbar(x, Y(0), Y(v), bw) + '" style="fill:' + (on ? W : DIM) + '" ' +
        tip(year + '년 ' + m + '월: 하루 평균 ' + n0(v) + '명\n2019년 ' + m + '월: ' + (b ? n0(b.daily_avg_visitors) + '명' : '--') + (chg != null ? ' → ' + pct(chg) : '') + '\n외국인 ' + r.foreign_ratio_pct + '% · 전년 같은 달 대비 ' + pct(r.yoy_change_pct)) + '/>';
      if (b && b.daily_avg_visitors && year !== 2019) { var yb = Y(b.daily_avg_visitors); g += line(x - 5, x + bw + 5, yb, yb, 'rgba(6,22,34,.6)', 6) + line(x - 5, x + bw + 5, yb, yb, ACC, 3); }
      g += text(cx, Y(v) + 17, (v / 1e4).toFixed(1), { fs: 12, fw: 700, c: on ? INK : W, pe: true });
      if (chg != null) g += text(cx, h - 9, pct(chg), { fs: 12, fw: 700, c: chg >= 0 ? UP : DOWN });
    }
    return g + '</svg>';
  }

  /* ── 4. 롤리팝: 평소(100)에서 얼마나 벗어나나 · ○ = 2019 ── rows: [{name, v, b, tip}] */
  function lollipop(rows, o) {
    o = o || {};
    var w = o.w || 640, L = 112, R = 104, T = 26, rh = 27, h = T + rows.length * rh + 4;
    var vals = []; rows.forEach(function (r) { if (r.v != null) vals.push(r.v); if (r.b != null) vals.push(r.b); });
    var tk = nice(Math.min.apply(null, vals.concat([60])), Math.max.apply(null, vals.concat([140])), 5);
    var mn = Math.min.apply(null, [tk[0]].concat(vals)), mx = Math.max.apply(null, [tk[tk.length - 1]].concat(vals));
    var X = function (v) { return L + (v - mn) / (mx - mn) * (w - L - R); };
    var g = svg(w, h);
    tk.forEach(function (t) { var x = X(t); g += line(x, x, T - 6, h - 2, t === 100 ? AX : GRID, t === 100 ? 1.5 : 1) + text(x, T - 10, t === 100 ? '100 평소' : t, { fs: 11, fw: t === 100 ? 700 : 400, c: t === 100 ? W : T3 }); });
    rows.forEach(function (r, i) {
      var y = T + i * rh + rh / 2, up = r.v >= 100;
      g += text(L - 10, y + 4, r.name, { a: 'end', fs: 12.5, c: T2 });
      if (r.v != null) g += line(X(100), X(r.v), y, y, up ? W : DIM, 3.5);
      if (r.b != null) g += '<circle cx="' + X(r.b) + '" cy="' + y + '" r="5.5" style="fill:none;stroke:' + ACC + '" stroke-width="2"/>';
      if (r.v != null) g += '<circle cx="' + X(r.v) + '" cy="' + y + '" r="6.5" style="fill:' + (up ? W : 'rgba(255,255,255,.7)') + ';stroke:rgba(6,22,34,.5)" stroke-width="1.5"/>';
      g += '<rect class="hit" x="' + L + '" y="' + (y - rh / 2) + '" width="' + (w - L - R) + '" height="' + rh + '" style="fill:transparent" ' + tip(r.tip) + '/>';
      g += '<text x="' + (w - R + 12) + '" y="' + (y + 4) + '" font-size="12"><tspan font-weight="700" style="fill:#fff">' + (r.v == null ? '--' : Math.round(r.v)) + '</tspan><tspan font-size="11" style="fill:' + T3 + '"> 2019 ' + (r.b == null ? '--' : Math.round(r.b)) + '</tspan></text>';
    });
    return g + '</svg>';
  }

  /* ── 5. 폭포: 2019 = 0 → 입도객 효과 → 1인당 효과 = 명목 → 물가 효과 = 실질 ── x = decompose 항목 */
  function waterfall(x, dom, o) {
    o = o || {};
    var v = x.visitors_change_pct, s = x.spending_change_pct, r = x.real_spending_change_pct;
    var man = function (k) { return (k / 1e4).toFixed(1) + '만 원'; };
    var steps = [
      { l: ['입도객 수', '효과'], a: 0, b: v, t: '입도객 ' + pct(v) },
      { l: ['1인당 소비', '효과'], a: v, b: s, t: '1인당 ' + man(x.base_per_capita_krw) + ' → ' + man(x.target_per_capita_krw) + ' (' + pct(x.per_capita_change_pct) + ')' },
      { l: ['= 명목', '소비 변화'], a: 0, b: s, tot: 'rgba(255,255,255,.62)', t: '카드 결제액 그대로 ' + pct(s) },
      { l: ['물가', '효과'], a: s, b: r, t: '제주 외식 물가 ' + pct(x.price_change_pct) + '만큼 깎음' },
      { l: ['= 실질', '소비 변화'], a: 0, b: r, tot: ACC, t: '물가를 뺀 관광 소비 ' + pct(r) }
    ];
    var w = o.w || 600, h = o.h || 260, L = 44, R = 8, T = 20, B = 40, ih = h - T - B, cw = (w - L - R) / steps.length, bw = Math.min(60, cw * 0.62);
    var Y = function (q) { return T + (dom[1] - q) / (dom[1] - dom[0]) * ih; };
    var g = svg(w, h);
    nice(dom[0], dom[1], 5).forEach(function (t) { var y = Y(t); g += line(L, w - R, y, y, t ? GRID : AX, t ? 1 : 1.5) + text(L - 6, y + 4, (t > 0 ? '+' : '') + t + '%', { a: 'end', fs: 11, c: t ? T3 : W }); });
    steps.forEach(function (p, i) {
      var cx = L + i * cw + cw / 2, x0 = cx - bw / 2, d = p.b - p.a, up = d >= 0;
      var col = p.tot || (up ? W : 'rgba(255,255,255,.3)'), y1 = Math.min(Y(p.a), Y(p.b)), hh = Math.max(Math.abs(Y(p.a) - Y(p.b)), 2);
      g += '<rect class="hit" x="' + x0 + '" y="' + y1 + '" width="' + bw + '" height="' + hh + '" rx="4" style="fill:' + col + (!p.tot && !up ? ';stroke:rgba(255,255,255,.75)' : '') + '"' + (!p.tot && !up ? ' stroke-dasharray="3 2"' : '') + ' ' + tip(p.t) + '/>';
      if (i < steps.length - 1) g += line(x0 + bw, x0 + cw, Y(p.b), Y(p.b), T3, 1, '2 2');
      var lab = p.tot ? pct(p.b) : pp(d), ly = (p.tot ? p.b >= 0 : up) ? y1 - 6 : y1 + hh + 14;
      g += text(cx, ly, lab, { fs: 12, fw: p.tot ? 700 : 500, c: p.tot === ACC ? ACC : W });
      g += text(cx, h - 22, p.l[0], { fs: 11.5, fw: p.tot ? 700 : 400, c: p.tot ? W : T2 }) + text(cx, h - 7, p.l[1], { fs: 11.5, fw: p.tot ? 700 : 400, c: p.tot ? W : T2 });
    });
    return g + '</svg>';
  }

  /* ── 6. 아령: ○ 명목 → ● 물가 반영 ── rows: [{label, a, b, strong, sep, tip}] */
  function dumbbell(rows, o) {
    o = o || {};
    var w = o.w || 640, L = 96, R = 136, T = 26, rh = 26, h = T + rows.length * rh + 6;
    var vals = []; rows.forEach(function (r) { vals.push(r.a, r.b); });
    var tk = nice(Math.min.apply(null, vals.concat([0])), Math.max.apply(null, vals.concat([0])), 5);
    var mn = Math.min.apply(null, [tk[0]].concat(vals)), mx = Math.max.apply(null, [tk[tk.length - 1]].concat(vals));
    var X = function (v) { return L + (v - mn) / (mx - mn) * (w - L - R); };
    var g = svg(w, h);
    tk.forEach(function (t) { var x = X(t); g += line(x, x, T - 6, h - 2, t ? GRID : AX, t ? 1 : 1.5) + text(x, T - 10, (t > 0 ? '+' : '') + t + '%', { fs: 11, c: t ? T3 : W, fw: t ? 400 : 700 }); });
    rows.forEach(function (r, i) {
      var y = T + i * rh + rh / 2;
      if (r.sep) g += line(0, w, y - rh / 2, y - rh / 2, GRID);
      if (r.strong) g += '<rect x="0" y="' + (y - rh / 2 + 1) + '" width="' + w + '" height="' + (rh - 2) + '" rx="8" style="fill:rgba(255,255,255,.09)"/>';
      g += text(L - 10, y + 4, r.label, { a: 'end', fs: 12.5, fw: r.strong ? 700 : 400, c: r.strong ? W : T2 });
      g += line(X(r.a), X(r.b), y, y, 'rgba(255,255,255,.45)', 2.5);
      g += '<circle cx="' + X(r.a) + '" cy="' + y + '" r="5.5" style="fill:none;stroke:#fff" stroke-width="1.8"/>';
      g += '<circle cx="' + X(r.b) + '" cy="' + y + '" r="6.5" style="fill:' + ACC + ';stroke:rgba(6,22,34,.5)" stroke-width="1.5"/>';
      g += '<rect class="hit" x="' + L + '" y="' + (y - rh / 2) + '" width="' + (w - L - R) + '" height="' + rh + '" style="fill:transparent" ' + tip(r.tip) + '/>';
      g += '<text x="' + (w - R + 10) + '" y="' + (y + 4) + '" font-size="12"><tspan style="fill:' + T3 + '">' + pct(r.a) + ' → </tspan><tspan font-weight="700" style="fill:' + (r.b >= 0 ? UP : DOWN) + '">' + pct(r.b) + '</tspan></text>';
    });
    return g + '</svg>';
  }

  /* ── 7. 시간순 막대 (누적 가능): items [{season, year, sel, top, segs:[{v, col, open, tip}]}] ── */
  function colBars(items, o) {
    o = o || {};
    var w = o.w || 600, h = o.h || 230, fmt = o.fmt || function (v) { return v; };
    var L = 46, R = 8, T = 22, B = 36, ih = h - T - B, cw = (w - L - R) / items.length, bw = Math.min(42, cw * 0.62);
    var M = Math.max.apply(null, items.map(function (it) { return it.segs.reduce(function (a, s) { return a + s.v; }, 0); })) * 1.14, Y = function (v) { return T + ih - v / M * ih; };
    var g = svg(w, h);
    g += gridY(L, R, w, nice(0, M, 4), Y, fmt);
    items.forEach(function (it, i) {
      var cx = L + i * cw + cw / 2, x = cx - bw / 2, acc = 0;
      if (it.sel) g += '<rect x="' + (L + i * cw + 1) + '" y="4" width="' + (cw - 2) + '" height="' + (h - 4) + '" rx="8" style="fill:rgba(255,255,255,.08)"/>';
      it.segs.forEach(function (s, k) {
        var yb = Y(acc), ye = Y(acc + s.v), last = k === it.segs.length - 1;
        g += s.open ? '<path class="hit" d="' + rbar(x + 1, yb, ye + 1, bw - 2) + '" style="fill:none;stroke:rgba(255,255,255,.8)" stroke-dasharray="3 3" ' + tip(s.tip) + '/>'
          : last ? '<path class="hit" d="' + rbar(x, yb - (k ? 1.5 : 0), ye, bw) + '" style="fill:' + s.col + '" ' + tip(s.tip) + '/>'
            : '<rect class="hit" x="' + x + '" y="' + ye + '" width="' + bw + '" height="' + Math.max(yb - ye - (k ? 1.5 : 0), 0) + '" style="fill:' + s.col + '" ' + tip(s.tip) + '/>';
        acc += s.v;
      });
      if (it.top) g += text(cx, Y(acc) - 6, it.top, { fs: 11.5, fw: it.sel ? 700 : 500 });
      g += text(cx, h - 20, it.season, { fs: 11.5, fw: it.sel ? 700 : 400, c: it.sel ? W : T2 });
      if (it.season === '봄' || i === 0) g += text(cx, h - 5, "'" + String(it.year).slice(2), { fs: 10.5, c: T3 });
    });
    return g + '</svg>';
  }

  /* ── AI 인사이트 (탭·계절별) ── /api/insights/season */
  var AI = {};
  function aiPanel(tab, season, examples) {
    var key = tab + '|' + season, cur = state.aiLast && state.aiLast.indexOf(key + '|') === 0 ? AI[state.aiLast] : null;
    var q = cur ? state.aiLast.split('|').slice(2).join('|') : '';
    var li = function (a) { return a && a.length ? '<ul>' + a.map(function (x) { return '<li>' + esc(x) + '</li>'; }).join('') + '</ul>' : '<p>--</p>'; };
    var body = '<div class="msg">버튼을 누르면 이 화면의 ' + season + ' 집계값(계절 지수·2019 비교·소비 분해 등)을 AI가 읽고 핵심과 할 일을 정리합니다. 원본 데이터는 보내지 않습니다.</div>';
    if (cur && cur.loading) body = '<div class="msg"><span class="jc-spin"></span>AI가 ' + season + ' 데이터를 읽는 중… (최대 1분)</div>';
    else if (cur && cur.error) body = '<div class="msg"><b>AI 해설을 받지 못했습니다.</b> ' + esc(cur.error) + '</div>';
    else if (cur && cur.result) body = '<div class="res"><div><h4>핵심' + (q ? ' · Q. ' + esc(q) : '') + (cur.is_mock ? ' · MOCK 응답' : '') + '</h4><p>' + esc(cur.result.summary) + '</p></div>' +
      '<div><h4>주의할 점</h4>' + li(cur.result.risks) + '</div><div><h4>지자체·관광공사 제안</h4>' + li(cur.result.actions) + '</div></div>';
    if (cur && cur.facts) body += '<details class="jc-t"><summary>AI에게 보낸 근거 숫자 ' + cur.facts.length + '줄</summary><pre>' + cur.facts.map(function (f) { return '· ' + esc(f); }).join('\n') + '</pre></details>';
    return '<div class="jc-ai" data-ai-tab="' + tab + '" data-ai-season="' + season + '"><div class="top"><h3><i>✦</i>AI 인사이트 <small style="font-weight:400;color:' + T3 + '">' + season + '</small></h3>' +
      '<form class="jc-ai-form"><input name="q" maxlength="200" placeholder="질문 입력 (비워 두면 기본 해설)" value="' + esc(state.aiInput || '') + '"><button class="go"' + (cur && cur.loading ? ' disabled' : '') + '>인사이트 생성</button></form></div>' +
      '<div class="jc-chips">' + (examples || []).map(function (x) { return '<button type="button" data-aiq="' + esc(x) + '">' + x + '</button>'; }).join('') + '</div>' + body + '</div>';
  }
  function askAI(tab, season, q) {
    var k = tab + '|' + season + '|' + (q || ''); state.aiLast = k; AI[k] = { loading: true }; redraw('ai');
    var params = { tab: tab, season: season, question: q || null };
    JejuAPI.get('/api/insights/season', params, { timeout: 90000 }).then(function (d) {
      AI[k] = { result: d.result, is_mock: d.is_mock, facts: d.facts }; redraw('ai');
    }, function (err) {
      var msg = err && err.detail ? err.detail : 'API 서버 또는 AI 서버에 연결하지 못했습니다.';
      JejuAPI.get('/api/insights/season', { tab: tab, season: season, question: q || null, preview: true }).then(function (pv) {
        AI[k] = { error: msg, facts: pv.facts }; redraw('ai');
      }, function () { AI[k] = { error: msg }; redraw('ai'); });
    });
  }
  document.addEventListener('submit', function (e) {
    if (!e.target.classList.contains('jc-ai-form')) return;
    e.preventDefault();
    var box = e.target.closest('.jc-ai'); state.aiInput = e.target.q.value.trim();
    askAI(box.dataset.aiTab, box.dataset.aiSeason, state.aiInput);
  });
  document.addEventListener('input', function (e) { if (e.target.closest && e.target.closest('.jc-ai-form')) state.aiInput = e.target.value; });
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-aiq]'); if (!b) return;
    var box = b.closest('.jc-ai'); state.aiInput = b.dataset.aiq;
    askAI(box.dataset.aiTab, box.dataset.aiSeason, b.dataset.aiq);
  });

  return {
    W: W, DIM: DIM, ACC: ACC, UP: UP, DOWN: DOWN, SEASONS: SEASONS,
    esc: esc, n0: n0, pct: pct, pp: pp, nice: nice,
    legend: legend, how: how, chips: chips, table: table,
    state: state, live: live, redraw: redraw, lazy: lazy,
    groupBars: groupBars, yearBars: yearBars, monthYears: monthYears, monthBars: monthBars,
    lollipop: lollipop, waterfall: waterfall, dumbbell: dumbbell, colBars: colBars, aiPanel: aiPanel
  };
})();
