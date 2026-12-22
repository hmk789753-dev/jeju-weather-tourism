/* ─────────────────────────────────────────────────────────────
   언제 왐서 (when.html) — 담당: 최글라라
   · 2026-12-17 최글라라: 홍미경 님 와이어프레임 톤(유리 패널·흰 글자·한 화면 고정)은 그대로 두고,
     내용을 최글라라 v3 기관용 '언제 오나'(dashboard/season/v3.html)의 구성·문장으로 바꿈.
     (12-17 밤) '보기' 탭 → 누게 오맨처럼 한 페이지 스크롤: 1줄 숫자 카드 4개, 2줄부터 한 줄에 칸 1~2개
       흐름 → 1년 중 몫·내국인/외국인 → 요일·달 → 날씨가 나쁜 날(Q11) → 4계절 비교(Q1·Q2) → 1년 달력·겨울 비중 → AI 인사이트 자리
     방문객 버튼은 두지 않고 항상 전체 (내국인·외국인은 칸 안에 따로 표시)
     AI 인사이트 = 자리만 (팀 토큰 규칙 정한 뒤 /api/season/insight 연결)
   · 2026-12-17 최글라라 (1차 회의 수정사항 반영):
     - 분석 기간 = 상단 기간 달력(홍미경 period.js). 비교는 '코로나 전 대비' 대신 '기간 첫해 → 마지막 해'
     - 코로나 내용 축소: 회복률·코로나 3구간 비교·'코로나 구간 표시' 버튼을 빼고,
       추이 그래프의 2020~23에 '코로나' 띠만 남김 (2026-12-21 팀 결정으로 2023 포함)
     오른쪽 칸 맨 아래 = AI 인사이트 자리 (표시만, 팀 토큰 규칙 정한 뒤 /api/season/insight 연결)
   · 데이터: 팀 백엔드 /api/season/*  (backend/app/routers/season_trend.py, 명세 docs/04_API_명세.md)
       /when · /offpeak(Q1) · /weather-impact(Q11)  (Q2 는 /when 월별 자료로 계산)
   · 계산·차트·스타일은 season_kit.js (이 파일이 불러옴). 서버가 꺼지면 season_sd*.js 값으로 그림
   ───────────────────────────────────────────────────────────── */
