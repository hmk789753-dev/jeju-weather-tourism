/* ─────────────────────────────────────────────────────────────
   언제 왐서 (when.html) — 담당: 최글라라
   · 2026-12-17 최글라라: 홍미경 님 와이어프레임 톤(유리 패널·흰 글자·한 화면 고정)은 그대로 두고,
     내용을 최글라라 v3 기관용 '언제 오나'(dashboard/season/v3.html)의 구성·문장으로 바꿈.
     (12-17 밤) '보기' 탭 4개 → 한 페이지 스크롤 6개 섹션 (오른쪽 위 목차 칩으로 이동)
       01 흐름 · 02 1년 중 몫(도넛) · 03 이 계절 안에서(달·요일·날씨) · 04 날씨가 나쁜 날(Q11) · 05 4계절 비교(Q1·Q2) · 06 AI 인사이트 자리
     방문객 버튼은 두지 않고 항상 전체 (내국인·외국인은 칸 안에 따로 표시)
     AI 인사이트 = 자리만 (팀 토큰 규칙 정한 뒤 /api/season/insight 연결)
   · 2026-12-17 최글라라 (1차 회의 수정사항 반영):
     - 분석 기간 = 상단 기간 달력(홍미경 period.js). 비교는 '코로나 전 대비' 대신 '기간 첫해 → 마지막 해'
     - 코로나 내용 축소: 회복률·코로나 3구간 비교·'코로나 구간 표시' 버튼을 빼고,
       추이 그래프의 2020~22에 '코로나로 감소' 띠만 남김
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
    s.src = dir + files[i]; s.onload = s.onerror = () => next(i + 1);
    document.head.appendChild(s);
  })(0);

  function start() {
    const { SS, YEARS, HEX, VC, fmt, pct, sgn, esc, Q, lines, groups, gbars, hrank, svg, tx, gl, H, so, auto, note, none, ptxt, span, spanYear, donut, ring, kp, cell, sec } = SK;

    const need = S => [
      ...['전체', '내국인', '외국인'].map(v => ['/api/season/offpeak', { visitor_type: v }]),
      ['/api/season/weather-impact', { season: S, visitor_type: '내국인' }], ['/api/season/weather-impact', { season: S, visitor_type: '외국인' }]
    ];

    /* ── 칸 너비 (기준 화면, 섹션 안 12칸) ── */
    const W12 = 1190, W8 = 785, W6 = 585, W5 = 480, W4 = 350;
    const DAYS = ['월', '화', '수', '목', '금', '토', '일'], MS = { 봄: [3, 4, 5], 여름: [6, 7, 8], 가을: [9, 10, 11], 겨울: [12, 1, 2] };
    const sp = v => `${v >= 0 ? '+' : ''}${v.toFixed(1)}%p`;
    const stat = (l, n, u = '') => `<div class="sk-stat"><div class="l">${l}</div><div class="n">${n}${u ? `<small>${u}</small>` : ''}</div></div>`;

    // 계절별 기간 첫해 → 마지막 해 1일 평균 (전체·내국인·외국인)
    function change(M, s) {
      const [f, l] = span(M, s), a = M.G(f, s), b = M.G(l, s);
      const dom = o => (o.v - o.f) / o.d, fg = o => o.f / o.d;
      return { s, f, l, a: a.pd, b: b.pd, p: pct(b.pd, a.pd), dom: pct(dom(b), dom(a)), fgn: pct(fg(b), fg(a)) };
    }
    const allChange = M => SS.map(s => change(M, s));

    // 계절별 1일 평균 추이 (S 진하게)
    // y축은 고른 기간의 값 범위에 맞춤 (5천 명 단위) → 3년만 골라도 차이가 보이게
    function sline(M, S, w, h) {
      const vs = SS.flatMap(s => M.VY.map(y => M.G(y, s)).filter(Boolean).map(o => o.pd));
      const lo = Math.floor(Math.min(...vs) * 0.95 / 5000) * 5000, hi = Math.ceil(Math.max(...vs) * 1.04 / 5000) * 5000, step = (hi - lo) / 5000 > 5 ? 10000 : 5000;
      return lines(SS.map(s => ({ key: s, c: HEX[s], pts: M.VY.map(y => { const o = M.G(y, s); return o && { v: o.pd, part: !o.full, tip: `${y} ${s}${o.full ? '' : ' (진행 중·일부)'}\n하루 평균 ${fmt(o.pd)}명\n외국인 ${o.fp.toFixed(1)}%` }; }) })),
        { w, h, yMin: lo, yMax: hi, step, yf: v => (v / 10000).toFixed(1) + '만', labelsFor: S, years: M.VY });
    }

    // 1년 달력 — 월별 1일 평균 (기간 첫해 vs 마지막 해, 계절연도 기준)
    function month12(M, w, h) {
      const [f, l] = spanYear(M);
      const per = sy => Array.from({ length: 12 }, (_, i) => { const r = M.MON.find(x => x.m === i + 1 && x.sy === sy); return r ? r.pd : null; });
      const a = per(f), b = per(l), pad = { l: 36, r: 6, t: 8, b: 16 }, iw = w - pad.l - pad.r, ih = h - pad.t - pad.b, bw = iw / 12;
      const yMin = 20000, yMax = 55000, Y = v => pad.t + ih - ih * (v - yMin) / (yMax - yMin), X = i => pad.l + bw / 2 + i * bw;
      let g = '';
      for (let i = 0; i < 12; i++) g += `<rect x="${pad.l + i * bw}" y="${pad.t}" width="${bw}" height="${ih}" fill="${HEX[SK.seasonOf(i + 1)]}" opacity="0.1"/>`;
      [20000, 37500, 55000].forEach(v => { g += gl(pad.l, w - pad.r, Y(v)) + tx(pad.l - 4, Y(v) + 4, (v / 10000).toFixed(1) + '만', 'end'); });
      [[a, 'rgba(255,255,255,.5)', 1.6, `${f}`], [b, '#fff', 2.6, `${l}`]].forEach(([v, c, sw, lab]) => {
        g += `<path d="${v.map((y, i) => y == null ? '' : (i && v[i - 1] != null ? 'L' : 'M') + X(i) + ',' + Y(y)).join('')}" fill="none" stroke="${c}" stroke-width="${sw}"/>`;
        v.forEach((y, i) => { if (y != null) g += `<circle cx="${X(i)}" cy="${Y(y)}" r="3" fill="${c}" data-tip="${i + 1}월 · 계절연도 ${lab}\n1일 평균 ${fmt(y)}명"/>`; });
      });
      for (let i = 0; i < 12; i++) g += tx(X(i), h - 3, (i + 1) + '월');
      return { svg: svg(w, h, g), f, l };
    }
    // Q1 기간 안 연도만 (기간 달력이 없으면 최근 3년 + 진행 중인 해)
    const offYears = (off, M) => off.years.filter(y => y.year >= M.R0 && y.year <= M.R1 + 1);
    function offFL(off, M) {
      const ys = offYears(off, M), full = ys.filter(y => !y.is_partial);
      return { ys, f: full[0] || ys[0], l: full[full.length - 1] || ys[ys.length - 1] };
    }
    function q1Chart(off, M, w, h) {
      const { ys, f } = offFL(off, M), cap = Math.max(3, Math.ceil(Math.max(...ys.map(y => Math.min(y.peak_low_ratio, 7))))), pad = { l: 30, r: 6, t: 14, b: 16 }, iw = w - pad.l - pad.r, ih = h - pad.t - pad.b, cw = iw / ys.length;
      const Y = v => pad.t + ih - ih * Math.min(v, cap) / cap;
      let g = '';
      for (let v = 0; v <= cap; v += 1) g += gl(pad.l, w - pad.r, Y(v)) + tx(pad.l - 4, Y(v) + 4, v + '배', 'end');
      if (f) g += `<line x1="${pad.l}" x2="${w - pad.r}" y1="${Y(f.peak_low_ratio)}" y2="${Y(f.peak_low_ratio)}" stroke="var(--accent)" stroke-dasharray="4 4"/>` + tx(w - pad.r, 9, `- - ${f.year} 기준 ${f.peak_low_ratio.toFixed(2)}배`, 'end', 'fill:var(--accent);font-size:10px');
      ys.forEach((y, i) => {
        const cv = y.year >= 2020 && y.year <= 2022, op = cv ? 0.35 : y.is_partial ? 0.5 : 0.9, bw = Math.min(46, cw * 0.6), x = pad.l + i * cw + (cw - bw) / 2;
        g += `<rect x="${x}" y="${Y(y.peak_low_ratio)}" width="${bw}" height="${Y(0) - Y(y.peak_low_ratio)}" rx="3" fill="#fff" opacity="${op}" data-tip="${esc(`${y.year}${y.is_partial ? ' (1~10월)' : ''}${cv ? ' · 코로나로 감소' : ''}\n최대 ${y.peak_month}월 ÷ 최소 ${y.low_month}월 = ${y.peak_low_ratio}배`)}"/>`;
        g += tx(x + bw / 2, Y(y.peak_low_ratio) - 3, y.peak_low_ratio > cap ? y.peak_low_ratio.toFixed(0) + '↑' : y.peak_low_ratio.toFixed(2), 'middle', 'fill:#fff;font-weight:700;font-size:10px');
        g += tx(x + bw / 2, h - 3, y.year + (cv ? '·코로나' : ''));
      });
      return svg(w, h, g);
    }
    function fgnShare(M) {
      const [f, l] = spanYear(M), o = { f, l };
      [f, l].forEach(y => { const v = s => M.G(y, s).f, t = SS.reduce((a, s) => a + v(s), 0); SS.forEach(s => { (o[s] = o[s] || {})[y] = 100 * v(s) / t; }); });
      return o;
    }
    // Q11 날씨가 나쁜 날 입도객 (내국인·외국인)
    const L11 = { rain: ['비', '1mm↑'], heavy_rain: ['큰비', '30mm↑'], strong_wind: ['강풍', '20m/s↑'], heat: ['폭염', '33℃↑'] };
    function q11(S, w, h) {
      const d = Q('/api/season/weather-impact', { season: S, visitor_type: '내국인' }), f = Q('/api/season/weather-impact', { season: S, visitor_type: '외국인' });
      if (!d || !f) return { html: none('Q11'), so: '' };
      const cats = d.conditions.map(c => ({ label: L11[c.condition][0], sub: `${L11[c.condition][1]} · ${c.days}일`, c }));
      const by = (x, k) => x.conditions.find(c => c.condition === k), hv = by(d, 'heavy_rain'), wd = by(d, 'strong_wind'), ht = by(d, 'heat');
      const few = d.conditions.filter(c => c.days < 10).map(c => L11[c.condition][0]);
      const html = H(`${S} 날씨가 나쁜 날 입도객`, `<span style="color:${VC.내국인}">■</span> 내국인 <span style="color:${VC.외국인}">■</span> 외국인`,
        `그날 입도객 ÷ 같은 연·월·요일 평균 − 1 · 제주 관측소 4곳 · ${d.total_days.toLocaleString()}일${few.length ? ` · ${few.join('·')}은 해당 날이 10일 미만이라 참고만` : ''}`)
        + gbars(cats, [['내국인', d], ['외국인', f]].map(([n, x]) => ({ c: VC[n], vals: x.conditions.map(c => c.vs_expected_pct), tip: (c, v) => `${n} · ${c.c.label}\n평소보다 ${v > 0 ? '+' : ''}${v}% (${c.c.days}일)` })), { w, h });
      const sotx = so(`큰비 날 내국인 <b>${hv.vs_expected_pct ?? '-'}%</b>, 강풍 날 <b>${wd.vs_expected_pct ?? '-'}%</b> → 특보 2~3일 전 실내 관광지·일정 변경 안내, 결항 대비 숙박·렌터카 변경 상품`,
        ht.vs_expected_pct == null ? '폭염(33℃↑) 날은 이 계절에 없어요' : ht.vs_expected_pct > 0 ? `폭염 날 +${ht.vs_expected_pct}%는 여름 성수기와 겹친 결과 (더위가 관광객을 늘린 건 아님)` : `폭염 날 ${ht.vs_expected_pct ?? '-'}%`);
      return { html, so: sotx };
    }
    function bestMonth(M, S, ms) {
      const mrow = (sy, m) => M.MON.find(r => r.sy === sy && r.m === m);
      const yrs = YEARS.filter(y => y >= M.R0 && y <= M.R1);
      return ms.map(m => { const xs = yrs.filter(y => mrow(y, m)); return { m, v: xs.length ? xs.reduce((a, y) => a + mrow(y, m).pd, 0) / xs.length : 0 }; });
    }

    /* ── 한 페이지 (스크롤) ── */
    function page(S, M) {
      const c = change(M, S), ly = c.l, o = M.G(ly, S), p = M.G(ly - 1, S), PT = ptxt(M);
      const [yf, yl] = spanYear(M), sh = M.share(yl, S), shf = M.share(yf, S);
      const rank = [...SS].sort((a, b) => M.G(span(M, b)[1], b).pd - M.G(span(M, a)[1], a).pd).indexOf(S) + 1;
      const all = allChange(M), up = [...all].sort((a, b) => a.p - b.p), ord = up.findIndex(x => x.s === S);
      const wk = M.D.weekday[S] || [100, 100, 100, 100, 100, 100, 100], mm = bestMonth(M, S, MS[S]), top = [...mm].sort((a, b) => b.v - a.v)[0], Wt = M.D.weather[S] || {};
      const mx = DAYS[wk.indexOf(Math.max(...wk))], mn = DAYS[wk.indexOf(Math.min(...wk))];
      const yrs = M.VY.filter(y => M.G(y, S));
      const yoy = p ? pct(o.pd, p.pd) : null;

      const kpis = [
        kp('users', `${ly} ${S} 하루 평균 입도객`, `${fmt(o.pd)}<small>명</small>`, `4계절 중 ${rank}위 · 외국인 ${o.fp.toFixed(1)}%`),
        kp('arrow', '전년 같은 계절 대비', yoy == null ? '-' : sgn(yoy), p ? `${ly - 1} ${S} ${fmt(p.pd)}명` : '', yoy >= 0 ? 'up' : 'down'),
        kp('up', '기간 첫해 대비', sgn(c.p), `${c.f} ${S} ${fmt(c.a)}명 → ${ly}`, c.p >= 0 ? 'up' : 'down'),
        kp('chart', `1년 중 ${S}의 몫 (${yl})`, `${sh.toFixed(1)}<small>%</small>`, `${yf} ${shf.toFixed(1)}% → ${sp(sh - shf)}`, '', ring(sh, { size: 84, c: HEX[S], label: `${sh.toFixed(0)}%`, sub: '1년 중' }))
      ];

      const secs = [];
      // 01 흐름
      secs.push(sec('trend', `${S} 입도객 흐름`, `${S}에 하루 몇 명이 오고, 어떻게 변해 왔나?`, [
        cell(8, H('계절별 하루 평균 입도객', '빈 점 = 진행 중 · 회색 띠 = 코로나로 감소', `${PT} · ${S}만 진하게, 다른 계절은 흐리게`) + sline(M, S, W8, 250)),
        cell(4, `<div class="sk-stats">${stat('전년 대비', yoy == null ? '-' : sgn(yoy))}${stat(`${c.f} → ${c.l}`, sgn(c.p))}${stat('내국인', sgn(c.dom))}${stat('외국인', sgn(c.fgn))}</div>`
          + so(`${S}은 ${c.f} → ${c.l} 하루 평균 <b>${sgn(c.p)}</b> — 네 계절 중 ${['가장 적게', '두 번째로 적게', '두 번째로 많이', '가장 많이'][ord]} 늘었어요${c.p < 0 ? ' → 이 계절 수요 보강(행사·노선·상품)이 우선 과제' : ''}.`,
            `외국인은 ${sgn(c.fgn)}, 내국인은 ${sgn(c.dom)} → ${c.fgn > c.dom ? '외국인이 증가를 이끌어요' : '내국인 비중이 커졌어요'}.`), 'box')
      ]));
      // 02 1년 중 몫
      const fp0 = M.G(c.f, S).fp;
      secs.push(sec('share', `1년 중 ${S}의 몫`, `1년 방문객 가운데 ${S}이 얼마나 차지하고, 누가 오나?`, [
        cell(4, H(`${yl}년 계절별 비중`, '계절연도') + donut(SS.map(s => ({ k: s, v: M.G(yl, s).v, c: HEX[s] })), { w: W4, h: 170, center: [`${sh.toFixed(1)}%`, S], hl: S })),
        cell(4, H(`1년 중 ${S} 비중 추이`, '%') + lines([{ key: S, c: HEX[S], pts: M.VY.map(y => { const v = M.share(y, S); return v == null ? null : { v, tip: `${y} ${S}\n1년 중 ${v.toFixed(1)}%` }; }) }], { w: W4, h: 190, yMin: 15, yMax: 35, step: 5, yf: v => v + '%', pf: v => v.toFixed(1), labelsFor: S, years: M.VY })),
        cell(4, H(`${S} 내국인 · 외국인`, `<span style="color:${VC.내국인}">■</span> 내국인 <span style="color:${VC.외국인}">■</span> 외국인`)
          + groups(yrs.map(y => ({ label: String(y).slice(2) + (M.full(y, S) ? '' : '*'), covid: y >= 2020 && y <= 2022 })), [
            { name: '내국인', c: VC.내국인, vals: yrs.map(y => { const g = M.G(y, S); return (g.v - g.f) / g.d; }) },
            { name: '외국인', c: VC.외국인, vals: yrs.map(y => { const g = M.G(y, S); return g.f / g.d; }) }],
            { w: W4, h: 190, tip: (cc, se, v) => `20${cc.label} ${S} · ${se.name}\n하루 평균 ${fmt(v)}명` })
          + note(`외국인 비중 ${c.f} ${fp0.toFixed(1)}% → ${ly} <b>${o.fp.toFixed(1)}%</b>${yrs.some(y => !M.full(y, S)) ? ' · * = 진행 중' : ''}`))
      ]));
      // 03 이 계절 안에서
      secs.push(sec('inside', `${S} 안에서 언제 붐비나`, `같은 ${S}이라도 어느 달·요일에 몰리고, 날씨는 어떤가?`, [
        cell(4, H('달별 하루 평균 순위', PT) + hrank([...mm].sort((a, b) => b.v - a.v).map(x => ({ name: x.m + '월', v: x.v, vlab: `${(x.v / 10000).toFixed(2)}만`, tip: `${x.m}월 하루 평균 ${fmt(x.v)}명` })), { w: W4, rowH: 44, nameW: 40, c: HEX[S], chipW: 0 })
          + note(`가장 붐비는 달 <b>${top.m}월</b> (${fmt(top.v)}명/일) · 가장 한산한 달과 ${(top.v / Math.min(...mm.map(x => x.v)) * 100 - 100).toFixed(1)}% 차이`)),
        cell(5, H('요일 패턴', '0 = 평균 요일', `요일별 하루 평균 ÷ ${S} 평균 × 100 (코로나 기간 제외)`) + gbars(DAYS.map(d => ({ label: d, on: d === mx })), [{ c: HEX[S], vals: wk.map(v => v - 100), tip: (cc, v) => `${S} ${cc.label}요일\n지수 ${v + 100} (평균보다 ${v > 0 ? '+' : ''}${v}%)` }], { w: W5, h: 190 })
          + note(`가장 많은 요일 <b>${mx}</b>(${Math.max(...wk)}) · 가장 적은 요일 <b>${mn}</b>(${Math.min(...wk)}) → 적은 요일 할인·행사로 분산`)),
        cell(3, H(`${S} 날씨`, PT) + `<div class="sk-stats">${stat('평균기온', Wt.temp ?? '-', '℃')}${stat('월 강수량', Wt.rain ?? '-', 'mm')}${stat('월 강수일수', Wt.rain_days ?? '-', '일')}${stat('붐비는 요일', mx, '요일')}</div>`, 'box')
      ]));
      // 04 날씨가 나쁜 날
      const q = q11(S, W8, 220);
      secs.push(sec('weather', '날씨가 나쁜 날', `비·강풍·폭염 날 ${S} 입도객은 평소보다 얼마나 줄까?`, [cell(8, q.html), cell(4, q.so, 'box')]));
      // 05 4계절 비교 (기관 질문)
      const off = Q('/api/season/offpeak', { visitor_type: '전체' });
      if (off) {
        const { f: b, l } = offFL(off, M), fs = fgnShare(M), upr = l.peak_low_ratio > b.peak_low_ratio, by = Object.fromEntries(all.map(x => [x.s, x])), lo = up[0];
        const dOff = Q('/api/season/offpeak', { visitor_type: '내국인' }), fOff = Q('/api/season/offpeak', { visitor_type: '외국인' });
        const m12 = month12(M, W6, 200);
        const vtLine = dOff && fOff ? (() => { const a = offFL(dOff, M), z = offFL(fOff, M); return note(`<span style="color:${VC.내국인}">■</span> 내국인 ${a.f.year} ${a.f.peak_low_ratio.toFixed(2)} → ${a.l.year} <b>${a.l.peak_low_ratio.toFixed(2)}배</b> · <span style="color:${VC.외국인}">■</span> 외국인 ${z.f.peak_low_ratio.toFixed(2)} → <b>${z.l.peak_low_ratio.toFixed(2)}배</b>`); })() : '';
        secs.push(sec('q', '4계절 비교', '비수기는 깊어지나? 어느 계절이 덜 늘었나? (기관 질문 Q1·Q2)', [
          cell(6, H('Q1 붐비는 달 ÷ 한산한 달', `${b.year} ${b.peak_low_ratio.toFixed(2)}배 → ${l.year} <b>${l.peak_low_ratio.toFixed(2)}배</b>`, '해마다 가장 붐비는 달 ÷ 가장 한산한 달 (월 하루 평균 입도객) · 흐린 막대 = 코로나로 감소') + q1Chart(off, M, W6, 180) + vtLine),
          cell(6, H('Q2 계절별 하루 평균 변화', '0 = 기간 첫해와 같음', '그 계절 기간 첫해 → 마지막 해 (석 달이 다 있는 계절)')
            + gbars(SS.map(s => ({ label: s, on: s === S, sub: `${by[s].f} → ${by[s].l}` })), [{ c: '#fff', vals: SS.map(s => +by[s].p.toFixed(1)), tip: (cc, v) => `${cc.label} ${by[cc.label].f} → ${by[cc.label].l}\n하루 평균 ${fmt(by[cc.label].a)} → ${fmt(by[cc.label].b)}명\n${sgn(v)}` }], { w: W6, h: 210 })
            + note(`<span style="color:${VC.내국인}">■</span> 내국인 ${all.map(x => `${x.s} ${sgn(x.dom)}`).join(' · ')}<br><span style="color:${VC.외국인}">■</span> 외국인 ${all.map(x => `${x.s} ${sgn(x.fgn)}`).join(' · ')}`)),
          cell(6, H('1년 달력 — 월별 하루 평균', `<span style="color:#fff">━</span> ${m12.l} · <span style="color:rgba(255,255,255,.5)">━</span> ${m12.f}`, '계절연도 기준 첫해 vs 마지막 해 · 배경색 = 계절') + m12.svg),
          cell(6, H('겨울 비중 · 외국인 계절 쏠림', `${b.year} → ${l.year}`) + `<div class="sk-rings">${ring(b.winter_share_pct, { size: 92, c: HEX['겨울'], label: b.winter_share_pct + '%', sub: `${b.year} 겨울` })}<span class="ar">→</span>${ring(l.winter_share_pct, { size: 92, c: HEX['겨울'], label: l.winter_share_pct + '%', sub: `${l.year} 겨울` })}<span style="width:calc(18*var(--u))"></span>${ring(fs['여름'][fs.f], { size: 92, c: HEX['여름'], label: fs['여름'][fs.f].toFixed(0) + '%', sub: `${fs.f} 외국인 여름` })}<span class="ar">→</span>${ring(fs['여름'][fs.l], { size: 92, c: HEX['여름'], label: fs['여름'][fs.l].toFixed(0) + '%', sub: `${fs.l} 외국인 여름` })}</div>`
            + so(`성수기·비수기 차이가 ${b.year} ${b.peak_low_ratio.toFixed(2)}배 → ${l.year} ${l.peak_low_ratio.toFixed(2)}배로 ${upr ? '<b>커졌어요</b>. 가장 한산한 ' + l.low_month + '월에 맞춘 상품·행사·홍보를 먼저 검토할 만해요' : '줄었어요. 비수기 대책의 효과인지 원인을 함께 확인해요'}.`,
              lo.p >= 0 ? `가장 덜 늘어난 <b>${lo.s}</b>(${sgn(lo.p)})은 행사·노선·상품으로 수요를 보강할 계절이에요.` : `<b>${lo.s}</b>은 ${lo.f} → ${lo.l}에 하루 평균이 ${Math.abs(lo.p).toFixed(1)}% 줄었어요 → 항공 노선·축제 유치 같은 수요 보강 대상.`,
              `외국인 중 겨울 몫 ${fs['겨울'][fs.f].toFixed(1)} → ${fs['겨울'][fs.l].toFixed(1)}% → ${fs['겨울'][fs.l] < fs['겨울'][fs.f] ? '겨울 외국인 노선·상품 보강' : '겨울 외국인 수요가 늘고 있어요'}.`))
        ]));
      }
      // 06 AI 인사이트 자리
      secs.push(sec('ai', 'AI 인사이트', '숫자로 만든 자동 요약 (AI 해설은 팀 토큰 규칙을 정한 뒤 연결)', [cell(12, auto(`언제 오나 — ${S}`, [
        `${ly} ${S} 하루 평균 <b>${fmt(o.pd)}명</b> — 전년 대비 ${yoy == null ? '-' : sgn(yoy)}, 기간 첫해(${c.f}) 대비 ${sgn(c.p)}`,
        `${S} 안에서는 <b>${top.m}월</b>이 가장 붐비고, 요일로는 <b>${mx}요일</b>에 몰림`,
        `1년 중 ${S} 비중은 ${yf} ${shf.toFixed(1)}% → ${yl} ${sh.toFixed(1)}%로 ${sh >= shf ? '커짐' : '작아짐'}`]))]));
      return { kpis, secs, meta: '위 계절 버튼 = 볼 계절' };
    }

    SK.page('when', { need, page });
  }
})();
