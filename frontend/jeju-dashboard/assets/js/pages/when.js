/* ─────────────────────────────────────────────────────────────
   언제 왐서 (when.html) — 담당: 최글라라
   · 2026-12-17 최글라라: 홍미경 님 와이어프레임 톤(유리 패널·흰 글자·한 화면 고정)은 그대로 두고,
     내용을 최글라라 v3 기관용 '언제 오나'(dashboard/season/v3.html)의 구성·문장으로 바꿈.
     v3 칸이 많아서 패널 안에 '보기' 탭 4개로 나눔 (오른쪽 위 버튼, 이름·폭 고정)
       기관 질문     Q1 비수기 · Q2 회복(+내·외국인 한 줄) · Q11 날씨 충격 · 코로나 구간 비교 + 그래서
       4계절 흐름    계절별 1일 평균 추이 · 1년 중 계절 비중 · 1년 달력 + 자동 요약
       이 계절 흐름  고른 계절의 추이 · 1년 중 비중 · 코로나 구간 + 그래서
       이 계절 안에서 고른 계절의 달별 · 요일 · 날씨 충격(Q11)
     방문객 버튼은 두지 않고 항상 전체 (내국인·외국인은 칸 안에 따로 표시)
     오른쪽 칸 맨 아래 = AI 인사이트 자리 (표시만, 팀 토큰 규칙 정한 뒤 /api/season/insight 연결)
   · 데이터: 팀 백엔드 /api/season/*  (backend/app/routers/season_trend.py, 명세 docs/04_API_명세.md)
       /when · /offpeak(Q1) · /recovery(Q2) · /weather-impact(Q11)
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
    const { SS, YEARS, B, SB, PR, PERIODS, HEX, VC, fmt, pct, sgn, esc, st, vtl, Q, lines, stack, groups, gbars, svg, tx, gl, H, T, K, so, auto, note, none, rail } = SK;

    const need = S => [
      // 방문객 버튼 없이 항상 전체로 보고, 내국인·외국인은 Q1·Q2 칸 아래 한 줄로 따로 보여 줌
      ...['전체', '내국인', '외국인'].flatMap(v => [['/api/season/offpeak', { visitor_type: v }], ['/api/season/recovery', { season: '전체', visitor_type: v }]]),
      ['/api/season/weather-impact', { season: '전체', visitor_type: '내국인' }], ['/api/season/weather-impact', { season: '전체', visitor_type: '외국인' }],
      ['/api/season/weather-impact', { season: S, visitor_type: '내국인' }], ['/api/season/weather-impact', { season: S, visitor_type: '외국인' }]
    ];
    const views = () => [['q', '기관 질문', 'all'], ['flow', '4계절 흐름', 'all'], ['s1', '이 계절 흐름', 's'], ['s2', '이 계절 안에서', 's']];   // 이름 고정(계절 이름을 넣지 않음) → 탭 폭·위치가 안 바뀜
    const opts = v => ({ covid: true, meta: v === 'q' || v === 'flow' ? '4계절 비교 (위 계절 버튼 = 강조할 계절)' : '위 계절 버튼으로 계절 변경' });

    /* ── 차트 크기 (기준 화면에서 칸 안쪽 크기) ── */
    const W5 = 485, W4 = 378, W9 = 939, HR = 112;

    // 계절별 1일 평균 추이 (S = 진하게 볼 계절, null = 4계절 모두)
    const sline = (M, S, w = W9, h = HR) => lines(SS.map(s => ({ key: s, c: HEX[s], pts: YEARS.map(y => { const o = M.G(y, s); return o && { v: o.pd, part: !o.full, tip: `${y} ${s}${o.full ? '' : ' (진행 중·일부)'}\n1일 평균 ${fmt(o.pd)}명\n외국인 ${o.fp.toFixed(1)}%` }; }) })),
      { w, h, yMin: 15000, yMax: 45000, step: 10000, yf: v => (v / 10000).toFixed(1) + '만', labelsFor: S });

    // 1년 달력 — 월별 1일 평균 (코로나 전 vs 최근)
    function month12(M, w, h) {
      const per = (y0, y1) => Array.from({ length: 12 }, (_, i) => { const xs = M.MON.filter(r => r.m === i + 1 && r.y >= y0 && r.y <= y1); return xs.reduce((a, r) => a + r.dom + r.fgn, 0) / xs.reduce((a, r) => a + r.days, 0); });
      const a = per(2018, 2019), b = per(M.R0, M.R1), pad = { l: 36, r: 6, t: 8, b: 16 }, iw = w - pad.l - pad.r, ih = h - pad.t - pad.b, bw = iw / 12;
      const yMin = 25000, yMax = 50000, Y = v => pad.t + ih - ih * (v - yMin) / (yMax - yMin), X = i => pad.l + bw / 2 + i * bw;
      let g = '';
      for (let i = 0; i < 12; i++) g += `<rect x="${pad.l + i * bw}" y="${pad.t}" width="${bw}" height="${ih}" fill="${HEX[SK.seasonOf(i + 1)]}" opacity="0.1"/>`;
      [25000, 37500, 50000].forEach(v => { g += gl(pad.l, w - pad.r, Y(v)) + tx(pad.l - 4, Y(v) + 4, (v / 10000).toFixed(1) + '만', 'end'); });
      [[a, 'rgba(255,255,255,.5)', 1.6, '코로나 전 2018~19'], [b, '#fff', 2.6, `최근 ${M.RL}`]].forEach(([v, c, sw, lab]) => {
        g += `<path d="${v.map((y, i) => (i ? 'L' : 'M') + X(i) + ',' + Y(y)).join('')}" fill="none" stroke="${c}" stroke-width="${sw}"/>`;
        v.forEach((y, i) => { g += `<circle cx="${X(i)}" cy="${Y(y)}" r="3" fill="${c}" data-tip="${i + 1}월 · ${lab}\n1일 평균 ${fmt(y)}명"/>`; });
      });
      for (let i = 0; i < 12; i++) g += tx(X(i), h - 3, (i + 1) + '월');
      return svg(w, h, g);
    }
    // Q1 연도별 붐비는 달 ÷ 한산한 달 (코로나 해 흐리게, 너무 큰 값은 위를 잘라 숫자로)
    function q1Chart(off, w, h) {
      const ys = off.years, cap = st.vt === '외국인' ? 7 : 3, pad = { l: 30, r: 6, t: 14, b: 16 }, iw = w - pad.l - pad.r, ih = h - pad.t - pad.b, cw = iw / ys.length;
      const Y = v => pad.t + ih - ih * Math.min(v, cap) / cap;
      let g = '';
      for (let v = 0; v <= cap; v += 1) g += gl(pad.l, w - pad.r, Y(v)) + tx(pad.l - 4, Y(v) + 4, v + '배', 'end');
      if (off.base) g += `<line x1="${pad.l}" x2="${w - pad.r}" y1="${Y(off.base.peak_low_ratio)}" y2="${Y(off.base.peak_low_ratio)}" stroke="var(--accent)" stroke-dasharray="4 4"/>` + tx(w - pad.r, 9, `- - 2019 기준 ${off.base.peak_low_ratio.toFixed(2)}배`, 'end', 'fill:var(--accent);font-size:10px');
      ys.forEach((y, i) => {
        const cv = y.year >= 2020 && y.year <= 2022, op = cv ? 0.3 : y.is_partial ? 0.5 : 0.9, x = pad.l + i * cw + cw * 0.2, bw = cw * 0.6;
        g += `<rect x="${x}" y="${Y(y.peak_low_ratio)}" width="${bw}" height="${Y(0) - Y(y.peak_low_ratio)}" rx="3" fill="${st.vt === '외국인' ? VC['외국인'] : '#fff'}" opacity="${op}" data-tip="${esc(`${y.year}${y.is_partial ? ' (1~10월)' : ''}${cv ? ' · 코로나' : ''}\n최대 ${y.peak_month}월 ÷ 최소 ${y.low_month}월 = ${y.peak_low_ratio}배`)}"/>`;
        g += tx(x + bw / 2, Y(y.peak_low_ratio) - 3, y.peak_low_ratio > cap ? y.peak_low_ratio.toFixed(0) + '↑' : y.peak_low_ratio.toFixed(2), 'middle', 'fill:#fff;font-weight:700;font-size:10px');
        g += tx(x + bw / 2, h - 3, y.year);
      });
      return svg(w, h, g);
    }
    // 외국인 계절 몫 (2018 → 2025)
    const fgnShare = M => { const o = {}; [SB, 2025].forEach(y => { const v = s => M.MON.filter(r => r.sy === y && r.s === s).reduce((a, r) => a + r.fgn, 0), t = SS.reduce((a, s) => a + v(s), 0); SS.forEach(s => { (o[s] = o[s] || {})[y] = 100 * v(s) / t; }); }); return o; };

    // Q11 날씨가 나쁜 날 입도객 (내국인·외국인)
    const L11 = { rain: ['비', '1mm↑'], heavy_rain: ['큰비', '30mm↑'], strong_wind: ['강풍', '20m/s↑'], heat: ['폭염', '33℃↑'] };
    function q11(S, col, w, h, row) {
      const d = Q('/api/season/weather-impact', { season: S, visitor_type: '내국인' }), f = Q('/api/season/weather-impact', { season: S, visitor_type: '외국인' });
      if (!d || !f) return { tile: T(col, row, none('Q11')), so: '' };
      const cats = d.conditions.map(c => ({ label: L11[c.condition][0], sub: `${L11[c.condition][1]} · ${c.days}일`, c }));
      const by = (x, k) => x.conditions.find(c => c.condition === k), hv = by(d, 'heavy_rain'), wd = by(d, 'strong_wind'), ht = by(d, 'heat');
      const few = d.conditions.filter(c => c.days < 10).map(c => L11[c.condition][0]);
      const tile = T(col, row, H(`Q11 날씨가 나쁜 날 입도객${S === '전체' ? '' : ` — ${S}`}`, `<span style="color:${VC.내국인}">■</span> 내국인 <span style="color:${VC.외국인}">■</span> 외국인`,
        `그날 입도객 ÷ 같은 연·월·요일 평균 − 1 · 코로나 구간 제외 · 제주 관측소 4곳 · ${d.total_days.toLocaleString()}일${few.length ? ` · ${few.join('·')}은 해당 날이 10일 미만이라 참고만` : ''}`)
        + gbars(cats, [['내국인', d], ['외국인', f]].map(([n, x]) => ({ c: VC[n], vals: x.conditions.map(c => c.vs_expected_pct), tip: (c, v) => `${n} · ${c.c.label}\n평소보다 ${v > 0 ? '+' : ''}${v}% (${c.c.days}일)` })), { w, h }));
      const sotx = so(`큰비 날 내국인 ${hv.vs_expected_pct ?? '-'}%, 강풍 날 ${wd.vs_expected_pct ?? '-'}% → 특보 2~3일 전 실내 관광지·일정 변경 안내, 결항 대비 숙박·렌터카 변경 상품`,
        ht.vs_expected_pct == null ? '폭염(33℃↑) 날은 이 계절에 없어요' : ht.vs_expected_pct > 0 ? `폭염 날 +${ht.vs_expected_pct}%는 여름 성수기와 겹친 결과 (더위가 관광객을 늘린 건 아님)` : `폭염 날 ${ht.vs_expected_pct ?? '-'}%`);
      return { tile, so: sotx };
    }

    // 내국인 · 외국인 따로 보기 (버튼 대신 한 줄)
    function byVt(k) {
      const g = v => k === 'q1' ? Q('/api/season/offpeak', { visitor_type: v }) : Q('/api/season/recovery', { season: '전체', visitor_type: v });
      const d = g('내국인'), f = g('외국인');
      if (!d || !f) return '';
      if (k === 'q1') return note(`<span style="color:${VC.내국인}">■</span> 내국인 2019 ${d.base.peak_low_ratio.toFixed(2)} → ${d.latest.year} <b>${d.latest.peak_low_ratio.toFixed(2)}배</b> · <span style="color:${VC.외국인}">■</span> 외국인 ${f.base.peak_low_ratio.toFixed(2)} → <b>${f.latest.peak_low_ratio.toFixed(2)}배</b>`);
      const r = x => SS.map(s => `${s} ${x.seasons.find(o => o.season === s).recovery_pct.toFixed(0)}`).join(' · ');
      return note(`회복률(코로나 전 = 100) <span style="color:${VC.내국인}">■</span> 내국인 ${r(d)}<br><span style="color:${VC.외국인}">■</span> 외국인 ${r(f)}`);
    }

    /* ── 보기 1: 기관 질문 · 4계절 ── */
    function viewQ(S, M) {
      const off = Q('/api/season/offpeak', { visitor_type: st.vt }), rc = Q('/api/season/recovery', { season: '전체', visitor_type: st.vt });
      if (!off || !rc) return [T(12, '1 / 4', none('Q1·Q2'))];
      const b = off.base, l = off.latest, sl = rc.seasons[0], fs = fgnShare(M), up = off.ratio_change > 0;
      const by = Object.fromEntries(rc.seasons.map(x => [x.season, x]));
      const recTxt = sl.recovery_pct >= 100 ? `${sl.season}은 코로나 전보다 ${(sl.recovery_pct - 100).toFixed(0)}% 많지만 네 계절 중 늘어난 폭이 가장 작아요` : `회복이 가장 늦은 <b>${sl.season}</b>(코로나 전의 ${sl.recovery_pct.toFixed(0)}%)은 항공 노선·축제 유치 같은 수요 보강 대상이에요`;
      const rec2 = SS.map(s => ({ s, r: M.avgPd(s, 2023, 2026) / M.avgPd(s, 2018, B(s)) * 100 })).sort((a, c) => c.r - a.r);
      const per = PERIODS.map(([lab]) => ({ label: lab, covid: lab === '코로나' }));
      const w11 = q11('전체', 5, W5, HR, '3');
      return [
        K('chart', `Q1 붐비는 달 ÷ 한산한 달${vtl()}`, `${l.peak_low_ratio.toFixed(2)}<small>배</small>`, `2019 ${b.peak_low_ratio.toFixed(2)}배 → ${l.year} · 최대 ${l.peak_month}월 / 최소 ${l.low_month}월`, up ? 'up' : 'down'),
        K('up', `Q2 회복이 가장 늦은 계절${vtl()}`, `<span style="color:${HEX[sl.season]}">${sl.season}</span><small>${sl.recovery_pct.toFixed(0)}%</small>`, `코로나 전 = 100 (겨울은 2018 겨울) · ${rc.seasons.map(x => `${x.season} ${x.recovery_pct.toFixed(0)}`).join(' · ')}`),
        K('snow', `겨울 비중${vtl()}`, `${l.winter_share_pct}<small>%</small>`, `2019 ${b.winter_share_pct}% → ${l.year} (${(l.winter_share_pct - b.winter_share_pct >= 0 ? '+' : '')}${(l.winter_share_pct - b.winter_share_pct).toFixed(1)}%p)`, l.winter_share_pct < b.winter_share_pct ? 'down' : 'up'),
        K('globe', '외국인 계절 쏠림', `여름 ${fs['여름'][2025].toFixed(1)}<small>%</small>`, `외국인 중 여름 몫 ${SB} ${fs['여름'][SB].toFixed(1)}% → 2025 · 겨울 ${fs['겨울'][SB].toFixed(1)} → ${fs['겨울'][2025].toFixed(1)}%`),
        T(5, '2', H(`Q1 비수기가 깊어지고 있나${vtl()}`, '흐린 막대 = 코로나 · 2026(1~10월)', '해마다 가장 붐비는 달 ÷ 가장 한산한 달 (월 1일 평균 입도객)') + q1Chart(off, W5, HR) + byVt('q1')),
        T(4, '2', H(`Q2 코로나 전 대비 계절별 회복${vtl()}`, '0 = 코로나 전 수준', '최근 완전한 계절 1일 평균 ÷ 코로나 전 같은 계절 − 100 (겨울은 2018 겨울)')
          + gbars(SS.map(s => ({ label: s, on: s === S, sub: `${by[s].latest_season_year} vs ${by[s].base_season_year}` })),
            [{ c: st.vt === '외국인' ? VC['외국인'] : '#fff', vals: SS.map(s => +(by[s].recovery_pct - 100).toFixed(1)), tip: (c, v) => `${by[c.label].latest_season_year} ${c.label}${vtl()}\n1일 평균 ${fmt(by[c.label].per_day)}명 · 코로나 전 ${fmt(by[c.label].base_per_day)}명\n회복률 ${by[c.label].recovery_pct}%` }], { w: W4, h: HR }) + byVt('q2')),
        rail(so(`성수기·비수기 차이가 2019 ${b.peak_low_ratio.toFixed(2)}배 → ${l.year} ${l.peak_low_ratio.toFixed(2)}배로 ${up ? '<b>커졌어요</b>. 가장 한산한 ' + l.low_month + '월에 맞춘 상품·행사·홍보를 먼저 검토할 만해요' : '줄었어요. 비수기 대책의 효과인지 원인을 함께 확인해요'}.`,
          recTxt + '.', `외국인은 여름 쏠림이 커지고(${fs['여름'][SB].toFixed(1)} → ${fs['여름'][2025].toFixed(1)}%) 겨울 몫이 줄었어요 → 겨울 외국인 노선·상품 보강.`) + w11.so),
        w11.tile,
        T(4, '3', H('코로나 전 · 코로나 · 회복기', '계절별 1일 평균', '코로나 전 2018~19 / 코로나 2020~22 / 회복기 2023~26 (겨울은 코로나 전 2018 / 코로나 2019~22)')
          + groups(per, SS.map(s => ({ name: s, c: HEX[s], vals: PR(s).map(([, a, c]) => M.avgPd(s, a, c)) })), { w: W4, h: HR - 14, tip: (c, s, v) => `${c.label} · ${s.name}\n1일 평균 ${fmt(v)}명` })
          + note(`회복률(회복기 ÷ 코로나 전): ${rec2.map(x => `${x.s} ${x.r.toFixed(0)}%`).join(' · ')}`))
      ];
    }

    /* ── 보기 2: 흐름 · 4계절 ── */
    function viewFlow(S, M) {
      const rec = SS.map(s => ({ s, v: M.avgPd(s, M.R0, M.R1) })).sort((a, b) => b.v - a.v);
      const yrs = YEARS.filter(y => SS.every(s => M.full(y, s)));
      const sh19 = Object.fromEntries(SS.map(s => [s, M.share(SB, s)])), sh25 = Object.fromEntries(SS.map(s => [s, M.share(2025, s)]));
      const big = SS.map(s => ({ s, d: sh25[s] - sh19[s] })).sort((a, b) => Math.abs(b.d) - Math.abs(a.d))[0];
      const rec2 = SS.map(s => ({ s, r: M.avgPd(s, 2023, 2026) / M.avgPd(s, 2018, B(s)) * 100 })).sort((a, b) => b.r - a.r);
      const Wt = M.D.weather;
      return [
        K('up', `가장 붐비는 계절 (${M.RL})`, `<span style="color:${HEX[rec[0].s]}">${rec[0].s}</span><small>${fmt(rec[0].v)}명/일</small>`, `최근 3년 계절별 1일 평균 1위`),
        K('cal', '가장 한산한 계절', `<span style="color:${HEX[rec[3].s]}">${rec[3].s}</span><small>${fmt(rec[3].v)}명/일</small>`, `가장 붐비는 계절과 ${(rec[0].v / rec[3].v).toFixed(2)}배 차이`),
        K('chart', '1년 중 비중이 가장 크게 변한 계절', `${big.s} <small>${big.d >= 0 ? '+' : ''}${big.d.toFixed(1)}%p</small>`, `계절연도 ${SB} ${sh19[big.s].toFixed(1)}% → 2025 ${sh25[big.s].toFixed(1)}%`),
        K('grid', '회복률 (회복기 ÷ 코로나 전)', `${rec2[0].s} ${rec2[0].r.toFixed(0)}<small>%</small>`, `가장 높음 · 가장 낮음 ${rec2[3].s} ${rec2[3].r.toFixed(0)}%`),
        T(9, '2', H('A-1 계절별 1일 평균 입도객 추이', '빈 점 = 진행 중 (2026 가을은 9~10월)', '계절연도 기준 (겨울 = 12월이 속한 해, 2024 겨울 = 2024.12~2025.02)') + sline(M, S)),
        rail(auto('언제 오나 — 자동 요약 (전체)', [
          `최근 3년(${M.RL}) 가장 붐비는 계절은 <b>${rec[0].s}</b>(${fmt(rec[0].v)}명/일), 가장 한산한 계절은 <b>${rec[3].s}</b>(${fmt(rec[3].v)}명/일)로 ${(rec[0].v / rec[3].v).toFixed(2)}배 차이`,
          `1년(계절연도) 중 비중은 2018 → 2025에 ${SS.map(s => `${s} ${(sh25[s] - sh19[s] >= 0 ? '+' : '')}${(sh25[s] - sh19[s]).toFixed(1)}%p`).join(', ')}`,
          `코로나 전 대비 회복률은 ${rec2[0].s}(${rec2[0].r.toFixed(0)}%)가 가장 높고 ${rec2[3].s}(${rec2[3].r.toFixed(0)}%)가 가장 낮음`])
          + note(`<b>날씨 (${M.RL} 평균)</b><br>${SS.map(s => `${s} ${Wt[s].temp}℃ · 월 ${Wt[s].rain}mm`).join('<br>')}`)),
        T(5, '3', H('A-2 1년 중 계절 비중 추이', '그해 입도객 중 각 계절의 몫 (%)') + stack(yrs.map(y => ({ label: String(y), covid: y >= 2020 && y <= 2022, v: Object.fromEntries(SS.map(s => [s, M.G(y, s).v])) })), SS, SS.map(s => HEX[s]), { w: W5, h: HR + 10, tipOf: (c, k, v) => `${c.label} ${k}\n1년 중 ${v.toFixed(1)}%` })),
        T(4, '3', H('A-3 1년 달력 — 월별 1일 평균', `<span style="color:#fff">━</span> 최근 ${M.RL} · <span style="color:rgba(255,255,255,.5)">━</span> 코로나 전 2018~19`, '배경색 = 계절') + month12(M, W4, HR))
      ];
    }

    /* ── 보기 3: ○ 흐름 ── */
    function viewS1(S, M) {
      const ly = M.lastFull(S), o = M.G(ly, S), p = M.G(ly - 1, S), b = M.G(B(S), S), sh = M.share(2025, S), sh19 = M.share(SB, S);
      const rank = [...SS].sort((a, c) => M.G(M.lastFull(c), c).pd - M.G(M.lastFull(a), a).pd).indexOf(S) + 1;
      const per = PR(S).map(([lab]) => ({ label: lab, covid: lab === '코로나' }));
      const rc = Q('/api/season/recovery', { season: '전체', visitor_type: st.vt }), x = rc && rc.seasons.find(r => r.season === S);
      const ms = { 봄: [3, 4, 5], 여름: [6, 7, 8], 가을: [9, 10, 11], 겨울: [12, 1, 2] }[S], wk = M.D.weekday[S], days = ['월', '화', '수', '목', '금', '토', '일'];
      const best = bestMonth(M, S, ms);
      return [
        K('users', `${ly} ${S} 1일 평균`, `${fmt(o.pd)}<small>명</small>`, `4계절 중 ${rank}위 · 외국인 ${o.fp.toFixed(1)}%`),
        K('arrow', '전년 같은 계절 대비', sgn(pct(o.pd, p.pd)), `${ly - 1} ${S} ${fmt(p.pd)}명`, pct(o.pd, p.pd) >= 0 ? 'up' : 'down'),
        K('up', '코로나 전 대비', sgn(pct(o.pd, b.pd)), `${B(S)} ${S} ${fmt(b.pd)}명`, pct(o.pd, b.pd) >= 0 ? 'up' : 'down'),
        K('chart', `1년 중 ${S} 비중 (2025)`, `${sh.toFixed(1)}<small>%</small>`, `${SB} ${sh19.toFixed(1)}% → ${(sh - sh19 >= 0 ? '+' : '')}${(sh - sh19).toFixed(1)}%p`),
        T(9, '2', H(`A-1 ${S} 1일 평균 입도객 추이`, '빈 점 = 진행 중', `${S}만 진하게 · 다른 계절은 흐리게 비교`) + sline(M, S)),
        rail((x ? so(`${S}${vtl()}은 코로나 전(${x.base_season_year} ${S})의 <b>${x.recovery_pct.toFixed(0)}%</b> 수준 (${x.latest_season_year} ${S} · 회복 속도 네 계절 중 ${['가장 느림', '두 번째로 느림', '두 번째로 빠름', '가장 빠름'][rc.seasons.indexOf(x)]})${x.recovery_pct < 95 ? ' → 이 계절 수요 보강(행사·노선·상품)이 우선 과제' : ''}.`) : '')
          + auto(`언제 오나 — 자동 요약 (${S})`, [
            `${ly} ${S} 1일 평균 <b>${fmt(o.pd)}명</b> — 전년 대비 ${sgn(pct(o.pd, p.pd))}, 코로나 전(${B(S)} ${S}) 대비 ${sgn(pct(o.pd, b.pd))}`,
            `${S} 안에서는 <b>${best[0].m}월</b>이 가장 붐비고, 요일로는 <b>${days[wk.indexOf(Math.max(...wk))]}요일</b>에 몰림`,
            `1년 중 ${S} 비중은 ${SB} ${sh19.toFixed(1)}% → 2025 ${sh.toFixed(1)}%로 ${sh >= sh19 ? '커짐' : '작아짐'}`])),
        T(5, '3', H(`A-4 1년 중 ${S} 비중 추이`, '', `그해 입도객 중 ${S}이 차지한 몫`) + lines([{ key: S, c: HEX[S], pts: YEARS.map(y => { const v = M.share(y, S); return v == null ? null : { v, tip: `${y} ${S}\n1년 중 ${v.toFixed(1)}%` }; }) }], { w: W5, h: HR, yMin: 15, yMax: 35, step: 5, yf: v => v + '%', pf: v => v.toFixed(1), labelsFor: S })),
        T(4, '3', H(`A-5 ${S} — 코로나 전 · 코로나 · 회복기`, '', '구간별 1일 평균 입도객') + groups(per, [{ name: S, c: HEX[S], vals: PR(S).map(([, a, c]) => M.avgPd(S, a, c)) }], { w: W4, h: HR - 14, tip: (c, s, v) => `${c.label} ${S}\n1일 평균 ${fmt(v)}명` })
          + note(`회복률 ${(M.avgPd(S, 2023, 2026) / M.avgPd(S, 2018, B(S)) * 100).toFixed(0)}% (회복기 ÷ 코로나 전)`))
      ];
    }
    function bestMonth(M, S, ms) {
      const mrow = (sy, m) => M.MON.find(r => r.sy === sy && r.m === m);
      const yrs = YEARS.filter(y => y >= M.R0 && y <= M.R1);
      return ms.map(m => { const xs = yrs.filter(y => mrow(y, m)); return { m, v: xs.reduce((a, y) => a + mrow(y, m).pd, 0) / xs.length }; }).sort((a, b) => b.v - a.v);
    }

    /* ── 보기 4: ○ 안에서 ── */
    function viewS2(S, M) {
      const ms = { 봄: [3, 4, 5], 여름: [6, 7, 8], 가을: [9, 10, 11], 겨울: [12, 1, 2] }[S];
      const mrow = (sy, m) => M.MON.find(r => r.sy === sy && r.m === m);
      const yrs = YEARS.filter(y => ms.some(m => mrow(y, m)));
      const wk = M.D.weekday[S], days = ['월', '화', '수', '목', '금', '토', '일'], best = bestMonth(M, S, ms), Wt = M.D.weather[S];
      const w11 = q11(S, 9, W9, HR, '3');
      const mx = days[wk.indexOf(Math.max(...wk))], mn = days[wk.indexOf(Math.min(...wk))];
      return [
        K('therm', `${S} 평균기온 (${M.RL})`, `${Wt.temp}<small>℃</small>`, '제주 관측소 4곳 평균'),
        K('rain', `${S} 월 강수량`, `${Wt.rain}<small>mm</small>`, `월 강수일수 ${Wt.rain_days}일`),
        K('cal', `${S} 가장 붐비는 달`, `${best[0].m}<small>월</small>`, `최근 3년 ${fmt(best[0].v)}명/일`),
        K('users', '가장 많은 요일', `${mx}<small>요일</small>`, `${Math.max(...wk)} · 가장 적은 요일 ${mn}(${Math.min(...wk)})`),
        T(5, '2', H(`A-2 ${S} 안에서 — 월별 1일 평균`, `${ms.map((m, j) => `${m}월 ${['연함', '중간', '진함'][j]}`).join(' · ')}`, `${ms.map(m => m + '월').join('·')}을 계절연도마다 나란히 (겨울 1·2월 = 다음 해 1·2월)`)
          + groups(yrs.map(y => ({ label: String(y).slice(2), covid: y >= 2020 && y <= 2022 })), ms.map((m, j) => ({ name: m + '월', c: HEX[S], op: [0.4, 0.65, 1][j], vals: yrs.map(y => (mrow(y, m) ? mrow(y, m).pd : null)) })), { w: W5, h: HR, tip: (c, s, v) => `20${c.label} ${S} · ${s.name}\n1일 평균 ${fmt(v)}명` })),
        T(4, '2', H(`A-3 ${S} 요일 패턴`, '100 = 평균', `요일별 1일 평균 ÷ ${S} 전체 평균 × 100 (코로나 구간 제외)`)
          + groups(days.map(d => ({ label: d })), [{ name: '지수', c: HEX[S], vals: wk }], { w: W4, h: HR, yf: v => v.toFixed(0), tip: (c, s, v) => `${S} ${c.label}요일\n평균 대비 ${v}` })),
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
