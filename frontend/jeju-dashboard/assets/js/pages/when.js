/* ─────────────────────────────────────────────────────────────
   언제 왐서 (when.html) — 담당: 최글라라
   · 2026-12-17 최글라라: 홍미경 님 와이어프레임 톤(유리 패널·흰 글자·한 화면 고정)은 그대로 두고,
     내용을 최글라라 v3 기관용 '언제 오나'(dashboard/season/v3.html)의 구성·문장으로 바꿈.
     v3 칸이 많아서 패널 안에 '보기' 탭 4개로 나눔 (오른쪽 위 버튼, 이름·폭 고정)
       기관 질문     Q1 비수기 · Q2 계절별 변화(기간 첫해 → 마지막 해, +내·외국인 한 줄) · Q11 날씨 충격 · 첫해 vs 마지막 해 + 그래서
       4계절 흐름    계절별 1일 평균 추이 · 1년 중 계절 비중 · 1년 달력(첫해 vs 마지막 해) + 자동 요약
       이 계절 흐름  고른 계절의 추이 · 1년 중 비중 · 기간 안 내국인·외국인 + 그래서
       이 계절 안에서 고른 계절의 달별 · 요일 · 날씨 충격(Q11)
     방문객 버튼은 두지 않고 항상 전체 (내국인·외국인은 칸 안에 따로 표시)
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
    const { SS, YEARS, HEX, VC, fmt, pct, sgn, esc, st, vtl, Q, lines, stack, groups, gbars, svg, tx, gl, H, T, K, so, auto, note, none, rail, ptxt, span, spanYear } = SK;

    const need = S => [
      // 방문객 버튼 없이 항상 전체로 보고, 내국인·외국인은 Q1·Q2 칸 아래 한 줄로 따로 보여 줌
      ...['전체', '내국인', '외국인'].map(v => ['/api/season/offpeak', { visitor_type: v }]),
      ['/api/season/weather-impact', { season: '전체', visitor_type: '내국인' }], ['/api/season/weather-impact', { season: '전체', visitor_type: '외국인' }],
      ['/api/season/weather-impact', { season: S, visitor_type: '내국인' }], ['/api/season/weather-impact', { season: S, visitor_type: '외국인' }]
    ];
    const views = () => [['q', '기관 질문', 'all'], ['flow', '4계절 흐름', 'all'], ['s1', '이 계절 흐름', 's'], ['s2', '이 계절 안에서', 's']];   // 이름 고정(계절 이름을 넣지 않음) → 탭 폭·위치가 안 바뀜
    const opts = v => ({ meta: v === 'q' || v === 'flow' ? '4계절 비교 (위 계절 버튼 = 강조할 계절)' : '위 계절 버튼으로 계절 변경' });

    /* ── 차트 크기 (기준 화면에서 칸 안쪽 크기) ── */
    const W5 = 485, W4 = 378, W9 = 939, HR = 112;
    const DAYS = ['월', '화', '수', '목', '금', '토', '일'], MS = { 봄: [3, 4, 5], 여름: [6, 7, 8], 가을: [9, 10, 11], 겨울: [12, 1, 2] };
    const sp = v => `${v >= 0 ? '+' : ''}${v.toFixed(1)}%p`;

    // 계절별 기간 첫해 → 마지막 해 1일 평균 (전체·내국인·외국인)
    function change(M, s) {
      const [f, l] = span(M, s), a = M.G(f, s), b = M.G(l, s);
      const dom = o => (o.v - o.f) / o.d, fg = o => o.f / o.d;
      return { s, f, l, a: a.pd, b: b.pd, p: pct(b.pd, a.pd), dom: pct(dom(b), dom(a)), fgn: pct(fg(b), fg(a)) };
    }
    const allChange = M => SS.map(s => change(M, s));

    // 계절별 1일 평균 추이 (S = 진하게 볼 계절, null = 4계절 모두)
    const sline = (M, S, w = W9, h = HR) => lines(SS.map(s => ({ key: s, c: HEX[s], pts: M.VY.map(y => { const o = M.G(y, s); return o && { v: o.pd, part: !o.full, tip: `${y} ${s}${o.full ? '' : ' (진행 중·일부)'}\n1일 평균 ${fmt(o.pd)}명\n외국인 ${o.fp.toFixed(1)}%` }; }) })),
      { w, h, yMin: 15000, yMax: 45000, step: 10000, yf: v => (v / 10000).toFixed(1) + '만', labelsFor: S, years: M.VY });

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
    // Q1 연도별 붐비는 달 ÷ 한산한 달 (기간 첫해를 기준선으로, 너무 큰 값은 위를 잘라 숫자로)
    function q1Chart(off, M, w, h) {
      const { ys, f } = offFL(off, M), cap = Math.max(3, Math.ceil(Math.max(...ys.map(y => Math.min(y.peak_low_ratio, 7))))), pad = { l: 30, r: 6, t: 14, b: 16 }, iw = w - pad.l - pad.r, ih = h - pad.t - pad.b, cw = iw / ys.length;
      const Y = v => pad.t + ih - ih * Math.min(v, cap) / cap, bwMax = 46;
      let g = '';
      for (let v = 0; v <= cap; v += 1) g += gl(pad.l, w - pad.r, Y(v)) + tx(pad.l - 4, Y(v) + 4, v + '배', 'end');
      if (f) g += `<line x1="${pad.l}" x2="${w - pad.r}" y1="${Y(f.peak_low_ratio)}" y2="${Y(f.peak_low_ratio)}" stroke="var(--accent)" stroke-dasharray="4 4"/>` + tx(w - pad.r, 9, `- - ${f.year} 기준 ${f.peak_low_ratio.toFixed(2)}배`, 'end', 'fill:var(--accent);font-size:10px');
      ys.forEach((y, i) => {
        const cv = y.year >= 2020 && y.year <= 2022, op = cv ? 0.35 : y.is_partial ? 0.5 : 0.9, bw = Math.min(bwMax, cw * 0.6), x = pad.l + i * cw + (cw - bw) / 2;
        g += `<rect x="${x}" y="${Y(y.peak_low_ratio)}" width="${bw}" height="${Y(0) - Y(y.peak_low_ratio)}" rx="3" fill="#fff" opacity="${op}" data-tip="${esc(`${y.year}${y.is_partial ? ' (1~10월)' : ''}${cv ? ' · 코로나로 감소' : ''}\n최대 ${y.peak_month}월 ÷ 최소 ${y.low_month}월 = ${y.peak_low_ratio}배`)}"/>`;
        g += tx(x + bw / 2, Y(y.peak_low_ratio) - 3, y.peak_low_ratio > cap ? y.peak_low_ratio.toFixed(0) + '↑' : y.peak_low_ratio.toFixed(2), 'middle', 'fill:#fff;font-weight:700;font-size:10px');
        g += tx(x + bw / 2, h - 3, y.year + (cv ? '·코로나' : ''));
      });
      return svg(w, h, g);
    }
    // 외국인 계절 몫 (기간 첫해 → 마지막 해)
    function fgnShare(M) {
      const [f, l] = spanYear(M), o = { f, l };
      [f, l].forEach(y => { const v = s => M.G(y, s).f, t = SS.reduce((a, s) => a + v(s), 0); SS.forEach(s => { (o[s] = o[s] || {})[y] = 100 * v(s) / t; }); });
      return o;
    }

    // Q11 날씨가 나쁜 날 입도객 (내국인·외국인)
    const L11 = { rain: ['비', '1mm↑'], heavy_rain: ['큰비', '30mm↑'], strong_wind: ['강풍', '20m/s↑'], heat: ['폭염', '33℃↑'] };
    function q11(S, col, w, h, row) {
      const d = Q('/api/season/weather-impact', { season: S, visitor_type: '내국인' }), f = Q('/api/season/weather-impact', { season: S, visitor_type: '외국인' });
      if (!d || !f) return { tile: T(col, row, none('Q11')), so: '' };
      const cats = d.conditions.map(c => ({ label: L11[c.condition][0], sub: `${L11[c.condition][1]} · ${c.days}일`, c }));
      const by = (x, k) => x.conditions.find(c => c.condition === k), hv = by(d, 'heavy_rain'), wd = by(d, 'strong_wind'), ht = by(d, 'heat');
      const few = d.conditions.filter(c => c.days < 10).map(c => L11[c.condition][0]);
      const tile = T(col, row, H(`Q11 날씨가 나쁜 날 입도객${S === '전체' ? '' : ` — ${S}`}`, `<span style="color:${VC.내국인}">■</span> 내국인 <span style="color:${VC.외국인}">■</span> 외국인`,
        `그날 입도객 ÷ 같은 연·월·요일 평균 − 1 · 제주 관측소 4곳 · ${d.total_days.toLocaleString()}일${few.length ? ` · ${few.join('·')}은 해당 날이 10일 미만이라 참고만` : ''}`)
        + gbars(cats, [['내국인', d], ['외국인', f]].map(([n, x]) => ({ c: VC[n], vals: x.conditions.map(c => c.vs_expected_pct), tip: (c, v) => `${n} · ${c.c.label}\n평소보다 ${v > 0 ? '+' : ''}${v}% (${c.c.days}일)` })), { w, h }));
      const sotx = so(`큰비 날 내국인 ${hv.vs_expected_pct ?? '-'}%, 강풍 날 ${wd.vs_expected_pct ?? '-'}% → 특보 2~3일 전 실내 관광지·일정 변경 안내, 결항 대비 숙박·렌터카 변경 상품`,
        ht.vs_expected_pct == null ? '폭염(33℃↑) 날은 이 계절에 없어요' : ht.vs_expected_pct > 0 ? `폭염 날 +${ht.vs_expected_pct}%는 여름 성수기와 겹친 결과 (더위가 관광객을 늘린 건 아님)` : `폭염 날 ${ht.vs_expected_pct ?? '-'}%`);
      return { tile, so: sotx };
    }

    // 내국인 · 외국인 따로 보기 (버튼 대신 한 줄)
    function byVt(k, M) {
      if (k === 'q1') {
        const d = Q('/api/season/offpeak', { visitor_type: '내국인' }), f = Q('/api/season/offpeak', { visitor_type: '외국인' });
        if (!d || !f) return '';
        const a = offFL(d, M), b = offFL(f, M);
        return note(`<span style="color:${VC.내국인}">■</span> 내국인 ${a.f.year} ${a.f.peak_low_ratio.toFixed(2)} → ${a.l.year} <b>${a.l.peak_low_ratio.toFixed(2)}배</b> · <span style="color:${VC.외국인}">■</span> 외국인 ${b.f.peak_low_ratio.toFixed(2)} → <b>${b.l.peak_low_ratio.toFixed(2)}배</b>`);
      }
      const c = allChange(M);
      return note(`<span style="color:${VC.내국인}">■</span> 내국인 ${c.map(x => `${x.s} ${sgn(x.dom)}`).join(' · ')}<br><span style="color:${VC.외국인}">■</span> 외국인 ${c.map(x => `${x.s} ${sgn(x.fgn)}`).join(' · ')}`);
    }

    /* ── 보기 1: 기관 질문 · 4계절 ── */
    function viewQ(S, M) {
      const off = Q('/api/season/offpeak', { visitor_type: '전체' });
      if (!off) return [T(12, '1 / 4', none('Q1'))];
      const { f: b, l } = offFL(off, M), fs = fgnShare(M), up = l.peak_low_ratio > b.peak_low_ratio;
      const ch = allChange(M), by = Object.fromEntries(ch.map(x => [x.s, x])), lo = [...ch].sort((a, c) => a.p - c.p)[0];
      const recTxt = lo.p >= 0 ? `가장 덜 늘어난 <b>${lo.s}</b>(${sgn(lo.p)})은 행사·노선·상품으로 수요를 보강할 계절이에요` : `<b>${lo.s}</b>은 ${lo.f} → ${lo.l}에 1일 평균이 ${Math.abs(lo.p).toFixed(1)}% 줄었어요 → 항공 노선·축제 유치 같은 수요 보강 대상`;
      const w11 = q11('전체', 5, W5, HR, '3');
      return [
        K('chart', 'Q1 붐비는 달 ÷ 한산한 달', `${l.peak_low_ratio.toFixed(2)}<small>배</small>`, `${b.year} ${b.peak_low_ratio.toFixed(2)}배 → ${l.year} · 최대 ${l.peak_month}월 / 최소 ${l.low_month}월`, up ? 'up' : 'down'),
        K('up', 'Q2 가장 덜 늘어난 계절', `<span style="color:${HEX[lo.s]}">${lo.s}</span><small>${sgn(lo.p)}</small>`, `1일 평균, 기간 첫해 → 마지막 해 · ${ch.map(x => `${x.s} ${sgn(x.p)}`).join(' · ')}`),
        K('snow', '겨울 비중', `${l.winter_share_pct}<small>%</small>`, `${b.year} ${b.winter_share_pct}% → ${l.year} (${sp(l.winter_share_pct - b.winter_share_pct)})`, l.winter_share_pct < b.winter_share_pct ? 'down' : 'up'),
        K('globe', '외국인 계절 쏠림', `여름 ${fs['여름'][fs.l].toFixed(1)}<small>%</small>`, `외국인 중 여름 몫 ${fs.f} ${fs['여름'][fs.f].toFixed(1)}% → ${fs.l} · 겨울 ${fs['겨울'][fs.f].toFixed(1)} → ${fs['겨울'][fs.l].toFixed(1)}%`),
        T(5, '2', H('Q1 비수기가 깊어지고 있나', '흐린 막대 = 코로나로 감소 · 2026(1~10월)', '해마다 가장 붐비는 달 ÷ 가장 한산한 달 (월 1일 평균 입도객)') + q1Chart(off, M, W5, HR) + byVt('q1', M)),
        T(4, '2', H('Q2 계절별 1일 평균 변화', '0 = 기간 첫해와 같음', '그 계절 기간 첫해 → 마지막 해 (석 달이 다 있는 계절, 겨울 = 12월이 속한 해)')
          + gbars(SS.map(s => ({ label: s, on: s === S, sub: `${by[s].f} → ${by[s].l}` })),
            [{ c: '#fff', vals: SS.map(s => +by[s].p.toFixed(1)), tip: (c, v) => `${c.label} ${by[c.label].f} → ${by[c.label].l}\n1일 평균 ${fmt(by[c.label].a)} → ${fmt(by[c.label].b)}명\n${sgn(v)}` }], { w: W4, h: HR }) + byVt('q2', M)),
        rail(so(`성수기·비수기 차이가 ${b.year} ${b.peak_low_ratio.toFixed(2)}배 → ${l.year} ${l.peak_low_ratio.toFixed(2)}배로 ${up ? '<b>커졌어요</b>. 가장 한산한 ' + l.low_month + '월에 맞춘 상품·행사·홍보를 먼저 검토할 만해요' : '줄었어요. 비수기 대책의 효과인지 원인을 함께 확인해요'}.`,
          recTxt + '.', `외국인 중 여름 몫 ${fs.f} ${fs['여름'][fs.f].toFixed(1)} → ${fs.l} ${fs['여름'][fs.l].toFixed(1)}%, 겨울 ${fs['겨울'][fs.f].toFixed(1)} → ${fs['겨울'][fs.l].toFixed(1)}% → ${fs['겨울'][fs.l] < fs['겨울'][fs.f] ? '겨울 외국인 노선·상품 보강' : '겨울 외국인 수요가 늘고 있어요'}.`) + w11.so),
        w11.tile,
        T(4, '3', H('계절별 1일 평균 — 첫해 vs 마지막 해', `<span style="opacity:.55">■</span> 첫해 ■ 마지막 해`, '분석 기간 안에서 석 달이 다 있는 그 계절의 첫해·마지막 해')
          + groups(SS.map(s => ({ label: `${s} ${String(by[s].f).slice(2)}→${String(by[s].l).slice(2)}` })), [
            { name: '첫해', c: '#fff', op: 0.45, vals: SS.map(s => by[s].a) }, { name: '마지막 해', c: '#fff', vals: SS.map(s => by[s].b) }],
            { w: W4, h: HR - 14, tip: (c, se, v) => `${c.label} · ${se.name}\n1일 평균 ${fmt(v)}명` })
          + note(`가장 많이 늘어난 계절: ${[...ch].sort((a, c) => c.p - a.p).map(x => `${x.s} ${sgn(x.p)}`).join(' · ')}`))
      ];
    }

    /* ── 보기 2: 흐름 · 4계절 ── */
    function viewFlow(S, M) {
      const rec = SS.map(s => ({ s, v: M.avgPd(s, M.R0, M.R1) })).sort((a, b) => b.v - a.v);
      const yrs = M.VY.filter(y => SS.every(s => M.full(y, s)));
      const [f, l] = spanYear(M), shf = Object.fromEntries(SS.map(s => [s, M.share(f, s)])), shl = Object.fromEntries(SS.map(s => [s, M.share(l, s)]));
      const big = SS.map(s => ({ s, d: shl[s] - shf[s] })).sort((a, b) => Math.abs(b.d) - Math.abs(a.d))[0];
      const ch = allChange(M).sort((a, b) => b.p - a.p), m12 = month12(M, W4, HR);
      const Wt = M.D.weather, PT = ptxt(M);
      return [
        K('up', '가장 붐비는 계절', `<span style="color:${HEX[rec[0].s]}">${rec[0].s}</span><small>${fmt(rec[0].v)}명/일</small>`, `${PT} 계절별 1일 평균 1위`),
        K('cal', '가장 한산한 계절', `<span style="color:${HEX[rec[3].s]}">${rec[3].s}</span><small>${fmt(rec[3].v)}명/일</small>`, `가장 붐비는 계절과 ${(rec[0].v / rec[3].v).toFixed(2)}배 차이`),
        K('chart', '1년 중 비중이 가장 크게 변한 계절', `${big.s} <small>${sp(big.d)}</small>`, `계절연도 ${f} ${shf[big.s].toFixed(1)}% → ${l} ${shl[big.s].toFixed(1)}%`),
        K('grid', '가장 많이 늘어난 계절', `${ch[0].s} <small>${sgn(ch[0].p)}</small>`, `1일 평균 ${ch[0].f} → ${ch[0].l} · 가장 적게 ${ch[3].s} ${sgn(ch[3].p)}`),
        T(9, '2', H(`A-1 계절별 1일 평균 입도객 추이 (${ptxt(M)})`, '빈 점 = 진행 중 (2026 가을은 9~10월)', '계절연도 기준 (겨울 = 12월이 속한 해, 2024 겨울 = 2024.12~2025.02)') + sline(M, S)),
        rail(auto('언제 오나 — 자동 요약 (전체)', [
          `${PT} 가장 붐비는 계절은 <b>${rec[0].s}</b>(${fmt(rec[0].v)}명/일), 가장 한산한 계절은 <b>${rec[3].s}</b>(${fmt(rec[3].v)}명/일)로 ${(rec[0].v / rec[3].v).toFixed(2)}배 차이`,
          `1년(계절연도) 중 비중은 ${f} → ${l}에 ${SS.map(s => `${s} ${sp(shl[s] - shf[s])}`).join(', ')}`,
          `기간 첫해 → 마지막 해 1일 평균은 ${ch[0].s}(${sgn(ch[0].p)})가 가장 많이, ${ch[3].s}(${sgn(ch[3].p)})가 가장 적게 늘어남`])
          + note(`<b>날씨 (${PT} 평균)</b><br>${SS.map(s => Wt[s] ? `${s} ${Wt[s].temp}℃ · 월 ${Wt[s].rain}mm` : `${s} -`).join('<br>')}`)),
        T(5, '3', H('A-2 1년 중 계절 비중 추이', '그해 입도객 중 각 계절의 몫 (%) · 회색 = 코로나로 감소') + stack(yrs.map(y => ({ label: String(y), covid: y >= 2020 && y <= 2022, v: Object.fromEntries(SS.map(s => [s, M.G(y, s).v])) })), SS, SS.map(s => HEX[s]), { w: W5, h: HR + 10, tipOf: (c, k, v) => `${c.label} ${k}\n1년 중 ${v.toFixed(1)}%` })),
        T(4, '3', H('A-3 1년 달력 — 월별 1일 평균', `<span style="color:#fff">━</span> ${m12.l} · <span style="color:rgba(255,255,255,.5)">━</span> ${m12.f}`, '계절연도 기준 첫해 vs 마지막 해 · 배경색 = 계절') + m12.svg)
      ];
    }

    /* ── 보기 3: ○ 흐름 ── */
    function viewS1(S, M) {
      const c = change(M, S), ly = c.l, o = M.G(ly, S), p = M.G(ly - 1, S);
      const [yf, yl] = spanYear(M), sh = M.share(yl, S), shf = M.share(yf, S);
      const rank = [...SS].sort((a, b) => M.G(span(M, b)[1], b).pd - M.G(span(M, a)[1], a).pd).indexOf(S) + 1;
      const all = allChange(M).sort((a, b) => a.p - b.p), ord = all.findIndex(x => x.s === S);
      const wk = M.D.weekday[S], best = bestMonth(M, S, MS[S]);
      const yrs = YEARS.filter(y => y >= M.R0 && y <= M.R1 && M.G(y, S));
      return [
        K('users', `${ly} ${S} 1일 평균`, `${fmt(o.pd)}<small>명</small>`, `4계절 중 ${rank}위 · 외국인 ${o.fp.toFixed(1)}%`),
        K('arrow', '전년 같은 계절 대비', p ? sgn(pct(o.pd, p.pd)) : '-', p ? `${ly - 1} ${S} ${fmt(p.pd)}명` : '', p && pct(o.pd, p.pd) >= 0 ? 'up' : 'down'),
        K('up', '기간 첫해 대비', sgn(c.p), `${c.f} ${S} ${fmt(c.a)}명 → ${ly}`, c.p >= 0 ? 'up' : 'down'),
        K('chart', `1년 중 ${S} 비중 (${yl})`, `${sh.toFixed(1)}<small>%</small>`, `${yf} ${shf.toFixed(1)}% → ${sp(sh - shf)}`),
        T(9, '2', H(`A-1 ${S} 1일 평균 입도객 추이`, '빈 점 = 진행 중 · 회색 = 코로나로 감소', `${S}만 진하게 · 다른 계절은 흐리게 비교`) + sline(M, S)),
        rail(so(`${S}은 ${c.f} → ${c.l} 1일 평균 <b>${sgn(c.p)}</b> (내국인 ${sgn(c.dom)} · 외국인 ${sgn(c.fgn)}, 네 계절 중 ${['가장 적게', '두 번째로 적게', '두 번째로 많이', '가장 많이'][ord]} 늘어남)${c.p < 0 ? ' → 이 계절 수요 보강(행사·노선·상품)이 우선 과제' : ''}.`)
          + auto(`언제 오나 — 자동 요약 (${S})`, [
            `${ly} ${S} 1일 평균 <b>${fmt(o.pd)}명</b> — 전년 대비 ${p ? sgn(pct(o.pd, p.pd)) : '-'}, 기간 첫해(${c.f}) 대비 ${sgn(c.p)}`,
            `${S} 안에서는 <b>${best[0].m}월</b>이 가장 붐비고, 요일로는 <b>${DAYS[wk.indexOf(Math.max(...wk))]}요일</b>에 몰림`,
            `1년 중 ${S} 비중은 ${yf} ${shf.toFixed(1)}% → ${yl} ${sh.toFixed(1)}%로 ${sh >= shf ? '커짐' : '작아짐'}`])),
        T(5, '3', H(`A-4 1년 중 ${S} 비중 추이`, '', `그해 입도객 중 ${S}이 차지한 몫`) + lines([{ key: S, c: HEX[S], pts: M.VY.map(y => { const v = M.share(y, S); return v == null ? null : { v, tip: `${y} ${S}\n1년 중 ${v.toFixed(1)}%` }; }) }], { w: W5, h: HR, yMin: 15, yMax: 35, step: 5, yf: v => v + '%', pf: v => v.toFixed(1), labelsFor: S, years: M.VY })),
        T(4, '3', H(`A-5 ${S} 내국인 · 외국인 (기간 안)`, `<span style="color:${VC.내국인}">■</span> 내국인 <span style="color:${VC.외국인}">■</span> 외국인`, '계절연도별 1일 평균 입도객')
          + groups(yrs.map(y => ({ label: String(y).slice(2) + (M.full(y, S) ? '' : '*') })), [
            { name: '내국인', c: VC.내국인, vals: yrs.map(y => { const g = M.G(y, S); return (g.v - g.f) / g.d; }) },
            { name: '외국인', c: VC.외국인, vals: yrs.map(y => { const g = M.G(y, S); return g.f / g.d; }) }],
            { w: W4, h: HR - 14, tip: (cc, se, v) => `20${cc.label} ${S} · ${se.name}\n1일 평균 ${fmt(v)}명` })
          + note(`* = 진행 중(석 달이 다 차지 않음) · 외국인 비중 ${c.f} ${M.G(c.f, S).fp.toFixed(1)}% → ${ly} ${o.fp.toFixed(1)}%`))
      ];
    }
    function bestMonth(M, S, ms) {
      const mrow = (sy, m) => M.MON.find(r => r.sy === sy && r.m === m);
      const yrs = YEARS.filter(y => y >= M.R0 && y <= M.R1);
      return ms.map(m => { const xs = yrs.filter(y => mrow(y, m)); return { m, v: xs.reduce((a, y) => a + mrow(y, m).pd, 0) / xs.length }; }).sort((a, b) => b.v - a.v);
    }

    /* ── 보기 4: ○ 안에서 ── */
    function viewS2(S, M) {
      const ms = MS[S];
      const mrow = (sy, m) => M.MON.find(r => r.sy === sy && r.m === m);
      const yrs = M.VY.filter(y => ms.some(m => mrow(y, m)));
      const wk = M.D.weekday[S], best = bestMonth(M, S, ms), Wt = M.D.weather[S] || {}, PT = ptxt(M);
      const w11 = q11(S, 9, W9, HR, '3');
      const mx = DAYS[wk.indexOf(Math.max(...wk))], mn = DAYS[wk.indexOf(Math.min(...wk))];
      return [
        K('therm', `${S} 평균기온`, `${Wt.temp ?? '-'}<small>℃</small>`, `${PT} · 제주 관측소 4곳 평균`),
        K('rain', `${S} 월 강수량`, `${Wt.rain ?? '-'}<small>mm</small>`, `월 강수일수 ${Wt.rain_days ?? '-'}일`),
        K('cal', `${S} 가장 붐비는 달`, `${best[0].m}<small>월</small>`, `${PT} ${fmt(best[0].v)}명/일`),
        K('users', '가장 많은 요일', `${mx}<small>요일</small>`, `${Math.max(...wk)} · 가장 적은 요일 ${mn}(${Math.min(...wk)})`),
        T(5, '2', H(`A-2 ${S} 안에서 — 월별 1일 평균`, `${ms.map((m, j) => `${m}월 ${['연함', '중간', '진함'][j]}`).join(' · ')}`, `${ms.map(m => m + '월').join('·')}을 계절연도마다 나란히 (겨울 1·2월 = 다음 해 1·2월) · 회색 = 코로나로 감소`)
          + groups(yrs.map(y => ({ label: String(y).slice(2), covid: y >= 2020 && y <= 2022 })), ms.map((m, j) => ({ name: m + '월', c: HEX[S], op: [0.4, 0.65, 1][j], vals: yrs.map(y => (mrow(y, m) ? mrow(y, m).pd : null)) })), { w: W5, h: HR, tip: (c, s, v) => `20${c.label} ${S} · ${s.name}\n1일 평균 ${fmt(v)}명` })),
        T(4, '2', H(`A-3 ${S} 요일 패턴`, '100 = 평균', `요일별 1일 평균 ÷ ${S} 전체 평균 × 100 (코로나 기간 제외)`)
          + groups(DAYS.map(d => ({ label: d })), [{ name: '지수', c: HEX[S], vals: wk }], { w: W4, h: HR, yf: v => v.toFixed(0), tip: (c, s, v) => `${S} ${c.label}요일\n평균 대비 ${v}` })),
        rail(w11.so + note(`가장 붐비는 달 <b>${best[0].m}월</b> (${fmt(best[0].v)}명/일) · 가장 많은 요일 <b>${mx}</b>(${Math.max(...wk)}) · 가장 적은 요일 <b>${mn}</b>(${Math.min(...wk)})`)),
        w11.tile
      ];
    }

    SK.page('when', {
      need, views, opts,
      tiles: (v, S, M) => (v === 'q' ? viewQ : v === 'flow' ? viewFlow : v === 's1' ? viewS1 : viewS2)(S, M)
    });
  }
})();
