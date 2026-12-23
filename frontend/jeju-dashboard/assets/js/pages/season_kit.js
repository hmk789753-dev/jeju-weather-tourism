/* ─────────────────────────────────────────────────────────────
   계절 관광 추이 키트 (담당: 최글라라) — pages/when.js · pages/where.js 가 함께 씀
   · v3 기관용 대시보드(dashboard/season/v3.html)의 계산·차트·문장을
     이 대시보드 톤(유리 패널 · 흰 글자 · 계절 사진)에 맞게 옮긴 것
   · 공통 파일(sub.js · css · html · data.js)은 고치지 않음.
     필요한 스타일은 아래 <style>로 붙이고, 패널 안 칸 배치는 sub.js 와 같은 방식으로 직접 다시 그림
   · 2026-12-17 최글라라: '보기' 탭 대신 한 페이지를 스크롤하며 보는 구성으로 바꿈 (sub.js long 모드)
       KPI 4개 → 섹션(번호·제목·질문 + 칸) 여러 개. 오른쪽 위 목차 칩을 누르면 그 섹션으로 이동
       순위·비중은 표 대신 그래프: 순위 막대(hrank) · 순위 흐름(bump) · 도넛(donut) · 링(ring)
   · 서버가 꺼져 있으면 season_sd.js · season_sd3.js (v3 와 같은 DB 추출값)로 그림
   · AI 인사이트(교육용 AI 서버) 버튼은 넣지 않음 — 팀 토큰 사용 규칙을 정한 뒤 붙임
   ───────────────────────────────────────────────────────────── */
