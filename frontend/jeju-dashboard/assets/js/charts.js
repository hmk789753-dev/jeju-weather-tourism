/* ─────────────────────────────────────────────────────────────
   누게 오맨 · 뭐에 쓰젠 — 아래로 스크롤하는 자세한 분석용 차트 부품 (김경철)
   · 원래 화면: frontend/who_what/index.html. 이 파일은 유리 디자인에 맞춰 색만 다시 칠한 것
   · 색: 흰색(강조) · 반투명 흰색(나머지) · 계절 강조색 var(--accent)(외국인·고른 것)
   · 누게 오맨: monthLines · donut · flowMap(+flag) / 뭐에 쓰젠: groupBars · yearBars · waterfall · dumbbell / 공통: aiPanel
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

  /* ── 3. 폭포: 2019 = 0 → 입도객 효과 → 1인당 효과 = 명목 → 물가 효과 = 실질 ── x = decompose 항목 */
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

  /* ── 4. 아령: ○ 명목 → ● 물가 반영 ── rows: [{label, a, b, strong, sep, tip}] */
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

  /* ── 5. 월별 선: 여러 값을 같은 y축(만 명) 하나에 · 코로나 기간·고른 계절은 띠로 ──
     rows: /api/visitors/monthly 응답 · lines: [{key, name, col}] · o.season = 옅은 띠로 표시할 계절
     o.covid = ['2020-01','2022-12'] 처럼 표시할 코로나 기간 */
  function monthLines(rows, lines, o) {
    o = o || {};
    var w = o.w || 680, h = o.h || 300, L = 46, R = 92, T = 24, B = 22, n = rows.length, ih = h - T - B;
    var X = function (i) { return L + i / (n - 1) * (w - L - R); }, half = (w - L - R) / (n - 1) / 2;
    var all = []; lines.forEach(function (p) { rows.forEach(function (r) { all.push(r[p.key]); }); });
    var M = Math.max.apply(null, all) * 1.08, Y = function (v) { return T + ih - v / M * ih; };
    var g = svg(w, h);
    var band = function (test, fill) {   // 조건에 맞는 달이 이어지는 구간마다 띠 하나
      var run = null, out = [];
      rows.concat([null]).forEach(function (r, i) {
        var on = r && test(r);
        if (on && run == null) run = i;
        if (!on && run != null) { out.push([run, i - 1]); g += '<rect x="' + (X(run) - half) + '" y="' + T + '" width="' + (X(i - 1) - X(run) + half * 2) + '" height="' + ih + '" style="fill:' + fill + '"/>'; run = null; }
      });
      return out;
    };
    var sel = SEASON_MONTHS[o.season] || [];
    band(function (r) { return sel.indexOf(+r.year_month.slice(5)) >= 0; }, 'rgba(255,255,255,.06)');
    if (o.covid) {
      var cv = band(function (r) { return r.year_month >= o.covid[0] && r.year_month <= o.covid[1]; }, 'rgba(6,22,34,.28)')[0];
      if (cv) {
        var x0 = X(cv[0]) - half, x1 = X(cv[1]) + half;
        g += line(x0, x0, T - 4, h - B, AX, 1, '3 3') + line(x1, x1, T - 4, h - B, AX, 1, '3 3') +
          text((x0 + x1) / 2, T - 8, o.covidLabel || '코로나 기간', { fs: 11.5, fw: 700, c: T2 });
      }
    }
    nice(0, M, 4).forEach(function (t) { var y = Y(t); g += line(L, w - R, y, y, t ? GRID : AX) + text(L - 6, y + 4, Math.round(t / 1e4) + '만', { a: 'end', fs: 11, c: T3 }); });
    lines.forEach(function (p) {
      g += '<path d="' + rows.map(function (r, i) { return (i ? 'L' : 'M') + X(i).toFixed(1) + ',' + Y(r[p.key]).toFixed(1); }).join('') + '" style="fill:none;stroke:' + p.col + '" stroke-width="2.2" stroke-linejoin="round"/>';
      var lv = rows[n - 1][p.key], ly = Y(lv);
      g += '<circle cx="' + X(n - 1) + '" cy="' + ly + '" r="4" style="fill:' + p.col + ';stroke:rgba(6,22,34,.5)" stroke-width="1.5"/>' +
        text(X(n - 1) + 8, ly - 4, p.name, { a: 'start', fs: 11.5, c: T2 }) + text(X(n - 1) + 8, ly + 11, (lv / 1e4).toFixed(1) + '만', { a: 'start', fs: 12.5, fw: 700 });
    });
    rows.forEach(function (r, i) {
      // x축: 1월마다 'YY · 기간이 2년 이하로 짧으면 4·7·10월도 표시
      var mo = +r.year_month.slice(5), short = n <= 25;
      if (mo === 1) g += line(X(i), X(i), h - B, h - B + 4, AX) + text(X(i), h - 6, "'" + r.year_month.slice(2, 4) + (short ? '.1' : ''), { fs: 11, c: T3 });
      else if (short && mo % 3 === 1) g += line(X(i), X(i), h - B, h - B + 3, GRID) + text(X(i), h - 6, mo + '월', { fs: 10.5, c: T3 });
      g += '<rect class="hit" x="' + (X(i) - half) + '" y="' + T + '" width="' + half * 2 + '" height="' + ih + '" style="fill:transparent" ' +
        tip(r.year_month.replace('-', '년 ') + '월 (' + r.season + ')\n' + lines.map(function (p) { return p.name + ' ' + n0(r[p.key]) + '명'; }).join('\n') + '\n외국인 비율 ' + r.foreign_ratio_pct + '%') + '/>';
    });
    return g + '</svg>';
  }

  /* ── 6. 도넛(원그래프): 한 계절의 구성 비율 · 오른쪽에 이름·% 목록 ──
     items: [{name, v(%), tip}] — 순서 = 색 순서(계절이 바뀌어도 같은 집단은 같은 색) · o.center = 가운데 글 [큰 글, 작은 글] */
  var DONUT_FILL = [[ACC, 1], [W, .85], [ACC, .55], [W, .5], [ACC, .3], [W, .26], [W, .13]];
  function donut(items, o) {
    o = o || {};
    var w = o.w || 500, h = o.h || 250, cx = h / 2, cy = h / 2, r = h / 2 - 8, ri = r * .58;
    var tot = items.reduce(function (a, i) { return a + (i.v || 0); }, 0) || 1, a = -Math.PI / 2, g = svg(w, h);
    var pt = function (rad, t) { return (cx + rad * Math.cos(t)).toFixed(1) + ',' + (cy + rad * Math.sin(t)).toFixed(1); };
    items.forEach(function (it, k) {
      var f = DONUT_FILL[k % DONUT_FILL.length], da = (it.v || 0) / tot * Math.PI * 2;
      if (da <= 0) return;
      var a1 = a + Math.min(da, Math.PI * 2 - 1e-4), big = da > Math.PI ? 1 : 0;
      g += '<path class="hit" d="M' + pt(r, a) + 'A' + r + ',' + r + ' 0 ' + big + ' 1 ' + pt(r, a1) + 'L' + pt(ri, a1) + 'A' + ri + ',' + ri + ' 0 ' + big + ' 0 ' + pt(ri, a) + 'Z" ' +
        'style="fill:' + f[0] + ';fill-opacity:' + f[1] + ';stroke:rgba(6,22,34,.45)" stroke-width="2" ' + tip(it.tip || it.name + ' ' + it.v + '%') + '/>';
      a = a1;
    });
    if (o.center) g += text(cx, cy + 2, o.center[0], { fs: 24, fw: 700 }) + text(cx, cy + 22, o.center[1], { fs: 11.5, c: T2 });
    // 오른쪽 목록
    var lx = h + 18, rowH = Math.min(30, (h - 16) / items.length), ly0 = cy - rowH * items.length / 2 + rowH / 2;
    items.forEach(function (it, k) {
      var f = DONUT_FILL[k % DONUT_FILL.length], y = ly0 + k * rowH;
      g += '<rect x="' + lx + '" y="' + (y - 6) + '" width="12" height="12" rx="3" style="fill:' + f[0] + ';fill-opacity:' + f[1] + '"/>' +
        text(lx + 20, y + 4.5, it.name, { a: 'start', fs: 12.5, c: T2 }) +
        text(w - 4, y + 4.5, (it.v == null ? '--' : it.v.toFixed(1)) + '%', { a: 'end', fs: 13, fw: 700 }) +
        '<rect class="hit" x="' + lx + '" y="' + (y - rowH / 2) + '" width="' + (w - lx) + '" height="' + rowH + '" style="fill:transparent" ' + tip(it.tip || it.name) + '/>';
    });
    return g + '</svg>';
  }

  /* ── 7. 국기: 작은 단순화 국기 (외부 그림 없이 SVG로) ── */
  function star(cx, cy, r, col) {
    var p = []; for (var i = 0; i < 10; i++) { var a = -Math.PI / 2 + i * Math.PI / 5, rr = i % 2 ? r * 0.42 : r; p.push((cx + rr * Math.cos(a)).toFixed(1) + ',' + (cy + rr * Math.sin(a)).toFixed(1)); }
    return '<polygon points="' + p.join(' ') + '" style="fill:' + col + '"/>';
  }
  function flag(name, x, y, w, h) {
    var R = function (xx, yy, ww, hh, c) { return '<rect x="' + (x + xx * w) + '" y="' + (y + yy * h) + '" width="' + ww * w + '" height="' + hh * h + '" style="fill:' + c + '"/>'; };
    var Cc = function (xx, yy, r, c) { return '<circle cx="' + (x + xx * w) + '" cy="' + (y + yy * h) + '" r="' + r * h + '" style="fill:' + c + '"/>'; };
    var stripes = function (cols) { return cols.map(function (c, i) { return R(0, i / cols.length, 1, 1 / cols.length + 0.01, c); }).join(''); };
    var b = '';
    switch (name) {
      case '중국': b = R(0, 0, 1, 1, '#de2910') + star(x + w * 0.2, y + h * 0.3, h * 0.2, '#ffde00'); break;
      case '대만': b = R(0, 0, 1, 1, '#fe0000') + R(0, 0, 0.5, 0.5, '#000095') + Cc(0.25, 0.25, 0.13, '#fff'); break;
      case '홍콩': b = R(0, 0, 1, 1, '#de2910') + star(x + w / 2, y + h / 2, h * 0.3, '#fff'); break;
      case '일본': b = R(0, 0, 1, 1, '#fff') + Cc(0.5, 0.5, 0.3, '#bc002d'); break;
      case '미국': b = stripes(['#b22234', '#fff', '#b22234', '#fff', '#b22234', '#fff', '#b22234']) + R(0, 0, 0.42, 0.57, '#3c3b6e'); break;
      case '싱가폴': b = R(0, 0, 1, 0.5, '#ef3340') + R(0, 0.5, 1, 0.5, '#fff') + Cc(0.22, 0.25, 0.16, '#fff') + Cc(0.27, 0.25, 0.15, '#ef3340'); break;
      case '말레이시아': b = stripes(['#cc0001', '#fff', '#cc0001', '#fff', '#cc0001', '#fff', '#cc0001']) + R(0, 0, 0.5, 0.57, '#010066') + Cc(0.22, 0.28, 0.16, '#fc0') + Cc(0.26, 0.28, 0.14, '#010066'); break;
      case '태국': b = stripes(['#a51931', '#f4f5f8', '#2d2a4a', '#2d2a4a', '#f4f5f8', '#a51931']); break;
      case '인도네시아': b = R(0, 0, 1, 0.5, '#ce1126') + R(0, 0.5, 1, 0.5, '#fff'); break;
      case '베트남': b = R(0, 0, 1, 1, '#da251d') + star(x + w / 2, y + h / 2, h * 0.32, '#ff0'); break;
      default: b = R(0, 0, 1, 1, 'rgba(255,255,255,.22)') + text(x + w / 2, y + h * 0.72, '···', { fs: h * 0.6, fw: 700 });
    }
    var id = 'fc' + Math.round(x) + '_' + Math.round(y);
    return '<clipPath id="' + id + '"><rect x="' + x + '" y="' + y + '" width="' + w + '" height="' + h + '" rx="3"/></clipPath><g clip-path="url(#' + id + ')">' + b + '</g>' +
      '<rect x="' + x + '" y="' + y + '" width="' + w + '" height="' + h + '" rx="3" style="fill:none;stroke:rgba(255,255,255,.55)"/>';
  }

  /* ── 8. 흐름 지도: 어디서 제주로 오나 · 화살표 굵기 = 비중 ──
     한눈에 보이도록 납작하게: 왼쪽 = 본토(축소) · 가운데 = 제주(크게 확대) · 오른쪽 = 국기 한 줄
     map = window.JEJU_MAP · dom: [{name, lon, lat, share, tip, bend, dx, dy, anchor}] (흰 화살표, 왼쪽에서)
     fr: [{name, share, sub, up, tip}] (강조색 화살표, 오른쪽 국기에서) */
  function flowMap(map, dom, fr, o) {
    o = o || {};
    var W0 = 1180, H0 = 330, pr = map.meta.proj;
    var SM = 0.6, MX = 24, MY = 6;                       // 본토: 0.6배, 위치
    var SJ = 4.4, JC = [167, 532.5], J = [575, 196];    // 제주: 4.4배 확대, 가운데 위치
    var RX = 66 * SJ / 2 + 14, RY = 37 * SJ / 2 + 12;   // 화살표가 멈추는 제주 둘레(타원)
    var P = function (lon, lat) { return [MX + SM * (lon - pr.lon0) * pr.k * pr.scale, MY + SM * (pr.lat0 - lat) * pr.scale]; };
    var wOf = function (s) { return 1.4 + s * 0.2; };   // 비중 1%p = 0.2 굵기 (내국인·외국인 같은 눈금)
    var g = svg(W0, H0) + '<g transform="translate(' + MX + ',' + MY + ') scale(' + SM + ')">';
    map.sido.forEach(function (s) {
      if (s.code === '39') return;
      g += '<path d="' + s.d + '" style="fill:rgba(255,255,255,.10);stroke:rgba(255,255,255,.3)" stroke-width="' + (0.8 / SM) + '"/>';
    });
    g += '</g>';
    var je = map.sido.filter(function (s) { return s.code === '39'; })[0];
    g += '<ellipse cx="' + J[0] + '" cy="' + J[1] + '" rx="' + (RX - 4) + '" ry="' + (RY - 4) + '" style="fill:none;stroke:' + ACC + ';stroke-opacity:.45" stroke-dasharray="4 4"/>';
    if (je) g += '<g transform="translate(' + (J[0] - JC[0] * SJ) + ',' + (J[1] - JC[1] * SJ) + ') scale(' + SJ + ')"><path d="' + je.d + '" style="fill:' + ACC + ';fill-opacity:.8;stroke:#fff" stroke-width="' + (1.4 / SJ) + '"/></g>';
    // 화살표: from → 제주 둘레(타원)까지 휘어진 선 + 끝 삼각형
    function arrow(a, col, s, bend, t) {
      var w = wOf(s), dx = J[0] - a[0], dy = J[1] - a[1], L = Math.hypot(dx, dy);
      var cx = (a[0] + J[0]) / 2 - dy / L * bend, cy = (a[1] + J[1]) / 2 + dx / L * bend;
      var ex = J[0] - cx, ey = J[1] - cy, eL = Math.hypot(ex, ey), ux = ex / eL, uy = ey / eL;
      var R = 1 / Math.sqrt(ux * ux / (RX * RX) + uy * uy / (RY * RY));
      var hl = 6 + w * 0.55, hw = 4 + w * 0.55, bx = J[0] - ux * R, by = J[1] - uy * R, sx = bx - ux * hl, sy = by - uy * hl;
      return '<path d="M' + a[0].toFixed(1) + ',' + a[1].toFixed(1) + 'Q' + cx.toFixed(1) + ',' + cy.toFixed(1) + ' ' + sx.toFixed(1) + ',' + sy.toFixed(1) + '" style="fill:none;stroke:' + col + ';stroke-opacity:.85" stroke-width="' + w.toFixed(1) + '" stroke-linecap="round"/>' +
        '<polygon points="' + bx.toFixed(1) + ',' + by.toFixed(1) + ' ' + (sx - uy * hw).toFixed(1) + ',' + (sy + ux * hw).toFixed(1) + ' ' + (sx + uy * hw).toFixed(1) + ',' + (sy - ux * hw).toFixed(1) + '" style="fill:' + col + '"/>' +
        '<path class="hit" d="M' + a[0].toFixed(1) + ',' + a[1].toFixed(1) + 'Q' + cx.toFixed(1) + ',' + cy.toFixed(1) + ' ' + bx.toFixed(1) + ',' + by.toFixed(1) + '" style="fill:none;stroke:transparent" stroke-width="' + Math.max(w + 10, 16) + '" ' + tip(t) + '/>';
    }
    // 외국인: 오른쪽 한 줄에 국기를 비중 큰 순으로 (이름·비중·변화를 한 줄에)
    var fl = '', gapY = Math.min(40, (H0 - 24) / Math.max(fr.length, 1)), top0 = (H0 - gapY * (fr.length - 1)) / 2 - 10, FX = 905;
    fr.forEach(function (f, i) {
      var y = top0 + i * gapY, mid = (fr.length - 1) / 2;
      g += arrow([FX - 12, y + 10], ACC, f.share, (i - mid) * 6, f.tip);
      fl += flag(f.name, FX, y, 30, 20) +
        '<text x="' + (FX + 40) + '" y="' + (y + 15) + '" font-size="13"><tspan font-weight="700" style="fill:#fff">' + esc(f.name) + '</tspan>' +
        '<tspan dx="8" font-weight="700" style="fill:' + ACC + '">' + f.share.toFixed(1) + '%</tspan>' +
        (f.sub ? '<tspan dx="6" font-size="11.5" style="fill:' + (f.up ? UP : DOWN) + '">' + f.sub + '</tspan>' : '') + '</text>' +
        '<rect class="hit" x="' + FX + '" y="' + (y - 6) + '" width="' + (W0 - FX) + '" height="' + gapY + '" style="fill:transparent" ' + tip(f.tip) + '/>';
    });
    // 내국인: 권역 중심 → 제주
    var dl = '';
    dom.forEach(function (r) {
      var a = P(r.lon, r.lat);
      g += arrow(a, 'rgba(255,255,255,.95)', r.share, r.bend || 0, r.tip);
      dl += '<circle cx="' + a[0].toFixed(1) + '" cy="' + a[1].toFixed(1) + '" r="4" style="fill:#fff;stroke:rgba(6,22,34,.6)" stroke-width="1.5"/>' +
        '<text x="' + (a[0] + (r.dx == null ? 8 : r.dx)).toFixed(1) + '" y="' + (a[1] + (r.dy == null ? -7 : r.dy)).toFixed(1) + '" text-anchor="' + (r.anchor || 'start') + '" font-size="12" style="paint-order:stroke;stroke:rgba(6,22,34,.6);stroke-width:3px"><tspan font-weight="700" style="fill:#fff">' + r.name + '</tspan><tspan dx="4" font-weight="700" style="fill:#fff">' + r.share.toFixed(1) + '%</tspan></text>';
    });
    g += text(J[0], J[1] + 6, '제주', { fs: 20, fw: 700, c: INK }) + text(J[0], J[1] + RY + 16, '제주 (크게 확대)', { fs: 11, c: T3 });
    return g + dl + fl + '</svg>';
  }

  /* ── AI 인사이트 (탭·계절별) ── /api/insights/season */
  var AI = {};
  function aiPanel(tab, season, examples) {
    var key = tab + '|' + season, cur = state.aiLast && state.aiLast.indexOf(key + '|') === 0 ? AI[state.aiLast] : null;
    var q = cur ? state.aiLast.split('|').slice(2).join('|') : '';
    var li = function (a) { return a && a.length ? '<ul>' + a.map(function (x) { return '<li>' + esc(x) + '</li>'; }).join('') + '</ul>' : '<p>--</p>'; };
    var what = tab === 'who' ? '국적·출발 권역 비중, 전년 대비·월별 추이, 방문 목적·여행 형태·연령 비중' : '계절 지수·2019 비교·소비 분해 등';
    var body = '<div class="msg">버튼을 누르면 이 화면의 ' + season + ' 집계값(' + what + ')을 AI가 읽고 핵심과 할 일을 정리합니다. 원본 데이터는 보내지 않습니다.</div>';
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
    groupBars: groupBars, yearBars: yearBars, waterfall: waterfall, dumbbell: dumbbell, aiPanel: aiPanel,
    monthLines: monthLines, donut: donut, flowMap: flowMap, flag: flag
  };
})();
