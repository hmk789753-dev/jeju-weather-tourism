/* ─────────────────────────────────────────────────────────────
   계절 관광 추이 키트 (담당: 최글라라) — pages/when.js · pages/where.js 가 함께 씀
   · v3 기관용 대시보드(dashboard/season/v3.html)의 계산·차트·문장을
     이 대시보드 톤(유리 패널 · 흰 글자 · 계절 사진)에 맞게 옮긴 것
   · 공통 파일(sub.js · css · html · data.js)은 고치지 않음.
     필요한 스타일은 아래 <style>로 붙이고, 패널 안 칸 배치는 sub.js 와 같은 방식으로 직접 다시 그림
   · 패널은 한 화면 고정(스크롤 없음)이라, v3 내용을 '보기' 탭으로 나눠 담음
   · 서버가 꺼져 있으면 season_sd.js · season_sd3.js (v3 와 같은 DB 추출값)로 그림
   · AI 인사이트(교육용 AI 서버) 버튼은 넣지 않음 — 팀 토큰 사용 규칙을 정한 뒤 붙임
   ───────────────────────────────────────────────────────────── */
window.SK = (function () {
  /* ── 기준 (v3 와 같음) ── */
  const SS = ['봄', '여름', '가을', '겨울'];
  const YEARS = [2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026];
  // 겨울 = 12월이 속한 해 (2024 겨울 = 2024.12~2025.02)
  // 코로나 전 비교 기준: 봄·여름·가을 2019, 겨울 2018 (2019 겨울엔 2020-02 가 섞임). 1년 비중 기준 SB = 계절연도 2018
  const B = s => (s === '겨울' ? 2018 : 2019), SB = 2018;
  const PR = s => (s === '겨울' ? [['코로나 전', 2018, 2018], ['코로나', 2019, 2022], ['회복기', 2023, 2026]] : [['코로나 전', 2018, 2019], ['코로나', 2020, 2022], ['회복기', 2023, 2026]]);
  const PERIODS = PR('봄');

  /* ── 색: 유리 위에서 읽히는 밝은 색 (보라색 쓰지 않음) ── */
  const HEX = { 봄: '#a6e88f', 여름: '#ffd54f', 가을: '#ffa07a', 겨울: '#8fd0ff' };
  const VC = { 내국인: '#ffffff', 외국인: '#8fd0ff' };
  const KC = ['#8fd0ff', '#d9b38c', '#a6e88f', '#ffd54f', '#ffa07a', 'rgba(255,255,255,.55)'];   // 관광지 유형 6개
  const UP = '#ffa07a', DOWN = '#8fd0ff';
  const TX = 'rgba(255,255,255,.72)', GRID = 'rgba(255,255,255,.16)', COV = 'rgba(255,255,255,.08)';

  /* ── 작은 도구 ── */
  const fmt = n => Math.round(n).toLocaleString('ko-KR');
  const pct = (a, b) => (a / b - 1) * 100;
  const sgn = (v, d = 1) => (v > 0 ? '+' : '') + v.toFixed(d) + '%';
  const pp = v => (v >= 0 ? '+' : '') + v.toFixed(1) + '%p';
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const seasonOf = m => (m >= 3 && m <= 5 ? '봄' : m >= 6 && m <= 8 ? '여름' : m >= 9 && m <= 11 ? '가을' : '겨울');
  const use = n => JejuSub.parts.use(n);

  /* ── 화면 상태 ── */
  const st = { view: {}, vt: '전체', wkm: 'avg_temp_c', covid: true, mapAll: false };
  const vtl = () => (st.vt === '전체' ? '' : ` · ${st.vt}`);

  /* ── 데이터: 기관 질문 API (필터 조합마다) ── */
  const QD = {};
  let SRC = 'api';
  const qkey = (p, o) => p + '?' + Object.keys(o).sort().map(k => `${k}=${o[k]}`).join('&');
  function qget(p, o) {
    const k = qkey(p, o);
    if (QD[k]) return Promise.resolve(QD[k]);
    return JejuAPI.get(p, o).then(j => (QD[k] = j), () => {
      const v = (window.SD3 || {})[k];
      if (v) { SRC = 'file'; QD[k] = v; }
      return v || null;
    });
  }
  const Q = (p, o) => QD[qkey(p, o)] || null;

  /* ── 데이터: 월별 입도객 · 관광지 검색 (계절과 상관없이 한 번) ── */
  let baseP = null;
  function base() {
    if (baseP) return baseP;
    const off = window.SD;
    baseP = Promise.all([JejuAPI.get('/api/season/when'), JejuAPI.get('/api/season/where')]).then(([w, h]) => {
      const where = Object.assign({}, h); delete where.season; delete where.recent;
      // 해안선은 DB 에 없는 지도 모양이라 season_sd.js 것을 씀
      where.coast = off && off.where.coast; where.islets = off && off.where.islets;
      return prep({ monthly: w.monthly, weekday: w.weekday, weather: w.weather, meta: { recent: w.recent }, where }, 'api');
    }, () => (off ? prep(off, 'file') : null));
    return baseP;
  }
  function prep(D, src) {
    if (src === 'file') SRC = 'file';
    const R0 = D.meta.recent[0], R1 = D.meta.recent[1];
    const MON = D.monthly.map(r => { const y = +r.ym.slice(0, 4), m = +r.ym.slice(5); return Object.assign({}, r, { y, m, sy: m <= 2 ? y - 1 : y, s: seasonOf(m), pd: (r.dom + r.fgn) / r.days }); });
    const SEA = {};
    MON.forEach(r => { const k = r.sy + r.s; const o = SEA[k] || (SEA[k] = { sy: r.sy, s: r.s, v: 0, f: 0, d: 0, n: 0 }); o.v += r.dom + r.fgn; o.f += r.fgn; o.d += r.days; o.n++; });
    Object.values(SEA).forEach(o => { o.pd = o.v / o.d; o.fp = 100 * o.f / o.v; o.full = o.n === 3; });
    const G = (sy, s) => SEA[sy + s];
    const full = (sy, s) => !!(G(sy, s) && G(sy, s).full);
    const lastFull = s => Math.max(...YEARS.filter(y => full(y, s)));
    const share = (sy, s) => { if (!SS.every(k => full(sy, k))) return null; const t = SS.reduce((a, k) => a + G(sy, k).v, 0); return 100 * G(sy, s).v / t; };
    const avgPd = (s, y0, y1) => { const xs = YEARS.filter(y => y >= y0 && y <= y1 && full(y, s)).map(y => G(y, s)); return xs.length ? xs.reduce((a, o) => a + o.v, 0) / xs.reduce((a, o) => a + o.d, 0) : null; };
    // VY = 화면 그래프의 연도 축: 상단 기간 달력의 기간(계절연도 R0~R1)만 (2026-12-17, 달력 반영)
    const VY = YEARS.filter(y => y >= R0 && y <= R1);
    return { D, W: D.where, src, R0, R1, RL: `${R0}~${R1}`, VY, MON, G, full, lastFull, share, avgPd };
  }

  /* ── 분석 기간 (상단 기간 달력 period.js → /api/season/when 의 recent = [첫 계절연도, 끝 계절연도]) ──
     회의(2026-12) 결정: 코로나 전 비교 대신 '기간 첫해 → 마지막 해' 비교. 코로나는 추이 그래프의 '코로나로 감소' 띠로만 표시 */
  const ptxt = M => (window.JejuPeriod && JejuPeriod.range ? JejuPeriod.text() : `최근 3년(${M.RL})`);
  // 계절 s 의 기간 안 첫해·마지막 해 (석 달이 다 있는 계절만). 기간이 1년뿐이면 첫해 = 그 전년
  function span(M, s) {
    const ys = YEARS.filter(y => y >= M.R0 && y <= M.R1 && M.full(y, s));
    const l = ys.length ? ys[ys.length - 1] : M.lastFull(s);
    const f = ys.length > 1 ? ys[0] : (M.full(l - 1, s) ? l - 1 : l);
    return [f, l];
  }
  // 4계절이 다 있는 해 기준 첫해·마지막 해 (1년 중 비중 비교용)
  function spanYear(M) {
    const all = YEARS.filter(y => SS.every(s => M.full(y, s)));
    const ys = all.filter(y => y >= M.R0 && y <= M.R1);
    const l = ys.length ? ys[ys.length - 1] : all.filter(y => y <= M.R1).pop() || all[all.length - 1];
    const f = ys.length > 1 ? ys[0] : (all.includes(l - 1) ? l - 1 : l);
    return [f, l];
  }

  /* ── 차트 (SVG). viewBox 크기 = 칸의 실제 크기(기준 화면 1357×871)에 맞춰 넘김 ── */
  const svg = (w, h, body) => `<svg class="ch" viewBox="0 0 ${w} ${h}" preserveAspectRatio="xMidYMid meet">${body}</svg>`;
  const gl = (x1, x2, y, c = GRID) => `<line x1="${x1}" x2="${x2}" y1="${y}" y2="${y}" stroke="${c}"/>`;
  const tx = (x, y, s, a = 'middle', style = '') => `<text x="${x}" y="${y}" text-anchor="${a}"${style ? ` style="${style}"` : ''}>${s}</text>`;
  // 코로나 띠: 연도 축에 2020~2022 가 있을 때만 (기간 달력으로 그 해들을 빼면 띠도 없음)
  const covidOn = ys => ys.map((y, i) => (y >= 2020 && y <= 2022 ? i : -1)).filter(i => i >= 0);
  const covidBand = (X, pad, ih, i0, i1, label = true) => (st.covid && i0 != null ? `<rect x="${X(i0) - (X(1) - X(0)) / 2}" y="${pad.t}" width="${X(i1) - X(i0) + (X(1) - X(0))}" height="${ih}" fill="${COV}"/>${label ? tx((X(i0) + X(i1)) / 2, pad.t + 11, '코로나로 감소', 'middle', 'font-size:10px') : ''}` : '');

  // 연도별 선 (계절연도 2018~2026)
  // series[].pts 는 years 와 같은 순서 (기본 = 전체 연도, 화면에서는 M.VY = 기간 달력의 연도)
  function lines(series, { w, h, yMin, yMax, step, yf = v => fmt(v), pf, labelsFor = null, years = YEARS }) {
    pf = pf || yf;
    const n = Math.max(2, years.length), pad = { l: 40, r: 40, t: 10, b: 16 }, iw = w - pad.l - pad.r, ih = h - pad.t - pad.b, X = i => (years.length < 2 ? pad.l + iw / 2 : pad.l + iw * i / (n - 1)), Y = v => pad.t + ih - ih * (v - yMin) / (yMax - yMin);
    const cv = covidOn(years);
    let g = cv.length && years.length > 1 ? covidBand(X, pad, ih, cv[0], cv[cv.length - 1], cv.length > 1) : '';
    for (let v = yMin; v <= yMax + 1e-9; v += step) g += gl(pad.l, w - pad.r, Y(v)) + tx(pad.l - 6, Y(v) + 4, yf(v), 'end');
    years.forEach((y, i) => { g += tx(X(i), h - 3, y); });
    series.slice().sort((a, b) => (a.key === labelsFor) - (b.key === labelsFor)).forEach(se => {
      const dim = labelsFor && se.key !== labelsFor, pts = se.pts.map((p, i) => p && Object.assign({}, p, { x: X(i), y: Y(p.v) })).filter(Boolean), solid = pts.filter(p => !p.part);
      g += `<path d="${solid.map((p, i) => (i ? 'L' : 'M') + p.x + ',' + p.y).join('')}" fill="none" stroke="${se.c}" stroke-width="${dim ? 1.5 : 2.6}" opacity="${dim ? 0.35 : 1}"/>`;
      const pt = pts.find(p => p.part);
      if (pt && solid.length) { const l = solid[solid.length - 1]; g += `<path d="M${l.x},${l.y}L${pt.x},${pt.y}" stroke="${se.c}" stroke-width="1.8" stroke-dasharray="4 4" fill="none" opacity="${dim ? 0.35 : 1}"/>`; }
      pts.forEach(p => { g += `<circle cx="${p.x}" cy="${p.y}" r="${dim ? 2.5 : 3.8}" fill="${p.part ? 'rgba(10,34,51,.6)' : se.c}" stroke="${se.c}" stroke-width="1.8" opacity="${dim ? 0.4 : 1}" data-tip="${esc(p.tip)}"/>`; });
      const l = solid[solid.length - 1];
      if (l) g += tx(l.x + 8, l.y + 4, se.key, 'start', `fill:${se.c};font-weight:700;opacity:${dim ? 0.55 : 1}`);
      if (se.key === labelsFor) solid.forEach(p => { g += tx(p.x, p.y - 8, pf(p.v), 'middle', 'fill:#fff;font-weight:700;font-size:10.5px'); });
    });
    return svg(w, h, g);
  }
  // 100% 쌓은 막대
  function stack(cols, keys, colors, { w, h, tipOf = (c, k, v) => `${c.label} ${k}\n${v.toFixed(1)}%` }) {
    const pad = { l: 32, r: 4, t: 6, b: 16 }, iw = w - pad.l - pad.r, ih = h - pad.t - pad.b, bw = iw / cols.length;
    let g = '';
    [0, 50, 100].forEach(v => { const y = pad.t + ih - ih * v / 100; g += gl(pad.l, w - pad.r, y) + tx(pad.l - 4, y + 4, v + '%', 'end'); });
    cols.forEach((c, i) => {
      let acc = 0; const x = pad.l + i * bw + bw * 0.14, ww = bw * 0.72;
      if (st.covid && c.covid) g += `<rect x="${pad.l + i * bw}" y="${pad.t}" width="${bw}" height="${ih}" fill="${COV}"/>`;
      const tot = keys.reduce((a, k) => a + (c.v[k] || 0), 0);
      keys.forEach((k, j) => {
        const v = 100 * (c.v[k] || 0) / tot, hh = ih * v / 100, y = pad.t + ih - acc - hh;
        g += `<rect x="${x}" y="${y + 1}" width="${ww}" height="${Math.max(0, hh - 2)}" fill="${colors[j]}" opacity="${c.part ? 0.45 : 0.9}" data-tip="${esc(tipOf(c, k, v))}"/>`;
        if (hh > 13 && ww > 22) g += tx(x + ww / 2, y + hh / 2 + 4, v.toFixed(0), 'middle', 'fill:#0a2233;font-weight:700;font-size:10px');
        acc += hh;
      });
      g += tx(x + ww / 2, h - 3, c.label);
    });
    return svg(w, h, g);
  }
  // 묶음 막대 (값이 0 이상)
  function groups(cats, series, { w, h, yf = v => (v / 10000).toFixed(1) + '만', tip }) {
    const pad = { l: 38, r: 4, t: 10, b: 16 }, iw = w - pad.l - pad.r, ih = h - pad.t - pad.b, cw = iw / cats.length;
    const max = Math.max(...series.flatMap(s => s.vals.filter(v => v != null))) * 1.1, Y = v => pad.t + ih - ih * v / max;
    let g = '';
    [0, max / 2, max].forEach(v => { g += gl(pad.l, w - pad.r, Y(v)) + tx(pad.l - 4, Y(v) + 4, yf(v), 'end'); });
    cats.forEach((c, i) => {
      const bw = cw * 0.76 / series.length;
      if (st.covid && c.covid) g += `<rect x="${pad.l + i * cw}" y="${pad.t}" width="${cw}" height="${ih}" fill="${COV}"/>`;
      series.forEach((s, j) => { const v = s.vals[i]; if (v == null) return; const x = pad.l + i * cw + cw * 0.12 + j * bw;
        g += `<rect x="${x}" y="${Y(v)}" width="${Math.max(1, bw - 2)}" height="${Y(0) - Y(v)}" rx="2" fill="${s.c}" opacity="${s.op || 0.92}" data-tip="${esc(tip(c, s, v))}"/>`; });
      g += tx(pad.l + i * cw + cw / 2, h - 3, c.label);
    });
    return svg(w, h, g);
  }
  // 0 을 가운데 둔 묶음 막대 (음수 = 아래)
  function gbars(cats, series, { w, h }) {
    const pad = { l: 36, r: 4, t: 10, b: 30 }, iw = w - pad.l - pad.r, ih = h - pad.t - pad.b, cw = iw / cats.length;
    const mx = Math.max(5, ...series.flatMap(s => s.vals).filter(v => v != null).map(Math.abs)) * 1.55, Y = v => pad.t + ih / 2 - (ih / 2) * v / mx;
    let stp = mx > 60 ? 25 : mx > 16 ? 10 : 5;
    while ((ih / 2) * stp / mx < 13) stp *= 2;   // 칸이 낮으면 눈금 간격을 넓힘
    let g = '';
    for (let v = -Math.floor(mx / stp) * stp; v <= mx; v += stp) g += gl(pad.l, w - pad.r, Y(v), v ? GRID : 'rgba(255,255,255,.55)') + tx(pad.l - 4, Y(v) + 4, (v > 0 ? '+' : '') + v + '%', 'end');
    cats.forEach((c, i) => {
      const bw = cw * 0.7 / series.length;
      series.forEach((se, j) => { const v = se.vals[i]; if (v == null) return; const x = pad.l + i * cw + cw * 0.15 + j * bw;
        g += `<rect x="${x}" y="${Y(Math.max(v, 0))}" width="${Math.max(1, bw - 3)}" height="${Math.abs(Y(v) - Y(0))}" rx="2" fill="${se.c}" opacity="${se.op || 0.92}" data-tip="${esc(se.tip(c, v))}"/>`;
        g += tx(x + (bw - 3) / 2, v >= 0 ? Y(v) - 3 : Y(v) + 11, (v > 0 ? '+' : '') + v.toFixed(1), 'middle', `fill:#fff;font-weight:700;font-size:10px`); });
      g += tx(pad.l + i * cw + cw / 2, h - 15, c.label, 'middle', `fill:#fff;font-weight:600${c.on ? ';text-decoration:underline' : ''}`) + tx(pad.l + i * cw + cw / 2, h - 3, c.sub || '', 'middle', 'font-size:10px');
    });
    return svg(w, h, g);
  }
  // 좌우로 갈리는 가로 막대 (+ 오른쪽 / − 왼쪽)
  function dbars(items, { w, h }) {
    const rh = Math.min(24, (h - 6) / items.length), l = 76, x0 = l + (w - l - 12) / 2, mx = Math.max(...items.map(x => Math.abs(x.v))) || 1, k = (w - l - 12) / 2 * 0.72 / mx;
    let g = `<line x1="${x0}" x2="${x0}" y1="0" y2="${items.length * rh + 4}" stroke="rgba(255,255,255,.5)"/>`;
    items.forEach((x, i) => {
      const y = i * rh + 3, bw = Math.abs(x.v) * k, pos = x.v >= 0, c = pos ? UP : DOWN;
      g += `<text x="${l - 6}" y="${y + rh / 2 + 4}" text-anchor="end" style="fill:#fff;cursor:pointer" data-rg="${x.label}">${x.label}</text>`;
      g += `<rect x="${pos ? x0 : x0 - bw}" y="${y + rh / 2 - 6}" width="${bw}" height="12" rx="3" fill="${c}" data-tip="${esc(x.tip)}"/>`;
      g += tx(pos ? x0 + bw + 4 : x0 - bw - 4, y + rh / 2 + 4, pp(x.v), pos ? 'start' : 'end', `fill:${c};font-weight:700`);
    });
    return svg(w, h, g);
  }
  // 1~12월 선 (x축 이름 두 줄: 달 + 날씨 값)
  function mlines(series, xl, { w, h }) {
    const pad = { l: 34, r: 84, t: 8, b: 28 }, iw = w - pad.l - pad.r, ih = h - pad.t - pad.b;
    const top = Math.ceil(Math.max(...series.flatMap(s => s.vals)) / 10) * 10, X = i => pad.l + iw * i / 11, Y = v => pad.t + ih - ih * v / top;
    let g = '';
    for (let v = 0; v <= top; v += 10) g += gl(pad.l, w - pad.r, Y(v)) + tx(pad.l - 5, Y(v) + 4, v + '%', 'end');
    xl.forEach(([a, b], i) => { g += tx(X(i), h - 15, a, 'middle', 'fill:#fff') + tx(X(i), h - 3, b, 'middle', 'font-size:10px'); });
    series.forEach(se => {
      g += `<path d="${se.vals.map((v, i) => (i ? 'L' : 'M') + X(i) + ',' + Y(v)).join('')}" fill="none" stroke="${se.c}" stroke-width="2.2"/>`;
      se.vals.forEach((v, i) => { g += `<circle cx="${X(i)}" cy="${Y(v)}" r="3.4" fill="${se.c}" stroke="rgba(10,34,51,.5)" stroke-width="1" data-tip="${esc(`${i + 1}월 · ${se.key}\n검색 비중 ${v.toFixed(1)}%\n${xl[i][1]}`)}"/>`; });
    });
    // 끝 이름표: 겹치지 않게 위아래로 벌림
    const ends = series.map(se => ({ se, y: Y(se.vals[11]) })).sort((a, b) => a.y - b.y);
    ends.forEach((e, i) => { if (i && e.y - ends[i - 1].y < 12) e.y = ends[i - 1].y + 12; });
    ends.forEach(e => { g += tx(X(11) + 8, e.y + 4, e.se.key, 'start', `fill:${e.se.c};font-weight:700;font-size:10.5px`); });
    return svg(w, h, g);
  }

  /* ── 칸(타일) 부품 ── */
  // 제목 + 오른쪽 작은 글씨 + 아래 설명(줄바꿈 됨)
  const H = (title, right, desc) => `<div class="tile-h"><h3>${title}</h3>${right ? `<small>${right}</small>` : ''}</div>${desc ? `<div class="sk-d">${desc}</div>` : ''}`;
  const T = (col, row, html, cls = '') => ({ col, row, cls, html: () => html });
  const K = (icon, label, value, sub, cls = '') => ({ col: 3, row: '1', cls: 'kpi sk-k ' + cls, html: () => `<div class="lb">${use(icon)}${label}</div><div class="v">${value}</div><div class="s">${sub}</div>` });
  const so = (...xs) => `<div class="sk-so"><b class="t">그래서</b>${xs.length > 1 ? `<ul>${xs.map(x => `<li>${x}</li>`).join('')}</ul>` : `<div>${xs[0]}</div>`}</div>`;
  // AI 인사이트 자리 (표시만 · 실제 AI 호출 없음). items 가 있으면 그 자리에 숫자로 만든 자동 요약을 미리 보여 줌
  const ai = (title, items) => `<div class="sk-ai" aria-label="AI 인사이트 자리 (준비 중)"><div class="sk-ai-h"><b>✦ AI 인사이트</b><span class="sk-badge">준비 중</span></div>
    ${items ? `<div class="sk-ai-lab">${title} · 지금은 숫자로 만든 자동 요약</div><ul>${items.map(x => `<li>${x}</li>`).join('')}</ul>` : ''}
    <div class="sk-note">${items ? '' : '이 보기의 해설·주의할 점·제안 자리 · '}연결 예정 /api/season/insight (팀 토큰 규칙 정한 뒤)</div></div>`;
  const auto = (title, items) => ai(title, items);
  const note = s => `<div class="sk-note">${s}</div>`;
  const none = what => `<div class="empty"><b>${what} · 자료를 불러오지 못함</b><code>backend 서버와 season_sd3.js 모두 없음</code></div>`;
  // 오른쪽 세로 칸 (그래서 · 자동 요약)
  const rail = html => T(3, '2 / 4', html.includes('sk-ai') ? html : html + ai(), 'sk-rail');

  /* ── 12칸 × 3줄 배치 (sub.js 의 layout 과 같은 규칙) ── */
  function layout(tiles) {
    const used = [[], [], []];
    return tiles.map((t, i) => {
      const r = String(t.row).split('/').map(x => parseInt(x, 10)), r0 = r[0] - 1, r1 = (r[1] || r[0] + 1) - 1;
      let start = 0;
      for (let c = 0; c <= 12 - t.col; c++) {
        let free = true;
        for (let y = r0; y < r1; y++) for (let x = c; x < c + t.col; x++) if (used[y][x]) free = false;
        if (free) { start = c; break; }
      }
      for (let y = r0; y < r1; y++) for (let x = start; x < start + t.col; x++) used[y][x] = true;
      const sep = (start > 0 ? ' sepL' : '') + (r0 > 0 ? ' sepT' : '');
      return `<section class="tile ${t.cls || ''}${sep}" style="grid-column:${start + 1} / span ${t.col};grid-row:${t.row};--i:${i}">${t.html()}</section>`;
    }).join('');
  }

  /* ── 보기 탭 · 방문객 · 코로나 표시 (페이지 제목 오른쪽) ── */
  function controls(views, cur, opt, M) {
    const meta = document.querySelector('.page-meta');
    if (!meta) return;
    let tabs = '';
    views.forEach(([id, n, g], i) => {
      if (i && g !== views[i - 1][2]) tabs += '<i class="sk-div" aria-hidden="true"></i>';
      tabs += `<button type="button" data-skv="${id}" class="${id === cur ? 'on' : ''}" role="tab" aria-selected="${id === cur}" tabindex="${id === cur ? 0 : -1}" data-tip="${n} · ${g === 'all' ? '4계절을 한 번에 비교' : '위에서 고른 계절만'}">${n}</button>`;
    });
    meta.innerHTML = `<div class="sk-ctl">
      <div class="sk-seg sk-tabs" role="tablist" aria-label="보기">${tabs}</div>
      <div class="sk-meta" title="${esc(opt.meta)}">분석 기간 ${M ? ptxt(M) : ''} · ${opt.meta}</div></div>`;
  }

  /* ── 페이지 등록: JejuSub.page 를 감싸서 '보기' 탭을 바꿀 때도 다시 그림 ── */
  let cur = null, def = null, pageName = '';
  const urlView = new URLSearchParams(location.search).get('view');
  function saveView() {   // 새로고침·링크 공유해도 같은 보기가 열리게 주소창에 기록
    const u = new URL(location.href); u.searchParams.set('view', st.view[pageName]);
    const k = cur && Object.keys(JEJU.seasons).find(x => JEJU.seasons[x].ko === cur.s.ko); if (k) u.searchParams.set('season', k);
    history.replaceState(null, '', u);
  }
  function page(name, d) {
    def = d; pageName = name;
    if (urlView) st.view[name] = urlView;
    const need = s => Promise.all(def.need(s).map(([p, o]) => qget(p, o)));
    JejuSub.page(name, {
      load: key => base().then(M => (M ? need(JEJU.seasons[key].ko).then(() => M) : null)),
      tiles: (s, M) => {
        if (!M) { cur = null; return [T(12, '1 / 4', none('계절 관광 추이'))]; }
        cur = { s, M };
        afterDraw();
        return build();
      }
    });
    SK.redraw = () => {
      if (!cur) return;
      const box = document.getElementById('tiles');
      const t = setTimeout(() => box.classList.add('sk-busy'), 150);   // 오래 걸릴 때만 '불러오는 중'
      need(cur.s.ko).then(() => {
        clearTimeout(t); box.classList.remove('sk-busy');
        // 보기 탭을 바꿀 때는 머리글은 그대로 두고 칸만 짧게 바뀌는 효과
        document.getElementById('stage').classList.remove('intro', 'swap');
        box.classList.remove('sk-in'); box.innerHTML = layout(build()); void box.offsetWidth; box.classList.add('sk-in');
        afterDraw();
      });
    };
  }
  function build() {
    const S = cur.s.ko, views = def.views(S);
    if (!views.some(v => v[0] === st.view[pageName])) st.view[pageName] = views[0][0];
    const v = st.view[pageName], vd = def.opts(v);
    controls(views, v, vd, cur.M);
    saveView();
    return def.tiles(v, S, cur.M);
  }
  function afterDraw() {
    setTimeout(() => {
      const foot = document.querySelector('.sub-foot');
      if (foot) foot.textContent = SRC === 'api'
        ? `실제 데이터 · 팀 DB (API ${JejuAPI.base}) · 검색 수는 실제 방문객 수가 아님`
        : '서버에 연결되지 않아 season_sd.js(팀 DB 추출 2026-12-16) 값을 보여 줍니다 · backend 서버를 켜고 새로고침하면 실시간 API 로 바뀜'
      if (foot && def && def.foot) foot.textContent += ' · ' + def.foot;
      if (def && def.after) def.after();
    }, 0);
  }

  /* ── 클릭 · 툴팁 ── */
  document.addEventListener('click', e => {
    const v = e.target.closest('[data-skv]');
    if (v) { st.view[pageName] = v.dataset.skv; SK.redraw(); }
  });
  document.addEventListener('keydown', e => {
    const b = e.target.closest && e.target.closest('[data-skv]');
    if (!b || (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft')) return;
    const all = [...document.querySelectorAll('[data-skv]')], i = all.indexOf(b), n = all[(i + (e.key === 'ArrowRight' ? 1 : all.length - 1)) % all.length];
    st.view[pageName] = n.dataset.skv; SK.redraw(); setTimeout(() => { const f = document.querySelector(`[data-skv="${n.dataset.skv}"]`); if (f) f.focus(); }, 60);
  });
  const tip = document.createElement('div');
  tip.className = 'sk-tip';
  document.body.appendChild(tip);
  document.addEventListener('mousemove', e => {
    const t = e.target.closest && e.target.closest('[data-tip]');
    if (!t) { tip.style.opacity = 0; return; }
    tip.textContent = t.getAttribute('data-tip'); tip.style.opacity = 1;
    tip.style.left = Math.min(e.clientX + 14, innerWidth - 240) + 'px'; tip.style.top = (e.clientY + 14) + 'px';
  });

  /* ── 이 키트가 쓰는 스타일 (모든 크기는 calc(N*var(--u))) ── */
  const css = document.createElement('style');
  css.textContent = `
  .page-meta .sk-ctl{display:flex;flex-direction:column;align-items:flex-end;gap:calc(7*var(--u));height:calc(98*var(--u));justify-content:flex-end}
  .sk-row{display:flex;align-items:center;gap:calc(8*var(--u));height:calc(30*var(--u))}
  .sk-tabs{display:flex;align-items:center}
  .sk-tabs button{width:calc(98*var(--u));text-align:center;padding-left:0;padding-right:0}
  .sk-div{display:block;width:1px;height:calc(18*var(--u));background:rgba(255,255,255,.35);margin:0 calc(4*var(--u))}
  .sk-seg button:focus-visible,.sk-chk:focus-visible,.sk-chips button:focus-visible{outline:2px solid #fff;outline-offset:1px}
  .sk-row .off{opacity:.38}
  .sk-row button[disabled]{cursor:not-allowed}
  .sk-row button[disabled]:hover{background:none}
  .sk-meta{max-width:calc(620*var(--u));white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  #tiles.sk-busy{opacity:.55;cursor:progress;transition:opacity .2s}
  #tiles.sk-in .tile{animation:skIn .4s var(--e-out) both;animation-delay:calc(var(--i) * 25ms)}
  @keyframes skIn{from{opacity:0;transform:translateY(calc(6*var(--u)))}to{opacity:1;transform:none}}
  @media (prefers-reduced-motion:reduce){#tiles.sk-in .tile{animation:none}}
  .kpi.sk-k.on .lb{color:var(--accent);font-weight:700}
  .kpi.sk-k.on .v{text-shadow:0 0 calc(16*var(--u)) rgba(255,255,255,.35)}
  .sk-ai{margin-top:auto;border:1px dashed rgba(255,255,255,.5);border-radius:calc(12*var(--u));padding:calc(8*var(--u)) calc(10*var(--u));background:rgba(255,255,255,.06);font-size:calc(12*var(--u));line-height:1.45;color:rgba(255,255,255,.9)}
  .sk-ai-h{display:flex;align-items:center;justify-content:space-between;margin-bottom:calc(3*var(--u))}
  .sk-ai-h b{font-size:calc(12.5*var(--u))}
  .sk-badge{font-size:calc(10*var(--u));padding:0 calc(7*var(--u));border-radius:calc(8*var(--u));border:1px solid rgba(255,255,255,.5);line-height:1.6}
  .sk-ai-lab{font-size:calc(11*var(--u));color:rgba(255,255,255,.7)}
  .sk-ai ul{margin:calc(3*var(--u)) 0;padding-left:calc(15*var(--u))}
  .sk-ai li{margin:calc(2*var(--u)) 0}
  .sk-seg{display:flex;gap:calc(3*var(--u));padding:calc(4*var(--u));border-radius:calc(20*var(--u));background:rgba(255,255,255,.16);border:1px solid rgba(255,255,255,.28);backdrop-filter:blur(calc(14*var(--u))) saturate(1.4);-webkit-backdrop-filter:blur(calc(14*var(--u))) saturate(1.4)}
  .sk-seg button,.sk-chk{border:0;background:none;color:#fff;font:inherit;font-size:calc(13*var(--u));font-weight:600;padding:calc(6*var(--u)) calc(13*var(--u));border-radius:calc(16*var(--u));cursor:pointer;white-space:nowrap}
  .sk-seg button:hover,.sk-chk:hover{background:rgba(255,255,255,.14)}
  .sk-seg button.on{background:rgba(255,255,255,.92);color:#0a2233}
  .sk-seg.sm button{font-size:calc(12*var(--u));padding:calc(4*var(--u)) calc(10*var(--u))}
  .sk-chk{font-size:calc(12*var(--u));border:1px solid rgba(255,255,255,.3);padding:calc(5*var(--u)) calc(10*var(--u))}
  .sk-chk::before{content:"";display:inline-block;width:calc(8*var(--u));height:calc(8*var(--u));border-radius:50%;margin-right:calc(6*var(--u));border:1px solid #fff;vertical-align:middle}
  .sk-chk.on::before{background:var(--accent);border-color:var(--accent)}
  .sk-lab{font-size:calc(12*var(--u));color:rgba(255,255,255,.75)}
  .sk-meta{font-size:calc(11.5*var(--u));color:rgba(255,255,255,.7)}
  .tile svg.ch{display:block;width:100%;flex:1;min-height:0;overflow:visible}
  .tile svg.ch text{fill:${TX};font-size:11px;font-family:inherit}
  .tile{gap:calc(6*var(--u))}
  .sk-d{font-size:calc(11*var(--u));line-height:1.35;color:rgba(255,255,255,.68);margin-top:calc(-2*var(--u))}
  .sk-note{font-size:calc(11*var(--u));line-height:1.4;color:rgba(255,255,255,.7)}
  .sk-note b,.sk-so b,.sk-auto b{color:#fff}
  .kpi.sk-k .v{font-size:calc(31*var(--u))}
  .kpi.sk-k .v small{font-size:calc(16*var(--u));margin-left:calc(4*var(--u));letter-spacing:0}
  .kpi.sk-k .s{font-size:calc(11.5*var(--u));line-height:1.35;white-space:normal}
  .kpi.sk-k.up .v{color:#ffd0c2}.kpi.sk-k.down .v{color:#cde9ff}
  .sk-rail{overflow:auto;scrollbar-width:thin;scrollbar-color:rgba(255,255,255,.35) transparent;gap:calc(9*var(--u))}
  .sk-so{border-left:calc(3*var(--u)) solid var(--accent);padding:calc(1*var(--u)) 0 calc(1*var(--u)) calc(10*var(--u));font-size:calc(12*var(--u));line-height:1.45;color:rgba(255,255,255,.95)}
  .sk-so .t,.sk-auto .t{display:block;color:var(--accent);font-size:calc(12.5*var(--u));margin-bottom:calc(3*var(--u))}
  .sk-so ul,.sk-auto ul{margin:0;padding-left:calc(15*var(--u))}
  .sk-so li,.sk-auto li{margin:calc(3*var(--u)) 0}
  .sk-auto{font-size:calc(12*var(--u));line-height:1.45;color:rgba(255,255,255,.9)}
  .sk-auto .t{color:#fff}
  .sk-t{width:100%;border-collapse:collapse;font-size:calc(11.5*var(--u))}
  .sk-t td,.sk-t th{padding:calc(2.5*var(--u)) calc(4*var(--u));border-bottom:1px solid rgba(255,255,255,.12);text-align:left;white-space:nowrap}
  .sk-t th{font-weight:500;color:rgba(255,255,255,.7)}
  .sk-t .r{text-align:right}
  .sk-t .m{color:rgba(255,255,255,.6)}
  .sk-t tr.on td{color:#fff;font-weight:700}
  .sk-pill{display:inline-block;margin-left:calc(5*var(--u));padding:0 calc(5*var(--u));border-radius:calc(8*var(--u));border:1px solid;font-size:calc(10*var(--u));line-height:1.5;vertical-align:1px}
  .sk-leg{display:flex;flex-wrap:wrap;gap:calc(4*var(--u)) calc(10*var(--u));font-size:calc(11*var(--u));color:rgba(255,255,255,.85)}
  .sk-leg i{display:inline-block;width:calc(9*var(--u));height:calc(9*var(--u));border-radius:calc(2*var(--u));margin-right:calc(4*var(--u));vertical-align:-1px}
  .sk-chips{display:inline-flex;gap:calc(3*var(--u))}
  .sk-chips button{border:1px solid rgba(255,255,255,.35);background:none;color:#fff;font:inherit;font-size:calc(11*var(--u));padding:0 calc(8*var(--u));border-radius:calc(10*var(--u));cursor:pointer;line-height:1.7}
  .sk-chips button.on{background:#fff;color:#0a2233}
  .sk-cols{flex:1;min-height:0;display:grid;grid-template-columns:repeat(4,1fr);gap:calc(10*var(--u))}
  .sk-cols h4{margin:0 0 calc(3*var(--u));font-size:calc(12*var(--u))}
  .sk-tip{position:fixed;z-index:60;pointer-events:none;opacity:0;max-width:calc(260*var(--u));padding:calc(6*var(--u)) calc(9*var(--u));border-radius:calc(8*var(--u));
    background:rgba(10,34,51,.88);color:#fff;font-size:calc(12*var(--u));line-height:1.4;white-space:pre-line;transition:opacity .12s}
  @media (max-width:860px){
    .page-meta .sk-ctl{align-items:flex-start;height:auto;max-width:100%}
    .sk-tabs{max-width:100%;overflow-x:auto;scrollbar-width:none}
    .sk-tabs button{flex:0 0 auto}
    .sk-row{flex-wrap:wrap;height:auto}
    .sk-meta{white-space:normal}
    .tile svg.ch{min-height:calc(190*var(--u))}
    .sk-rail{overflow:visible}
    .sk-cols{grid-template-columns:repeat(2,1fr)}
  }`;
  document.head.appendChild(css);

  return {
    SS, YEARS, B, SB, PR, PERIODS, ptxt, span, spanYear, HEX, VC, KC, UP, DOWN,
    fmt, pct, sgn, pp, esc, seasonOf, use, st, vtl, qget, Q, qkey,
    lines, stack, groups, gbars, dbars, mlines, svg, tx, gl,
    H, T, K, so, auto, ai, note, none, rail, layout, page,
    redraw: () => {}
  };
})();