(function () {
  // 필요한 내 파일 3개를 차례로 불러온 뒤 시작 (HTML 은 고치지 않음)
  const dir = document.currentScript.src.replace(/[^/]*$/, '');
  const files = ['season_sd.js', 'season_sd3.js', 'season_kit.js'];
  (function next(i) {
    if (i === files.length) return start();
    const s = document.createElement('script');
    s.src = dir + files[i] + '?v=20261222a'; s.onload = s.onerror = () => next(i + 1);
    document.head.appendChild(s);
  })(0);

  function start() {
    const { SS, YEARS, HEX, VC, fmt, pct, sgn, esc, Q, lines, groups, gbars, hrank, svg, tx, gl, H, so, auto, note, none, ptxt, span, spanYear, donut, ring, kp, cell } = SK;

    const need = S => [
      ...['전체', '내국인', '외국인'].map(v => ['/api/season/offpeak', { visitor_type: v }]),
      ['/api/season/weather-impact', { season: S, visitor_type: '내국인' }], ['/api/season/weather-impact', { season: S, visitor_type: '외국인' }]
    ];

    /* ── 칸 너비 (기준 화면, 섹션 안 12칸) ── */
    const W12 = 1220, W7 = 690, W6 = 585, W5 = 480;   // 칸 너비 (기준 화면 · 12칸 중 7 / 6 / 5)
    const MS = { 봄: [3, 4, 5], 여름: [6, 7, 8], 가을: [9, 10, 11], 겨울: [12, 1, 2] };
    const sp = v => `${v >= 0 ? '+' : ''}${v.toFixed(1)}%p`;
    const stat = (l, n, u = '') => `<div class="sk-stat"><div class="l">${l}</div><div class="n">${n}${u ? `<small>${u}</small>` : ''}</div></div>`;

    // 계절별 기간 첫해 → 마지막 해 월평균 (전체·내국인·외국인)
    function change(M, s) {
      const [f, l] = span(M, s), a = M.G(f, s), b = M.G(l, s);
      const dom = o => (o.v - o.f) / o.d, fg = o => o.f / o.d;
      // one = 기간 안에 이 계절이 한 해뿐 → 증감 비교 없음 (기간 밖 해를 끌어오지 않음)
      return { s, f, l, one: f === l, a: a.pd, b: b.pd, p: pct(b.pd, a.pd), dom: pct(dom(b), dom(a)), fgn: pct(fg(b), fg(a)) };
    }
    // 고른 기간 안에 자료가 있는 계절만 (예: 9월만 고르면 가을뿐)
    const SA = M => SS.filter(s => YEARS.some(y => M.has(y, s)));
    const allChange = M => SA(M).map(s => change(M, s));
    const yl = (M, y, s) => { const pt = M.part(y, s); return `${y} ${s}${pt ? ` (${pt})` : ''}`; };

    // 계절별 월평균 추이 (S 진하게)
    // y축은 고른 기간의 값 범위에 맞춤 (월평균이라 5만·10만 명 단위) → 3년만 골라도 차이가 보이게
    function sline(M, S, w, h) {
      const vs = SA(M).flatMap(s => M.VY.filter(y => M.has(y, s)).map(y => M.G(y, s).pd));
      const lo = Math.floor(Math.min(...vs) * 0.95 / 50000) * 50000, hi = Math.ceil(Math.max(...vs) * 1.04 / 50000) * 50000, step = (hi - lo) / 50000 > 5 ? 100000 : 50000;
      return lines(SA(M).map(s => ({ key: s, c: HEX[s], pts: M.VY.map(y => { const o = M.has(y, s) && M.G(y, s); return o && { v: o.pd, part: !o.full, tip: `${y} ${s}${o.full ? '' : ' (진행 중·일부)'}\n월평균 ${fmt(o.pd)}명\n외국인 ${o.fp.toFixed(1)}%` }; }) })),
        { w, h, yMin: lo, yMax: hi, step, yf: v => Math.round(v / 10000) + '만', labelsFor: S, years: M.VY });
    }

    // 1년 달력 — 월별 월평균 (기간 첫해 vs 마지막 해, 계절연도 기준)
    function month12(M, w, h) {
      // 4계절이 다 든 해가 없으면(예: 2025.12~2026.11) 기간 안 달만 한 줄로
      const yr = spanYear(M), f = yr ? yr[0] : null, l = yr ? yr[1] : '기간';
      const per = sy => Array.from({ length: 12 }, (_, i) => { const r = sy === '기간' ? M.MON.find(x => x.m === i + 1 && M.inYm(x.ym)) : M.MON.find(x => x.m === i + 1 && x.sy === sy); return r ? r.pd : null; });
      const a = f != null && f !== l ? per(f) : Array(12).fill(null), b = per(l), pad = { l: 36, r: 6, t: 8, b: 16 }, iw = w - pad.l - pad.r, ih = h - pad.t - pad.b, bw = iw / 12;
      const vv = a.concat(b).filter(v => v != null), yMin = Math.floor(Math.min(...vv) * 0.9 / 100000) * 100000, yMax = Math.ceil(Math.max(...vv) / 100000) * 100000, Y = v => pad.t + ih - ih * (v - yMin) / (yMax - yMin), X = i => pad.l + bw / 2 + i * bw;
      let g = '';
      for (let i = 0; i < 12; i++) g += `<rect x="${pad.l + i * bw}" y="${pad.t}" width="${bw}" height="${ih}" fill="${HEX[SK.seasonOf(i + 1)]}" opacity="0.1"/>`;
      [yMin, (yMin + yMax) / 2, yMax].forEach(v => { g += gl(pad.l, w - pad.r, Y(v)) + tx(pad.l - 4, Y(v) + 4, Math.round(v / 10000) + '만', 'end'); });
      [[a, 'rgba(255,255,255,.5)', 1.6, `${f}`], [b, '#fff', 2.6, `${l}`]].forEach(([v, c, sw, lab]) => {
        g += `<path d="${v.map((y, i) => y == null ? '' : (i && v[i - 1] != null ? 'L' : 'M') + X(i) + ',' + Y(y)).join('')}" fill="none" stroke="${c}" stroke-width="${sw}"/>`;
        v.forEach((y, i) => { if (y != null) g += `<circle cx="${X(i)}" cy="${Y(y)}" r="3" fill="${c}" data-tip="${i + 1}월 · 계절연도 ${lab}\n월 입도객 ${fmt(y)}명"/>`; });
      });
      for (let i = 0; i < 12; i++) g += tx(X(i), h - 3, (i + 1) + '월');
      return { svg: svg(w, h, g), f: f !== l ? f : null, l: l === '기간' ? (M.P.start === M.P.end ? M.P.start.replace('-', '.') : `${M.P.start.replace('-', '.')}~${M.P.end.replace('-', '.')}`) : l };
    }
    // 비수기 깊이(달력 연도) — 6월이 기간 안에 드는 해만 (기간과 대부분 겹치는 해)
    const offYears = (off, M) => off.years.filter(y => M.inYm(`${y.year}-06`));
    function offFL(off, M) {
      const ys = offYears(off, M), full = ys.filter(y => !y.is_partial);
      if (!ys.length) return null;
      return { ys, f: full[0] || ys[0], l: ys[ys.length - 1] };
    }
    const offLab = y => `${y.year}${y.is_partial ? '(1~10월)' : ''}`;
    function q1Chart(off, M, w, h) {
      const { ys, f } = offFL(off, M), cap = Math.max(3, Math.ceil(Math.max(...ys.map(y => Math.min(y.peak_low_ratio, 7))))), pad = { l: 30, r: 6, t: 14, b: 16 }, iw = w - pad.l - pad.r, ih = h - pad.t - pad.b, cw = iw / ys.length;
      const Y = v => pad.t + ih - ih * Math.min(v, cap) / cap;
      let g = '';
      for (let v = 0; v <= cap; v += 1) g += gl(pad.l, w - pad.r, Y(v)) + tx(pad.l - 4, Y(v) + 4, v + '배', 'end');
      if (f) g += `<line x1="${pad.l}" x2="${w - pad.r}" y1="${Y(f.peak_low_ratio)}" y2="${Y(f.peak_low_ratio)}" stroke="var(--accent)" stroke-dasharray="4 4"/>` + tx(w - pad.r, 9, `- - ${f.year} 기준 ${f.peak_low_ratio.toFixed(2)}배`, 'end', 'fill:var(--accent);font-size:10px');
      ys.forEach((y, i) => {
        const cv = y.year >= 2020 && y.year <= 2023, op = cv ? 0.35 : y.is_partial ? 0.5 : 0.9, bw = Math.min(46, cw * 0.6), x = pad.l + i * cw + (cw - bw) / 2;
        g += `<rect x="${x}" y="${Y(y.peak_low_ratio)}" width="${bw}" height="${Y(0) - Y(y.peak_low_ratio)}" rx="3" fill="#fff" opacity="${op}" data-tip="${esc(`${y.year}${y.is_partial ? ' (1~10월)' : ''}${cv ? ' · 코로나 기간' : ''}\n최대 ${y.peak_month}월 ÷ 최소 ${y.low_month}월 = ${y.peak_low_ratio}배`)}"/>`;
        g += tx(x + bw / 2, Y(y.peak_low_ratio) - 3, y.peak_low_ratio > cap ? y.peak_low_ratio.toFixed(0) + '↑' : y.peak_low_ratio.toFixed(2), 'middle', 'fill:#fff;font-weight:700;font-size:10px');
        g += tx(x + bw / 2, h - 3, y.year + (cv ? '·코로나' : ''));
      });
      return svg(w, h, g);
    }
    function fgnShare(M) {
      const [f, l] = spanYear(M), o = { f, l };   // spanYear 가 있을 때만 부름
      [f, l].forEach(y => { const v = s => M.G(y, s).f, t = SS.reduce((a, s) => a + v(s), 0); SS.forEach(s => { (o[s] = o[s] || {})[y] = 100 * v(s) / t; }); });
      return o;
    }
    // Q11 날씨가 나쁜 달 입도객 (내국인·외국인) — 2026-12-21 월 단위 (일별 자료 안 씀)
    const L11 = { rainy: ['비 잦은 달', '비 온 날 +3일↑'], heavy_rain: ['큰비 달', '강수 1.5배↑'], strong_wind: ['강풍 달', '순간 25m/s↑'], heat: ['폭염 달', '폭염 3일↑'] };
    function q11(S, w, h) {
      const d = Q('/api/season/weather-impact', { season: S, visitor_type: '내국인' }), f = Q('/api/season/weather-impact', { season: S, visitor_type: '외국인' });
      if (!d || !f) return { html: none('Q11'), so: '' };
      const cats = d.conditions.map(c => ({ label: L11[c.condition][0], sub: `${L11[c.condition][1]} · ${c.months}달`, c }));
      const by = (x, k) => x.conditions.find(c => c.condition === k), hv = by(d, 'heavy_rain'), wd = by(d, 'strong_wind'), ht = by(d, 'heat');
      if (!d.total_months) return { html: H(`${S} 날씨가 나쁜 달 입도객`) + note('기간 안에 같은 달이 두 해 이상 있어야 비교할 수 있어요 (코로나 2020~2023 제외) — 기간을 넓히세요'), so: '' };
      const few = d.conditions.filter(c => c.months < 3).map(c => L11[c.condition][0]);
      const html = H(`${S} 날씨가 나쁜 달 입도객`, `<i class="sk-sw" style="background:${VC.내국인}"></i>내국인 <i class="sk-sw" style="background:${VC.외국인}"></i>외국인`,
        `그달 월평균 ÷ 같은 달(다른 해) 평균 − 1 · 월별 자료 · 제주 관측소 4곳 · ${d.total_months}달 (코로나 제외)${few.length ? ` · ${few.join('·')}은 3달 미만이라 참고만` : ''}`)
        + gbars(cats, [['내국인', d], ['외국인', f]].map(([n, x]) => ({ c: VC[n], vals: x.conditions.map(c => c.vs_expected_pct), tip: (c, v) => `${n} · ${c.c.label}\n같은 달 평균보다 ${v > 0 ? '+' : ''}${v}% (${c.c.months}달)` })), { w, h });
      const sotx = so(`큰비 달 내국인 <b>${hv.vs_expected_pct ?? '-'}%</b>, 강풍 달 <b>${wd.vs_expected_pct ?? '-'}%</b> — 월 단위라 하루하루 차이보다 작게 나와요`,
        ht.vs_expected_pct == null ? '폭염 달은 이 계절에 없어요' : `폭염 달 ${ht.vs_expected_pct > 0 ? '+' : ''}${ht.vs_expected_pct}%${ht.vs_expected_pct > 0 ? ' (성수기와 겹친 결과일 수 있어요)' : ''}`);
      return { html, so: sotx };
    }
    function bestMonth(M, S, ms) {
      const mrow = (sy, m) => M.MON.find(r => r.sy === sy && r.m === m && M.inYm(r.ym));   // 기간 안 달만
      const yrs = YEARS.filter(y => y >= M.R0 - 1 && y <= M.R1);
      return ms.map(m => { const xs = yrs.filter(y => mrow(y, m)); return { m, v: xs.length ? xs.reduce((a, y) => a + mrow(y, m).pd, 0) / xs.length : 0 }; });
    }

    /* ── 한 페이지 (스크롤) — 2026-12-21 데이터 구성 개선 ──
       ① 흐름(늘었나?) ② 누가 오나 ③ 이 계절 안에서 언제 붐비나 ④ 날씨 ⑤ 4계절 비교 ⑥ 그래서 무엇을 할까
       · 숫자 카드와 같은 숫자를 아래 칸에서 반복하지 않음 · 제목에서 Q번호 뺌 · 링·도넛 → 막대 */
    // 1년을 100% 로 본 계절 몫 (전체·외국인 × 첫해·마지막 해)
    function share100(M, S, off, w) {
      const yr = spanYear(M);
      let rws;
      if (!yr) rws = M.shareW(S) == null ? [] : [['전체 (기간)', SS.map(s => M.shareW(s))], ['외국인 (기간)', SS.map(s => M.fgnW(s))]];
      else {
        const [f, l] = yr, fs = fgnShare(M);
        rws = f === l ? [[`전체 ${l}`, SS.map(s => M.share(l, s))], [`외국인 ${l}`, SS.map(s => fs[s][l])]]
          : [[`전체 ${f}`, SS.map(s => M.share(f, s))], [`전체 ${l}`, SS.map(s => M.share(l, s))], [`외국인 ${f}`, SS.map(s => fs[s][f])], [`외국인 ${l}`, SS.map(s => fs[s][l])]];
      }
      if (!rws.length) return note('기간 안에 4계절 자료가 다 있지 않아 1년 중 몫을 계산하지 않아요');
      const lw = 78, rh = 28, gap = 9, iw = w - lw - 2;
      let g = '';
      rws.forEach(([lab, vals], r) => {
        const y = r * (rh + gap) + (r >= 2 ? 10 : 0); let x = lw;
        g += tx(0, y + rh / 2 + 4, lab, 'start', 'fill:#fff;font-size:12px');
        vals.forEach((v, i) => {
          const s = SS[i], on = s === S, ww = iw * v / 100;
          g += `<rect x="${x}" y="${y}" width="${Math.max(0, ww - 2)}" height="${rh}" rx="4" fill="${HEX[s]}" opacity="${on ? 1 : 0.4}" data-tip="${esc(`${lab} · ${s} ${v.toFixed(1)}%`)}"/>`;
          if (ww > 36) g += tx(x + ww / 2, y + rh / 2 + 4, `${on ? s + ' ' : ''}${v.toFixed(0)}%`, 'middle', `fill:#0a2233;font-weight:${on ? 800 : 600};font-size:11.5px`);
          x += ww;
        });
      });
      return svg(w, rws.length * (rh + gap) + (rws.length > 2 ? 12 : 0), g);
    }

    function page(S, M) {
      // 2026-12-21 최글라라: 모든 연도·비교는 고른 기간 안에서만 (기간 밖 전년·첫해를 끌어오지 않음)
      const c = change(M, S), ly = c.l, o = M.G(ly, S), p = M.has(ly - 1, S) ? M.G(ly - 1, S) : null, PT = ptxt(M), LY = yl(M, ly, S);
      const yr = spanYear(M), yf = yr ? yr[0] : null, yll = yr ? yr[1] : null;
      const sh = yr ? M.share(yll, S) : M.shareW(S), shf = yr && yf !== yll ? M.share(yf, S) : null;
      const sa = SA(M), rank = [...sa].sort((a, b) => M.G(span(M, b)[1], b).pd - M.G(span(M, a)[1], a).pd).indexOf(S) + 1;
      const all = allChange(M), cmp = all.filter(x => !x.one), lo = [...cmp].sort((a, b) => a.p - b.p)[0];
      const mm = bestMonth(M, S, MS[S]), Wt = M.D.weather[S] || {};
      const mmv = mm.filter(x => x.v), mtop = mmv.length ? mmv.reduce((a, b) => (b.v > a.v ? b : a)) : null, mlow = mmv.length ? mmv.reduce((a, b) => (b.v < a.v ? b : a)) : null;
      const yrs = M.VY.filter(y => M.has(y, S));
      const yoy = p ? pct(o.pd, p.pd) : null, fp0 = M.G(c.f, S).fp;
      const off = Q('/api/season/offpeak', { visitor_type: '전체' }), ofl = off && offFL(off, M);
      const wi = Q('/api/season/weather-impact', { season: S, visitor_type: '내국인' }), wf = Q('/api/season/weather-impact', { season: S, visitor_type: '외국인' });
      const wv = (x, k) => x && (x.conditions.find(q => q.condition === k) || {}).vs_expected_pct;

      // 숫자 카드 = 고른 기간 기준 (2026-12-21): 기간 안 이 계절 전체 평균 · 기간 처음 → 끝 비교 한 번 · 기간 중 최고·최저 해
      const pv = yrs.reduce((t, y) => { const g = M.G(y, S); t.v += g.v; t.f += g.f; t.d += g.d; return t; }, { v: 0, f: 0, d: 0 });
      const pAvg = pv.d ? pv.v / pv.d : o.pd, pFp = pv.v ? pv.f / pv.v * 100 : o.fp;
      const pdOf = y => M.G(y, S).pd, yHi = yrs.length ? yrs.reduce((a, b) => (pdOf(b) > pdOf(a) ? b : a)) : ly, yLo = yrs.length ? yrs.reduce((a, b) => (pdOf(b) < pdOf(a) ? b : a)) : ly;
      const savg = x => { const t = M.VY.filter(y => M.has(y, x)).reduce((q, y) => { const g = M.G(y, x); q.v += g.v; q.d += g.d; return q; }, { v: 0, d: 0 }); return t.d ? t.v / t.d : 0; };
      const prank = [...sa].sort((a, b) => savg(b) - savg(a)).indexOf(S) + 1;
      const kpis = [
        kp('users', `${S} 월평균 입도객 · 기간 평균`, `${fmt(pAvg)}<i>명</i>`, `${PT} · ${yrs.length}번의 ${S}` + (sa.length > 1 ? ` · 4계절 중 ${prank}위` : '')),
        kp('up', c.one ? '기간 처음 → 끝' : `기간 처음 → 끝 (${c.f} → ${c.l})`, c.one ? '-' : sgn(c.p), c.one ? `기간 안에 ${S}이 ${ly} 한 번뿐이라 비교 없음` : `월평균 ${fmt(c.a)}명 → ${fmt(o.pd)}명`),
        kp('arrow', '기간 중 가장 많았던 해', `${yl(M, yHi, S)}`, yrs.length > 1 ? `월평균 ${fmt(pdOf(yHi))}명 · 가장 적은 해 ${yLo} ${fmt(pdOf(yLo))}명` : `월평균 ${fmt(pdOf(yHi))}명 · 기간 안에 ${S}이 한 번뿐`),
        kp('globe', `외국인 비중 · 기간 평균`, `${pFp.toFixed(1)}<i>%</i>`, c.one ? `${LY} 입도객 중 외국인` : `${c.f} ${fp0.toFixed(1)}% → ${c.l} ${o.fp.toFixed(1)}% (${sp(o.fp - fp0)})`)
      ];
      const rows = [];
      // ① 흐름 — 늘었나?
      rows.push([
        // 기간이 1년이라 계절마다 점이 하나뿐이면 선 대신 4계절 막대 (기간 안 그 계절의 해 · 진행 중이면 자료 있는 달 표시)
        all.every(x => x.one)
          ? cell(7, H(`언제 많이 오나? — 기간 안 ${sa.length}계절`, '많은 순', `계절별 월평균 입도객 · ${PT} · ${S} 진하게`)
            + hrank([...sa].map(s => { const y = span(M, s)[1], g = M.G(y, s); return { name: yl(M, y, s), v: g.pd, vlab: `${fmt(g.pd)}명`, c: s === S ? HEX[s] : 'rgba(255,255,255,.45)', tip: `${yl(M, y, s)}\n월평균 ${fmt(g.pd)}명\n외국인 ${g.fp.toFixed(1)}%` }; }).sort((x, y) => y.v - x.v), { w: W7, rowH: 52, nameW: 200, chipW: 0 })
            + note(sa.length > 1 ? '기간 안에 계절마다 한 해씩만 있어 해마다 흐름 대신 계절끼리 비교해요' : `기간 안에 ${S}만 있어요 — 다른 계절과 비교하려면 기간을 넓히세요`))
          : cell(7, H(`언제 많이 오나? — ${S}`, '빈 점 = 진행 중', `계절별 월평균 입도객 · ${PT} · ${S}만 진하게`) + sline(M, S, W7, 300)),
        c.one ? cell(5, H(`누가 오나? — ${LY}`, PT, '월평균 입도객 · 기간 안에 이 계절이 한 해뿐이라 증감 비교 없음')
          + `<div class="sk-stats">${stat('내국인', fmt((o.v - o.f) / o.d), '명')}${stat('외국인', fmt(o.f / o.d), '명')}</div>`
          + so(`${LY} 월평균 <b>${fmt(o.pd)}명</b> 중 외국인 <b>${o.fp.toFixed(1)}%</b>.${M.part(ly, S) ? ` 자료가 ${M.part(ly, S)}까지라 석 달 평균과 다를 수 있어요.` : ''} 증감을 보려면 기간을 2년 이상으로 고르세요.`))
        : cell(5, H(`누가 늘렸나? — ${S}`, `${c.f} → ${c.l}`, '월평균 입도객 변화율') + `<div class="sk-stats">${stat('내국인', sgn(c.dom))}${stat('외국인', sgn(c.fgn))}</div>`
          + so(`${S} 월평균 ${c.f} → ${yl(M, c.l, S)} <b>${sgn(c.p)}</b>. ${c.fgn > c.dom ? `<b>외국인</b>(${sgn(c.fgn)})이 내국인(${sgn(c.dom)})보다 빠르게 늘어 증가를 이끌어요.` : `<b>내국인</b>(${sgn(c.dom)})이 증가를 이끌어요.`}`))
      ]);
      // ② 누가 오나 (12칸 전체 폭)
      rows.push([
        cell(12, H(`${S} 내국인 · 외국인 월평균`, `<i class="sk-sw" style="background:${VC.내국인}"></i>내국인 <i class="sk-sw" style="background:${VC.외국인}"></i>외국인`, `계절연도별 · ${PT}`)
          + groups(yrs.map(y => ({ label: String(y) + (M.full(y, S) ? '' : '*'), covid: y >= 2020 && y <= 2023 })), [
            { name: '내국인', c: VC.내국인, vals: yrs.map(y => { const g = M.G(y, S); return (g.v - g.f) / g.d; }) },
            { name: '외국인', c: VC.외국인, vals: yrs.map(y => { const g = M.G(y, S); return g.f / g.d; }) }],
            { w: W12, h: 200, tip: (cc, se, v) => `${cc.label} ${S} · ${se.name}\n월평균 ${fmt(v)}명` })
          + note(`${c.one ? `외국인 비중 ${LY} <b>${o.fp.toFixed(1)}%</b>` : `외국인 비중 ${c.f} ${fp0.toFixed(1)}% → ${ly} <b>${o.fp.toFixed(1)}%</b>`}${yrs.some(y => !M.full(y, S)) ? ' · * = 진행 중(일부 달만)' : ''}`))
      ]);
      // ③ 이 계절 안에서 언제 붐비나 (큰 단위 → 작은 단위)
      rows.push([
        cell(5, H(`${S} 달별 월평균`, '많은 순', PT) + hrank([...mm].filter(x => x.v).sort((a, b) => b.v - a.v).map(x => ({ name: x.m + '월', v: x.v, vlab: `${fmt(x.v)}명`, tip: `${x.m}월 월평균 ${fmt(x.v)}명` })), { w: W5, rowH: 46, nameW: 44, c: HEX[S], chipW: 0 })),
        // 2026-12-21: 요일 패턴(일별 자료) 대신 해마다 달별 월평균 (월별 자료만)
        cell(7, H(`${S} 달별 — 해마다`, yrs.slice(-3).map((y, i, a) => `<i class="sk-sw" style="background:rgba(255,255,255,${[0.35, 0.6, 0.95].slice(-a.length)[i]})"></i>${y}`).join(' '), `월평균 입도객 · ${PT} · 최근 ${Math.min(3, yrs.length)}해`)
          + groups(MS[S].map(m => ({ label: m + '월' })), yrs.slice(-3).map((y, i, a) => ({ name: String(y), c: `rgba(255,255,255,${[0.35, 0.6, 0.95].slice(-a.length)[i]})`, op: 1, vals: MS[S].map(m => { const r = M.MON.find(x => x.sy === y && x.m === m); return r ? r.pd : null; }) })),
            { w: W7, h: 220, tip: (cc, se, v) => `${se.name} ${S} ${cc.label}\n월평균 ${fmt(v)}명` }))
      ]);
      // ④ 날씨
      const q = q11(S, W7, 250);
      const hv = wv(wi, 'heavy_rain'), wd = wv(wi, 'strong_wind'), wdf = wv(wf, 'strong_wind');
      rows.push([
        cell(7, q.html),
        cell(5, H(`${S} 날씨`, PT) + `<div class="sk-stats">${stat('평균기온', Wt.temp ?? '-', '℃')}${stat('월 강수량', Wt.rain ?? '-', 'mm')}</div>`
          + so(wd == null ? '강풍 달 자료가 없어요 (기간 안에 같은 달이 두 해 이상 필요)' : `강풍 달 내국인 <b>${wd}%</b>·외국인 <b>${wdf ?? '-'}%</b>${hv != null ? `, 큰비 달 내국인 <b>${hv}%</b>` : ''} — 같은 달 평균 대비 (월 단위라 차이가 작게 나와요)`))
      ]);
      // ④-2 입도객 × 날씨 함께 보기 (2026-12-22 최글라라) — 달마다 입도객 막대 + 날씨 선, 오른쪽은 상관(점 그래프 + r)
      {
        const wk = SK.st.wxk || 'temp', [wl, wu] = SK.WXK[wk];
        const pts = M.MON.map(r => ({ ym: r.ym, s: r.s, v: r.dom + r.fgn, w: r[wk] == null ? null : +r[wk], on: r.s === S }));
        if (pts.some(p => p.w != null)) {
          const cr = SK.wxCorr(pts), cS = SK.wxCorr(pts.filter(p => p.on));
          const o = { vlab: '입도객', vfmt: v => fmt(v) + '명', vax: v => Math.round(v / 10000) + '만', wlab: wl, wunit: wu };
          const lg = `<i class="sk-sw" style="background:${HEX[S] || '#fff'}"></i>입도객(${S} 진하게) <i class="sk-sw ln" style="background:${SK.WXC}"></i>${wl}`;
          rows.push([
            cell(7, H('입도객과 날씨 — 달마다 함께', SK.wxSeg(), `${PT} · 막대 = 그달 입도객(왼쪽 축) · 노란 선 = 그달 ${wl}(오른쪽 축, 관측소 4곳 평균) · ${lg}`)
              + SK.wxCombo(pts, Object.assign({ w: W7, h: 250 }, o))),
            cell(5, H(`${wl}이 오르면 입도객은?`, `${cr.n}달`, `점 하나 = 한 달 · 점선 = 추세 · ${S} 점 진하게`)
              + SK.wxScatter(pts, Object.assign({ w: W5, h: 200 }, o))
              + `<div class="sk-stats">${stat('상관 r (그대로)', SK.rTxt(cr.raw))}${stat('계절 효과 뺀 r', SK.rTxt(cr.des))}${stat(`${S}만`, SK.rTxt(cS.raw))}</div>`
              + so(`${wl}과 입도객은 <b>${SK.rWord(cr.raw)}</b>(r ${SK.rTxt(cr.raw)}). ` + SK.wxRead(cr, wl, '입도객') + ' r은 같이 움직이는 정도일 뿐 원인을 뜻하진 않아요.')),
          ]);
        }
      }
      // ⑤ 4계절 비교 (계절 버튼과 무관)
      if (off) {
        const m12 = month12(M, W7, 230);
        rows.push([
          cell(7, H('1년 달력 — 달마다 입도객', `<i class="sk-sw ln" style="background:#fff"></i>${m12.l}${m12.f != null ? ` · <i class="sk-sw ln" style="background:rgba(255,255,255,.5)"></i>${m12.f}` : ''}`, `${m12.f != null ? '계절연도 기준 기간 첫해 vs 마지막 해' : '기간 안의 달'} · 배경색 = 계절 · 계절 버튼과 무관`) + m12.svg),
          cell(5, H('1년 중 계절 몫', yr ? (yf === yll ? `${yll}` : `${yf} → ${yll}`) : '기간 전체', `1년 입도객 = 100% · 전체와 외국인 · ${S} 진하게`) + share100(M, S, off, W5)
            + `<div class="sk-stats">${ofl ? stat('붐비는 달 ÷ 한산한 달', ofl.f === ofl.l ? `${ofl.l.peak_low_ratio.toFixed(2)}` : `${ofl.f.peak_low_ratio.toFixed(2)} → ${ofl.l.peak_low_ratio.toFixed(2)}`, `배 · ${ofl.f === ofl.l ? offLab(ofl.l) : `${ofl.f.year}→${offLab(ofl.l)}`}`) : ''}${stat(`1년 중 ${S} 몫`, sh == null ? '-' : sh.toFixed(1), sh == null ? '' : `%${shf != null ? ` (${sp(sh - shf)})` : ''}`)}</div>`)
        ]);
        if (cmp.length) rows.push([
          cell(12, H('어느 계절이 덜 늘었나?', '0 = 기간 첫해와 같음', `계절별 월평균 · 기간 첫해 → 마지막 해 · 아래 = 내국인 / 외국인 변화 · 기관 질문 Q2`)
            + gbars(cmp.map(x => ({ label: x.s, on: x.s === S, sub: `내 ${sgn(x.dom)} · 외 ${sgn(x.fgn)}` })), [{ c: '#fff', vals: cmp.map(x => +x.p.toFixed(1)), tip: (cc, v) => { const x = all.find(a => a.s === cc.label); return `${cc.label} ${x.f} → ${x.l}\n월평균 ${fmt(x.a)} → ${fmt(x.b)}명\n${sgn(v)}`; } }], { w: W12, h: 200 }))
        ]);
      }
      // ⑥ 그래서 무엇을 할까 (흩어져 있던 대응 문장 모음)
      const todo = [
        ['수요 보강', !lo && sa.length < 2 ? `기간 안에 ${S}만 있어 계절끼리 비교할 수 없어요 — 기간을 넓히면 덜 늘어난 계절을 알려 드려요` : !lo ? '기간 안에 계절마다 한 해씩만 있어 증감 비교가 없어요 — 기간을 2년 이상으로 고르면 덜 늘어난 계절을 알려 드려요' : lo.p >= 0 ? `네 계절 중 가장 덜 늘어난 <b>${lo.s}</b>(${sgn(lo.p)}) — 노선·축제·상품 보강 우선` : `<b>${lo.s}</b>은 월평균이 ${Math.abs(lo.p).toFixed(1)}% 줄었어요 — 노선·축제 등 수요 보강 대상`],
        ['달 분산', !mtop || mtop === mlow ? `기간 안에 ${S} 달이 하나뿐이라 달끼리 비교하지 않아요` : `${S}엔 <b>${mtop.m}월</b>에 가장 붐비고 <b>${mlow.m}월</b>이 가장 한산 — ${mlow.m}월 할인·행사로 분산`],
        ['날씨 대응', wd == null ? '강풍 달 비교 자료가 없어요' : `강풍 달 내국인 <b>${wd}%</b> — 특보 2~3일 전 실내 관광지·일정 변경 안내, 결항 대비 숙박·렌터카 변경 상품`],
        ['비수기', ofl && ofl.f === ofl.l ? `${offLab(ofl.l)} 붐비는 ${ofl.l.peak_month}월 ÷ 한산한 <b>${ofl.l.low_month}월</b> = ${ofl.l.peak_low_ratio.toFixed(2)}배 — 한산한 달 상품·행사 먼저 검토` : ofl ? `붐비는 달 ÷ 한산한 달이 ${ofl.f.peak_low_ratio.toFixed(2)} → <b>${ofl.l.peak_low_ratio.toFixed(2)}배</b>로 ${ofl.l.peak_low_ratio > ofl.f.peak_low_ratio ? `커졌어요 — 가장 한산한 <b>${ofl.l.low_month}월</b> 상품·행사 먼저 검토` : '줄었어요 — 비수기 보강이 효과를 보고 있어요'}` : '기간이 1년보다 짧아 1년 중 붐비는 달 ÷ 한산한 달은 계산하지 않아요']
      ];
      rows.push([cell(12, H('그래서 무엇을 할까', `${S} 기준`) + `<div class="sk-todo">${todo.map(([h, t]) => `<div><h4>${h}</h4><p>${t}</p></div>`).join('')}</div>`
        + note('AI 해설 자리 — 팀 토큰 규칙을 정한 뒤 /api/season/insight 연결'))]);
      return { kpis, rows, meta: '아래로 스크롤하면 자세한 분석 · 계절 버튼으로 기준 변경' };
    }
    if (!document.getElementById('sk-todo-css')) {
      const st2 = document.createElement('style'); st2.id = 'sk-todo-css';
      st2.textContent = `.sk-todo{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:calc(16*var(--u))}
        .sk-todo>div{border-top:1px solid rgba(255,255,255,.25);padding-top:calc(8*var(--u))}
        .sk-todo h4{margin:0 0 calc(4*var(--u));font-size:calc(13*var(--u));color:var(--accent)}
        .sk-todo p{margin:0;font-size:calc(12.5*var(--u));line-height:1.5;color:rgba(255,255,255,.9)}
        .sk-todo b{color:#fff}
        @media (max-width:860px){.sk-todo{grid-template-columns:1fr 1fr}}`;
      document.head.appendChild(st2);
    }

    SK.page('when', { need, page });
    // AI 인사이트 = 상단 검색창 드롭다운 (누게 오맨·뭐에 쓰젠과 같은 모양, season_kit.js 에서 그림 · 2026-12-22 최글라라)
    //   관광 기관(제주관광공사·제주도 관광 부서·관광협회) 담당자가 정책·마케팅을 정할 때 묻는 질문을 예시로
    //   답 = 핵심 | 근거 데이터(고른 기간 안 숫자, '그래프 보기'로 그 칸 이동) | 기관 제안 · 질문은 고른 기간으로
    const AIQ = ko => [`${ko} 비수기 대책은 언제 시작해야 하나?`, `${ko}에 외국인 유치는 어느 달에 집중해야 하나?`, '날씨가 나쁜 달 관광객 감소에 어떻게 대비하나?'];
    if (window.JejuSearch) JejuSearch.use(SK.aiDrop('when', AIQ));   // 내 파일(season_kit.js)의 드롭다운 · /api/season/insight
  }
})();
