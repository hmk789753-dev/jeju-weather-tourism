/* ─────────────────────────────────────────────────────────────
   누게 오맨 · 뭐에 쓰젠 — 아래로 스크롤하는 자세한 분석용 차트 부품 (김경철)
   · 원래 화면: frontend/who_what/index.html (2019 비교 기준이라 2026-12-22 삭제, git 149ded1). 이 파일은 유리 디자인에 맞춰 색만 다시 칠한 것
   · 색: 흰색(강조) · 반투명 흰색(나머지) · 계절 강조색 var(--accent)(외국인·고른 것)
   · 누게 오맨: flowMap(+flag) / 뭐에 쓰젠: treemap / 둘 다: donut(+flag) · seasonBars · aiPanel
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
  function svg(w, h) { return '<svg class="jc" viewBox="0 0 ' + w + ' ' + h + '" role="img">'; }
  function text(x, y, s, o) {
    o = o || {};
    return '<text x="' + x + '" y="' + y + '" text-anchor="' + (o.a || 'middle') + '" font-size="' + (o.fs || 12) + '" font-weight="' + (o.fw || 400) + '" style="fill:' + (o.c || W) + '"' + (o.pe ? ' pointer-events="none"' : '') + '>' + s + '</text>';
  }
  function line(x1, x2, y1, y2, c, sw, dash) { return '<line x1="' + x1 + '" x2="' + x2 + '" y1="' + y1 + '" y2="' + y2 + '" style="stroke:' + c + '" stroke-width="' + (sw || 1) + '"' + (dash ? ' stroke-dasharray="' + dash + '"' : '') + '/>'; }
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
      var el = document.querySelector('[data-live="' + k + '"]'); if (el) JejuDom.set(el, lives[k]());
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
  var tipEl = document.createElement('div'); tipEl.className = 'jc-tip'; tipEl.style.whiteSpace = 'pre-line'; document.body.appendChild(tipEl);
  document.addEventListener('mousemove', function (e) {
    var h = e.target.closest && e.target.closest('[data-tip]');
    if (!h) { tipEl.style.display = 'none'; return; }
    tipEl.textContent = h.getAttribute('data-tip');
    tipEl.style.display = 'block';
    var x = Math.min(e.clientX + 14, innerWidth - tipEl.offsetWidth - 8);
    var y = e.clientY + 16 + tipEl.offsetHeight > innerHeight ? e.clientY - tipEl.offsetHeight - 10 : e.clientY + 16;
    tipEl.style.left = x + 'px'; tipEl.style.top = y + 'px';
  });

  /* ── 2-1. 계절 달 막대: 고른 계절의 달만, 해(계절연도)마다 묶어 쌓은 막대 (아래 a + 위 b = 합계) ──
     groups: [{label, dim(코로나 등 옅게), months: [{m, a, b, open(점선 = 주의 구간), tip, label(막대 위 글자, 없으면 합계)}]}]
     o.names = [a 이름, b 이름] · o.fmt = 눈금 글자 (기본 억) · o.barFmt = 막대 위 합계 글자 (기본 fmt 에서 '억' 뺌) */
  function seasonBars(groups, o) {
    o = o || {};
    var w = o.w || 680, h = o.h || 300, L = 46, R = 8, T = 26, B = 40, ih = h - T - B;
    var fmt = o.fmt || function (v) { return Math.round(v / 1e8).toLocaleString('ko-KR') + '억'; };
    var barFmt = o.barFmt || function (v) { return fmt(v).replace('억', ''); };   // 막대 위 합계 (단위 없이)
    var n = groups.reduce(function (t, g) { return t + g.months.length; }, 0), gapG = groups.length > 1 ? 14 : 0;
    var slot = (w - L - R - gapG * (groups.length - 1)) / Math.max(n, 1), bw = Math.min(34, slot * 0.68);
    var M = Math.max.apply(null, groups.map(function (g) { return Math.max.apply(null, g.months.map(function (x) { return (x.a || 0) + (x.b || 0); })); })) * 1.12 || 1;
    var Y = function (v) { return T + ih - v / M * ih; };
    var g = svg(w, h);
    nice(0, M, 4).forEach(function (t) { var y = Y(t); g += line(L, w - R, y, y, t ? GRID : AX) + text(L - 6, y + 4, fmt(t), { a: 'end', fs: 11, c: T3 }); });
    var x = L, last = groups.length - 1;
    groups.forEach(function (gr, gi) {
      var gx0 = x;
      gr.months.forEach(function (mo) {
        var cx = x + slot / 2, x0 = cx - bw / 2, ya = Y(mo.a || 0), yb = Y((mo.a || 0) + (mo.b || 0)), op = gr.dim ? 0.45 : 1;
        g += '<rect class="hit" x="' + x0 + '" y="' + ya + '" width="' + bw + '" height="' + Math.max(Y(0) - ya, 0.5) + '" rx="3" style="fill:' + W + ';fill-opacity:' + (0.9 * op) + '" ' + tip(mo.tip) + '/>';
        g += '<rect class="hit" x="' + x0 + '" y="' + yb + '" width="' + bw + '" height="' + Math.max(ya - yb - 1.5, 0.5) + '" rx="3" style="fill:' + ACC + ';fill-opacity:' + op + (mo.open ? ';stroke:#fff' : '') + '"' + (mo.open ? ' stroke-dasharray="3 2"' : '') + ' ' + tip(mo.tip) + '/>';
        if (gi === last || slot > 30) g += text(cx, yb - 5, mo.label != null ? mo.label : barFmt((mo.a || 0) + (mo.b || 0)), { fs: slot > 30 ? 11 : 10, fw: gi === last ? 700 : 400, c: gi === last ? W : T2 });
        g += text(cx, h - B + 14, mo.m, { fs: 10.5, c: T3 });
        x += slot;
      });
      g += text((gx0 + x) / 2, h - 8, gr.label, { fs: 12, fw: gi === last ? 700 : 400, c: gi === last ? W : T2 });
      if (gi < last) { g += line(x + gapG / 2, x + gapG / 2, T, h - B + 4, GRID, 1, '2 3'); x += gapG; }
    });
    return g + '</svg>';
  }

  /* ── 3. 도넛(원그래프): 한 계절의 구성 비율 · 오른쪽에 이름·% 목록 ──
     items: [{name, v(%), tip}] — 순서 = 색 순서(계절이 바뀌어도 같은 집단은 같은 색) · o.center = 가운데 글 [큰 글, 작은 글]
     it.ref = 비교값(%)이 있으면 목록에 '평균 n%' 를 함께 (그 값이 비교값보다 8%p 이상 높으면 초록 ▲·낮으면 주황 ▼) · o.refLabel = 그 이름
     o.key = 조각을 누르면 JejuCharts.state[o.key] = 이름 (고르기 버튼과 같은 방식) · o.sel = 고른 조각 이름(나머지는 얇고 흐리게) · o.flag = 목록 이름 앞에 국기 · it.fill = [색, 투명도] 로 그 조각 색 지정(기본 색이 모자랄 때) */
  // 색: 언제 왐서 · 어디 감나 도넛(season_kit.js)과 같은 파스텔 색 (보라 제외) — 트리맵·업종 막대·100% 가로 막대도 같은 순서
  var DONUT_FILL = [['#8fd0ff', 1], ['#ffd54f', 1], ['#a6e88f', 1], ['#ffa07a', 1], ['#d9b38c', 1], ['#80cbc4', 1], [W, .55]];
  // k번째 색을 CSS 색 하나로 (범례 네모·업종 막대용)
  function fill(k) { var f = DONUT_FILL[k % DONUT_FILL.length]; return 'color-mix(in srgb, ' + f[0] + ' ' + Math.round(f[1] * 100) + '%, transparent)'; }
  /* 모양도 season_kit.js 도넛과 통일 (2026-12-21 홍미경): 연한 바탕 고리 위에 조각 · 조각 사이 틈 ·
     고른 조각(o.sel)이 있으면 나머지는 얇고 흐리게 · 가운데 큰 글자 · 오른쪽 이름과 % */
  function donut(items, o) {
    o = o || {};
    var pick = function (it) { return o.key ? ' data-jc="' + o.key + '" data-v="' + esc(it.name) + '"' : ''; };
    var w = o.w || 500, h = o.h || 250, cx = h / 2, cy = h / 2, r = h / 2 - 12, sw = r * .36, C = 2 * Math.PI * r;
    var tot = items.reduce(function (a, i) { return a + (i.v || 0); }, 0) || 1, acc = 0, g = svg(w, h);
    g += '<circle cx="' + cx + '" cy="' + cy + '" r="' + r + '" style="fill:none;stroke:rgba(255,255,255,.1)" stroke-width="' + sw + '"/>';
    items.forEach(function (it, k) {
      var f = it.fill || DONUT_FILL[k % DONUT_FILL.length], L = C * (it.v || 0) / tot;
      if (L <= 0) return;
      var on = !o.sel || o.sel === it.name;
      g += '<circle class="hit"' + pick(it) + ' cx="' + cx + '" cy="' + cy + '" r="' + r + '" transform="rotate(-90 ' + cx + ' ' + cy + ')" ' +
        'stroke-dasharray="' + Math.max(0, L - 2).toFixed(1) + ' ' + C.toFixed(1) + '" stroke-dashoffset="' + (-acc).toFixed(1) + '" stroke-width="' + (on ? sw : sw * .7).toFixed(1) + '" ' +
        'style="fill:none;stroke:' + f[0] + ';stroke-opacity:' + f[1] + ';opacity:' + (on ? 1 : .55) + (o.key ? ';cursor:pointer' : '') + '" ' + tip(it.tip || it.name + ' ' + it.v + '%') + '/>';
      acc += L;
    });
    if (o.center) g += text(cx, cy + 4, o.center[0], { fs: 24, fw: 800 }) + text(cx, cy + 19, o.center[1], { fs: 12, c: T2 });
    // 오른쪽 목록
    var lx = h + 10, rowH = Math.min(26, (h - 10) / items.length), ly0 = cy - rowH * items.length / 2 + rowH / 2;
    items.forEach(function (it, k) {
      var f = it.fill || DONUT_FILL[k % DONUT_FILL.length], y = ly0 + k * rowH, on = !o.sel || o.sel === it.name, op = on ? 1 : .75;
      g += '<rect x="' + lx + '" y="' + (y - 5) + '" width="10" height="10" rx="2" style="fill:' + f[0] + ';fill-opacity:' + f[1] + '"/>' +
        '<g style="opacity:' + op + '">' + (o.flag ? flag(it.name, lx + 16, y - 7, 21, 14) : '') +
        text(lx + (o.flag ? 45 : 16), y + 5, esc(it.name), { a: 'start', fs: 13.5, fw: o.sel === it.name ? 700 : 500 }) +
        text(w - 4, y + 5, (it.v == null ? '--' : it.v.toFixed(1)) + '%' + (it.ref == null ? '' : it.v - it.ref >= 8 ? ' ▲' : it.ref - it.v >= 8 ? ' ▼' : ''), { a: 'end', fs: 13.5, fw: 700, c: it.ref == null ? W : it.v - it.ref >= 8 ? UP : it.ref - it.v >= 8 ? DOWN : W }) +
        (it.ref != null ? text(w - 80, y + 5, (o.refLabel || '평균') + ' ' + it.ref.toFixed(0) + '%', { a: 'end', fs: 11, c: T3 }) : '') + '</g>' +
        '<rect class="hit"' + pick(it) + ' x="' + lx + '" y="' + (y - rowH / 2) + '" width="' + (w - lx) + '" height="' + rowH + '" style="fill:transparent' + (o.key ? ';cursor:pointer' : '') + '" ' + tip(it.tip || it.name) + '/>';
    });
    return g + '</svg>';
  }

  /* ── 3-1. 트리맵: 큰 네모 = 대분류, 안의 작은 네모 = 그 안의 중분류 · 면적 = 금액 비중 ──
     groups: [{name, v(전체 중 %), tip, kids: [{name, v(대분류 안 %), tip}]}] — 순서 = 색 순서
     o.key = 네모를 누르면 state[o.key] = 대분류 이름 · o.sel = 고른 대분류(흰 테두리)
     o.minKid = 전체 중 이 %보다 작은 중분류는 그 업종 안에서 '그 외'로 묶음(기본 2, 두 개 이상일 때만)
     글자가 안 들어가는 칸: 이름 대신 %만 → 그것도 안 되면 비움 · 이름이 안 보인 칸은 그래프 아래 '작은 칸' 한 줄에 모두 적음 */
  var KID_OP = [1, .78, .6, .46, .36, .28];
  // 면적 비율을 지키면서 정사각형에 가깝게 자름 (squarified) → [[x, y, w, h], ...] (vals 순서대로)
  function squarify(vals, x, y, w, h) {
    var sum = function (r) { return r.reduce(function (t, v) { return t + v; }, 0); };
    var tot = sum(vals) || 1, areas = vals.map(function (v) { return v / tot * w * h; }), out = [], i = 0;
    while (i < areas.length) {
      var sh = Math.min(w, h), row = [areas[i]], j = i + 1;
      var worst = function (r) { var t = sum(r); return Math.max(sh * sh * Math.max.apply(null, r) / (t * t), t * t / (sh * sh * Math.min.apply(null, r))); };
      while (j < areas.length && worst(row.concat([areas[j]])) <= worst(row)) row.push(areas[j++]);
      var t = sum(row);
      if (w >= h) { var cw = t / h, yy = y; row.forEach(function (a) { out.push([x, yy, cw, a / cw]); yy += a / cw; }); x += cw; w -= cw; }
      else { var ch = t / w, xx = x; row.forEach(function (a) { out.push([xx, y, a / ch, ch]); xx += a / ch; }); y += ch; h -= ch; }
      i = j;
    }
    return out;
  }
  function treemap(groups, o) {
    o = o || {};
    var w = o.w || 560, h = o.h || 320, g = svg(w, h);
    var tw = function (str, fs) { return String(str).split('').reduce(function (t, c) { return t + (/[0-9.%\s]/.test(c) ? fs * .58 : fs * .98); }, 0); };
    var gs = groups.map(function (gr, k) { return { gr: gr, k: k }; }).filter(function (x) { return x.gr.v > 0; }).sort(function (a, b) { return b.gr.v - a.gr.v; });
    var rs = squarify(gs.map(function (x) { return x.gr.v; }), 0, 0, w, h), selR = null, hid = [], minKid = o.minKid == null ? 2 : o.minKid;
    gs.forEach(function (x, i) {
      var gr = x.gr, f = DONUT_FILL[x.k % DONUT_FILL.length], R = rs[i], on = o.sel === gr.name;
      var pk = o.key ? ' data-jc="' + o.key + '" data-v="' + esc(gr.name) + '"' : '', cur = o.key ? ';cursor:pointer' : '';
      var gl = gr.name + ' ' + Math.round(gr.v) + '%', head = R[3] >= 50 && R[2] >= tw(gl, 12.5) + 12 ? 20 : 0;
      // 대분류 바탕 + 이름 띠
      g += '<rect class="hit"' + pk + ' x="' + (R[0] + 1) + '" y="' + (R[1] + 1) + '" width="' + Math.max(R[2] - 2, .5) + '" height="' + Math.max(R[3] - 2, .5) + '" rx="4" style="fill:' + f[0] + ';fill-opacity:' + (f[1] * .25).toFixed(2) + cur + '" ' + tip(gr.tip || gl) + '/>';
      if (head) g += text(R[0] + 7, R[1] + 15, '<tspan font-weight="700">' + esc(gr.name) + '</tspan> ' + Math.round(gr.v) + '%', { a: 'start', fs: 12.5, pe: 1 });
      // 중분류
      var ks = (gr.kids || []).filter(function (kd) { return kd.v > 0; }).sort(function (a, b) { return b.v - a.v; });
      var tiny = ks.filter(function (kd) { return kd.v * gr.v / 100 < minKid; });
      if (tiny.length >= 2) {   // 아주 작은 세부 업종 → '그 외' 하나로
        ks = ks.filter(function (kd) { return tiny.indexOf(kd) < 0; }).concat([{ name: '그 외', list: tiny.map(function (kd) { return kd.name; }).join('·'), v: tiny.reduce(function (t, kd) { return t + kd.v; }, 0),
          tip: gr.name + ' › 그 외 (작은 세부 업종 ' + tiny.length + '개)\n' + tiny.map(function (kd) { return kd.name + ' ' + kd.v.toFixed(1) + '%'; }).join('\n') }]);
      }
      if (ks.length && R[2] > 6 && R[3] - head > 6) {
        squarify(ks.map(function (kd) { return kd.v; }), R[0] + 3, R[1] + head + 3, R[2] - 6, R[3] - head - 6).forEach(function (q, j) {
          var kd = ks[j], op = f[1] * KID_OP[Math.min(j, KID_OP.length - 1)], ink = op >= .5 ? INK : W;
          g += '<rect class="hit"' + pk + ' x="' + (q[0] + 1) + '" y="' + (q[1] + 1) + '" width="' + Math.max(q[2] - 2, .5) + '" height="' + Math.max(q[3] - 2, .5) + '" rx="3" style="fill:' + f[0] + ';fill-opacity:' + op.toFixed(2) + cur + '" ' + tip(kd.tip || kd.name) + '/>';
          var pv = Math.round(kd.v) + '%', nw = tw(kd.name, 11.5);
          if (!head) return;   // 이름 띠가 없는 작은 업종은 세부 업종 대신 업종 이름만 (아래)
          if (q[2] >= nw + 10 && q[3] >= 34) g += text(q[0] + 6, q[1] + 16, esc(kd.name), { a: 'start', fs: 11.5, fw: 600, c: ink, pe: 1 }) + text(q[0] + 6, q[1] + 30, pv, { a: 'start', fs: 11, c: ink, pe: 1 });
          else if (q[2] >= nw + 10 && q[3] >= 18) g += text(q[0] + 6, q[1] + q[3] / 2 + 4, esc(kd.name), { a: 'start', fs: 11.5, fw: 600, c: ink, pe: 1 });
          else {   // 이름이 안 들어감 → %만 (그것도 안 되면 비움) · 아래 '작은 칸'에 적음
            if (q[2] >= tw(pv, 10.5) + 6 && q[3] >= 15) g += text(q[0] + q[2] / 2, q[1] + q[3] / 2 + 4, pv, { fs: 10.5, c: ink, pe: 1 });
            hid.push(esc(gr.name) + ' › ' + esc(kd.name) + (kd.list ? '(' + esc(kd.list) + ')' : '') + ' ' + kd.v.toFixed(1) + '%');
          }
        });
      }
      if (!head) {
        var gp = Math.round(gr.v) + '%';
        if (R[2] >= tw(gr.name, 11) + 8 && R[3] >= 18) g += text(R[0] + 5, R[1] + R[3] / 2 + 4, esc(gr.name), { a: 'start', fs: 11, fw: 700, c: W, pe: 1 });
        else {
          if (R[2] >= tw(gp, 10.5) + 6 && R[3] >= 15) g += text(R[0] + R[2] / 2, R[1] + R[3] / 2 + 4, gp, { fs: 10.5, fw: 700, c: W, pe: 1 });
          hid.push('<b>' + esc(gr.name) + '</b> ' + gr.v.toFixed(1) + '%');
        }
      }
      g += '<rect x="' + (R[0] + 1) + '" y="' + (R[1] + 1) + '" width="' + Math.max(R[2] - 2, .5) + '" height="' + Math.max(R[3] - 2, .5) + '" rx="4" style="fill:none;stroke:rgba(6,22,34,.55)" stroke-width="1.5" pointer-events="none"/>';
      if (on) selR = R;
    });
    if (selR) g += '<rect x="' + (selR[0] + 1.5) + '" y="' + (selR[1] + 1.5) + '" width="' + Math.max(selR[2] - 3, .5) + '" height="' + Math.max(selR[3] - 3, .5) + '" rx="4" style="fill:none;stroke:' + W + '" stroke-width="3" pointer-events="none"/>';
    return g + '</svg>' + (hid.length ? '<div class="jc-how"><b>작은 칸</b> · ' + hid.join(' · ') + '</div>' : '');
  }

  /* ── 4. 국기: 작은 단순화 국기 (외부 그림 없이 SVG로) ── */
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

  /* ── 5. 흐름 지도: 어디서 제주로 오나 · 화살표 굵기 = 비중 ──
     한눈에 보이도록 납작하게: 왼쪽 = 본토(축소) · 가운데 = 제주(크게 확대) · 오른쪽 = 국기 한 줄
     map = window.JEJU_MAP · dom: [{name, lon, lat, share, tip, bend, dx, dy, anchor}] (흰 화살표, 왼쪽에서)
     fr: [{name, share, sub, up, tip, key}] (강조색 화살표, 오른쪽 국기에서) */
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
    // 제주 섬: 어디 감나 지도와 같은 해안선(jeju_coast.js) · 같은 3D 유리 모양(island3d.js) — 파일이 없으면 예전 모양
    if (je) {
      var JI = window.JejuIsland, JCo = window.JEJU_COAST, jd = je.d;
      if (JI && JCo && JCo.coast) jd = JI.smooth(JCo.coast.map(function (q) { return [(q[1] - pr.lon0) * pr.k * pr.scale, (pr.lat0 - q[0]) * pr.scale]; }));
      g += '<g transform="translate(' + (J[0] - JC[0] * SJ) + ',' + (J[1] - JC[1] * SJ) + ') scale(' + SJ + ')">' +
        (JI ? JI.svg(jd, { u: 1 / SJ }) : '<path d="' + jd + '" style="fill:' + ACC + ';fill-opacity:.8;stroke:#fff" stroke-width="' + (1.4 / SJ) + '"/>') + '</g>';
    }
    // 화살표: from → 제주 둘레(타원)까지 휘어진 선 + 끝 삼각형
    function arrow(a, col, s, bend, t, at) {
      var w = wOf(s), dx = J[0] - a[0], dy = J[1] - a[1], L = Math.hypot(dx, dy);
      var cx = (a[0] + J[0]) / 2 - dy / L * bend, cy = (a[1] + J[1]) / 2 + dx / L * bend;
      var ex = J[0] - cx, ey = J[1] - cy, eL = Math.hypot(ex, ey), ux = ex / eL, uy = ey / eL;
      var R = 1 / Math.sqrt(ux * ux / (RX * RX) + uy * uy / (RY * RY));
      var hl = 6 + w * 0.55, hw = 4 + w * 0.55, bx = J[0] - ux * R, by = J[1] - uy * R, sx = bx - ux * hl, sy = by - uy * hl;
      return '<path d="M' + a[0].toFixed(1) + ',' + a[1].toFixed(1) + 'Q' + cx.toFixed(1) + ',' + cy.toFixed(1) + ' ' + sx.toFixed(1) + ',' + sy.toFixed(1) + '" style="fill:none;stroke:' + col + ';stroke-opacity:.85" stroke-width="' + w.toFixed(1) + '" stroke-linecap="round"/>' +
        '<polygon points="' + bx.toFixed(1) + ',' + by.toFixed(1) + ' ' + (sx - uy * hw).toFixed(1) + ',' + (sy + ux * hw).toFixed(1) + ' ' + (sx + uy * hw).toFixed(1) + ',' + (sy - ux * hw).toFixed(1) + '" style="fill:' + col + '"/>' +
        '<path class="hit" d="M' + a[0].toFixed(1) + ',' + a[1].toFixed(1) + 'Q' + cx.toFixed(1) + ',' + cy.toFixed(1) + ' ' + bx.toFixed(1) + ',' + by.toFixed(1) + '" style="fill:none;stroke:transparent" stroke-width="' + Math.max(w + 10, 16) + '" ' + tip(t) + (at || '') + '/>';
    }
    // 외국인: 오른쪽 한 줄에 국기를 비중 큰 순으로 (이름·비중·변화를 한 줄에)
    var fl = '', gapY = Math.min(40, (H0 - 24) / Math.max(fr.length, 1)), top0 = (H0 - gapY * (fr.length - 1)) / 2 - 10, FX = 905;
    fr.forEach(function (f, i) {
      var y = top0 + i * gapY, mid = (fr.length - 1) / 2;
      var at = f.key ? ' data-cty="' + esc(f.key) + '"' : '';   // key 를 주면 누를 수 있음 (누게 오맨 나라 창)
      g += arrow([FX - 12, y + 10], ACC, f.share, (i - mid) * 6, f.tip, at);
      fl += flag(f.name, FX, y, 30, 20) +
        '<text x="' + (FX + 40) + '" y="' + (y + 15) + '" font-size="13"><tspan font-weight="700" style="fill:#fff">' + esc(f.name) + '</tspan>' +
        '<tspan dx="8" font-weight="700" style="fill:' + ACC + '">' + f.share.toFixed(1) + '%</tspan>' +
        (f.sub ? '<tspan dx="6" font-size="11.5" style="fill:' + (f.up ? UP : DOWN) + '">' + f.sub + '</tspan>' : '') + '</text>' +
        '<rect class="hit" x="' + FX + '" y="' + (y - 6) + '" width="' + (W0 - FX) + '" height="' + gapY + '" style="fill:transparent" ' + tip(f.tip) + at + (at ? ' tabindex="0" role="button" aria-label="' + esc(f.name) + ' 자세히 보기"' : '') + '/>';
    });
    // 내국인: 권역 중심 → 제주
    var dl = '';
    dom.forEach(function (r) {
      var a = P(r.lon, r.lat);
      g += arrow(a, 'rgba(255,255,255,.95)', r.share, r.bend || 0, r.tip);
      dl += '<circle cx="' + a[0].toFixed(1) + '" cy="' + a[1].toFixed(1) + '" r="4" style="fill:#fff;stroke:rgba(6,22,34,.6)" stroke-width="1.5"/>' +
        '<text x="' + (a[0] + (r.dx == null ? 8 : r.dx)).toFixed(1) + '" y="' + (a[1] + (r.dy == null ? -7 : r.dy)).toFixed(1) + '" text-anchor="' + (r.anchor || 'start') + '" font-size="12" style="paint-order:stroke;stroke:rgba(6,22,34,.6);stroke-width:3px"><tspan font-weight="700" style="fill:#fff">' + r.name + '</tspan><tspan dx="4" font-weight="700" style="fill:#fff">' + r.share.toFixed(1) + '%</tspan></text>';
    });
    g += text(J[0], J[1] + 6, '제주', { fs: 20, fw: 700, c: window.JejuIsland ? W : INK }) + text(J[0], J[1] + RY + 16, '제주 (크게 확대)', { fs: 11, c: T3 });
    return g + dl + fl + '</svg>';
  }

  /* ── AI 인사이트 (탭·계절별) ── /api/insights/season */
  var AI = {};
  function aiPanel(tab, season, examples) {
    var q = questionOf(tab, season), mode = modeOf(), cur = AI[aiKey(tab, season, q)];
    var li = function (a) { return a && a.length ? '<ul>' + a.map(function (x) { return '<li>' + esc(x) + '</li>'; }).join('') + '</ul>' : '<p>--</p>'; };
    // 가운데 칸 = 근거 데이터 (2026-12-21 '주의할 점' 대신)
    //   머리: 분석 기간 · 비교 계절 → AI가 쓴 근거(basis)를 먼저, 카드마다 번호·수치 문장·작은 막대·'그래프 보기' → 나머지는 접어 둠
    var evBars = function (e) {
      if (!e.bars || !e.bars.length) return '';
      if (e.unit === 'chg') {   // 증감률: 가운데 0 기준 +/− 막대
        var m = Math.max.apply(null, e.bars.map(function (b) { return Math.abs(b.v); })) || 1;
        return '<div class="ebs chg">' + e.bars.map(function (b) {
          var w = Math.abs(b.v) / m * 50;
          return '<div class="eb"><span>' + esc(b.name) + '</span><i><b class="' + (b.v < 0 ? 'neg' : '') + '" style="left:' + (b.v < 0 ? 50 - w : 50) + '%;width:' + w + '%"></b></i><em>' + pct(b.v) + '</em></div>';
        }).join('') + '</div>';
      }
      var mx = Math.max.apply(null, e.bars.map(function (b) { return b.v; })) || 1;
      return '<div class="ebs">' + e.bars.map(function (b) {
        return '<div class="eb"><span>' + esc(b.name) + '</span><i><b style="width:' + (b.v / mx * 100) + '%"></b></i><em>' + b.v.toFixed(1) + '%</em></div>';
      }).join('') + '</div>';
    };
    var evCard = function (e, on) {
      return '<div class="evc' + (on ? ' on' : '') + '"><div class="et"><span class="n">' + e.n + '</span>' + esc(e.text.replace(/^[①②③]\s*/, '')) + '</div>' + evBars(e) +
        '<button type="button" class="eg" data-evgo="' + esc(e.chart) + '" data-opt="' + esc(JSON.stringify(e.opt || {})) + '">' + esc(e.label) + ' 보기 →</button></div>';
    };
    var evBox = function (cur) {
      var evs = cur.evidence || [], basis = (cur.result && cur.result.basis) || [], P = cur.period;
      var used = evs.filter(function (e) { return basis.indexOf(e.n) >= 0; }), rest = evs.filter(function (e) { return used.indexOf(e) < 0; });
      var cmp = P && P.compare && P.compare.base ? P.compare : null, cov = cmp && cmp.label.indexOf('코로나') >= 0 ? cmp.label.slice(cmp.label.indexOf('코로나')) : '';
      var head = P ? '<div class="evp">분석 기간 <b>' + esc(P.label) + '</b>' + (P.label === '최근 3년' ? ' (' + P.start.replace('-', '.') + '~' + P.end.replace('-', '.') + ')' : '') +
        (cmp ? ' · 비교 <b>' + cmp.base + ' ' + season + ' → ' + cmp.now + ' ' + season + '</b>' : '') + (cov ? '<br><span class="cv">' + esc(cov) + '</span>' : '') + '</div>' : '';
      if (!evs.length) return head + '<p>--</p>';
      return head + '<div class="evw">' +
        (used.length ? '<div class="evs">AI가 이 해설에 쓴 근거 ' + used.length + '개</div>' + used.map(function (e) { return evCard(e, true); }).join('') : '') +
        (rest.length ? (used.length ? '<details class="evr"><summary>나머지 근거 ' + rest.length + '개</summary>' : '<div class="evs">AI에게 보낸 근거 ' + rest.length + '개</div>') +
          rest.map(function (e) { return evCard(e, false); }).join('') + (used.length ? '</details>' : '') : '') + '</div>';
    };
    // 분석 종류마다 위 = 데이터로 바로 계산한 것(AI 없이 바로 나옴), 아래 = AI 해설 (2026-12-23)
    var an = AN[anKey(tab, season)], data = '';
    if (!q) data = !an || an.loading ? '<div class="msg"><span class="jc-spin"></span>데이터를 계산하는 중…</div>' : an.error ? '<div class="msg">' + esc(an.error) + '</div>' : DATA_BOX[mode](an.d);
    var body = '', cut = cur && cur.result && cur.result.truncated ? '<p class="cut">AI 답이 중간에 끊겨 끝난 문장까지만 보여 줍니다. 다시 누르면 새로 받습니다.</p>' : '';
    if (cur && cur.result && (cur.result.unverified || []).length) cut += '<p class="cut">확인 필요 · 근거 데이터에서 찾지 못한 숫자: ' + esc(cur.result.unverified.join(', ')) + '</p>';
    if (cur && cur.loading) body = '<div class="msg"><span class="jc-spin"></span>AI가 ' + season + ' 데이터를 읽고 ' + (q ? '답' : '해설') + '을 쓰는 중… (최대 1분)</div>';
    else if (cur && cur.error) body = '<div class="msg"><b>AI 해설을 받지 못했습니다.</b> ' + esc(cur.error) + (q ? '' : ' 위 숫자는 AI 없이 계산한 것이라 그대로 볼 수 있습니다.') + '</div>';
    else if (cur && cur.result) body = '<div class="res' + (q || mode === 'summary' ? '' : ' two') + '"><div><h4>' + (q ? 'Q. ' + esc(q) : 'AI ' + modeName(mode, tab)) + (cur.is_mock ? ' · MOCK 응답' : '') + '</h4><p>' + esc(cur.result.summary) + '</p>' + cut + '</div>' +
      (q || mode === 'summary' ? '<div><h4>근거 데이터</h4>' + evBox(cur) + '</div>' : '') + '<div><h4>지자체·관광공사 제안</h4>' + li(cur.result.actions) + '</div></div>';
    else if (!q && an && an.d) body = '<div class="msg">' + (mode === 'summary' ? '잠시 뒤 AI가 이 숫자를 읽고 해설을 씁니다.' : '\'AI 해설 받기\'를 누르면 AI가 이 숫자를 풀어 씁니다.') + ' 집계값만 보내고 원본 데이터는 보내지 않습니다.</div>';
    if (cur && cur.error && cur.facts) body += '<details class="jc-t"><summary>이 화면의 근거 숫자 ' + cur.facts.length + '줄</summary><pre>' + cur.facts.map(function (f) { return '· ' + esc(f); }).join('\n') + '</pre></details>';
    ensure(tab, season);
    return '<div class="jc-ai" data-ai-tab="' + tab + '" data-ai-season="' + season + '"><div class="top"><h3><i>✦</i>AI 인사이트 <small style="font-weight:400;color:' + T3 + '">' + season + '</small></h3>' +
      // 질문 입력은 상단 검색창(search.js 드롭다운)이 맡음 → 여기엔 분석 종류와 'AI 해설 받기' 버튼만
      '<button type="button" class="go" data-aigo' + (cur && cur.loading ? ' disabled' : '') + '>' + (cur && (cur.result || cur.error) ? '다시 받기' : 'AI 해설 받기') + '</button></div>' +
      '<div class="jc-chips modes">' + Object.keys(MODES).map(function (m) { return '<button type="button" class="' + (!q && m === mode ? 'on' : '') + '" data-aimode="' + m + '">' + modeName(m, tab) + '</button>'; }).join('') + '</div>' +
      '<div class="jc-chips"><span class="lab">질문 예시</span>' + (examples || []).map(function (x) { return '<button type="button" data-aiq="' + esc(x) + '">' + esc(x) + '</button>'; }).join('') + '</div>' +
      (data ? '<div class="dbox">' + data + '</div>' : '') + body + '</div>';
  }

  /* 분석 종류: 숫자는 /api/insights/season/analysis 가 계산 (AI 서버가 꺼져 있어도 나옴), AI는 글로 풀기만 — 2026-12-23 */
  var MODES = { summary: '요약', trend: '추세 해설', anomaly: '평소와 다른 달', compare: '두 해 비교' };
  // 뭐에 쓰젠은 첫 타일이 이미 전체 추세라 '업종별 추세' (2026-12-23)
  function modeName(m, tab) { return m === 'trend' && tab === 'what' ? '업종별 추세' : MODES[m]; }
  var AN = {}, autoT = null;
  var ymKo = function (ym) { return ym.slice(0, 4) + '년 ' + (+ym.slice(5)) + '월'; };
  var diffC = function (v) { return v == null || !v ? '#fff' : v > 0 ? UP : DOWN; };
  function cmpOf(tab, season) { return (state.aiCmp || {})[tab + '|' + season] || {}; }   // 두 해 비교에서 고른 해 {base, target}
  function anKey(tab, season) { var c = cmpOf(tab, season); return [tab, season, c.base || '', c.target || ''].join('|'); }
  function modeOf() { return state.aiMode || 'summary'; }
  function questionOf(tab, season) { var a = state.aiQ; return a && a.k === tab + '|' + season ? a.q : ''; }
  function aiKey(tab, season, q) { return q ? tab + '|' + season + '|q|' + q : [tab, season, modeOf(), modeOf() === 'compare' ? anKey(tab, season) : ''].join('|'); }
  function periodQ() { var R = window.JejuPeriod && JejuPeriod.range; return R ? { start: R.start, end: R.end } : {}; }
  var graphBtn = function (k, opt, t) { return '<button type="button" class="eg" data-evgo="' + k + '" data-opt="' + esc(JSON.stringify(opt || {})) + '">' + t + ' 보기 →</button>'; };
  // 업종별 추세: 내국인·외국인마다 처음 해 → 마지막 해에 하루 소비가 많이 늘고 줄어든 업종 (막대 = 달라진 금액)
  function industryBox(d) {
    if (!(d.industries || []).length) return '<p>고른 기간에 ' + d.season + '이 하나뿐이라 업종별 추세를 낼 수 없습니다. 기간을 넓혀 보세요.</p>';
    var seq = function (ps) { return ps.map(function (p) { return p.text.replace(/ 원$/, ''); }).join(' → ') + ' 원'; };
    var full = function (ps) { return ps.map(function (p) { return p.season_year + '년 ' + p.text + (p.covid ? ' (코로나 기간)' : ''); }).join('\n'); };
    var y = d.industries[0].total, cov = d.industries.some(function (g) { return g.total[0].covid; });
    return '<h4>' + y[0].season_year + '→' + y[y.length - 1].season_year + ' ' + d.season + ', 어떤 업종이 소비를 움직였나 (하루 평균)</h4><div class="tr3 ind3">' + d.industries.map(function (g) {
      var all = g.up.concat(g.down), mx = Math.max.apply(null, all.map(function (i) { return Math.abs(i.change); })) || 1, n = g.total.length;
      var rows = function (t, xs, c) {
        return '<div class="gh">' + t + '</div>' + (xs.length ? xs.map(function (i) {
          return '<div class="ir" data-tip="' + esc(i.name + '\n' + full(i.points)) + '"><span>' + esc(i.name) + '</span><i><b style="width:' + (Math.abs(i.change) / mx * 100) + '%;background:' + c + '"></b></i><em>' + i.change_text + '</em><em style="color:' + c + '">' + i.pct_text + '</em>' +
            '<small>' + seq(n > 3 ? [i.points[0], i.points[n - 1]] : i.points) + '</small></div>';
        }).join('') : '<p class="nt">눈에 띄게 ' + t + '이 없습니다.</p>');
      };
      return '<div><div class="tn"><b>' + g.who + '</b> 전체 ' + seq(n > 3 ? [g.total[0], g.total[n - 1]] : g.total) + '</div>' +
        rows('늘어난 업종', g.up, UP) + rows('줄어든 업종', g.down, DOWN) + '</div>';
    }).join('') + '</div><p class="nt">막대 = 처음 해와 마지막 해의 하루 소비 차이(내국인·외국인 칸마다 길이 기준이 다름). 물가가 오른 몫이 들어 있고, 항공운송(항공권 결제)은 뺐습니다.' +
      (cov ? ' 처음 해가 코로나 기간(2020~2023년)이라 변화가 크게 나올 수 있습니다.' : '') + (d.end >= '2026-03' ? ' 외국인은 2026년 3월부터 집계 기준 변화가 의심되어 그 전까지만 봅니다.' : '') + ' ' + graphBtn('ind', {}, '업종 그래프') + '</p>';
  }
  var DATA_BOX = {
    summary: function (d) {
      return '<h4>데이터로 바로 본 핵심</h4>' + (d.headlines.length ? '<ul class="hl">' + d.headlines.map(function (h) {
        return '<li><button type="button" data-aimode="' + h.kind + '">' + (h.kind === 'trend' && d.tab === 'what' ? '추세' : MODES[h.kind]) + '</button><span>' + esc(h.text) + '</span></li>';
      }).join('') + '</ul>' : '<p>고른 기간에 ' + d.season + '이 하나뿐이라 추세와 비교를 낼 수 없습니다.</p>');
    },
    trend: function (d) {
      if (d.tab === 'what') return industryBox(d);
      return '<h4>해마다 ' + d.season + ' 하루 평균 ' + '방문객</h4><div class="tr3">' + d.trend.map(function (t) {
        var mx = Math.max.apply(null, t.points.map(function (p) { return p.value; })) || 1;
        return '<div><div class="tn">' + t.name + ' <b style="color:' + diffC(t.direction) + '">' + (t.text || '해가 하나뿐이라 추세 없음') + '</b></div><div class="ebs">' + t.points.map(function (p) {
          return '<div class="eb"><span>' + p.season_year + (p.covid ? ' 코로나' : '') + '</span><i><b style="width:' + (p.value / mx * 100) + '%;opacity:' + (p.covid ? .5 : 1) + '"></b></i><em>' + p.text + '</em></div>';
        }).join('') + '</div></div>';
      }).join('') + '</div><p class="nt">막대 길이는 칸마다 따로 잡았습니다. 옅은 막대 = 코로나 기간(2020~2023년)에 든 해. ' + graphBtn('monthly', {}, '달마다 그래프') + '</p>';
    },
    anomaly: function (d) {
      var u = d.unusual;
      return '<h4>' + d.season + '에 평소와 크게 달랐던 달</h4>' + (u.items.length ? '<div class="odd">' + u.items.map(function (i) {
        return '<div class="evc"><div class="oh"><b>' + ymKo(i.year_month) + '</b> ' + i.who + '<em style="color:' + diffC(i.diff_pct) + '">' + pct(i.diff_pct) + '</em></div>' +
          '<div class="et">실제 <b>' + i.value + '</b> · 평소대로라면 약 ' + i.expected + '</div>' +
          '<div class="tg">함께 나타난 것' + (i.together.length ? '<ul>' + i.together.map(function (x) { return '<li>' + esc(x) + '</li>'; }).join('') + '</ul>' : ': 팀 자료에서 찾지 못했습니다') + '</div></div>';
      }).join('') + '</div>' : '') + '<p class="nt">' + (u.note ? esc(u.note) + ' ' : '') + (u.more ? '이 밖에 ' + u.more + '달이 더 있습니다. ' : '') +
        (u.items.length ? '\'평소\' = 그 해의 수준 × 그 달의 계절 높낮이로 예상한 값(10% 넘게 다르면 표시). 함께 나타난 것은 원인이라는 뜻이 아닙니다. ' : '') + graphBtn('monthly', d.tab === 'what' ? { trView: 'month' } : {}, '달마다 그래프') + '</p>';
    },
    compare: function (d) {
      var c = d.compare; if (!c) return '<p>고른 기간에 ' + d.season + '이 하나뿐이라 두 해를 비교할 수 없습니다. 기간을 넓혀 보세요.</p>';
      var pick = function (side) {
        return '<div class="jc-chips"><span class="lab">' + (side === 'base' ? '기준' : '비교') + '</span>' + c.years.map(function (y) {
          var off = side === 'base' ? y >= c.target : y <= c.base;
          return '<button type="button" class="' + (y === c[side] ? 'on' : '') + '" data-aicmp="' + side + '" data-v="' + y + '"' + (off ? ' disabled' : '') + '>' + y + '</button>';
        }).join('') + '</div>';
      };
      return '<h4>같은 ' + d.season + ' 두 해 비교</h4>' + (c.years.length > 2 ? '<div class="pk">' + pick('base') + pick('target') + '</div>' : '') +
        '<div class="cmp"><div class="h"><span></span><span>' + c.base + ' ' + d.season + '</span><span>' + c.target + ' ' + d.season + '</span><span>변화</span></div>' + c.rows.map(function (r) {
          return '<div><span>' + esc(r.name) + '</span><span>' + r.base + '</span><span>' + r.target + '</span><span style="color:' + (/일$/.test(r.change_text) ? '#fff' : diffC(r.change)) + '"' + (r.note ? ' title="' + esc(r.note) + '"' : '') + '>' + r.change_text + '</span></div>';
        }).join('') + '</div><p class="nt">비중(%p)은 분류마다 가장 늘고 줄어든 것만 적었습니다.' + (c.covid.length ? ' ' + c.covid.join('·') + '년은 코로나 기간이라 변화가 크게 튈 수 있습니다.' : '') +
        (c.rows.some(function (r) { return r.note; }) ? ' 외국인 소비는 2026년 3월부터 집계 기준 변화가 의심되어 비교하지 않습니다.' : '') + (c.note ? ' ' + esc(c.note) : '') + '</p>';
    }
  };
  // 드롭다운이 그려질 때: 계산값을 받고, 요약은 1.5초 뒤 AI 해설을 스스로 받음 (탭·계절마다 한 번 · 그 사이 질문하면 하지 않음)
  function ensure(tab, season) {
    var k = anKey(tab, season), c = cmpOf(tab, season);
    if (!AN[k]) {
      AN[k] = { loading: true };
      JejuAPI.get('/api/insights/season/analysis', Object.assign({ tab: tab, season: season, base: c.base || null, target: c.target || null }, periodQ())).then(function (d) {
        AN[k] = { d: d }; redraw('ai');
      }, function (err) { AN[k] = { error: err && err.detail ? err.detail : 'API 서버에 연결하지 못했습니다.' }; redraw('ai'); setTimeout(function () { delete AN[k]; }, 3000); });
    }
    clearTimeout(autoT);
    if (modeOf() !== 'summary' || questionOf(tab, season) || AI[aiKey(tab, season, '')] || !AN[k].d) return;
    autoT = setTimeout(function () {
      var box = document.querySelector('.jc-ai'), inp = searchInput();
      if (!box || !box.offsetParent || box.dataset.aiSeason !== season || (inp && inp.value.trim())) return;   // 닫았거나 질문을 쓰는 중
      if (modeOf() === 'summary' && !questionOf(tab, season) && !AI[aiKey(tab, season, '')]) askAI(tab, season, '');
    }, 1500);
  }
  function askAI(tab, season, q) {
    clearTimeout(autoT);
    q = q || ''; state.aiQ = q ? { k: tab + '|' + season, q: q } : null;
    var k = aiKey(tab, season, q), c = !q && modeOf() === 'compare' ? cmpOf(tab, season) : {};
    if (AI[k] && AI[k].loading) { redraw('ai'); return; }   // 이미 묻는 중
    var again = AI[k] && AI[k].result ? Date.now() : null;   // '다시 받기': 브라우저가 기억한 답 대신 새로 받음
    AI[k] = { loading: true }; redraw('ai');
    // 화면과 같은 기간으로 (기간 달력에서 고른 기간 · 안 고르면 서버 기본 최근 3년)
    var params = Object.assign({ tab: tab, season: season, question: q || null, mode: q ? null : modeOf(), base: c.base || null, target: c.target || null, again: again }, periodQ());
    JejuAPI.get('/api/insights/season', params, { timeout: 90000 }).then(function (d) {
      AI[k] = { result: d.result, is_mock: d.is_mock, facts: d.facts, evidence: d.evidence, period: d.period }; redraw('ai');
    }, function (err) {
      var msg = JejuAPI.why(err);
      JejuAPI.get('/api/insights/season', Object.assign({}, params, { preview: true })).then(function (pv) {
        AI[k] = { error: msg, facts: pv.facts }; redraw('ai');
      }, function () { AI[k] = { error: msg }; redraw('ai'); });
    });
  }
  document.addEventListener('click', function (e) {
    var m = e.target.closest('[data-aimode]'), y = e.target.closest('[data-aicmp]'); if (!m && !y) return;
    var box = (m || y).closest('.jc-ai'), tab = box.dataset.aiTab, season = box.dataset.aiSeason, inp = searchInput();
    if (m) {
      state.aiMode = m.dataset.aimode; state.aiQ = null; if (inp) inp.value = '';
      redraw('ai'); return;
    }
    var an = AN[anKey(tab, season)], c = an && an.d && an.d.compare; if (!c) return;
    var pick = { base: c.base, target: c.target }; pick[y.dataset.aicmp] = +y.dataset.v;
    state.aiCmp = state.aiCmp || {}; state.aiCmp[tab + '|' + season] = pick;
    redraw('ai');
  });
  // 근거 카드의 '그래프 보기' → 그 그래프 타일로 스크롤 + 잠깐 빛남 (분류·전체/내국인/외국인 버튼도 근거에 맞게 바꿈)
  var EV_FIND = { nat: '전국과 비교한 제주', map: '어디서 제주로 오나', monthly: '달마다', dim: '이 계절엔 누가 오나', ind: '어디에 쓰나', cty: '어느 나라 관광객', wf: '늘고 있나', sum: '한눈에', who: '어느 연령대가 쓰나' };
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-evgo]'); if (!b) return;
    var k = b.dataset.evgo, opt = {}; try { opt = JSON.parse(b.dataset.opt || '{}'); } catch (x) {}
    if (opt.dim) { state.dim = opt.dim; redraw('dim'); }
    if (opt.trView) { state.trView = opt.trView; redraw('trView'); }   // 뭐에 쓰젠 첫 타일: 해마다/달마다
    if (opt.vt) { state.vt = opt.vt; redraw('vt'); }
    var tiles = [].slice.call(document.querySelectorAll('.tile'));
    var t = k === 'kpi' ? document.querySelector('.tile.kpi') : tiles.filter(function (x) { var h = x.querySelector('h2,h3,.head,.hd'); return (h ? h.textContent : x.textContent.slice(0, 80)).indexOf(EV_FIND[k]) >= 0; })[0];
    if (!t) return;
    if (window.JejuSearch && JejuSearch.close) JejuSearch.close();   // 드롭다운을 닫고 그래프로
    t.scrollIntoView({ behavior: 'smooth', block: k === 'kpi' ? 'start' : 'center' });
    var fl = k === 'kpi' ? [].slice.call(document.querySelectorAll('.tile.kpi')) : [t];
    fl.forEach(function (x) { x.classList.remove('jc-flash'); void x.offsetWidth; x.classList.add('jc-flash'); });
    setTimeout(function () { fl.forEach(function (x) { x.classList.remove('jc-flash'); }); }, 1800);
  });
  // 상단 검색창 글자 (드롭다운 모드) — 예시 질문을 누르면 검색창에도 그 질문을 채움
  var searchInput = function () { return window.JejuSearch && JejuSearch.input ? JejuSearch.input() : null; };
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-aiq]'), g = e.target.closest('[data-aigo]'); if (!b && !g) return;
    var box = (b || g).closest('.jc-ai'), inp = searchInput(), q = b ? b.dataset.aiq : questionOf(box.dataset.aiTab, box.dataset.aiSeason);
    if (b && inp) inp.value = q;
    askAI(box.dataset.aiTab, box.dataset.aiSeason, q);
  });

  /* 비교 짝 (누게 오맨·뭐에 쓰젠 공통, 백엔드 season.py _pair 와 같은 규칙) — 2026-12-21 (최글라라: 팀 기간 규칙)
     고른 기간 안 이 계절 중 처음 → 끝 (석 달이 다 찬 계절이 둘 이상이면 그것끼리). 기간 안에 하나뿐이면 비교 없음 — 기간 밖 전년을 쓰지 않음.
     trend 는 고른 기간 그대로(span.from() = 기간 시작) 받음. 비교하는 두 계절 중 하나라도 코로나 기간(2020~2023)이면 covid = true + '코로나 기간 포함' 문구 */
  function span(trend, ko) {
    var R = span.range(), all = trend.filter(function (p) { return p.season === ko && p.end_month >= R.start && p.start_month <= R.end; });
    var full = all.filter(function (p) { return p.is_complete; }), ins = full.length ? full : all;
    if (!ins.length) return null;
    var now = ins[ins.length - 1], mode = ins.length > 1 ? 'span' : 'one';
    var base = mode === 'span' ? ins[0] : null;
    var n = base ? now.season_year - base.season_year : 0;
    var inCovid = function (p) { return !!p && p.start_month <= '2023-12' && p.end_month >= '2020-01'; };
    var cy = base ? [base, now].filter(inCovid).map(function (p) { return p.season_year; }) : [];   // 코로나 기간에 든 비교 계절의 연도
    var cov = cy.length ? '코로나 기간 포함(' + cy.join('·') + ')' : '';
    var x = {
      now: now, base: base, mode: mode, n: n,
      pts: all,   // 고른 기간 안 이 계절 전부 (기간 평균용)
      // 기간 평균 1일 값: 날수로 가중 (dailyKey = 1일 평균, totKey = 그 계절 합계 → 날수 = 합계 ÷ 1일 평균)
      avg: function (dailyKey, totKey, daysFrom) {
        var t = 0, d = 0;
        all.forEach(function (p) { var dd = daysFrom ? daysFrom(p) : (p[dailyKey] ? p[totKey] / p[dailyKey] : 0); if (dd > 0 && p[dailyKey] != null) { t += p[dailyKey] * dd; d += dd; } });
        return d ? t / d : null;
      },
      days: function (p) { return p.total_visitors && p.total_daily ? p.total_visitors / p.total_daily : (p.spending_krw && p.daily_avg_krw ? p.spending_krw / p.daily_avg_krw : 0); },
      covid: !!cov,
      by: base ? base.season_year + '' : '',   // 기간 첫 계절의 해
      yy: base ? base.season_year + '→' + now.season_year : '',                                      // '2019→2022'
      chg: function (a, b) { return a && b != null ? (b / a - 1) * 100 : null; },
      cagr: function (a, b) { return n > 1 && a > 0 && b > 0 ? (Math.pow(b / a, 1 / n) - 1) * 100 : null; },
      // '2019보다 +5.0% (연 +1.6%)' · 비교할 값이 없으면 ''
      // 숫자 카드용 '2019 → 2022 가을 +29.4% (연 +9.0%)' · 비교할 값이 없으면 '2022 가을'
      yyTxt: function (a, b, ko) { var c = x.chg(a, b), g = x.cagr(a, b); return c == null ? now.season_year + ' ' + ko : base.season_year + ' → ' + now.season_year + ' ' + ko + ' ' + pct(c) + (g == null ? '' : ' (연 ' + pct(g) + ')'); },
      txt: function (a, b) { var c = x.chg(a, b), g = x.cagr(a, b); return c == null ? '' : x.by + '보다 ' + pct(c) + (g == null ? '' : ' (연 ' + pct(g) + ')'); },
      short: cov,   // 숫자 카드용 짧은 경고: '코로나 기간 포함(2020)'
      warn: [mode === 'one' ? '기간 안에 이 계절이 하나뿐이라 비교하지 않음' : '', cov ? cov + ' — 증감이 크게 튈 수 있습니다' : ''].filter(Boolean).join(' · ')
    };
    return x;
  }
  span.range = function () { return window.JejuPeriod ? (JejuPeriod.range || JejuPeriod.DEFAULT) : { start: '2023-03', end: '2026-02' }; };
  span.from = function () { return span.range().start; };   // 2026-12-21: 기간보다 앞 자료를 받지 않음

  return {
    span: span,
    W: W, DIM: DIM, ACC: ACC, UP: UP, DOWN: DOWN, SEASONS: SEASONS,
    esc: esc, n0: n0, pct: pct, pp: pp, nice: nice,
    legend: legend, how: how, chips: chips, table: table,
    state: state, live: live, redraw: redraw, lazy: lazy,
    aiPanel: aiPanel, askAI: askAI, seasonBars: seasonBars,
    fill: fill, FILL: DONUT_FILL, treemap: treemap,
    donut: donut, flowMap: flowMap, flag: flag
  };
})();