window.SK = (function () {
  /* ── 기준 (v3 와 같음) ── */
  const SS = ['봄', '여름', '가을', '겨울'];
  // 해끼리 비교는 seasonYears(M, s) 만 씀 → 2020년 1~2월(12월이 없는 겨울)은 달 평균에는 들어가도 '2019 겨울'로 따로 나오지 않음
  const YEARS = [2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026];   // 계절연도 (2019 = 2020-01·02 가 든 2019 겨울)
  // 겨울 = 12월이 속한 해 (2024 겨울 = 2024.12~2025.02)
  // 2026-12-21: 자료 2020-01 ~ 2026-10 월별만 · 코로나 전(2019) 비교 없음 → 비교 기준·시기 구분 상수(B·SB·PR·PERIODS) 삭제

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
  // 서버에서 받은 값의 태그 글자(< > ")를 모양만 비슷한 글자로 바꿈 (2026-12-22 강사 피드백 XSS)
  //   값이 들어오는 입구 한 곳에서 막아, 그림마다 esc() 를 빠뜨려도 태그가 되지 않게. (AI 답은 aiHtml 이 모두 esc() 하므로 그대로)
  const safe = JejuDom.plain;
  const seasonOf = m => (m >= 3 && m <= 5 ? '봄' : m >= 6 && m <= 8 ? '여름' : m >= 9 && m <= 11 ? '가을' : '겨울');
  const use = n => JejuSub.parts.use(n);

  /* ── 화면 상태 ── */
  const st = { view: {}, vt: '전체', wkm: 'avg_temp_c', covid: true };
  const vtl = () => (st.vt === '전체' ? '' : ` · ${st.vt}`);

  /* ── 데이터: 기관 질문 API (필터 조합마다) ── */
  const QD = {};
  let SRC = 'api';
  /* 2026-12-21 최글라라: 기간 = 고른 날짜의 달 그대로 (9월만 고르면 9월만)
     · 공용 기간 달력(period.js)은 계절 단위·최소 1년으로 늘려 JejuPeriod.range 에 담음 → 팀 API(누게 오맨·뭐에 쓰젠)는 그대로 그걸 씀
     · 내 화면(언제 왐서·어디 감나)의 /api/season/* 호출에만 고른 달(JejuPeriod.picked)을 직접 붙임 (api.js 는 직접 준 start·end 를 건드리지 않음) */
  const PK = (() => { const J = window.JejuPeriod; return J && J.picked ? { start: J.picked.a.slice(0, 7), end: J.picked.b.slice(0, 7) } : null; })();
  // 2026-12-22: 연도 단위로 고르고 넘어오면 picked 가 없음 → 공용 range(자료 끝 2026-10 까지로 자름)를 씀.
  //   api.js 의 기간 붙이는 목록에 없는 주소(/spot · /correlation)가 늘 최근 3년으로 나오던 문제
  const PQ = PK || (() => { const r = window.JejuPeriod && JejuPeriod.range; return r ? { start: r.start, end: r.end > '2026-10' ? '2026-10' : r.end } : null; })();
  const withPK = (p, o = {}) => {
    if (!PQ || !/^\/api\/season\//.test(p)) return o;
    const x = Object.assign({}, o);
    if (p === '/api/season/offpeak') { if (x.start_year == null) { x.start_year = +PQ.start.slice(0, 4); x.end_year = +PQ.end.slice(0, 4); } }
    else if (x.start == null && x.end == null) { x.start = PQ.start; x.end = PQ.end; }
    return x;
  };
  const qkey = (p, o) => p + '?' + Object.keys(o).sort().map(k => `${k}=${o[k]}`).join('&');
  function qget(p, o) {
    const k = qkey(p, o);
    if (QD[k]) return Promise.resolve(QD[k]);
    return JejuAPI.get(p, withPK(p, o)).then(j => (QD[k] = safe(j)), () => {
      const v = (window.SD3 || {})[k];
      if (v) { SRC = 'file'; QD[k] = v; }
      return v || null;
    });
  }
  const Q = (p, o) => QD[qkey(p, o)] || null;

  /* ── 데이터: 월별 입도객 · 관광지 검색 (계절과 상관없이 한 번) ── */
  let baseP = null, baseErr = null;
  function base() {
    if (baseP) return baseP;
    const off = window.SD;
    baseP = Promise.all([JejuAPI.get('/api/season/when', withPK('/api/season/when')), JejuAPI.get('/api/season/where', withPK('/api/season/where'))]).then(safe).then(([w, h]) => {
      const where = Object.assign({}, h); delete where.season; delete where.recent;
      // 해안선은 DB 에 없는 지도 모양 → jeju_coast.js (없으면 로컬 season_sd.js)
      const C = window.JEJU_COAST || (off && off.where) || {};
      where.coast = C.coast; where.islets = C.islets;
      return prep({ monthly: w.monthly, weather: w.weather, meta: { recent: w.recent }, where }, 'api');
    }, e => { baseErr = e; return off ? prep(off, 'file') : null; });
    return baseP;
  }
  function prep(D, src) {
    if (src === 'file') SRC = 'file';
    const R0 = D.meta.recent[0], R1 = D.meta.recent[1];
    // 2026-12-21 최글라라: 고른 기간 안의 달만 씀 (계절 단위·최소 1년으로 늘리지 않음 → 9월만 고르면 9월만)
    const P = PK || (window.JejuPeriod && (JejuPeriod.range || JejuPeriod.DEFAULT)) || { start: '2023-03', end: '2026-02' };
    const inYm = ymv => ymv >= P.start && ymv <= P.end;
    const MON = D.monthly.filter(r => inYm(r.ym)).map(r => { const y = +r.ym.slice(0, 4), m = +r.ym.slice(5); return Object.assign({}, r, { y, m, sy: m <= 2 ? y - 1 : y, s: seasonOf(m), pd: r.dom + r.fgn }); });   // 2026-12-22: 월별 자료 → 한 달 입도객 그대로 (하루 평균 안 씀)
    const SEA = {};
    MON.forEach(r => { const k = r.sy + r.s; const o = SEA[k] || (SEA[k] = { sy: r.sy, s: r.s, v: 0, f: 0, d: 0, n: 0 }); o.v += r.dom + r.fgn; o.f += r.fgn; o.d += 1; o.n++; });   // d = 달 수 → pd = 월평균
    Object.values(SEA).forEach(o => { o.pd = o.v / o.d; o.fp = 100 * o.f / o.v; o.full = o.n === 3; });
    const G = (sy, s) => SEA[sy + s];
    const full = (sy, s) => !!(G(sy, s) && G(sy, s).full);
    const lastFull = s => { const ys = YEARS.filter(y => full(y, s)); return ys.length ? ys[ys.length - 1] : null; };
    const share = (sy, s) => { if (!SS.every(k => full(sy, k))) return null; const t = SS.reduce((a, k) => a + G(sy, k).v, 0); return 100 * G(sy, s).v / t; };
    const avgPd = (s, y0, y1) => { const xs = YEARS.filter(y => y >= y0 && y <= y1 && full(y, s)).map(y => G(y, s)); return xs.length ? xs.reduce((a, o) => a + o.v, 0) / xs.reduce((a, o) => a + o.d, 0) : null; };
    // VY = 화면 그래프의 연도 축: 상단 기간 달력의 기간(계절연도 R0~R1)만 (2026-12-17, 달력 반영)
    const VY = YEARS.filter(y => y >= R0 && y <= R1);
    // 계절(sy, s)에 기간 안 자료가 한 달이라도 있는지 (MON 이 이미 기간 안 달만 → full = 기간 안에 석 달이 다 있음)
    const has = (y, s) => !!G(y, s);
    const inP = has;
    // 계절 s 의 그해 기간 안 달 ('9월', '9~10월') — 석 달이 다 있으면 ''
    const part = (y, s) => { const ms = MON.filter(r => r.sy === y && r.s === s).map(r => r.m); return ms.length && ms.length < 3 ? (ms.length === 1 ? `${ms[0]}월` : `${ms[0]}~${ms[ms.length - 1]}월`) : ''; };
    // 기간 창 = 계절마다 기간 안 마지막 해 (4계절이 같은 계절연도에 다 들지 않는 기간, 예: 2025.12~2026.11)
    const winY = s => { const ys = YEARS.filter(y => has(y, s)); return ys.length ? ys[ys.length - 1] : null; };
    const shareW = s => { if (!SS.every(k => winY(k) != null)) return null; const t = SS.reduce((a, k) => a + G(winY(k), k).v, 0); return 100 * G(winY(s), s).v / t; };
    const fgnW = s => { if (!SS.every(k => winY(k) != null)) return null; const t = SS.reduce((a, k) => a + G(winY(k), k).f, 0); return 100 * G(winY(s), s).f / t; };
    return { D, W: D.where, src, R0, R1, RL: `${R0}~${R1}`, VY, MON, G, full, lastFull, share, avgPd, inP, inYm, has, part, winY, shareW, fgnW, P };
  }

  /* ── 분석 기간 (상단 기간 달력 period.js → /api/season/when 의 recent = [첫 계절연도, 끝 계절연도]) ──
     회의(2026-12) 결정: 코로나 전 비교 대신 '기간 첫해 → 마지막 해' 비교. 코로나는 추이 그래프의 '코로나 기간' 띠로만 표시 */
  const dotYm = v => v.replace('-', '.');
  // 2026-12-22: '최근 3년(2023~2025)' 대신 늘 고른 달 그대로 (2023.03–2026.02) — 상단 기간 버튼과 같은 글자
  const ptxt = M => { const a = M.P.start, b = M.P.end > '2026-10' ? '2026-10' : M.P.end; return a === b ? dotYm(a) : `${dotYm(a)}–${dotYm(b)}`; };
  // 계절 s 의 기간 안 첫해·마지막 해 (2026-12-21 최글라라: 고른 기간 기준으로 고침)
  //  · 기간 밖 해로 대신하지 않음. 기간 안에 그 계절이 한 해뿐이면 [l, l] (= 비교 없음)
  //  · 마지막 해는 진행 중(자료가 일부 달만)이어도 기간 안이면 씀 → 화면에서 M.part 로 '9~10월' 표시
  const seasonYears = (M, s) => { const ys = YEARS.filter(y => M.has(y, s)), i = ys.findIndex(y => M.full(y, s)); return i < 0 ? ys.slice(-1) : ys.slice(i); };   // 비교할 해: 석 달이 다 있는 첫 해부터 (서버 season_period.compare_years 와 같은 기준)
  function span(M, s) {
    const ys = seasonYears(M, s);
    if (!ys.length) { const l = M.lastFull(s); return [l, l]; }   // 기간 안에 자료가 없을 때만 (자료 범위 밖)
    return [ys[0], ys[ys.length - 1]];
  }
  // 4계절이 기간 안에 다 든 계절연도 기준 첫해·마지막 해 (1년 중 비중 비교용). 없으면 null (= 기간 창 하나로 계산: M.shareW)
  function spanYear(M) {
    const ys = YEARS.filter(y => SS.every(s => M.full(y, s) && M.inP(y, s)));
    return ys.length ? [ys[0], ys[ys.length - 1]] : null;
  }

  /* ── 차트 (SVG). viewBox 크기 = 칸의 실제 크기(기준 화면 1357×871)에 맞춰 넘김 ── */
  const svg = (w, h, body) => `<svg class="ch" viewBox="0 0 ${w} ${h}" preserveAspectRatio="xMidYMid meet">${body}</svg>`;
  const gl = (x1, x2, y, c = GRID) => `<line x1="${x1}" x2="${x2}" y1="${y}" y2="${y}" stroke="${c}"/>`;
  const tx = (x, y, s, a = 'middle', style = '') => `<text x="${x}" y="${y}" text-anchor="${a}"${style ? ` style="${style}"` : ''}>${s}</text>`;
  // 코로나 띠 (2026-12-21 팀 결정: 2020~2023): 연도 축에 그 해들이 있을 때만 (기간 달력으로 그 해들을 빼면 띠도 없음)
  const covidOn = ys => ys.map((y, i) => (y >= 2020 && y <= 2023 ? i : -1)).filter(i => i >= 0);
  const covidBand = (X, pad, ih, i0, i1, label = true) => (st.covid && i0 != null ? `<rect x="${X(i0) - (X(1) - X(0)) / 2}" y="${pad.t}" width="${X(i1) - X(i0) + (X(1) - X(0))}" height="${ih}" fill="${COV}"/>${label ? tx((X(i0) + X(i1)) / 2, pad.t + 11, '코로나 기간', 'middle', 'font-size:11.5px') : ''}` : '');

  // 연도별 선 (계절연도 2019~2026, 기간 안만)
  // series[].pts 는 years 와 같은 순서 (기본 = 전체 연도, 화면에서는 M.VY = 기간 달력의 연도)
  function lines(series, { w, h, yMin, yMax, step, yf = v => fmt(v), pf, labelsFor = null, years = YEARS }) {
    pf = pf || yf;
    const n = Math.max(2, years.length), pad = { l: 40, r: 40, t: 10, b: 16 }, iw = w - pad.l - pad.r, ih = h - pad.t - pad.b, X = i => (years.length < 2 ? pad.l + iw / 2 : pad.l + iw * i / (n - 1)), Y = v => pad.t + ih - ih * (v - yMin) / (yMax - yMin);
    const cv = covidOn(years);
    let g = cv.length && years.length > 1 ? covidBand(X, pad, ih, cv[0], cv[cv.length - 1], cv.length > 1) : '';
    for (let v = yMin; v <= yMax + 1e-9; v += step) g += gl(pad.l, w - pad.r, Y(v)) + tx(pad.l - 6, Y(v) + 4, yf(v), 'end');
    years.forEach((y, i) => { g += tx(X(i), h - 3, y); });
    // 끝 이름표 겹침 방지: 강조 계절 자리를 먼저 잡고, 흐린 선 이름표는 12px 안에 겹치면 생략
    const endY = se => { const q = se.pts.filter(p => p && !p.part); return q.length ? Y(q[q.length - 1].v) : null; }, taken = [];
    const hlS = series.find(se => se.key === labelsFor); if (hlS && endY(hlS) != null) taken.push(endY(hlS));
    series.slice().sort((a, b) => (a.key === labelsFor) - (b.key === labelsFor)).forEach(se => {
      const dim = labelsFor && se.key !== labelsFor, pts = se.pts.map((p, i) => p && Object.assign({}, p, { x: X(i), y: Y(p.v) })).filter(Boolean), solid = pts.filter(p => !p.part);
      // 2026-12-21 최글라라: 고른 계절 선 아래를 옅게 채움 (영역 그래프)
      if (!dim && labelsFor && solid.length > 1) g += `<path d="M${solid[0].x},${pad.t + ih}${solid.map(p => 'L' + p.x + ',' + p.y).join('')}L${solid[solid.length - 1].x},${pad.t + ih}Z" fill="${se.c}" opacity=".16"/>`;
      g += `<path d="${solid.map((p, i) => (i ? 'L' : 'M') + p.x + ',' + p.y).join('')}" fill="none" stroke="${se.c}" stroke-width="${dim ? 1.5 : 2.6}" opacity="${dim ? 0.35 : 1}"/>`;
      const pt = pts.find(p => p.part);
      if (pt && solid.length) { const l = solid[solid.length - 1]; g += `<path d="M${l.x},${l.y}L${pt.x},${pt.y}" stroke="${se.c}" stroke-width="1.8" stroke-dasharray="4 4" fill="none" opacity="${dim ? 0.35 : 1}"/>`; }
      pts.forEach(p => { g += `<circle cx="${p.x}" cy="${p.y}" r="${dim ? 2.5 : 3.8}" fill="${p.part ? 'rgba(10,34,51,.6)' : se.c}" stroke="${se.c}" stroke-width="1.8" opacity="${dim ? 0.4 : 1}" data-tip="${esc(p.tip)}"/>`; });
      const l = solid[solid.length - 1];
      const fit = l && (!dim || taken.every(t => Math.abs(t - l.y) >= 12));
      if (fit) { g += tx(l.x + 8, l.y + 4, se.key, 'start', `fill:${se.c};font-weight:700;opacity:${dim ? 0.55 : 1}`); if (dim) taken.push(l.y); }
      // 값 이름표: 첫 점은 오른쪽으로, 끝 점은 왼쪽으로 붙여 축 글자와 안 겹치게
      if (se.key === labelsFor) solid.forEach((p, i) => { const k = solid.length > 1 && i === 0 ? 'start' : solid.length > 1 && i === solid.length - 1 ? 'end' : 'middle', dx = k === 'start' ? -4 : k === 'end' ? 4 : 0; g += tx(p.x + dx, p.y - 9, pf(p.v), k, 'fill:#fff;font-weight:700;font-size:12px'); });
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
        if (hh > 13 && ww > 22) g += tx(x + ww / 2, y + hh / 2 + 4, v.toFixed(0), 'middle', 'fill:#0a2233;font-weight:700;font-size:11.5px');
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
    const pad = { l: 36, r: 4, t: 10, b: 34 }, iw = w - pad.l - pad.r, ih = h - pad.t - pad.b, cw = iw / cats.length;
    const mx = Math.max(5, ...series.flatMap(s => s.vals).filter(v => v != null).map(Math.abs)) * 1.3, Y = v => pad.t + ih / 2 - (ih / 2) * v / mx;
    let stp = mx > 60 ? 25 : mx > 16 ? 10 : 5;
    while ((ih / 2) * stp / mx < 13) stp *= 2;   // 칸이 낮으면 눈금 간격을 넓힘
    let g = '';
    for (let v = -Math.floor(mx / stp) * stp; v <= mx; v += stp) g += gl(pad.l, w - pad.r, Y(v), v ? GRID : 'rgba(255,255,255,.55)') + tx(pad.l - 4, Y(v) + 4, (v > 0 ? '+' : '') + v + '%', 'end');
    cats.forEach((c, i) => {
      const bw = cw * 0.7 / series.length;
      series.forEach((se, j) => { const v = se.vals[i]; if (v == null) return; const x = pad.l + i * cw + cw * 0.15 + j * bw;
        g += `<rect x="${x}" y="${Y(Math.max(v, 0))}" width="${Math.max(1, bw - 3)}" height="${Math.abs(Y(v) - Y(0))}" rx="2" fill="${se.c}" opacity="${se.op || 0.92}" data-tip="${esc(se.tip(c, v))}"/>`;
        g += tx(x + (bw - 3) / 2, v >= 0 ? Y(v) - 3 : Y(v) + 11, (v > 0 ? '+' : '') + v.toFixed(1), 'middle', `fill:#fff;font-weight:700;font-size:11.5px`); });
      g += tx(pad.l + i * cw + cw / 2, h - 18, c.label, 'middle', `fill:#fff;font-weight:600${c.on ? ';text-decoration:underline' : ''}`) + tx(pad.l + i * cw + cw / 2, h - 3, c.sub || '', 'middle', 'font-size:11.5px');
    });
    return svg(w, h, g);
  }
  // 순위 막대: 순위 동그라미 · 이름(+작은 설명) · 막대 · 값 · 오른쪽 칩(순위 변화 등)
  // items = [{ name, sub, v, vlab, c, chip: { t, c }, tip, rg }]
  function hrank(items, { w, rowH = 34, nameW = 170, c = '#fff', chipW = 52 }) {
    const h = items.length * rowH + 4, mx = Math.max(...items.map(x => x.v)) || 1;
    const x0 = 34 + nameW, x1 = w - chipW - 64, bw = x1 - x0;
    let g = '';
    items.forEach((x, i) => {
      const y = i * rowH + 2, cy = y + rowH / 2, col = x.c || c, len = Math.max(3, bw * x.v / mx);
      g += `<g data-tip="${esc(x.tip || `${x.name}\n${x.vlab}`)}"${x.rg ? ` data-rg="${esc(x.rg)}" style="cursor:pointer"` : ''}>`;
      g += `<circle cx="13" cy="${cy}" r="11" fill="${i === 0 ? col : 'rgba(255,255,255,.14)'}" stroke="${col}" stroke-width="1.2"/>`;
      g += tx(13, cy + 4, i + 1, 'middle', `fill:${i === 0 ? '#0a2233' : '#fff'};font-weight:800;font-size:11px`);
      const mxc = Math.max(3, Math.floor((nameW - 4) / 14)), nm = x.name.length > mxc ? x.name.slice(0, mxc - 1) + '…' : x.name;   // 이름이 길면 막대와 겹치지 않게 자름 (전체 이름은 툴팁)
      g += tx(32, x.sub ? cy - 1 : cy + 4, esc(nm), 'start', 'fill:#fff;font-weight:700;font-size:14px');
      if (x.sub) g += tx(32, cy + 13, esc(x.sub), 'start', 'font-size:11.5px');
      g += `<rect x="${x0}" y="${cy - 7}" width="${bw}" height="14" rx="7" fill="rgba(255,255,255,.08)"/>`;
      g += `<rect x="${x0}" y="${cy - 7}" width="${len}" height="14" rx="7" fill="${col}" opacity="${i === 0 ? 1 : 0.78}"/>`;
      g += tx(x1 + 8, cy + 5, x.vlab, 'start', 'fill:#fff;font-weight:700;font-size:13.5px');
      if (x.chip) g += `<rect x="${w - chipW}" y="${cy - 10}" width="${chipW}" height="20" rx="10" fill="none" stroke="${x.chip.c}" stroke-width="1.2"/>` + tx(w - chipW / 2, cy + 4, x.chip.t, 'middle', `fill:${x.chip.c};font-weight:800;font-size:11px`);
      g += '</g>';
    });
    return svg(w, h, g);
  }
  // 순위 변화 칩: 첫해 순위 → 지금 순위
  const rchip = (now, before) => before == null ? { t: 'NEW', c: '#ffd54f' } : before === now ? { t: '–', c: 'rgba(255,255,255,.6)' } : before > now ? { t: `▲${before - now}`, c: UP } : { t: `▼${now - before}`, c: DOWN };
  // 도넛: parts = [{ k, v, c }] · center = [큰 글자, 작은 글자] · 오른쪽 범례(값 %)
  function donut(parts, { w, h, center = ['', ''], hl = null }) {
    const tot = parts.reduce((a, x) => a + x.v, 0) || 1, r = h / 2 - 12, cx = h / 2, cy = h / 2, sw = r * 0.36, C = 2 * Math.PI * r;
    let g = `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="rgba(255,255,255,.1)" stroke-width="${sw}"/>`, acc = 0;
    parts.forEach(x => {
      const L = C * x.v / tot, on = !hl || x.k === hl;
      g += `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="${x.c}" stroke-width="${on ? sw : sw * 0.7}" opacity="${on ? 1 : 0.55}" stroke-dasharray="${Math.max(0, L - 2)} ${C}" stroke-dashoffset="${-acc}" transform="rotate(-90 ${cx} ${cy})" data-tip="${esc(`${x.k} ${(100 * x.v / tot).toFixed(1)}%`)}"/>`;
      acc += L;
    });
    g += tx(cx, cy + 4, center[0], 'middle', 'fill:#fff;font-weight:800;font-size:24px') + tx(cx, cy + 19, center[1], 'middle', 'font-size:12px');
    const lx = h + 10, lh = Math.min(24, (h - 10) / parts.length), ly = cy - lh * parts.length / 2 + lh / 2;
    parts.forEach((x, i) => {
      const y = ly + i * lh, on = !hl || x.k === hl;
      g += `<rect x="${lx}" y="${y - 5}" width="10" height="10" rx="2" fill="${x.c}"/>` + tx(lx + 16, y + 5, esc(x.k), 'start', `fill:#fff;font-size:13.5px;font-weight:${on ? 700 : 500};opacity:${on ? 1 : 0.75}`)
        + tx(w - 4, y + 5, (100 * x.v / tot).toFixed(1) + '%', 'end', `fill:#fff;font-weight:700;font-size:13.5px;opacity:${on ? 1 : 0.75}`);
    });
    return svg(w, h, g);
  }
  // 링(진행률 원): p = 0~100
  function ring(p, { size = 92, c = '#fff', label = '', sub = '' }) {
    const r = size / 2 - 8, C = 2 * Math.PI * r, cx = size / 2;
    return svg(size, size, `<circle cx="${cx}" cy="${cx}" r="${r}" fill="none" stroke="rgba(255,255,255,.14)" stroke-width="8"/>
      <circle cx="${cx}" cy="${cx}" r="${r}" fill="none" stroke="${c}" stroke-width="8" stroke-linecap="round" stroke-dasharray="${C * Math.min(100, Math.max(0, p)) / 100} ${C}" transform="rotate(-90 ${cx} ${cx})"/>
      ${tx(cx, cx + (sub ? 2 : 6), label, 'middle', 'fill:#fff;font-weight:800;font-size:17px')}${sub ? tx(cx, cx + 16, sub, 'middle', 'font-size:11px') : ''}`).replace('class="ch"', 'class="ch sk-ring"');
  }
  // 순위 흐름(bump): rows = [{ name, c, ranks: { 연도: 순위 } }] · 순위 1 이 맨 위, cap 밖은 아래 'cap+'
  function bump(rows, years, { w, h, cap = 12 }) {
    const pad = { l: 34, r: 150, t: 14, b: 22 }, iw = w - pad.l - pad.r, ih = h - pad.t - pad.b;
    const X = i => pad.l + (years.length < 2 ? iw / 2 : iw * i / (years.length - 1)), Y = r => pad.t + ih * (Math.min(r, cap + 1) - 1) / cap;
    let g = '';
    [1, 5, 10].filter(r => r <= cap).forEach(r => { g += gl(pad.l - 6, w - pad.r + 6, Y(r)) + tx(pad.l - 10, Y(r) + 4, r + '위', 'end'); });
    g += tx(pad.l - 10, Y(cap + 1) + 4, cap + '+', 'end');
    const cv = covidOn(years);
    if (cv.length && years.length > 1) { const a = X(cv[0]) - iw / (years.length - 1) / 2, b = X(cv[cv.length - 1]) + iw / (years.length - 1) / 2; g += `<rect x="${Math.max(pad.l - 6, a)}" y="${pad.t - 10}" width="${Math.min(w - pad.r + 6, b) - Math.max(pad.l - 6, a)}" height="${ih + 14}" fill="${COV}"/>` + tx((Math.max(pad.l - 6, a) + Math.min(w - pad.r + 6, b)) / 2, pad.t + ih - 4, '코로나 기간', 'middle', 'font-size:11px'); }
    years.forEach((y, i) => { g += tx(X(i), h - 3, y); });
    const ends = [];
    rows.forEach(rw => {
      const pts = years.map((y, i) => (rw.ranks[y] ? { x: X(i), y: Y(rw.ranks[y]), r: rw.ranks[y], yr: y } : { x: X(i), y: Y(cap + 1), r: null, yr: y }));
      g += `<path d="${pts.map((p, i) => (i ? 'L' : 'M') + p.x + ',' + p.y).join('')}" fill="none" stroke="${rw.c}" stroke-width="3" stroke-linejoin="round" opacity=".9"/>`;
      pts.forEach(p => { g += `<circle cx="${p.x}" cy="${p.y}" r="9" fill="${p.r ? rw.c : 'rgba(10,34,51,.8)'}" stroke="${rw.c}" stroke-width="1.5" data-tip="${esc(`${rw.name} · ${p.yr}\n${p.r ? p.r + '위' : cap + '위 밖'}`)}"/>` + (p.r ? tx(p.x, p.y + 4, p.r, 'middle', 'fill:#0a2233;font-weight:800;font-size:11.5px') : ''); });
      ends.push({ y: pts[pts.length - 1].y, rw });
    });
    ends.sort((a, b) => a.y - b.y).forEach((e, i, a) => { if (i && e.y - a[i - 1].y < 14) e.y = a[i - 1].y + 14; g += tx(X(years.length - 1) + 16, e.y + 4, esc(e.rw.name), 'start', `fill:${e.rw.c};font-weight:700;font-size:12px`); });
    return svg(w, h, g);
  }

  // 좌우로 갈리는 가로 막대 (+ 오른쪽 / − 왼쪽)
  function dbars(items, { w, h, vf = pp }) {   // vf = 값 글자 (기본 %p)
    const rh = Math.min(24, (h - 6) / items.length), l = 76, x0 = l + (w - l - 12) / 2, mx = Math.max(...items.map(x => Math.abs(x.v))) || 1, k = (w - l - 12) / 2 * 0.72 / mx;
    let g = `<line x1="${x0}" x2="${x0}" y1="0" y2="${items.length * rh + 4}" stroke="rgba(255,255,255,.5)"/>`;
    items.forEach((x, i) => {
      const y = i * rh + 3, bw = Math.abs(x.v) * k, pos = x.v >= 0, c = pos ? UP : DOWN;
      g += `<text x="${l - 6}" y="${y + rh / 2 + 4}" text-anchor="end" style="fill:#fff;cursor:pointer" data-rg="${x.label}">${x.label}</text>`;
      g += `<rect x="${pos ? x0 : x0 - bw}" y="${y + rh / 2 - 6}" width="${bw}" height="12" rx="3" fill="${c}" data-tip="${esc(x.tip)}"/>`;
      g += tx(pos ? x0 + bw + 4 : x0 - bw - 4, y + rh / 2 + 4, vf(x.v), pos ? 'start' : 'end', `fill:${c};font-weight:700`);
    });
    return svg(w, h, g);
  }
  // 1~12월 선 (x축 이름 두 줄: 달 + 날씨 값)
  function mlines(series, xl, { w, h }) {
    const pad = { l: 34, r: 84, t: 8, b: 28 }, iw = w - pad.l - pad.r, ih = h - pad.t - pad.b;
    const top = Math.ceil(Math.max(...series.flatMap(s => s.vals)) / 10) * 10, X = i => pad.l + iw * i / 11, Y = v => pad.t + ih - ih * v / top;
    let g = '';
    for (let v = 0; v <= top; v += 10) g += gl(pad.l, w - pad.r, Y(v)) + tx(pad.l - 5, Y(v) + 4, v + '%', 'end');
    xl.forEach(([a, b], i) => { g += tx(X(i), h - 15, a, 'middle', 'fill:#fff') + tx(X(i), h - 3, b, 'middle', 'font-size:11.5px'); });
    series.forEach(se => {
      g += `<path d="${se.vals.map((v, i) => (i ? 'L' : 'M') + X(i) + ',' + Y(v)).join('')}" fill="none" stroke="${se.c}" stroke-width="2.2"/>`;
      se.vals.forEach((v, i) => { g += `<circle cx="${X(i)}" cy="${Y(v)}" r="3.4" fill="${se.c}" stroke="rgba(10,34,51,.5)" stroke-width="1" data-tip="${esc(`${i + 1}월 · ${se.key}\n검색 비중 ${v.toFixed(1)}%\n${xl[i][1]}`)}"/>`; });
    });
    // 끝 이름표: 겹치지 않게 위아래로 벌림
    const ends = series.map(se => ({ se, y: Y(se.vals[11]) })).sort((a, b) => a.y - b.y);
    ends.forEach((e, i) => { if (i && e.y - ends[i - 1].y < 12) e.y = ends[i - 1].y + 12; });
    ends.forEach(e => { g += tx(X(11) + 8, e.y + 4, e.se.key, 'start', `fill:${e.se.c};font-weight:700;font-size:12px`); });
    return svg(w, h, g);
  }

  /* ── 칸(타일) 부품 ── */
  // 제목 + 오른쪽 작은 글씨 + 아래 설명(줄바꿈 됨)
  // 칸 제목 + 오른쪽 글자·버튼 + 설명. 설명은 ⓘ 에 마우스를 올리거나(휴대폰은 누르면) 나옴 — 글 때문에 길어지지 않게 (2026-12-23 최글라라)
  const info = t => `<button type="button" class="sk-i" aria-label="이 그래프 보는 법" data-tip="${t.replace(/<[^>]+>/g, '').split(' · ').join('\n').replace(/"/g, '&quot;')}">i</button>`;
  // 기준 화면(1357×871)보다 가로로 넓은 모니터(16:9 등): 늘어난 폭만큼 그래프도 넓게 그림 → 세로로 커져서 잘리지 않음. w = 기준 화면의 칸 너비 (약 102 = 1칸)
  // '종합 비교' 스위치 (언제 왐서·어디 감나 공통): 끄면 고른 계절만, 켜면 종합과 나란히. id = 화면 이름 → 화면마다 따로 켜짐. 상단 계절을 바꾸면 꺼짐
  st.cmp = {};
  const cmpOn = (S, id) => st.cmp[id] === S;
  const viewSeg = (S, id) => (all => `<button type="button" role="switch" aria-checked="${all}" class="sk-tg${all ? ' on' : ''}" data-skview="${all ? '' : S}" data-tip="${all ? `끄면 ${S}만 봐요` : `켜면 ${S}과 기간 안 모든 달(종합)을 나란히 봐요`}" data-skvid="${id}"><i></i>종합 비교</button>`)(cmpOn(S, id));
  document.addEventListener('click', e => {
    const b = e.target.closest && e.target.closest('[data-skview]'); if (!b) return;
    const id = b.dataset.skvid;
    st.cmp[id] = b.dataset.skview || null;
    SK.redraw().then(() => { const nb = document.querySelector(`[data-skvid="${id}"]`); if (nb) nb.focus({ preventScroll: true }); });   // 다시 그려도 키보드 자리 유지
  });
  const fitW = w => Math.round(w + Math.max(0, innerWidth / Math.min(innerWidth / 1357, innerHeight / 871) - 1357) * Math.round(w / 102) / 12);
  const H = (title, right, desc) => `<div class="tile-h"><h3>${title}</h3>${desc ? info(desc) : ''}${right ? `<small>${right}</small>` : ''}</div>`;
  const T = (col, row, html, cls = '') => ({ col, row, cls, html: () => html });
  const K = (icon, label, value, sub, cls = '') => ({ col: 3, row: '1', cls: 'kpi sk-k ' + cls, html: () => `<div class="lb">${use(icon)}${label}</div><div class="v">${value}</div><div class="s">${sub}</div>` });
  const so = (...ys) => ((...xs) => `<div class="sk-so"><b class="t">그래서</b>${xs.length > 1 ? `<ul>${xs.map(x => `<li>${x}</li>`).join('')}</ul>` : `<div>${xs[0]}</div>`}</div>`)(...ys.filter(Boolean));   // 빈 문장은 뺌
  // AI 인사이트 자리 (표시만 · 실제 AI 호출 없음). items 가 있으면 그 자리에 숫자로 만든 자동 요약을 미리 보여 줌
  const ai = (title, items) => `<div class="sk-ai" aria-label="AI 인사이트 자리 (준비 중)"><div class="sk-ai-h"><b>AI 인사이트</b><span class="sk-badge">준비 중</span></div>
    ${items ? `<div class="sk-ai-lab">${title} · 지금은 숫자로 만든 자동 요약</div><ul>${items.map(x => `<li>${x}</li>`).join('')}</ul>` : ''}
    <div class="sk-note">${items ? '' : '이 보기의 해설·주의할 점·제안 자리 · '}연결 예정</div></div>`;
  const auto = (title, items) => ai(title, items);
  const note = s => `<div class="sk-note">${s}</div>`;
  // 안내 문구 (2026-12-22 강사 피드백): 서버 주소·파일 이름·오류 코드는 화면에 쓰지 않음
  const OFF_TX = '현재 서버가 켜져 있지 않습니다', LATER = '잠시 후 다시 이용해 주세요', LATER_HTML = `<span style="font-size:calc(12*var(--u));color:rgba(255,255,255,.8)">${LATER}</span>`;
  const none = what => `<div class="empty"><b>${what} · 자료를 불러오지 못했습니다</b>${LATER_HTML}</div>`;
  // 실패 이유가 서버 꺼짐(답이 없거나 503)이면 서버 안내, 아니면 그 자료만 못 불러왔다고
  const isOff = e => !e || !e.status || e.status === 503;
  const fail = (e, what) => (isOff(e) ? `<div class="empty"><b>${OFF_TX}</b>${LATER_HTML}</div>` : none(what));
  // 고른 기간에 이 계절이 없을 때: 기간 안에 자료가 있는 계절 버튼 (누르면 상단 계절 버튼을 대신 누름)
  const EN = { 봄: 'spring', 여름: 'summer', 가을: 'autumn', 겨울: 'winter' };
  const noSeason = (M, S) => {
    const ok = SS.filter(s => YEARS.some(y => M.has(y, s)));
    return `<div class="sk-none"><b>${ptxt(M)}에는 ${S} 자료가 없어요</b>
      <span>자료가 월 단위라 고른 기간 안의 달만 계산해요. ${S}(${{ 봄: '3~5', 여름: '6~8', 가을: '9~11', 겨울: '12~2' }[S]}월)이 들어가게 기간을 넓히거나, 기간 안에 있는 계절을 보세요.</span>
      <div>${ok.map(s => `<button type="button" data-skgo="${EN[s]}">${s} 보기</button>`).join('')}</div></div>`;
  };
  // 오른쪽 세로 칸 (그래서 · 자동 요약)
  const rail = html => T(3, '2 / 4', html.includes('sk-ai') ? html : html + ai(), 'sk-rail');

  /* ── 관광 × 날씨 함께 보기 (2026-12-22 최글라라) ──
     pts = [{ ym, s(계절), v(입도객·검색 비중), w(날씨 값), on(고른 계절이면 진하게) }] · 달마다 한 점 (월별 자료)
     wxCombo: 시간 순 막대(관광) + 선(날씨) 두 축 · wxScatter: 날씨(가로) × 관광(세로) 점 + 추세선 + r */
  const WXC = '#ffd166';   // 날씨 선·축 색 (관광 막대 = 계절색과 구분)
  function corr(a, b) {
    const n = a.length; if (n < 4) return null;
    const ma = a.reduce((x, y) => x + y, 0) / n, mb = b.reduce((x, y) => x + y, 0) / n;
    let sab = 0, saa = 0, sbb = 0; for (let i = 0; i < n; i++) { sab += (a[i] - ma) * (b[i] - mb); saa += (a[i] - ma) ** 2; sbb += (b[i] - mb) ** 2; }
    return saa && sbb ? sab / Math.sqrt(saa * sbb) : null;
  }
  // r 두 개: 그대로 / 같은 달(다른 해) 평균을 뺀 뒤 = 계절 효과 뺀 관계 (같은 달이 두 해 이상인 달만)
  function wxCorr(pts) {
    const q = pts.filter(p => p.v != null && p.w != null), raw = corr(q.map(p => p.v), q.map(p => p.w));
    const by = {}; q.forEach(p => { const m = +p.ym.slice(5); (by[m] = by[m] || []).push(p); });
    const dv = [], dw = [];
    Object.values(by).filter(xs => xs.length > 1).forEach(xs => { const mv = xs.reduce((a, p) => a + p.v, 0) / xs.length, mw = xs.reduce((a, p) => a + p.w, 0) / xs.length; xs.forEach(p => { dv.push(p.v - mv); dw.push(p.w - mw); }); });
    return { n: q.length, raw, des: dv.length >= 6 ? corr(dv, dw) : null };
  }
  const rWord = r => r == null ? '계산할 달이 모자람' : Math.abs(r) < 0.2 ? '거의 관계 없음' : `${Math.abs(r) < 0.4 ? '약하게' : Math.abs(r) < 0.7 ? '뚜렷하게' : '강하게'} ${r > 0 ? '같이 움직임' : '반대로 움직임'}`;
  // 계절 효과를 뺀 r 해석 한 문장 (기관 담당자용)
  const wxRead = (c, wl, vl) => c.des == null ? '같은 달이 두 해 이상 있어야 계절 효과를 뺄 수 있어요 — 기간을 넓혀 보세요.'
    : Math.abs(c.des) >= 0.2 && c.n && Math.abs(c.des) < 1.96 / Math.sqrt(c.n) ? `같은 달끼리 비교한 값(계절 효과 뺀 r ${rTxt(c.des)})도 ${c.n}달로는 우연히 나올 수 있는 크기라 <b>참고만</b> 하세요.`
    : Math.abs(c.des) >= 0.2 ? `같은 달끼리 비교해도(계절 효과 뺀 r ${rTxt(c.des)}) ${wl}이 높을수록 ${vl}이 <b>${c.des > 0 ? '많았어요' : '적었어요'}</b> — 날씨 대응의 근거로 볼 수 있어요.`
    : Math.abs(c.raw ?? 0) >= 0.4 ? `같은 달끼리 비교하면(계절 효과 뺀 r ${rTxt(c.des)}) 관계가 사라져요 — 그대로 본 관계는 대부분 <b>계절(성수기·비수기)</b> 때문이에요.`
    : `같은 달끼리 비교해도(계절 효과 뺀 r ${rTxt(c.des)}) ${wl}에 따라 ${vl}이 거의 달라지지 않아요.`;
  const rTxt = r => r == null ? '-' : (r > 0 ? '+' : '') + r.toFixed(2);
  function wxCombo(pts, { w, h, vlab, vfmt, vax, wlab, wunit, mon }) {   // mon = 막대마다 달 이름 (한 계절만 그릴 때)
    const pad = { l: 44, r: 40, t: 10, b: 22 }, iw = w - pad.l - pad.r, ih = h - pad.t - pad.b, n = pts.length, bw = iw / Math.max(n, 1);
    const vv = pts.map(p => p.v).filter(v => v != null), ww = pts.map(p => p.w).filter(v => v != null);
    if (!vv.length) return svg(w, h, tx(w / 2, h / 2, '기간 안 자료 없음'));
    const vMax = Math.max(...vv) * 1.08, wMin = ww.length ? Math.min(0, Math.min(...ww)) : 0, wMax = ww.length ? Math.max(...ww) * 1.1 || 1 : 1;
    const YV = v => pad.t + ih - ih * v / vMax, YW = v => pad.t + ih - ih * (v - wMin) / (wMax - wMin), X = i => pad.l + bw * (i + 0.5);
    let g = '';
    [0, 0.5, 1].forEach(k => { const v = vMax / 1.08 * k; g += gl(pad.l, w - pad.r, YV(v)) + tx(pad.l - 5, YV(v) + 4, vax(v), 'end'); });
    [wMin, (wMin + wMax) / 2, wMax / 1.1].forEach(v => { g += tx(w - pad.r + 5, YW(v) + 4, (Math.abs(v) < 10 ? +v.toFixed(1) : Math.round(v)) + wunit, 'start', `fill:${WXC}`); });
    let lastX = -99;   // 해 이름끼리 겹치지 않게
    pts.forEach((p, i) => {
      if (p.v == null) return;
      const tip = `${p.ym.replace('-', '.')} · ${p.s}\n${vlab} ${vfmt(p.v)}\n${wlab} ${p.w == null ? '-' : p.w + wunit}`;
      g += `<rect x="${(X(i) - bw * 0.38).toFixed(1)}" y="${YV(p.v).toFixed(1)}" width="${Math.max(1, bw * 0.76).toFixed(1)}" height="${(pad.t + ih - YV(p.v)).toFixed(1)}" rx="1.5" fill="${HEX[p.s]}" opacity="${mon ? 0.45 : p.on ? 0.9 : 0.35}" data-tip="${esc(tip)}"/>`;
      if (mon) { if (bw >= 15) g += tx(X(i), h - 6, bw >= 32 ? `'${p.ym.slice(2, 4)}.${+p.ym.slice(5)}` : +p.ym.slice(5), 'middle', 'font-size:10.5px'); }
      else if ((i === 0 || p.ym.slice(0, 4) !== pts[i - 1].ym.slice(0, 4)) && X(i) - lastX > 32 && (lastX = X(i))) g += tx(X(i) - bw * 0.4, h - 6, p.ym.endsWith('-01') ? p.ym.slice(0, 4) : p.ym.slice(2).replace('-', '.'), 'start', 'font-size:10.5px');   // 해가 바뀌는 첫 달
    });
    const wl = pts.map((p, i) => p.w == null ? null : [X(i), YW(p.w)]);
    g += `<path d="${wl.map((q, i) => q ? (i && wl[i - 1] ? 'L' : 'M') + q[0].toFixed(1) + ',' + q[1].toFixed(1) : '').join('')}" fill="none" stroke="${mon ? '#fff' : WXC}" stroke-width="${mon ? 2.8 : 2.2}" stroke-linejoin="round" pointer-events="none"/>`;
    if (n <= 40) wl.forEach(q => { if (q) g += `<circle cx="${q[0].toFixed(1)}" cy="${q[1].toFixed(1)}" r="${mon ? 3.6 : 2.4}" fill="${mon ? '#fff' : WXC}" pointer-events="none"/>`; });
    return svg(w, h, g);
  }
  function wxScatter(pts, { w, h, vlab, vfmt, vax, wlab, wunit, lab }) {   // lab = 점 옆 글자 (연월 → 글자)
    const q = pts.filter(p => p.v != null && p.w != null);
    if (q.length < 2) return svg(w, h, tx(w / 2, h / 2, '점이 모자라요'));
    const pad = { l: 44, r: 10, t: 10, b: 30 }, iw = w - pad.l - pad.r, ih = h - pad.t - pad.b;
    const wv = q.map(p => p.w), vv = q.map(p => p.v);
    const x0 = Math.min(...wv), x1 = Math.max(...wv), y0 = Math.min(...vv) * 0.95, y1 = Math.max(...vv) * 1.04, sx = x1 - x0 || 1, sy = y1 - y0 || 1;
    const X = v => pad.l + iw * (v - x0) / sx, Y = v => pad.t + ih - ih * (v - y0) / sy;
    let g = '';
    [y0, (y0 + y1) / 2, y1].forEach(v => { g += gl(pad.l, w - pad.r, Y(v)) + tx(pad.l - 5, Y(v) + 4, vax(v), 'end'); });
    [x0, (x0 + x1) / 2, x1].forEach(v => { g += tx(X(v), h - 14, (Math.abs(v) < 10 ? +v.toFixed(1) : Math.round(v)) + wunit, 'middle', `fill:${WXC}`); });
    g += tx(pad.l + iw / 2, h - 1, `${wlab} →`, 'middle', `fill:${WXC};font-size:10.5px`);
    // 추세선 (최소제곱)
    const n = q.length, mx = wv.reduce((a, b) => a + b, 0) / n, my = vv.reduce((a, b) => a + b, 0) / n;
    const k = wv.reduce((a, x, i) => a + (x - mx) * (vv[i] - my), 0) / (wv.reduce((a, x) => a + (x - mx) ** 2, 0) || 1);
    g += `<line x1="${X(x0)}" y1="${Y(my + k * (x0 - mx))}" x2="${X(x1)}" y2="${Y(my + k * (x1 - mx))}" stroke="#fff" stroke-width="1.6" stroke-dasharray="5 4" opacity=".75" pointer-events="none"/>`;
    // 점 옆 글자: 다른 글자·점과 안 겹치는 자리(오른쪽·왼쪽 × 위·아래)를 차례로 찾고, 없으면 그 점은 글자 생략(누르면 보임)
    if (lab) {
      const box = [], dots = q.map(p => [X(p.w), Y(p.v)]), hit = (a, b) => a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3];
      q.forEach((p, i) => {
        const [x, y] = dots[i], t = lab(p.ym), tw = t.length * 6;
        for (const [dx, dy] of [[8, -4], [-8, -4], [8, 11], [-8, 11], [0, -9], [0, 17], [8, -14], [-8, -14], [8, 21], [-8, 21]]) {
          const l = dx > 0 ? x + dx : dx < 0 ? x + dx - tw : x - tw / 2, b = [l, y + dy - 9, l + tw, y + dy + 2];
          if (b[0] < pad.l || b[2] > w || b[1] < 0 || b[3] > pad.t + ih + 4 || box.some(o => hit(b, o)) || dots.some((d, k) => k !== i && hit(b, [d[0] - 5, d[1] - 5, d[0] + 5, d[1] + 5]))) continue;
          box.push(b); g += tx(l, y + dy, t, 'start', 'font-size:10.5px;pointer-events:none'); break;
        }
      });
    }
    q.forEach(p => { g += `<circle cx="${X(p.w).toFixed(1)}" cy="${Y(p.v).toFixed(1)}" r="${p.on ? 5 : 3.6}" fill="${HEX[p.s]}" opacity="${p.on ? 0.95 : 0.45}" stroke="rgba(10,34,51,.6)" stroke-width="1" data-tip="${esc(`${p.ym.replace('-', '.')} · ${p.s}\n${wlab} ${p.w}${wunit}\n${vlab} ${vfmt(p.v)}`)}"/>`; });
    return svg(w, h, g);
  }
  // 날씨 고르는 버튼 (data-skwx) — 누르면 st.wxk 바뀌고 다시 그림
  const WXK = { temp: ['평균기온', '℃'], rain: ['강수량', 'mm'], rain_days: ['비 온 날', '일'] };
  const wxSeg = (keys = ['temp', 'rain', 'rain_days']) => `<div class="sk-seg sm">${keys.map(k => `<button data-skwx="${k}" class="${(st.wxk || 'temp') === k ? 'on' : ''}">${WXK[k][0]}</button>`).join('')}</div>`;
  document.addEventListener('click', e => { const b = e.target.closest && e.target.closest('[data-skwx]'); if (b) { st.wxk = b.dataset.skwx; SK.redraw(); } });

  /* ── 스크롤 페이지 부품 (누게 오맨과 같은 방식): 1줄 = 숫자 카드 4개, 2줄부터 한 줄에 칸 1~2개 ── */
  // 2026-12-21 최글라라: 숫자 카드 = 왼쪽 아이콘 칩 + 오른쪽 숫자·설명 (칸 배치는 그대로, 보여주는 방식만)
  const kp = (icon, label, value, sub, cls = '') => ({ col: 3, row: '1', cls: 'kpi sk-kc ' + cls, html: () => `<div class="sk-kt"><div class="lb">${use(icon)}${label}</div><div class="v">${value}</div><div class="s">${sub}</div></div>` });
  const cell = (span, html, cls = '') => ({ span, html, cls });
  // 칸 위 큰 숫자 한 줄 (큰 숫자 + 강조색 설명)
  const big = (v, label) => `<div class="sk-big"><b>${v}</b><span>${label}</span></div>`;
  // 칸 아래 색 띠: 숫자 2~4개를 나란히 (items = [[값, 설명], ...])
  const band = items => `<div class="sk-band">${items.map(([v, l]) => `<div><b>${v}</b><span>${l}</span></div>`).join('')}</div>`;
  // 아이콘 표: cols = [제목, ...], rows = [{ icon, name, sub, cells: [html, ...] }]
  const itable = (cols, rows) => `<table class="sk-it"><thead><tr>${cols.map((c, i) => `<th scope="col"${i ? ' class="r"' : ''}>${c}</th>`).join('')}</tr></thead><tbody>${rows.map(r =>
    `<tr><td><span class="sk-in"><span class="sk-ico sm">${use(r.icon)}</span><span><b>${r.name}</b>${r.sub ? `<small>${r.sub}</small>` : ''}</span></span></td>${r.cells.map(c => `<td class="r">${c}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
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

  /* ── 오른쪽 위: 누게 오맨처럼 글자만 (분석 기간 · 안내) ── */
  function controls(M, meta) {
    const box = document.querySelector('.page-meta');
    if (box) JejuDom.set(box, `분석 기간 ${ptxt(M)}<br>${meta}`);
  }

  /* ── 페이지 등록: 한 화면씩 넘기는 3개 화면 (2026-12-23 최글라라)
     · page() 가 screens = [{ t: 화면 이름, kpis: [숫자 카드], cells: [칸, ...] }] 를 돌려주면 화면마다 유리 박스 높이에 꼭 맞춰 그리고, 스크롤하면 한 화면씩 넘어감
     · 비슷한 그래프는 한 칸 안의 탭으로: tabCell(칸 수, 묶음 이름, [{ k: 키, t: 탭 이름, html }]) · 설명은 ⓘ 툴팁 · 자세한 표는 팝업
     · 휴대폰(860px 이하)은 화면 맞춤 없이 위에서 아래로 이어짐 ── */
  let cur = null, def = null, view = null;
  st.vtab = st.vtab || {};
  const tabOn = c => c.tabs.find(t => t.k === st.vtab[c.g]) || c.tabs[0];
  const tabCell = (span, g, tabs, cls = '') => {
    const c = { span, g, tabs, cls }, on = tabOn(c);
    const bar = `<div class="sk-seg sm sk-vt" role="tablist" aria-label="볼 그래프 고르기">${tabs.map(t =>
      `<button type="button" role="tab" data-skvt="${g}:${t.k}" class="${t === on ? 'on' : ''}" aria-selected="${t === on}" tabindex="${t === on ? 0 : -1}">${t.t}</button>`).join('')}</div>`;
    c.html = on.html.includes('</h3>') ? on.html.replace('</h3>', () => '</h3>' + bar) : bar + on.html;   // 탭은 제목 줄 오른쪽 끝에 (자리를 따로 차지하지 않게)
    return c;
  };
  const scrHtml = x => {
    let at = 0;
    const row = (cs, kpi) => { at = 0; return cs.map(c => { const sp = kpi ? c.col : c.span, sep = at % 12 ? ' sepL' : at ? ' sepT' : ''; at += sp; return `<section class="tile ${kpi ? c.cls : ('more ' + (c.cls || '')).trim()}${sep}" style="grid-column:span ${sp}">${kpi ? c.html() : c.html}</section>`; }).join(''); };
    return `<div class="sk-scg${x.kpis ? ' k' : ''}">${x.kpis ? row(x.kpis, true) : ''}${row(x.cells)}</div>`;
  };
  function tilesOf() {
    const S = cur.s.ko, P = view = def.page(S, cur.M);
    controls(cur.M, P.meta || '');
    return P.screens.map((x, i) => ({ col: 12, row: String(i + 1), cls: 'sk-scr', html: () => scrHtml(x) }));
  }
  function goTab(gk, focus) {
    const [g, k] = gk.split(':'); st.vtab[g] = k;
    return SK.redraw().then(() => { const b = focus && document.querySelector(`[data-skvt="${gk}"]`); if (b) b.focus({ preventScroll: true }); });   // 다시 그려도 키보드 자리 유지
  }
  // 화면 넘기기 = 스크롤만 (오른쪽 점·화살표는 다른 페이지와 통일하려고 뺌, 2026-12-23)
  const scrs = () => [...document.querySelectorAll('#tiles>.sk-scr')], pane = () => document.querySelector('.panel');
  const scrAt = () => { const y = pane().scrollTop, h = pane().clientHeight; return scrs().reduce((a, t, i) => (t.offsetTop - y < h / 2 ? i : a), 0); };
  const goScr = i => { const t = scrs()[i]; if (t) pane().scrollTo({ top: i ? t.offsetTop - parseFloat(getComputedStyle(pane()).paddingTop) : 0, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' }); };
  // 휠을 한 번 굴리면 한 화면 (조금만 굴려도 제자리로 돌아오지 않게). 지도 확대·팝업·자체 스크롤 칸은 그대로 둠
  let wLock = 0, wLast = 0;
  window.addEventListener('wheel', e => {
    const p = pane(), n = scrs(), now = Date.now(), gap = now - wLast; wLast = now;
    if (e.defaultPrevented || e.ctrlKey || innerWidth <= 860 || n.length < 2 || !e.deltaY || !p.contains(e.target)) return;
    for (let q = e.target; q && q !== p; q = q.parentElement) if (q.scrollHeight > q.clientHeight + 1 && /auto|scroll/.test(getComputedStyle(q).overflowY)) return;
    const on = scrAt(), to = on + Math.sign(e.deltaY);
    if (n[on].offsetHeight > p.clientHeight + 4) return;   // 화면보다 긴 칸이 있으면 보통 스크롤
    e.preventDefault();
    if (now < wLock || (gap < 120 && Math.abs(e.deltaY) < 60)) return;   // 넘어가는 중이거나 터치패드의 남은 움직임
    if (n[to]) { wLock = now + 600; goScr(to); }
  }, { passive: false });
  // 창 비율이 바뀌면 그래프를 새 폭으로 다시 그림
  const wideOf = () => Math.max(0, innerWidth / Math.min(innerWidth / 1357, innerHeight / 871) - 1357), shape = () => (innerWidth <= 860 ? 's' : Math.round(wideOf() / 12));
  let shp = shape(), shT = 0;
  window.addEventListener('resize', () => { clearTimeout(shT); shT = setTimeout(() => { if (shape() !== shp) { shp = shape(); if (cur) SK.redraw(); } }, 200); });
  document.addEventListener('click', e => {
    const b = e.target.closest && e.target.closest('[data-skvt]'); if (b) { goTab(b.dataset.skvt, true); return; }
  });
  document.addEventListener('keydown', e => {
    const b = e.target.closest && e.target.closest('[data-skvt]'), step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
    if (!b || !step) return;
    const all = [...b.parentElement.children];
    e.preventDefault(); goTab(all[(all.indexOf(b) + step + all.length) % all.length].dataset.skvt, true);
  });
  // 제목에 글자 k 가 든 그래프가 숨은 탭 안에 있으면 그 탭의 '묶음:키' (AI 근거 카드의 '보기 →' 가 찾아 엶)
  const hasT = (html, k) => (html.match(/<h3>(.*?)<\/h3>/g) || []).some(h => h.replace(/<[^>]+>/g, '').includes(k));
  const findIn = k => {
    for (const c of view ? view.screens.flatMap(x => x.cells) : []) {
      if (hasT(c.html, k)) return 'here';
      const t = c.tabs && c.tabs.find(x => hasT(x.html, k)); if (t) return `${c.g}:${t.k}`;
    }
    return null;
  };
  function page(name, d) {
    def = d;
    const need = s => Promise.all(def.need(s).map(([p, o]) => qget(p, o)));
    // 지금 계절을 다 받으면 나머지 계절도 미리 받아 둠 → 계절 버튼을 누르면 바로 나옴. 한 계절씩 차례로, 한 번만 (2026-12-23, 빨리 보이게)
    let warmed = false;
    const warm = ko => {
      if (warmed || document.documentElement.classList.contains('api-demo')) return;   // 예시값일 땐 미리 받지 않음
      warmed = true;
      setTimeout(() => SS.filter(s => s !== ko).reduce((q, s) => q.then(() => Promise.all(def.need(s).map(([p, o]) => JejuAPI.get(p, withPK(p, o)).catch(() => null)))), Promise.resolve()), 300);
    };
    JejuSub.page(name, {
      long: true,
      load: key => {   // 공통 자료와 이 계절 자료를 한꺼번에 부름 (전에는 공통 자료를 다 받은 뒤에 불렀음)
        const ko = JEJU.seasons[key].ko, rest = need(ko);
        return base().then(M => (M ? rest.then(() => { warm(ko); return M; }) : null));
      },
      tiles: (s, M) => {
        if (!M) {   // 서버가 꺼짐: 예시값을 그리지 않고 안내만 (빈 화면을 '사람이 안 온다'로 잘못 읽지 않게)
          cur = null;
          setTimeout(() => { const f = document.querySelector('.sub-foot'); if (f) f.textContent = isOff(baseErr) ? `${OFF_TX}. ${LATER}.` : `자료를 불러오지 못했습니다. ${LATER}.`; }, 0);
          return [T(12, '1 / 4', fail(baseErr, '계절 관광 추이'))];
        }
        // 2026-12-21 최글라라: 고른 기간 안에 이 계절 자료가 한 달도 없으면 (예: 9월만 고르고 겨울) → 자료 있는 계절로 안내
        if (!YEARS.some(y => M.has(y, s.ko))) { cur = null; controls(M, '고른 기간 안의 달만 계산'); return [T(12, '1 / 4', noSeason(M, s.ko))]; }
        cur = { s, M };
        afterDraw();
        return tilesOf();
      }
    });
    // 지도 4계절·날씨 버튼: 스크롤 위치는 그대로 두고 칸만 다시 그림
    SK.redraw = () => {
      if (!cur) return Promise.resolve();
      return need(cur.s.ko).then(() => {
        const box = document.getElementById('tiles'), pn = box.closest('.panel'), y = pn ? pn.scrollTop : 0;
        JejuDom.set(box, layoutAll(tilesOf()));
        box.querySelectorAll('.tile, .tile>*, .sk-scg>*').forEach(x => { x.style.animation = 'none'; });   // 버튼을 누를 땐 등장 효과 없이 바로 (화면이 잠깐 비는 것 방지)
        if (pn) pn.scrollTop = y;
        afterDraw();
      });
    };
  }
  // 줄 수 제한 없는 배치 (sub.js layout 과 같은 규칙: 왼쪽 칸이 아니면 sepL, 첫 줄이 아니면 sepT)
  function layoutAll(tiles) {
    const used = {};
    return tiles.map((t, i) => {
      const r = parseInt(t.row, 10); used[r] = used[r] || 0;
      const start = used[r]; used[r] += t.col;
      const sep = (start > 0 ? ' sepL' : '') + (r > 1 ? ' sepT' : '');
      return `<section class="tile ${t.cls || ''}${sep}" style="grid-column:${start + 1} / span ${t.col};grid-row:${t.row};--i:${i}">${t.html()}</section>`;
    }).join('');
  }
  function afterDraw() {
    setTimeout(() => {
      const foot = document.querySelector('.sub-foot');
      if (foot) foot.hidden = false;   // 공통 코드(sub.js)가 숨겨도, 검색 수 주의와 자료 출처는 보여 줌
      if (foot) foot.textContent = SRC === 'api'
        ? '검색 수는 실제 방문객 수가 아님'
        : `${OFF_TX}. 저장해 둔 2026-12-16 자료를 보여 줍니다`
      if (foot && def && def.foot) foot.textContent += ' · ' + def.foot;
      if (def && def.after) def.after();
    }, 0);
  }

  /* ── 팝업 (언제 왐서·어디 감나 공통, 2026-12-23 최글라라) ──
     data-skpop="이름:값" 을 누르면 SK.pops({ 이름: 값 => html }) 로 등록한 내용을 보여 줌
     숫자 카드를 누르면 = 계산식(eq) + 근거 표(ptable) + 산출 기준·쓴 자료(basis) */
  let POPS = {}, popFrom = null; const KPOPS = {};   // KPOPS = 두 페이지가 같이 쓰는 팝업
  const pops = o => { POPS = o; };
  const pw = document.createElement('div'); pw.className = 'sk-pw'; pw.hidden = true;
  JejuDom.set(pw, '<div class="sk-pb" role="dialog" aria-modal="true" aria-label="자세히 보기" tabindex="-1"><button type="button" class="sk-px" aria-label="닫기">×</button><div class="sk-pin" style="display:contents"></div></div>');
  document.querySelector('.ui').appendChild(pw);
  function popShut(quiet) {   // quiet = 계절이 바뀌어 저절로 닫힐 때 (누른 자리로 돌아가지 않음)
    if (pw.hidden) return;
    pw.hidden = true;
    const b = quiet !== true && popFrom && document.querySelector(`#tiles [data-skpop="${popFrom}"]`); popFrom = null;
    if (b) b.focus({ preventScroll: true });
  }
  // 숫자 카드에서 연 팝업은 그 카드 바로 아래에 둠 (카드는 가리지도 어둡게 하지도 않음, 2026-12-23). 그래프에서 연 것은 가운데
  function place(first) {
    const pb = pw.firstElementChild, b = popFrom && document.querySelector(`#tiles .sk-kb[data-skpop="${popFrom}"]`), c = b && b.closest('.kpi');
    pb.classList.remove('two'); pb.style.cssText = ''; pw.classList.toggle('at', !!c); if (!c) return;
    const mob = innerWidth <= 860, gap = 8;
    if (mob && first) { const t = document.querySelector('.header'), h = t && /fixed|sticky/.test(getComputedStyle(t).position) ? t.getBoundingClientRect().bottom : 0; scrollBy({ top: c.getBoundingClientRect().top - h - 12, behavior: 'instant' }); }   // 휴대폰: 카드를 위로 올려 아래 자리를 넓힘
    const o = pw.getBoundingClientRect(), r = c.getBoundingClientRect(), top = r.bottom - o.top + gap;
    [['x', r.left - o.left], ['y', r.top - o.top], ['w', r.width], ['h', r.height]].forEach(([k, v]) => pw.style.setProperty('--h' + k, v + 'px'));
    pb.style.top = top + 'px'; pb.style.maxHeight = Math.max(200, o.height - top - gap) + 'px';
    if (!mob && pb.scrollHeight > pb.clientHeight + 1) pb.classList.add('two');   // 아래 자리보다 길면 2단으로 넓혀 스크롤을 없앰
    pb.style.left = Math.max(gap, Math.min(r.left - o.left, (mob ? o.right - gap : c.closest('.panel').getBoundingClientRect().right - 10) - o.left - pb.offsetWidth)) + 'px';
  }
  function pop(id) {
    const [p, v] = id.split(':'), html = (POPS[p] || KPOPS[p] || (() => ''))(v); if (!html) return;
    if (pw.hidden) popFrom = id;   // 닫으면 처음 누른 자리로 돌아감
    JejuDom.set(pw.querySelector('.sk-pin'), html); const first = pw.hidden; pw.hidden = false; place(first); pw.firstElementChild.scrollTop = 0; pw.querySelector('.sk-px').focus({ preventScroll: true });
  }
  ['resize', 'scroll'].forEach(t => addEventListener(t, () => { if (!pw.hidden && pw.classList.contains('at')) place(); }));
  document.addEventListener('click', e => {
    if (e.target === pw || (e.target.closest && e.target.closest('.sk-px'))) return popShut();
    const b = e.target.closest && e.target.closest('[data-skpop]'); if (b) pop(b.dataset.skpop);
  });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') return popShut();
    const b = (e.key === 'Enter' || e.key === ' ') && e.target.closest && e.target.closest('g[data-skpop],rect[data-skpop]'); if (b) { e.preventDefault(); return pop(b.dataset.skpop); }
    if (e.key === 'Tab' && !pw.hidden) { const f = [...pw.querySelectorAll('button')], a = f.indexOf(document.activeElement); if (e.shiftKey ? a <= 0 : a === f.length - 1) { e.preventDefault(); f[e.shiftKey ? f.length - 1 : 0].focus(); } }   // 팝업 안에서만 돌기
  });
  const ptable = (heads, rows) => `<table class="sk-cmp"><thead><tr>${heads.map(t => `<th scope="col">${t}</th>`).join('')}</tr></thead><tbody>${rows.map(r => `<tr><th scope="row">${r[0]}</th>${r.slice(1).map(t => `<td>${t}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
  // 숫자 카드 전체를 덮는 투명 버튼: 글자 없이 카드를 누르면 근거 팝업 (2026-12-23)
  const kpop = id => `<button type="button" class="sk-kb" data-skpop="${id}" aria-label="산출 근거 보기"></button>`;
  // 계산식: [값, 이름] 은 숫자 칸, 글자는 기호. 마지막 칸이 답
  const eq = xs => `<div class="sk-eq">${xs.map((x, i) => (Array.isArray(x) ? `<div${i === xs.length - 1 ? ' class="on"' : ''}><b>${x[0]}</b><span>${x[1]}</span></div>` : `<i>${x}</i>`)).join('')}</div>`;
  // 산출 기준: [[제목, 내용], ...] — 내용이 빈 줄은 뺌
  const basis = xs => `<dl class="sk-bs">${xs.filter(x => x[1]).map(([t, d]) => `<dt>${t}</dt><dd>${d}</dd>`).join('')}</dl>`;

  /* ── 스크롤 위치 막대: 움직일 때만 잠깐 보였다 사라짐 (자리를 차지하지 않게 화면 위에 띄움, 2026-12-23) ── */
  const sbar = document.createElement('div'); sbar.className = 'sk-sbar'; sbar.setAttribute('aria-hidden', 'true');
  document.body.appendChild(sbar);
  let sbT = 0, sbY = 0;
  document.addEventListener('scroll', e => {
    const p = e.target;
    if (!p.classList || !p.classList.contains('panel') || innerWidth <= 860) return;
    const y = p.scrollTop, max = p.scrollHeight - p.clientHeight;
    if (Math.abs(y - sbY) < 8 || max < 8) return;   // 다시 그리기만 하고 자리가 그대로면 안 보임
    sbY = y;
    const r = p.getBoundingClientRect(), pad = r.height * 0.05, len = r.height - pad * 2, h = Math.max(40, len * p.clientHeight / p.scrollHeight);
    sbar.style.height = h + 'px'; sbar.style.left = (r.right - 12) + 'px'; sbar.style.top = (r.top + pad + (len - h) * Math.min(1, y / max)) + 'px';
    sbar.classList.add('on'); clearTimeout(sbT); sbT = setTimeout(() => sbar.classList.remove('on'), 900);
  }, true);

  /* ── 클릭 · 툴팁 ── */
  const tip = document.createElement('div');
  tip.className = 'sk-tip';
  document.body.appendChild(tip);
  document.addEventListener('mousemove', e => {
    const t = e.target.closest && e.target.closest('[data-tip]');
    if (!t) { tip.style.opacity = 0; return; }
    tip.textContent = t.getAttribute('data-tip'); tip.style.opacity = 1;
    tipAt(e.clientX + 14, e.clientY + 14);
  });
  // 화면 밖으로 나가지 않는 자리에
  function tipAt(x, y) { tip.style.left = Math.max(8, Math.min(x, innerWidth - tip.offsetWidth - 8)) + 'px'; tip.style.top = Math.max(8, Math.min(y, innerHeight - tip.offsetHeight - 8)) + 'px'; }
  const tipOn = e => { const t = e.target.closest && e.target.closest('.sk-i'); if (!t) return; const b = t.getBoundingClientRect(); tip.textContent = t.dataset.tip; tip.style.opacity = 1; tipAt(b.right + 6, b.bottom + 6); };
  document.addEventListener('focusin', tipOn); document.addEventListener('click', tipOn);
  document.addEventListener('focusout', e => { if (e.target.closest && e.target.closest('.sk-i')) tip.style.opacity = 0; });

  /* ── 이 키트가 쓰는 스타일 (모든 크기는 calc(N*var(--u))) ── */
  const css = document.createElement('style');
  css.textContent = `
  .page-meta .sk-ctl{display:flex;flex-direction:column;align-items:flex-end;gap:calc(7*var(--u));height:calc(98*var(--u));justify-content:flex-end}
  .sk-row{display:flex;align-items:center;gap:calc(8*var(--u));height:calc(30*var(--u))}
  .sk-tabs{display:flex;align-items:center}
  .sk-tabs button{width:calc(98*var(--u));text-align:center;padding-left:0;padding-right:0}
  .sk-div{display:block;width:1px;height:calc(18*var(--u));background:rgba(255,255,255,.35);margin:0 calc(4*var(--u))}
  .sk-seg button:focus-visible,.sk-chk:focus-visible,.sk-ly button:focus-visible{outline:2px solid #fff;outline-offset:1px}
  .sk-row .off{opacity:.38}
  .sk-row button[disabled]{cursor:not-allowed}
  .sk-row button[disabled]:hover{background:none}
  .sk-meta{max-width:calc(620*var(--u));white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  /* 등장 효과를 짧게: 자료를 다 받아도 칸이 떠오르느라 다 보이기까지 1.7~2.0초 걸렸음 → 0.6~0.8초 (2026-12-23). 공용 sub.css 는 그대로 두고 내 두 화면만 */
  .intro .page-head>*{animation-duration:.4s;animation-delay:0s}
  .intro .panel{animation-duration:.45s;animation-delay:0s}
  .intro .tile{animation-duration:.35s;animation-delay:min(.2s,calc(var(--i) * 20ms))}
  .intro .vbars .c i,.intro .hb .tr i{animation-duration:.5s;animation-delay:calc(.15s + var(--k) * .03s)}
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
  .sk-tg{display:inline-flex;align-items:center;gap:calc(7*var(--u));border:0;background:none;color:rgba(255,255,255,.88);font:inherit;font-size:calc(13*var(--u));font-weight:600;padding:calc(4*var(--u)) 0;cursor:pointer;white-space:nowrap}
  .sk-tg i{position:relative;width:calc(34*var(--u));height:calc(19*var(--u));border-radius:calc(10*var(--u));background:rgba(255,255,255,.2);border:1px solid rgba(255,255,255,.45);transition:background .15s}
  .sk-tg i::after{content:'';position:absolute;top:calc(2*var(--u));left:calc(2*var(--u));width:calc(13*var(--u));height:calc(13*var(--u));border-radius:50%;background:#fff;transition:transform .15s}
  .sk-tg.on{color:#fff}.sk-tg.on i{background:var(--accent)}.sk-tg.on i::after{transform:translateX(calc(15*var(--u)))}
  .sk-tg:focus-visible{outline:2px solid #fff;outline-offset:2px;border-radius:calc(6*var(--u))}
  .sk-seg.sm button{font-size:calc(12*var(--u));padding:calc(4*var(--u)) calc(10*var(--u))}
  .sk-chk{font-size:calc(12*var(--u));border:1px solid rgba(255,255,255,.3);padding:calc(5*var(--u)) calc(10*var(--u))}
  .sk-chk::before{content:"";display:inline-block;width:calc(8*var(--u));height:calc(8*var(--u));border-radius:50%;margin-right:calc(6*var(--u));border:1px solid #fff;vertical-align:middle}
  .sk-chk.on::before{background:var(--accent);border-color:var(--accent)}
  .sk-lab{font-size:calc(12*var(--u));color:rgba(255,255,255,.75)}
  .sk-meta{font-size:calc(11.5*var(--u));color:rgba(255,255,255,.7)}
  .tile svg.ch{display:block;width:100%;flex:1;min-height:0;overflow:visible}
  /* 스크롤 페이지 (누게 오맨과 같은 틀) */
  /* charts.css(누게 오맨)와 같은 스크롤 규칙 — 내 페이지 HTML 에는 charts.css 가 없어서 여기 붙임 */
  body[data-page="when"] .panel.scroll,body[data-page="where"] .panel.scroll{overflow-y:auto;overflow-x:hidden;overscroll-behavior:contain;scrollbar-width:thin;scrollbar-color:rgba(255,255,255,.35) transparent}
  body[data-page="when"] .panel.scroll::-webkit-scrollbar,body[data-page="where"] .panel.scroll::-webkit-scrollbar{width:calc(8*var(--u))}
  body[data-page="when"] .panel.scroll::-webkit-scrollbar-thumb,body[data-page="where"] .panel.scroll::-webkit-scrollbar-thumb{background:rgba(255,255,255,.3);border-radius:calc(4*var(--u))}
  body[data-page="when"] .tiles.long,body[data-page="where"] .tiles.long{height:auto;grid-template-rows:calc(124*var(--u));grid-auto-rows:auto;row-gap:calc(26*var(--u))}
  /* 한 화면씩 넘기기 (2026-12-23 최글라라): 화면 하나 = 유리 박스 안쪽 높이. 첫 화면은 위의 검색창 줄만큼 낮음 */
  @media (min-width:861px){
    body[data-page="when"] .panel.scroll:has(.sk-scr),body[data-page="where"] .panel.scroll:has(.sk-scr){container-type:size;scroll-snap-type:y mandatory;scroll-padding-top:calc(10*var(--u));scrollbar-width:none}
    body[data-page] .panel.scroll:has(.sk-scr)::-webkit-scrollbar{display:none}
    body[data-page] .panel.scroll:has(.sk-scr) .page-side{scroll-snap-align:start}
    body[data-page] .tiles.long:has(.sk-scr){grid-template-rows:none;grid-auto-rows:auto;row-gap:calc(20*var(--u))}
    .tiles.long .sk-scr{min-height:100cqh;scroll-snap-align:start;scroll-snap-stop:always}
    .tiles.long .sk-scr:first-child{min-height:calc(100cqh - 71*var(--u));scroll-snap-align:none}
  }
  .tiles.long .tile.sk-scr{padding:0;gap:0}
  .tiles.long .sk-scr::after{display:none}
  .sk-scg{flex:1;display:grid;grid-template-columns:repeat(12,minmax(0,1fr));grid-template-rows:minmax(0,1fr);column-gap:calc(28*var(--u));row-gap:calc(14*var(--u))}
  .sk-scg.k{grid-template-rows:calc(94*var(--u)) minmax(0,1fr)}
  .sk-scg .kpi{padding-top:calc(4*var(--u));padding-bottom:calc(4*var(--u))}
  .tiles.long .sk-scg .tile.more{padding-top:calc(12*var(--u));padding-bottom:calc(6*var(--u))}
  .sk-scg.k .tile.more{border-top:1px solid rgba(255,255,255,.22)}
  .tile-h:has(.sk-vt){align-items:center}
  .tile-h .sk-vt{order:9;flex:none;margin:0 0 0 auto;padding:calc(3*var(--u))}
  .tile-h .sk-i~small,.tile-h .sk-vt~small{margin-left:auto}.tile-h:has(small) .sk-vt{margin-left:0}
  .sk-vt button{font-size:calc(12.5*var(--u))!important;padding:calc(5*var(--u)) calc(11*var(--u))!important}
  .sk-i{flex:none;align-self:center;margin-right:auto;width:calc(18*var(--u));height:calc(18*var(--u));padding:0;border-radius:50%;border:1px solid rgba(255,255,255,.55);background:rgba(255,255,255,.12);color:#fff;font:italic 700 calc(11*var(--u))/1 Georgia,serif;cursor:help}
  .sk-i:hover,.sk-i:focus-visible{background:#fff;color:#0a2233;outline:0}
  .sk-legend{font-size:calc(12*var(--u));color:rgba(255,255,255,.85);display:flex;flex-wrap:wrap;gap:calc(3*var(--u)) calc(14*var(--u))}
  .sk-pick{display:inline-flex;align-items:center;gap:calc(7*var(--u));font-size:calc(12*var(--u));color:rgba(255,255,255,.85)}
  .sk-pick select{font:inherit;font-weight:700;color:#fff;background:rgba(255,255,255,.16);border:1px solid rgba(255,255,255,.35);border-radius:calc(14*var(--u));padding:calc(4*var(--u)) calc(10*var(--u));cursor:pointer}
  .sk-pick option{color:#0a2233}
  .sk-pick select:focus-visible{outline:2px solid #fff;outline-offset:1px}
  .tiles.long .tile.more{gap:calc(10*var(--u));padding-bottom:calc(16*var(--u))}
  .tiles.long .tile.more svg.ch{flex:none;height:auto}
  .tiles.long .tile .tile-h h3{font-size:calc(16*var(--u))}
  .tiles.long .tile svg.sk-ring{width:calc(104*var(--u));flex:none}
  .sk-stats{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:calc(12*var(--u)) calc(16*var(--u))}
  .sk-stat .l{font-size:calc(11.5*var(--u));color:rgba(255,255,255,.72)}
  .sk-stat .n{font-size:calc(22*var(--u));font-weight:600;letter-spacing:-.02em;font-variant-numeric:tabular-nums}
  .sk-stat .n small{font-size:calc(12*var(--u));font-weight:500;margin-left:calc(3*var(--u))}
  .sk-ages{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:calc(16*var(--u))}
  .sk-age h4{margin:0 0 calc(6*var(--u));font-size:calc(14*var(--u));color:var(--accent)}
  .sk-age ol{margin:0;padding:0;list-style:none;display:flex;flex-direction:column;gap:calc(5*var(--u))}
  .sk-age li{display:flex;align-items:center;gap:calc(8*var(--u));font-size:calc(12.5*var(--u))}
  .sk-age li i{flex:none;width:calc(20*var(--u));height:calc(20*var(--u));border-radius:50%;border:1px solid rgba(255,255,255,.5);display:grid;place-items:center;font-style:normal;font-size:calc(10.5*var(--u));font-weight:800}
  .sk-age li:first-child i{background:#fff;color:#0a2233;border-color:#fff}
  .sk-rings{display:flex;flex-wrap:wrap;align-items:center;gap:calc(14*var(--u))}
  /* 2026-12-21 최글라라: 보여주는 방식만 바꿈 — 아이콘 칩 숫자 카드 · 큰 숫자 · 색 띠 · 작은 숫자 카드 · 아이콘 표 · 피드형 요약 */
  .kpi.sk-kc{justify-content:center}
  .sk-ico{flex:none;display:grid;place-items:center;color:rgba(255,255,255,.7)}
  .sk-ico svg{font-size:calc(16*var(--u))}
  .sk-kt{min-width:0;flex:1;display:flex;flex-direction:column;align-items:flex-start;gap:calc(4*var(--u));text-align:left}
  .kpi.sk-kc .lb{display:flex;align-items:center;gap:calc(7*var(--u));font-size:calc(12.5*var(--u));color:rgba(255,255,255,.82)}
  .kpi.sk-kc .lb svg{font-size:calc(15*var(--u));color:var(--accent)}
  .kpi.sk-kc .v{font-size:calc(30*var(--u));letter-spacing:-.02em;font-variant-numeric:tabular-nums}
  .kpi.sk-kc .s{font-size:calc(11.5*var(--u));line-height:1.35;white-space:normal;color:rgba(255,255,255,.7)}
  .kpi.sk-kc.up .v{color:#ffd0c2}.kpi.sk-kc.down .v{color:#cde9ff}
  .sk-big{display:flex;align-items:baseline;flex-wrap:wrap;gap:calc(4*var(--u)) calc(10*var(--u))}
  .sk-big b{font-size:calc(24*var(--u));font-weight:600;letter-spacing:-.02em;font-variant-numeric:tabular-nums}
  .sk-big span{font-size:calc(12*var(--u));font-weight:500;color:rgba(255,255,255,.72)}
  .sk-band{display:grid;grid-template-columns:repeat(auto-fit,minmax(calc(90*var(--u)),1fr));border-top:1px solid rgba(255,255,255,.2)}
  .sk-band div{display:flex;flex-direction:column;align-items:flex-start;gap:calc(2*var(--u));padding:calc(9*var(--u)) calc(12*var(--u)) 0}
  .sk-band div:first-child{padding-left:0}
  .sk-band div+div{border-left:1px solid rgba(255,255,255,.14)}
  .sk-band b{font-size:calc(18*var(--u));font-weight:600;letter-spacing:-.01em;font-variant-numeric:tabular-nums}
  .sk-band span{font-size:calc(11.5*var(--u));color:rgba(255,255,255,.72)}
  .sk-stat{padding:calc(8*var(--u)) 0 0;border-top:1px solid rgba(255,255,255,.18)}
  .sk-sw{display:inline-block;width:calc(9*var(--u));height:calc(9*var(--u));border-radius:calc(2*var(--u));margin-right:calc(4*var(--u));vertical-align:baseline}
  .sk-sw.ln{height:calc(2.5*var(--u));border-radius:1px;width:calc(14*var(--u));vertical-align:middle}
  .sk-it{width:100%;border-collapse:collapse;font-size:calc(13*var(--u))}
  .sk-it th{font-size:calc(11.5*var(--u));font-weight:500;color:rgba(255,255,255,.7);text-align:left;padding:calc(4*var(--u)) calc(8*var(--u))}
  .sk-it td{padding:calc(8*var(--u));border-top:1px solid rgba(255,255,255,.14);font-variant-numeric:tabular-nums}
  .sk-it .r{text-align:right}
  .sk-in{display:flex;align-items:center;gap:calc(10*var(--u))}
  .sk-in b{display:block;font-weight:600}
  .sk-in small{display:block;font-size:calc(11*var(--u));color:rgba(255,255,255,.7)}
  .sk-ai ul{list-style:none;padding-left:0}
  .sk-ai li{padding:calc(6*var(--u)) 0;margin:0;border-top:1px solid rgba(255,255,255,.12)}
  .sk-ai li:first-child{border-top:0}
  .sk-rings .ar{font-size:calc(20*var(--u));color:rgba(255,255,255,.6)}

  .tile svg.ch text{fill:${TX};font-size:12.5px;font-family:inherit}
  .tile{gap:calc(6*var(--u))}
  .sk-d{font-size:calc(11*var(--u));line-height:1.35;color:rgba(255,255,255,.68);margin-top:calc(-2*var(--u))}
  .sk-note{font-size:calc(11*var(--u));line-height:1.4;color:rgba(255,255,255,.7)}
  .sk-note b,.sk-so b,.sk-auto b{color:#fff}
  .kpi.sk-k .v{font-size:calc(30*var(--u));letter-spacing:-.02em;font-variant-numeric:tabular-nums}
  .kpi.sk-k .v small{font-size:calc(16*var(--u));margin-left:calc(4*var(--u));letter-spacing:0}
  .kpi.sk-k .s{font-size:calc(11.5*var(--u));line-height:1.35;white-space:normal}
  .kpi.sk-k.up .v{color:#ffd0c2}.kpi.sk-k.down .v{color:#cde9ff}
  .sk-rail{overflow:auto;scrollbar-width:thin;scrollbar-color:rgba(255,255,255,.35) transparent;gap:calc(9*var(--u))}
  .sk-none{height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:calc(10*var(--u));text-align:center;padding:calc(24*var(--u))}
  .sk-none b{font-size:calc(22*var(--u));color:#fff}
  .sk-none span{font-size:calc(13*var(--u));line-height:1.6;color:rgba(255,255,255,.78);max-width:calc(520*var(--u))}
  .sk-none div{display:flex;gap:calc(8*var(--u));flex-wrap:wrap;justify-content:center;margin-top:calc(6*var(--u))}
  .sk-none button{font:inherit;font-size:calc(13*var(--u));font-weight:700;color:#fff;cursor:pointer;padding:calc(8*var(--u)) calc(18*var(--u));border-radius:999px;border:1px solid rgba(255,255,255,.45);background:rgba(255,255,255,.14)}
  .sk-none button:hover{background:rgba(255,255,255,.26)}
  .sk-so{border-top:1px solid rgba(255,255,255,.18);padding:calc(8*var(--u)) 0 0;font-size:calc(12*var(--u));line-height:1.5;color:rgba(255,255,255,.92)}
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
  .sk-cols{flex:1;min-height:0;display:grid;grid-template-columns:repeat(4,1fr);gap:calc(10*var(--u))}
  .sk-cols h4{margin:0 0 calc(3*var(--u));font-size:calc(12*var(--u))}
  .sk-pw{position:absolute;inset:0;z-index:60;display:flex;align-items:center;justify-content:center;background:rgba(6,18,30,.45)}
  .sk-pw[hidden]{display:none}
  .sk-pw.at{display:block;background:none;overflow:hidden}.sk-pw.at[hidden]{display:none}
  .sk-pw.at::before{content:"";position:absolute;left:var(--hx);top:var(--hy);width:var(--hw);height:var(--hh);border-radius:calc(12*var(--u));box-shadow:0 0 0 200vmax rgba(6,18,30,.45);pointer-events:none}   /* 누른 카드만 밝게 */
  .sk-pw.at .sk-pb{position:absolute;overscroll-behavior:contain}
  .sk-pb.two{width:calc(940*var(--u))}
  .sk-pb.two .sk-pin{display:block!important;column-count:2;column-gap:calc(30*var(--u))}
  .sk-pb.two .sk-pin>*{break-inside:avoid;margin:0 0 calc(10*var(--u))}
  .sk-pb.two .sk-pin>.tile-h{column-span:all}
  .sk-pb.two .sk-pin>.sk-sub{break-after:avoid}
  .sk-pb{position:relative;display:flex;flex-direction:column;gap:calc(10*var(--u));width:calc(560*var(--u));max-width:94%;max-height:95%;overflow:auto;padding:calc(20*var(--u)) calc(26*var(--u));border-radius:calc(24*var(--u));color:#fff;background:linear-gradient(180deg,rgba(14,38,56,.94),rgba(10,28,42,.96));backdrop-filter:blur(calc(22*var(--u))) saturate(1.2);-webkit-backdrop-filter:blur(calc(22*var(--u))) saturate(1.2);border:1px solid rgba(255,255,255,.28);overscroll-behavior:contain}
  .sk-pb .tile-h{padding-right:calc(34*var(--u))}
  .sk-pb svg.ch{display:block;width:100%;height:auto;overflow:visible}
  .sk-pb svg.ch text{fill:rgba(255,255,255,.88);font-size:12px}
  .sk-pb .sk-px{position:absolute;top:calc(14*var(--u));right:calc(16*var(--u));width:calc(32*var(--u));height:calc(32*var(--u));border:0;border-radius:50%;background:rgba(255,255,255,.14);color:#fff;font-size:calc(19*var(--u));line-height:1;cursor:pointer}
  .sk-pb .sk-px:hover{background:rgba(255,255,255,.28)}.sk-pb .sk-px:focus-visible{outline:2px solid #fff}
  .sk-cmp{width:100%;border-collapse:collapse;font-size:calc(13*var(--u));color:#fff;font-variant-numeric:tabular-nums}
  .sk-cmp th,.sk-cmp td{padding:calc(6*var(--u)) calc(4*var(--u));text-align:right;border-bottom:1px solid rgba(255,255,255,.16);white-space:nowrap}
  .sk-cmp th:first-child{text-align:left}
  .sk-cmp thead th{font-size:calc(11.5*var(--u));font-weight:600;color:rgba(255,255,255,.8)}
  .sk-more{border:0;padding:0;background:none;color:#fff;font:inherit;font-weight:700;cursor:pointer;text-decoration:underline;text-underline-offset:calc(3*var(--u))}
  .sk-more:focus-visible{outline:2px solid #fff;outline-offset:2px}
  .sk-kb{position:absolute;inset:0;border:0;padding:0;background:none;border-radius:calc(12*var(--u));cursor:pointer;transition:background .15s}
  .sk-kb:hover{background:rgba(255,255,255,.1)}.sk-kb:focus-visible{outline:2px solid #fff;outline-offset:-2px}
  .sk-eq{display:flex;flex-wrap:wrap;align-items:center;gap:calc(8*var(--u)) calc(14*var(--u));padding:calc(12*var(--u)) 0;border-top:1px solid rgba(255,255,255,.22);border-bottom:1px solid rgba(255,255,255,.22)}
  .sk-eq div{display:flex;flex-direction:column;gap:calc(2*var(--u))}
  .sk-eq b{font-size:calc(21*var(--u));font-weight:600;letter-spacing:-.02em;line-height:1.15;font-variant-numeric:tabular-nums;white-space:nowrap}
  .sk-eq span{font-size:calc(11.5*var(--u));color:rgba(255,255,255,.8)}
  .sk-eq i{font-style:normal;font-size:calc(18*var(--u));color:rgba(255,255,255,.75)}
  .sk-eq .on b{color:var(--accent);font-size:calc(26*var(--u))}
  .sk-bs{display:grid;grid-template-columns:calc(74*var(--u)) minmax(0,1fr);gap:calc(5*var(--u)) calc(12*var(--u));margin:0;font-size:calc(12.5*var(--u));line-height:1.55}
  .sk-bs dt{color:var(--accent);font-weight:700}.sk-bs dd{margin:0;color:rgba(255,255,255,.9)}
  .sk-sbar{position:fixed;z-index:20;width:5px;border-radius:3px;background:rgba(255,255,255,.75);opacity:0;pointer-events:none;transition:opacity .35s}
  .sk-sbar.on{opacity:1;transition-duration:.1s}
  .sk-tip{position:fixed;z-index:60;pointer-events:none;opacity:0;max-width:calc(260*var(--u));padding:calc(6*var(--u)) calc(9*var(--u));border-radius:calc(8*var(--u));
    background:rgba(10,34,51,.88);color:#fff;font-size:calc(12*var(--u));line-height:1.4;white-space:pre-line;transition:opacity .12s}
  @media (max-width:860px){
    .sk-pw{position:fixed}.sk-pb{padding:calc(18*var(--u)) calc(16*var(--u));max-height:84%}
    .page-meta .sk-ctl{align-items:flex-start;height:auto;max-width:100%}
    .sk-tabs{max-width:100%;overflow-x:auto;scrollbar-width:none}
    .sk-tabs button{flex:0 0 auto}
    .sk-row{flex-wrap:wrap;height:auto}
    .sk-meta{white-space:normal}
    .tile svg.ch{min-height:calc(190*var(--u))}
    .sk-rail{overflow:visible}
    .sk-cols{grid-template-columns:repeat(2,1fr)}
    .tiles.long .tile.more svg.ch{min-height:0}
    .sk-ages{grid-template-columns:repeat(2,minmax(0,1fr))}
    .sk-scg{display:flex;flex-direction:column;gap:calc(16*var(--u))}
    .tile-h:has(.sk-vt){flex-wrap:wrap}.tile-h .sk-vt{flex:1 0 100%}.sk-vt button{flex:1 1 0;padding:calc(8*var(--u)) 0!important}
  }`;
  document.head.appendChild(css);

  /* ── AI 인사이트 드롭다운 (언제 왐서·어디 감나) — 2026-12-22 최글라라, 2026-12-23 뭐에 쓰젠과 같은 틀로 바꿈
     · 상단 검색창(search.js 의 드롭다운 모드)에 등록: JejuSearch.use(SK.aiDrop('when', 예시질문들))
     · 창을 열면 AI 없이 계산한 '데이터로 바로 본 핵심'이 먼저 나옴 (preview=true 응답의 data.view, 백엔드 season_view_service.py)
       주제 탭을 누르면 그 주제의 막대. AI는 'AI 해설 받기'를 누르거나 질문했을 때만 부름 (팀 토큰)
     · 모양은 누게 오맨·뭐에 쓰젠(charts.js)과 같게, 내 파일 안에서 따로 그림 (팀원 파일은 고치지 않음)
     · API /api/season/insight (season_trend.py) · 고른 달 그대로 (withPK) · 토큰은 백엔드 .env 에만, 브라우저는 질문 글자만 보냄 */
  const AI_TOPIC = {
    when: { change: '해마다 변화', offpeak: '한산한 때', weather: '날씨와 관계' },
    where: { region: '지역 관심', spot: '홍보 소재', flow: '동선·소비', wkind: '날씨별 유형' }
  };
  const AIS = {};   // '탭|계절|주제|질문' → { loading } | { r } | { err }
  const AIV = {};   // '탭|계절' → { loading } | { d } | { err } : AI 없이 계산한 값
  const aiNow = { mode: 'summary', q: null };   // 고른 주제 탭 · 지금 질문 { k: '탭|계절', q }
  const aiKey = (tab, ko, q) => [tab, ko, q ? '' : aiNow.mode, q].join('|');
  const aiQ = (tab, ko) => (aiNow.q && aiNow.q.k === tab + '|' + ko ? aiNow.q.q : '');
  const aiWhy = err => (err && typeof err.detail === 'string' ? err.detail : isOff(err) ? `${OFF_TX}. ${LATER}.` : `자료를 불러오지 못했습니다. ${LATER}.`);
  const aiView = v => (v && v.d && v.d.data && v.d.data.view && v.d.data.view.headlines.length ? v.d.data.view : null);

  function aiLoad(tab, ko) {   // 창을 그릴 때 한 번만 받음 (실패하면 다음에 열 때 다시)
    const k = tab + '|' + ko; if (AIV[k] && !AIV[k].err) return;
    if (AIV[k] && Date.now() - AIV[k].at < 3000) return;
    AIV[k] = { loading: true };
    JejuAPI.get('/api/season/insight', withPK('/api/season/insight', { tab, season: ko, preview: true }))
      .then(d => { AIV[k] = { d }; }, err => { AIV[k] = { err: aiWhy(err), at: Date.now() }; }).then(aiRefresh);
  }
  // 막대 묶음 하나. signed = 0 을 가운데 두고 왼쪽(−)·오른쪽(+)
  function aiBars(b) {
    const mx = Math.max(...b.rows.map(r => Math.abs(r.v))) || 1, pick = b.rows.some(r => r.on);
    const bar = r => { const w = Math.abs(r.v) / mx * (b.signed ? 50 : 100); return `<b class="${r.dim || (pick && !r.on) || (b.signed && r.v < 0) ? 'dim' : ''}" style="left:${b.signed ? (r.v < 0 ? 50 - w : 50) : 0}%;width:${w}%"></b>`; };
    return `<div class="bk"><div class="bt">${esc(b.title)}</div>` +
      b.rows.map(r => `<div class="br${b.signed ? ' sg' : ''}"><span title="${esc(r.name)}">${esc(r.name)}</span><i>${bar(r)}</i><em>${esc(r.text)}</em></div>`).join('') +
      (b.note ? `<p class="nt">${esc(b.note)}</p>` : '') + `<button type="button" class="eg" data-skai-ev="${esc(b.chart)}">그래프 보기 →</button></div>`;
  }
  function aiData(tab, ko, mode) {   // 위쪽 상자: AI 없이 계산한 것
    const v = AIV[tab + '|' + ko], view = aiView(v), names = AI_TOPIC[tab];
    if (!v || v.loading) return '<div class="msg"><span class="sk-spin"></span>데이터를 계산하는 중…</div>';
    if (v.err) return `<div class="msg">${esc(v.err)}</div>`;
    if (!view) return `<div class="msg"><b>자료 없음</b> · 고른 기간에 ${ko} 자료가 없습니다. 다른 계절을 고르거나 기간을 넓혀 보세요.</div>`;
    const ex = JejuAPI.isDemo && JejuAPI.isDemo() ? ' <small>저장된 예시값</small>' : '';
    if (mode === 'summary') return `<h4>데이터로 바로 본 핵심${ex}</h4><ul class="hl">${view.headlines.map(h => `<li><button type="button" data-skai-mode="${esc(h.kind)}">${esc(names[h.kind] || h.kind)}</button><span>${esc(h.text)}</span></li>`).join('')}</ul>`;
    const head = view.headlines.find(h => h.kind === mode), bs = view.topics[mode] || [];
    if (!head) return `<h4>${names[mode]}${ex}</h4><p>자료 없음 · 이 주제를 계산하기에 고른 기간이 짧습니다. 기간을 넓혀 보세요.</p>`;
    return `<h4>${names[mode]}${ex}</h4><p>${esc(head.text)}</p>${bs.length ? `<div class="bks">${bs.map(aiBars).join('')}</div>` : ''}`;
  }
  function aiHtml(tab, ko, examples) {
    aiLoad(tab, ko);
    if (!AI_TOPIC[tab][aiNow.mode]) aiNow.mode = 'summary';
    const q = aiQ(tab, ko), mode = aiNow.mode, cur = AIS[aiKey(tab, ko, q)], view = aiView(AIV[tab + '|' + ko]);
    const can = view && (mode === 'summary' || view.headlines.some(h => h.kind === mode));   // 자료가 없으면 AI를 부르지 않음
    const li = a => a && a.length ? `<ul>${a.map(x => `<li>${esc(x)}</li>`).join('')}</ul>` : '<p>--</p>';
    let body = '';
    if (cur && cur.loading) body = `<div class="msg"><span class="sk-spin"></span>AI가 ${ko} 데이터를 읽고 ${q ? '답' : '해설'}을 쓰는 중… (최대 1분)</div>`;
    else if (cur && cur.err) body = `<div class="msg"><b>AI 해설을 받지 못했습니다.</b> ${esc(cur.err)}${q || !can ? '' : ' 위 숫자는 AI 없이 계산한 것이라 그대로 볼 수 있습니다.'}</div>`;
    else if (cur && cur.r) {
      const d = cur.r, res = d.result || {}, basis = res.basis || [], evs = d.evidence || [], P = d.period, cmp = P && P.compare;
      const used = evs.filter(e => basis.includes(e.n)), rest = evs.filter(e => !basis.includes(e.n));
      const card = (e, on) => `<div class="evc${on ? ' on' : ''}"><div class="et"><span class="n">${e.n}</span>${esc(e.text)}</div><button type="button" class="eg" data-skai-ev="${esc(e.chart)}">${esc(e.label)} 보기 →</button></div>`;
      const head = P ? `<div class="evp">분석 기간 <b>${esc(P.label)}</b>${cmp ? ` · 비교 <b>${cmp.base} ${ko} → ${cmp.now} ${ko}</b>${cmp.label ? `<br><span class="cv">${esc(cmp.label)}</span>` : ''}` : ''}</div>` : '';
      const ev = head + (evs.length ? '<div class="evw">' +
        (used.length ? `<div class="evs">AI가 이 해설에 쓴 근거 ${used.length}개</div>${used.map(e => card(e, true)).join('')}` : '') +
        (rest.length ? (used.length ? `<details class="evr"><summary>나머지 근거 ${rest.length}개</summary>` : `<div class="evs">AI에게 보낸 근거 ${rest.length}개</div>`) + rest.map(e => card(e, false)).join('') + (used.length ? '</details>' : '') : '') + '</div>' : '<p>--</p>');
      body = `<div class="res"><div><h4>${q ? 'Q. ' + esc(q) : 'AI 해석 · ' + (AI_TOPIC[tab][mode] || '요약')}${d.is_mock ? ' · MOCK 응답' : ''}</h4><p>${esc(res.summary || '지금은 AI 해설을 받을 수 없습니다. ' + LATER + '.')}</p>` +
        (res.truncated ? '<p class="cut">AI 답이 중간에 끊겨 끝난 문장까지만 보여 줍니다. 다시 누르면 새로 받습니다.</p>' : '') +
        ((res.unverified || []).length ? `<p class="cut">확인 필요 · 근거 데이터에서 찾지 못한 숫자: ${esc(res.unverified.join(', '))}</p>` : '') + '</div>' +
        `<div><h4>근거 데이터</h4>${ev}</div><div><h4>지자체·관광공사 제안</h4>${li(res.actions)}</div></div>`;
    } else if (!q && can) body = `<div class="msg">'AI 해설 받기'를 누르면 AI가 이 숫자를 풀어 씁니다. 집계값만 보내고 원본 데이터는 보내지 않습니다.</div>`;
    const chip = (m, name) => `<button type="button" class="${!q && m === mode ? 'on' : ''}" aria-pressed="${!q && m === mode}" data-skai-mode="${m}">${name}</button>`;
    return `<div class="sk-aip" data-skai-tab="${tab}" data-skai-season="${ko}"><div class="top"><h3><i>✦</i>AI 인사이트 <small>${ko}</small></h3>` +
      `<button type="button" class="go" data-skai-go${(cur && cur.loading) || (!q && !can) ? ' disabled' : ''}>${cur && (cur.r || cur.err) ? '다시 받기' : 'AI 해설 받기'}</button></div>` +
      `<div class="chips modes">${chip('summary', '요약')}${Object.entries(AI_TOPIC[tab]).map(([m, n]) => chip(m, n)).join('')}</div>` +
      `<div class="chips"><span class="lab">질문 예시</span>${examples(ko).map(x => `<button type="button" data-skai-q="${esc(x)}">${esc(x)}</button>`).join('')}</div>` +
      (q ? '' : `<div class="dbox">${aiData(tab, ko, mode)}</div>`) + body + '</div>';
  }
  const aiRefresh = () => { if (window.JejuSearch && JejuSearch.refresh) JejuSearch.refresh(); };
  function aiAsk(tab, ko, q) {   // 질문이 있으면 그 질문, 없으면 지금 고른 주제 탭의 해설
    aiNow.q = q ? { k: tab + '|' + ko, q } : null;
    const k = aiKey(tab, ko, q), old = AIS[k];
    if (old && old.loading) { aiRefresh(); return; }   // 이미 묻는 중
    if (!q && AIV[tab + '|' + ko] && AIV[tab + '|' + ko].d && !aiView(AIV[tab + '|' + ko])) { aiRefresh(); return; }   // 자료 없는 계절
    AIS[k] = { loading: true }; aiRefresh();
    const prm = withPK('/api/season/insight', { tab, season: ko, question: q || null, topic: q || aiNow.mode === 'summary' ? null : aiNow.mode });
    if (old && old.r) prm.again = Date.now();   // '다시 받기': 브라우저가 기억한 답 대신 새로 받음
    JejuAPI.get('/api/season/insight', prm, { timeout: 90000 }).then(d => { AIS[k] = { r: d }; }, err => { AIS[k] = { err: aiWhy(err) }; }).then(aiRefresh);
  }
  /* ── '그래서' 자리의 AI 인사이트 (2026-12-23 최글라라)
     처음 설명(실제 숫자로 만든 글)은 늘 그대로 두고, AI 답은 그 아래에 더함. 칩을 눌렀을 때만 AI를 부름 (팀 토큰). API /api/season/insight/part
     상태마다 보여 주는 것 (수업 자료 Ch.26 'AI 서비스 UI 패턴'을 따름)
     · 시작: 무엇을 읽어 주는지 한 줄              · 기다림: 뼈대 두 줄 + 하는 일 + 그만두기
     · 3초가 지나면: AI 없이 숫자로 만든 '숫자 해석'(서버 data.plain)을 먼저 보여 주고, AI 답이 오면 그 자리에서 바꿈
     · 결과: AI 표시 + 요약 + 몇 달로 읽었는지 + 근거   · 다시 묻기: 더 쉽게 / 할 일 위주로 / 숫자가 이상해요 → 고르면 바로 바뀜
     · 자료 부족(6달 미만): AI를 부르지 않고 기간을 넓히게 안내   · 실패: 바로 '숫자 해석'으로 대신함 (서버가 꺼져 그것도 없으면 처음 설명만)
     · 답이 길면(최대 1,000자) 처음 설명과 함께 그 칸 안에서만 스크롤 (제목 줄과 아래 버튼은 고정)
     · AI가 답하는 동안(기다림·쓰는 중) 답 앞의 AI 아이콘이 깜빡임
     · 새로 나온 글은 타이핑하듯 한 글자씩 (눌렀을 때 무엇이 나왔는지 바로 보이게). 글을 누르면 한 번에 다 보임
     o = { cmp: 종합 비교 켜짐, kind: 고른 유형, hd: 버튼 → 제목 줄 html, after: 처음 설명 뒤에 붙일 html } */
  const SPARK = '<svg class="sk-spark" viewBox="0 0 24 24" aria-hidden="true"><path d="M10 3c.9 5.2 2.8 7.1 8 8-5.2.9-7.1 2.8-8 8-.9-5.2-2.8-7.1-8-8 5.2-.9 7.1-2.8 8-8z"/><path d="M19 2c.4 2.1 1.1 2.8 3.2 3.2C20.1 5.6 19.4 6.3 19 8.4c-.4-2.1-1.1-2.8-3.2-3.2C17.9 4.8 18.6 4.1 19 2z"/><path d="M19 15.6c.4 2.1 1.1 2.8 3.2 3.2-2.1.4-2.8 1.1-3.2 3.2-.4-2.1-1.1-2.8-3.2-3.2 2.1-.4 2.8-1.1 3.2-3.2z"/></svg>';   // AI 표시 기호 (반짝이)
  const AP = {}, APB = {}, SLOW_MS = 3000;   // 칸마다 상태 { loading, slow, pv, old } | { r, show, menu, doubt, prev, note } | { few } | { err, stopped, pv } · 칸 정보. pv = AI 없이 받은 근거와 숫자 해석
  const AP_WHAT = { mon: '입도객이 많고 적었던 달과 날씨', wx: '입도객과 날씨', plan: '붐비는 달·한산한 달과 날씨', spots: '많이 찾는 관광지와 날씨', age: '연령대별 관심과 날씨',
    card: '동네별 관심·소비와 날씨', kind: '찾는 관광지 유형과 날씨', wkind: '이 유형의 인기와 날씨' };
  const aiPart = (part, S, o, orig) => { const k = [part, S, o.cmp ? 1 : 0, o.kind || ''].join('|'); APB[k] = { part, S, o, orig: orig + (o.after || '') }; setTimeout(apFitAll); return `<div class="sk-ap" data-skap="${esc(k)}">${apIn(k)}</div>`; };
  const apBtn = (act, t) => `<button type="button" class="sk-more" data-skapdo="${act}">${t}</button>`;
  function apIn(k) {
    const { o, orig } = APB[k], a = AP[k] || {}, on = !!(a.r && a.show), [body, foot] = apOut(k, a, on);
    const btn = `<button type="button" class="sk-apb${on ? ' on' : ''}" data-skapdo="go" aria-label="AI 인사이트" aria-pressed="${on}"${a.loading ? ' disabled' : ''}>${a.loading ? '<span class="sk-spin"></span>읽는 중' : SPARK + '인사이트'}</button>`;
    return (o.hd ? o.hd(btn) : `<div class="sk-aph"><b class="t">그래서</b>${btn}</div>`) + `<div class="sk-aps"${body.includes('sk-apr') ? ' tabindex="0" role="region" aria-label="설명과 인사이트"' : ''}>${orig}${body ? `<div class="sk-apa" role="status">${body}</div>` : ''}</div><div class="sk-apx" role="status">${foot}</div>`;
  }
  // [처음 설명 아래에 붙는 글, 맨 아래 고정 줄]
  function apOut(k, a, on) {
    const { part, S, o } = APB[k], pop = t => `<button type="button" class="sk-more" data-skpop="ai:${esc(k)}">${t}</button>`;
    const who = part === 'wkind' ? '코로나 뒤' : o.cmp && /^(mon|wx|plan)$/.test(part) ? '기간 전체' : S, line = (t, b = '', c = '') => `<div class="sk-apf${c}"><span>${t}</span>${b ? `<span class="b">${b}</span>` : ''}</div>`;
    const read = (tag, t) => `<div class="sk-apr${tag === 'AI' && a.loading ? ' wait' : ''}">${tag === 'AI' ? `<span class="sk-api">${SPARK}</span>` : ''}<p><b class="sk-apt">${tag}</b>${esc(t)}</p></div>`, wait = `<span class="sk-api on">${SPARK}</span>`, plain = a.pv && a.pv.data && a.pv.data.plain;
    if (a.loading && a.slow && a.old) return [read('AI', a.old.r.result.summary), line('새로 쓰는 중이라 이전 답을 보여 드려요', apBtn('stop', '그만두기'))];
    if (a.loading && a.slow && plain) return [read('숫자 해석', plain), line(wait + 'AI 답이 늦어 계산으로 만든 해석을 먼저 보여 드려요', apBtn('stop', '그만 기다리기'))];
    if (a.loading) return [`<div class="sk-apw" aria-hidden="true">${wait}<div><i></i><i></i></div></div>`, line(a.slow ? '조금 더 걸리고 있어요. 위 설명을 먼저 보셔도 돼요' : `${who} 숫자를 읽고 있어요`, apBtn('stop', '그만두기'))];
    if (a.few != null) return ['', line(`${who} 달이 <b>${a.few}달</b>뿐이라 날씨와의 관계를 말하기 어려워요. 기간을 넓히면 읽어 드릴게요`, apBtn('period', '기간 넓히기'), ' msg')];
    if (a.err && plain) return [read('숫자 해석', plain), line(a.late ? 'AI 답이 도착했어요' : a.stopped ? 'AI 없이 계산으로 만든 해석이에요' : 'AI가 답하지 못해 계산으로 만든 해석이에요', pop('근거 숫자') + apBtn('go', a.late ? 'AI 답 보기' : 'AI에게 다시 묻기'))];
    if (a.err) return ['', line('지금은 인사이트를 받기 어려워요. 위 설명은 그대로 보실 수 있어요', apBtn('go', '다시 묻기'), ' msg')];
    if (a.doubt) return ['', line('이 답은 접어 뒀어요. 숫자를 직접 확인해 보세요', pop('근거 숫자') + apBtn('numbers', '근거 숫자만으로 다시') + apBtn('go', '다시 펼치기'))];
    if (!on) return ['', line(a.r ? '접어 둔 인사이트가 있어요. 칩을 누르면 다시 보여요' : `칩을 누르면 ${AP_WHAT[part]}의 관계를 AI가 읽어 드려요`)];
    const { result: res, data: d, is_mock } = a.r, un = res.unverified || [], n = d && d.months;
    return [read('AI', res.summary),
      a.menu ? line('어떻게 바꿔 드릴까요?', apBtn('easy', '더 쉽게') + apBtn('todo', '할 일 위주로') + apBtn('doubt', '숫자가 이상해요') + apBtn('menu', '닫기'))
        : line((is_mock ? 'MOCK 응답 · ' : '') + (a.note ? a.note + ' · ' : '') + (un.length ? `<b>근거에 없는 숫자: ${esc(un.join(', '))}</b>` : n ? `${who} ${n}달로 읽었어요${n < 12 ? '. 적어서 참고만 하세요' : ''}` : ''),
          pop('근거 · 할 일') + (a.prev ? apBtn('prev', '이전 답') : '') + apBtn('menu', '다시 묻기'))];
  }
  // 새로 나온 글을 한 글자씩 보여 줌. 안 나온 글자도 투명하게 자리를 잡아 두어 화면 높이가 흔들리지 않음
  const SEEN = {}, TY = {}, CPS = 35, TYPE_MAX = 8;   // 칸마다 이미 다 보여 준 글 · 지금 쓰는 중 { text, from, t } · 1초에 쓰는 글자 수 · 긴 글도 이 초 안에 끝냄
  function apType(k, b) {
    const was = TY[k], el = b.querySelector('.sk-apr p, .sk-apf.msg > span'); if (was) { clearInterval(was.t); delete TY[k]; }
    if (!el) return;
    const text = el.textContent, seen = SEEN[k] = SEEN[k] || new Set(), st = AP[k] || {};
    if (seen.has(text) || (st.loading && st.old) || matchMedia('(prefers-reduced-motion:reduce)').matches) { seen.add(text); return; }
    const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT), ns = [];
    while (w.nextNode()) if (!w.currentNode.parentElement.closest('.sk-apt')) ns.push(w.currentNode);
    const ps = ns.map(n => { const s = n.data, off = document.createElement('span'); off.className = 'sk-tyh'; n.after(off); return { n, s, off }; });
    const len = ps.reduce((a, p) => a + p.s.length, 0), cps = Math.max(CPS, len / TYPE_MAX), box = el.closest('.sk-aps'), live = el.closest('[role=status]'), ans = el.closest('.sk-apr');
    const cur = document.createElement('i'); cur.className = 'sk-cur'; cur.setAttribute('aria-hidden', 'true');
    const me = TY[k] = { text, from: was && was.text === text ? was.from : Date.now() };   // 쓰는 도중 다시 그려도(다시 묻기 메뉴 등) 이어서 씀
    let follow = !!box, done = false;
    if (ans) ans.classList.add('typing');   // 쓰는 동안 AI 아이콘이 깜빡임
    live.setAttribute('aria-busy', 'true');   // 화면 읽기 프로그램은 다 쓴 뒤 한 번만 읽음
    const end = () => { if (done) return; done = true; clearInterval(me.t); if (TY[k] === me) delete TY[k]; seen.add(text); ps.forEach(p => { p.n.data = p.s; p.off.remove(); }); cur.remove(); live.removeAttribute('aria-busy'); if (ans) ans.classList.remove('typing'); };
    const step = () => {
      let n = Math.floor((Date.now() - me.from) / 1000 * cps); if (n >= len || !el.isConnected) { end(); return; }
      for (const p of ps) { const c = Math.max(0, Math.min(n, p.s.length)); p.n.data = p.s.slice(0, c); p.off.textContent = p.s.slice(c); if (n >= 0 && n < p.s.length) p.n.after(cur); n -= p.s.length; }
      if (follow) { const d = cur.getBoundingClientRect().bottom - box.getBoundingClientRect().bottom; if (d > 0) box.scrollTop += d + 2; }   // 쓰는 줄을 따라 내려감
    };
    if (box) ['wheel', 'touchstart', 'keydown', 'pointerdown'].forEach(ev => box.addEventListener(ev, () => { follow = false; }, { passive: true }));   // 직접 스크롤하면 따라 내려가지 않음
    el.addEventListener('click', end);
    me.t = setInterval(step, 30); step();
  }
  // 스크롤 칸 크기: 처음 설명 + 답 몇 줄은 늘 보이고, 자리가 남으면 글 길이까지만 늘어남 (--oh 처음 설명 높이, --fit 글 전체 높이, 단위 u)
  function apFit(b) {
    const s = b.querySelector('.sk-aps'), r = b.querySelector('.sk-apr'); if (!s || !r) return;
    const u = r.querySelector('p').getBoundingClientRect().width && parseFloat(getComputedStyle(r.querySelector('p')).fontSize) / parseFloat(getComputedStyle(b).getPropertyValue('--afs') || 13.5); if (!u) return;
    s.style.setProperty('--fit', 0); s.style.setProperty('--oh', 0);
    const full = Math.ceil(s.scrollHeight / u) + 1, oh = Math.ceil((r.getBoundingClientRect().top - s.getBoundingClientRect().top + s.scrollTop) / u);
    s.style.setProperty('--fit', full); s.style.setProperty('--oh', oh);
  }
  const apFitAll = () => document.querySelectorAll('[data-skap]').forEach(apFit);
  // 다시 그리기. 누른 버튼이 사라지면 칩으로 초점을 옮기되, 그사이 다른 곳을 보고 있으면 건드리지 않음
  const apDraw = k => {
    const b = [...document.querySelectorAll('[data-skap]')].find(x => x.dataset.skap === k); if (!b) return;
    const act = document.activeElement, mine = b.contains(act) || (AP[k] && AP[k].back && act === document.body);
    const s0 = b.querySelector('.sk-aps'), t0 = b.querySelector('.sk-apr p'), top = s0 ? s0.scrollTop : 0, tx = t0 && t0.textContent;
    JejuDom.set(b, apIn(k)); apFit(b);
    const t1 = b.querySelector('.sk-apr p'); if (t1 && t1.textContent === tx) b.querySelector('.sk-aps').scrollTop = top;   // 같은 글이면(메뉴 열기 등) 읽던 자리 그대로
    apType(k, b); if (AP[k]) AP[k].back = mine;   // 기다리는 동안은 칩이 잠겨 초점이 풀리므로 기억해 둠
    if (mine) { const st = AP[k] || {}; b.querySelector(st.loading ? '[data-skapdo="stop"]' : st.menu ? '[data-skapdo="easy"]' : '.sk-apb').focus({ preventScroll: true }); }
  };
  function apAsk(k, tone) {
    const { part, S, o } = APB[k], U = '/api/season/insight/part', old = AP[k] && AP[k].r ? AP[k] : null;
    const prm = withPK(U, { part, season: S, compare: !!o.cmp, kind: o.kind || null, tone: tone || null }), me = { loading: true, old, back: AP[k] && AP[k].back };
    const put = v => { v.back = me.back; AP[k] = v; apDraw(k); }, live = () => AP[k] === me;
    const t = setTimeout(() => { if (live()) { me.slow = true; apDraw(k); } }, SLOW_MS);
    SEEN[k] = new Set(old ? [...(SEEN[k] || [])].filter(x => x.endsWith(old.r.result.summary)) : []);   // 새로 물으면 새 글은 다시 한 글자씩
    AP[k] = me; apDraw(k);
    // 숫자 해석은 AI를 부르지 않아 바로 옴 → 누를 때 함께 받아 두고 3초 뒤나 실패했을 때 씀
    const pvP = JejuAPI.get(U, Object.assign({}, prm, { tone: null, preview: true })).then(pv => { me.pv = pv; if (live() && me.slow) apDraw(k); }, () => {});
    const fail = () => pvP.then(() => { if (live()) put(old ? { ...old, show: true, menu: false, doubt: false, note: '새로 쓰지 못해 이전 답이에요' } : { err: true, pv: me.pv }); });
    JejuAPI.get(U, prm, { timeout: 90000 }).then(r => {
      clearTimeout(t);
      if (!r.result && r.data && r.data.months < r.data.min_months) { if (live()) put({ few: r.data.months }); return; }
      if (!r.result || !r.result.parsed) { fail(); return; }   // 모양이 깨진 답은 보여 주지 않음
      if (live()) put({ r, show: true, prev: old ? old.r : null });
      else if (AP[k] && AP[k].stopped) { AP[k].late = true; apDraw(k); }   // 숫자 해석을 읽는 중이면 바꾸지 않고 'AI 답 보기'만 띄움 (받은 답은 기억돼 있어 바로 나옴)
      else if (!AP[k] || (!AP[k].r && !AP[k].loading)) put({ r, show: false });   // 그만둔 뒤 온 답은 접어 두기만
    }, () => { clearTimeout(t); fail(); });
  }
  const apDo = {
    go: (k, a) => { if (a && a.r) { AP[k] = { ...a, show: a.doubt || !a.show, menu: false, doubt: false }; apDraw(k); } else if (!a || !a.loading) apAsk(k); },
    stop: (k, a) => { AP[k] = a.old ? { ...a.old, menu: false, back: a.back } : a.slow && a.pv ? { err: true, stopped: true, pv: a.pv, back: a.back } : { back: a.back }; apDraw(k); },
    menu: (k, a) => { a.menu = !a.menu; a.note = ''; apDraw(k); },
    easy: k => apAsk(k, 'easy'), todo: k => apAsk(k, 'todo'), numbers: k => apAsk(k, 'numbers'),
    doubt: (k, a) => { AP[k] = { ...a, show: false, menu: false, doubt: true }; apDraw(k); },
    prev: (k, a) => { AP[k] = { ...a, r: a.prev, prev: a.r, note: '' }; apDraw(k); },
    period: () => setTimeout(() => { const b = document.querySelector('#period button'); if (b && b.getAttribute('aria-expanded') !== 'true') b.click(); if (b) b.focus(); })   // 이 클릭이 끝난 뒤에 열어야 달력이 바로 닫히지 않음
  };
  // 근거 팝업: AI가 쓴 근거를 먼저, 나머지는 접어 둠
  function apPop(k) {
    const a = AP[k]; if (!a || !(a.r || a.pv)) return '';
    const li = xs => `<ul class="sk-apl">${xs.map(x => `<li>${esc(x)}</li>`).join('')}</ul>`, facts = (a.r || a.pv).facts || [], nums = facts.slice(1);
    if (!a.r) return H('숫자 해석 자세히') + (a.pv.data.plain ? `<p class="sk-apq">${esc(a.pv.data.plain)}</p>` : '') + `<div class="sk-sub">쓴 숫자</div>${li(nums)}`
      + basis([['분석 기간', esc(a.pv.period.label)], ['만든 방법', 'AI가 쓴 글이 아니라, 상관계수가 우연 수준을 넘은 날씨를 골라 정해진 문장으로 바꿨어요'], ['주의', '함께 움직인 정도일 뿐 원인이라는 뜻은 아니에요']]);
    const r = a.r.result, used = nums.filter((_, i) => (r.basis || []).includes(i + 1)), rest = nums.filter((_, i) => !(r.basis || []).includes(i + 1));
    return H(SPARK + '인사이트 자세히') + `<p class="sk-apq">${esc(r.summary)}</p>` + (r.truncated ? note('AI 답이 중간에 끊겨 끝난 문장까지만 보여 줘요') : '')
      + ((r.unverified || []).length ? note(`확인 필요 · 근거 숫자에서 찾지 못했어요: ${esc(r.unverified.join(', '))}`) : '')
      + (r.actions.length ? `<div class="sk-sub">기관이 할 일 (AI 제안)</div>${li(r.actions)}` : '')
      + (used.length ? `<div class="sk-sub">AI가 쓴 근거</div>${li(used)}` : '')
      + (rest.length ? `<details class="sk-apd"><summary>${used.length ? '나머지 근거' : 'AI에게 보낸 근거'} ${rest.length}개</summary>${li(rest)}</details>` : '')
      + basis([['분석 기간', esc(a.r.period.label)], ['주의', `함께 움직인 정도일 뿐 원인이라는 뜻은 아니에요${/^(mon|wx|plan)$/.test(APB[k].part) ? '' : '. 검색 수는 관심도이지 방문객 수가 아니에요'}`]]);
  }
  KPOPS.ai = apPop;
  document.addEventListener('click', e => {
    const b = e.target.closest && e.target.closest('[data-skapdo]'); if (!b) return;
    const k = b.closest('[data-skap]').dataset.skap; apDo[b.dataset.skapdo](k, AP[k]);
  });
  const soList = (...ys) => (xs => `<div class="sk-so">${xs.length > 1 ? `<ul>${xs.map(x => `<li>${x}</li>`).join('')}</ul>` : `<div>${xs[0] || ''}</div>`}</div>`)(ys.filter(Boolean));   // so() 에서 제목만 뺀 것
  const soAi = (part, S, o, ...ys) => aiPart(part, S, o, soList(...ys));

  const aiDrop = (tab, examples) => ({ dropdown: ko => aiHtml(tab, ko, examples), ask: (q, ko) => aiAsk(tab, ko, q) });
  document.addEventListener('click', e => {
    const go = e.target.closest('[data-skgo]'); if (go) { document.querySelector(`.seg [data-season=${go.dataset.skgo}]`).click(); return; }   // '봄 보기' → 상단 계절 버튼
    const m = e.target.closest('[data-skai-mode]');   // AI 창의 주제 탭 (핵심 줄의 버튼도 같은 일)
    if (m) { aiNow.mode = m.dataset.skaiMode; aiNow.q = null; const inp = window.JejuSearch && JejuSearch.input && JejuSearch.input(); if (inp) inp.value = ''; aiRefresh(); return; }
    const b = e.target.closest('[data-skai-q],[data-skai-go]');
    if (b) {
      const box = b.closest('.sk-aip'), inp = window.JejuSearch && JejuSearch.input ? JejuSearch.input() : null;
      const q = b.dataset.skaiQ != null ? b.dataset.skaiQ : (inp ? inp.value.trim() : '');
      if (b.dataset.skaiQ != null && inp) inp.value = q;
      aiAsk(box.dataset.skaiTab, box.dataset.skaiSeason, q);
      return;
    }
    const g = e.target.closest('[data-skai-ev]'); if (!g) return;   // 근거 카드 '그래프 보기' → 제목에 그 글자가 든 칸으로
    const k = g.dataset.skaiEv;
    let at = k === 'kpi' ? 'here' : findIn(k);
    if (!at && Object.values(st.cmp).some(Boolean)) { st.cmp = {}; tilesOf(); at = findIn(k); if (at === 'here') { SK.redraw().then(() => evShow(k)); return; } }   // '종합 비교' 화면에 없는 그래프 → 계절만 보기에서 찾음
    if (at && at !== 'here') goTab(at).then(() => evShow(k)); else evShow(k);
  });
  function evShow(k) {
    const tiles = [...document.querySelectorAll('.tile:not(.sk-scr)')], fl = k === 'kpi' ? [...document.querySelectorAll('.tile.kpi')] : tiles.filter(t => { const h = t.querySelector('h3'); return h && h.textContent.includes(k); }).slice(0, 1);
    if (!fl.length) return;
    if (window.JejuSearch && JejuSearch.close) JejuSearch.close();
    if (innerWidth <= 860) fl[0].scrollIntoView({ behavior: 'smooth', block: k === 'kpi' ? 'start' : 'center' });
    else goScr(scrs().indexOf(fl[0].closest('.sk-scr')));   // PC 는 그 화면으로만 넘김 (scrollIntoView 는 상단 메뉴까지 밀어 올림)
    fl.forEach(t => { t.classList.remove('sk-flash'); void t.offsetWidth; t.classList.add('sk-flash'); });
    setTimeout(() => fl.forEach(t => t.classList.remove('sk-flash')), 1800);
  }
  const aiCss = document.createElement('style');
  aiCss.textContent = `
  .sk-ap{border-top:1px solid rgba(255,255,255,.18);padding-top:calc(8*var(--u))}
  .sk-ap .sk-so{border-top:0;padding-top:0}
  .sk-aph{display:flex;align-items:center;justify-content:space-between;gap:calc(10*var(--u));margin-bottom:calc(3*var(--u))}
  .sk-aph .t{color:var(--accent);font-size:calc(12.5*var(--u))}
  .sk-apb{display:inline-flex;align-items:center;gap:calc(5*var(--u));height:calc(26*var(--u));padding:0 calc(12*var(--u)) 0 calc(9*var(--u));border:1px solid rgba(255,255,255,.45);border-radius:calc(13*var(--u));background:rgba(255,255,255,.14);color:#fff;font:inherit;font-size:calc(12*var(--u));font-weight:600;white-space:nowrap;cursor:pointer;transition:background .2s}
  .sk-apb:hover{background:rgba(255,255,255,.28)}.sk-apb:focus-visible{outline:2px solid #fff;outline-offset:2px}.sk-apb:disabled{cursor:wait;opacity:.8}
  .sk-apb.on{background:#fff;color:#16324a;border-color:#fff}.sk-apb.on .sk-spark{fill:#16324a}
  .sk-spark{width:calc(14*var(--u));height:calc(14*var(--u));flex:none;fill:var(--accent);stroke:none;vertical-align:calc(-2*var(--u))}
  h3 .sk-spark,h4 .sk-spark{margin-right:calc(5*var(--u))}
  .sk-ap{display:flex;flex-direction:column;flex:none;min-height:0;--ans:62;--afs:13.5}.sk-ap:has(.sk-apr){flex:1 1 auto}.sk-aps,.sk-apx{flex:none}
  .sk-aps:has(.sk-apr){flex:1 1 calc(min(var(--fit,999),var(--oh,40) + var(--ans))*var(--u));max-height:calc(var(--fit,999)*var(--u));min-height:calc(50*var(--u));overflow-y:auto;overscroll-behavior:contain;scrollbar-width:thin;scrollbar-color:rgba(255,255,255,.55) transparent;padding-right:calc(8*var(--u))}
  .sk-aps:focus-visible{outline:2px solid #fff;outline-offset:2px}
  .sk-apr,.sk-apw{display:flex;gap:calc(8*var(--u));align-items:flex-start}.sk-apw>div{flex:1}
  .sk-aps .sk-apr p{flex:1;margin:0;font-size:calc(var(--afs)*var(--u));line-height:1.55;color:#fff}
  .sk-api{flex:none;position:sticky;top:calc(2*var(--u));display:inline-flex;margin-top:calc(2*var(--u))}.sk-api .sk-spark{width:calc(17*var(--u));height:calc(17*var(--u))}
  .sk-apf .sk-api{position:static;margin:0 calc(5*var(--u)) 0 0;vertical-align:calc(-3*var(--u))}.sk-apf .sk-api .sk-spark{width:calc(14*var(--u));height:calc(14*var(--u))}
  .sk-api.on .sk-spark,.sk-apr.wait .sk-spark,.sk-apr.typing .sk-spark{animation:skapi .55s ease-in-out infinite alternate}
  @keyframes skapi{from{opacity:.2;transform:scale(.78)}to{opacity:1;transform:scale(1.1)}}
  @media (max-width:860px){.sk-aps:has(.sk-apr){flex:none;max-height:calc(min(var(--fit,999),340)*var(--u))}}
  .sk-apa{margin-top:calc(8*var(--u))}
  .sk-apf{display:flex;flex-wrap:wrap;align-items:baseline;gap:calc(2*var(--u)) calc(14*var(--u));margin-top:calc(4*var(--u));font-size:calc(11.5*var(--u));line-height:1.5;color:rgba(255,255,255,.8)}
  .sk-apf b{color:var(--accent)}.sk-apf .b{display:inline-flex;flex-wrap:wrap;gap:0 calc(14*var(--u))}
  .sk-apf.msg{font-size:calc(13*var(--u));color:#fff}
  .sk-tyh{opacity:0}.sk-cur{display:inline-block;width:calc(2*var(--u));height:1.1em;margin-right:calc(-2*var(--u));vertical-align:-.18em;background:var(--accent)}
  .sk-apt{margin-right:calc(7*var(--u));color:var(--accent)}.sk-apt .sk-spark{margin-right:calc(3*var(--u))}
  .sk-apw i{display:block;height:calc(11*var(--u));margin:calc(3*var(--u)) 0 calc(5*var(--u));border-radius:calc(6*var(--u));background:rgba(255,255,255,.22);animation:skapw 1.2s ease-in-out infinite alternate}.sk-apw i+i{width:62%}
  @keyframes skapw{to{background:rgba(255,255,255,.4)}}
  @media (prefers-reduced-motion:reduce){.sk-apw i,.sk-api .sk-spark{animation:none!important}}
  .sk-sub{margin-top:calc(8*var(--u));font-size:calc(13*var(--u));font-weight:700;color:var(--accent)}
  .sk-apq{margin:0;font-size:calc(14.5*var(--u));line-height:1.6}
  .sk-apl{margin:0;padding-left:calc(17*var(--u));font-size:calc(12.5*var(--u));line-height:1.6;color:rgba(255,255,255,.92)}.sk-apl li{margin:calc(3*var(--u)) 0}
  .sk-apd summary{cursor:pointer;font-size:calc(12.5*var(--u));font-weight:600}
  .ask-box.ask-wide:has(.sk-aip){max-height:calc(600*var(--u))}
  .sk-aip .top{display:flex;align-items:center;gap:calc(10*var(--u));flex-wrap:wrap}
  .sk-aip .top h3{margin:0;font-size:calc(15*var(--u));font-weight:600;display:inline-flex;align-items:center;gap:calc(7*var(--u))}
  .sk-aip .top h3 i{font-style:normal;color:var(--accent)}
  .sk-aip .top h3 small{font-weight:400;font-size:calc(12*var(--u));color:rgba(255,255,255,.7)}
  .sk-aip .go{margin-left:auto;margin-right:calc(30*var(--u));cursor:pointer;border:0;height:calc(34*var(--u));padding:0 calc(16*var(--u));border-radius:calc(17*var(--u));background:rgba(255,255,255,.92);color:#0a2233;font-weight:600;font-size:calc(13*var(--u));white-space:nowrap}
  .sk-aip .go:disabled{opacity:.6;cursor:wait}
  .sk-aip .chips{display:flex;flex-wrap:wrap;gap:calc(6*var(--u));margin:calc(8*var(--u)) 0}
  .sk-aip .chips button{height:calc(28*var(--u));padding:0 calc(12*var(--u));border:0;border-radius:calc(14*var(--u));font:inherit;font-size:calc(12.5*var(--u));font-weight:500;color:#fff;cursor:pointer;background:rgba(255,255,255,.12);transition:background .25s}
  .sk-aip .chips button:hover{background:rgba(255,255,255,.22)}
  .sk-aip .chips button.on{background:rgba(255,255,255,.92);color:#0a2233;font-weight:600}
  .sk-aip .chips .lab{align-self:center;font-size:calc(11.5*var(--u));color:rgba(255,255,255,.65)}
  .sk-aip .dbox{margin-bottom:calc(12*var(--u));padding:calc(12*var(--u)) calc(14*var(--u));border-radius:calc(12*var(--u));background:rgba(255,255,255,.07)}
  .sk-aip .dbox h4{margin:0 0 calc(8*var(--u));font-size:calc(12.5*var(--u));font-weight:600;color:var(--accent)}
  .sk-aip .dbox h4 small{font-weight:400;font-size:calc(11*var(--u));color:rgba(255,255,255,.65)}
  .sk-aip .dbox p{margin:0;font-size:calc(13*var(--u));line-height:1.55}
  .sk-aip .hl{list-style:none;margin:0;padding:0;display:grid;gap:calc(8*var(--u))}
  .sk-aip .hl li{display:grid;grid-template-columns:calc(96*var(--u)) 1fr;gap:calc(10*var(--u));align-items:start;font-size:calc(13*var(--u));line-height:1.55}
  .sk-aip .hl button{padding:calc(3*var(--u)) 0;border:1px solid rgba(255,255,255,.3);border-radius:calc(10*var(--u));background:none;color:#fff;font:inherit;font-size:calc(11*var(--u));cursor:pointer}
  .sk-aip .hl button:hover{background:rgba(255,255,255,.14)}
  .sk-aip .bks{display:grid;grid-template-columns:repeat(auto-fit,minmax(calc(300*var(--u)),1fr));gap:calc(14*var(--u)) calc(32*var(--u));margin-top:calc(12*var(--u))}
  .sk-aip .bt{margin-bottom:calc(5*var(--u));font-size:calc(12.5*var(--u));font-weight:600}
  .sk-aip .br{display:grid;grid-template-columns:calc(112*var(--u)) 1fr calc(84*var(--u));align-items:center;gap:calc(8*var(--u));padding:calc(2.5*var(--u)) 0;font-size:calc(12*var(--u))}
  .sk-aip .br span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:rgba(255,255,255,.85)}
  .sk-aip .br i{position:relative;height:calc(8*var(--u));border-radius:calc(4*var(--u));background:rgba(255,255,255,.12)}
  .sk-aip .br b{position:absolute;top:0;bottom:0;border-radius:calc(4*var(--u));background:var(--accent)}
  .sk-aip .br b.dim{background:rgba(255,255,255,.5)}
  .sk-aip .br.sg i::after{content:'';position:absolute;left:50%;top:calc(-2*var(--u));bottom:calc(-2*var(--u));width:1px;background:rgba(255,255,255,.5)}
  .sk-aip .br em{font-style:normal;text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
  .sk-aip .dbox p.nt{margin-top:calc(5*var(--u));font-size:calc(11*var(--u));color:rgba(255,255,255,.65)}
  .sk-aip .msg{font-size:calc(12.5*var(--u));color:rgba(255,255,255,.8)}
  .sk-aip .res{display:grid;grid-template-columns:1.2fr 1.4fr 1fr;gap:calc(22*var(--u))}
  .sk-aip .res h4{margin:0 0 calc(4*var(--u));font-size:calc(12*var(--u));font-weight:600;color:var(--accent)}
  .sk-aip .res p{margin:0;font-size:calc(13.5*var(--u));line-height:1.6}
  .sk-aip .res p.cut{margin-top:calc(6*var(--u));font-size:calc(11.5*var(--u));color:rgba(255,255,255,.6)}
  .sk-aip .res ul{margin:0;padding-left:calc(18*var(--u));font-size:calc(13*var(--u));line-height:1.55}
  .sk-aip .evp{font-size:calc(11.5*var(--u));color:rgba(255,255,255,.78);margin-bottom:calc(6*var(--u));line-height:1.5}
  .sk-aip .evp b{color:#fff;font-weight:600}
  .sk-aip .evp .cv{color:var(--accent)}
  .sk-aip .evw{max-height:calc(300*var(--u));overflow:auto;padding-right:calc(6*var(--u))}
  .sk-aip .evs{font-size:calc(11*var(--u));color:rgba(255,255,255,.6);margin:calc(2*var(--u)) 0 calc(4*var(--u))}
  .sk-aip .evc{padding:calc(8*var(--u)) calc(10*var(--u));border-radius:calc(10*var(--u));border:1px solid rgba(255,255,255,.14);margin-bottom:calc(6*var(--u))}
  .sk-aip .evc.on{border-color:color-mix(in srgb,var(--accent) 70%,transparent);background:rgba(255,255,255,.06)}
  .sk-aip .evc .et{font-size:calc(11.5*var(--u));line-height:1.5;color:rgba(255,255,255,.88)}
  .sk-aip .evc .n{display:inline-grid;place-items:center;min-width:calc(17*var(--u));height:calc(17*var(--u));margin-right:calc(5*var(--u));border-radius:50%;font-size:calc(10*var(--u));font-weight:700;background:rgba(255,255,255,.2)}
  .sk-aip .evc.on .n{background:var(--accent);color:#0a2233}
  .sk-aip .eg{margin-top:calc(6*var(--u));padding:0;background:none;border:0;color:var(--accent);font:inherit;font-size:calc(11*var(--u));cursor:pointer}
  .sk-aip .eg:hover{text-decoration:underline}
  .sk-aip .evr summary{font-size:calc(11*var(--u));color:rgba(255,255,255,.65);cursor:pointer;margin:calc(4*var(--u)) 0}
  .sk-aip pre{white-space:pre-wrap;margin:calc(6*var(--u)) 0 0;font:inherit;font-size:calc(11.5*var(--u));color:rgba(255,255,255,.75)}
  .sk-spin{display:inline-block;width:calc(12*var(--u));height:calc(12*var(--u));border:2px solid rgba(255,255,255,.3);border-top-color:#fff;border-radius:50%;animation:skspin .8s linear infinite;vertical-align:-2px;margin-right:calc(6*var(--u))}
  @keyframes skspin{to{transform:rotate(360deg)}}
  .tile.sk-flash{animation:skflash 1.8s ease}
  @keyframes skflash{0%,60%{box-shadow:0 0 0 2px var(--accent) inset;border-radius:calc(12*var(--u))}100%{box-shadow:0 0 0 0 transparent inset}}
  @media (max-width:860px){.sk-aip .res{grid-template-columns:1fr;gap:calc(14*var(--u))}.sk-aip .go{margin-right:calc(30*var(--u))}}`;
  document.head.appendChild(aiCss);

  return {
    SS, YEARS, seasonYears, viewSeg, cmpOn, ptxt, span, spanYear, HEX, VC, KC, UP, DOWN,
    fmt, pct, sgn, pp, esc, seasonOf, use, st, vtl, qget, Q, qkey, withPK,
    tabCell, info, fitW, lines, stack, groups, gbars, dbars, mlines, svg, tx, gl, hrank, rchip, donut, ring, bump, kp, cell, covidOn, big, band, itable,
    aiPart, soAi, pops, popShut, kpop, ptable, eq, basis,
    H, T, K, so, auto, ai, note, none, fail, safe, rail, layout, page, aiDrop,
    corr, wxCorr, rWord, rTxt, wxRead, wxCombo, wxScatter, wxSeg, WXK, WXC,
    redraw: () => Promise.resolve()
  };
})();
