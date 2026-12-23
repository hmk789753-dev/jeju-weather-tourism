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
       /when · /correlation · /weather-impact(Q11)
   · 2026-12-22 최글라라: 고른 계절의 달만으로 '날씨 × 입도객 상관' 보기로 다시 구성 (/api/season/correlation 의 by_season)
       숫자 카드 → 날씨 순위(누르면 고름) + 점 그래프 → 날씨 순서로 세운 입도객 + 달·해마다
       ('겨울만 / 종합' 버튼: 종합을 누르면 페이지 전체가 기간 안 모든 달로 바뀜)
       → 같은 계절끼리 해마다 + 날씨가 나쁜 달 → 할 일
       계절에만 보는 날씨: 여름 폭염일·열대야·장마 / 겨울 영하인 날·체감 영하인 날·가장 추운 날 기온 / 봄·가을 일교차
       입도객은 전체만 (내국인·외국인은 누게 오맨에서), 소비·교통·검색 같은 다른 탭 자료는 넣지 않음
   · 2026-12-23 최글라라: 긴 스크롤 → 한 화면씩 넘기는 3개 화면 (① 날씨와 관계 ② 입도객 변화 ③ 나쁜 날씨·할 일). 겹치던 숫자·문장은 빼고, 비슷한 그래프는 탭, 설명은 ⓘ 툴팁, 주의는 팝업 대신 ⓘ. 틀은 season_kit.js
   · 2026-12-23 최글라라 (다시 구성): 그래프를 하나씩 따로 두지 않고 질문 순서로 비교 — ① 무슨 일이 있었나(입도객·날씨 여러 개를 달마다 줄 맞춰, 달·날씨를 누르면 팝업으로 이유)
       ② 어떤 날씨가 흔드나(날씨마다 한 줄) ③ 어느 달에 무엇을(달마다 한 칸, 종합은 12달 원형). 막대만 있어 단조로워 ②는 상자 수염·방사형, ③은 꺾은선·원형으로 바꿈. '종합 비교' 스위치는 화면마다 따로 켜짐 · 자세한 숫자와 표는 팝업
   · 계산·차트·스타일은 season_kit.js (이 파일이 불러옴). 서버가 꺼지면 season_sd*.js 값으로 그림
   ───────────────────────────────────────────────────────────── */
(function () {
  // 필요한 내 파일 3개를 차례로 불러온 뒤 시작 (HTML 은 고치지 않음)
  const dir = document.currentScript.src.replace(/[^/]*$/, '');
  const files = ['season_sd.js', 'season_sd3.js', 'season_kit.js'];
  (function next(i) {
    if (i === files.length) return start();
    const s = document.createElement('script');
    s.src = dir + files[i] + '?v=20261223k1'; s.onload = s.onerror = () => next(i + 1);
    document.head.appendChild(s);
  })(0);

  function start() {
    const { viewSeg, cmpOn, HEX, fmt, pct, sgn, esc, Q, gbars, svg, tx, gl, H, so, note, none, ptxt, span, kp, cell } = SK;

    const need = S => [['/api/season/correlation', {}], ['/api/season/weather-impact', { season: S, visitor_type: '전체' }], ['/api/season/weather-impact', { season: '전체', visitor_type: '전체' }]];

    /* ── 칸 너비 (기준 화면, 섹션 안 12칸) ── */
    const W12 = 1220, W7 = 690, W6 = 585, W5 = 480;   // 칸 너비 (기준 화면 · 12칸 중 12 / 7 / 6 / 5)
    const small = () => innerWidth <= 860, cw_ = w => (small() ? 345 : SK.fitW(w));   // 휴대폰: 그림을 좁게 그려 글자가 작아지지 않게
    const man = v => (v ? (v / 10000).toFixed(v < 1e6 ? 1 : 0) + '만' : '0');
    const iga = w => { const k = w.charCodeAt(w.length - 1) - 44032; return k >= 0 && k % 28 ? '이' : '가'; };   // 받침 있으면 '이'
    const mlab = ym => `'${ym.slice(2, 4)}.${+ym.slice(5)}`;   // 2025-01 → '25.1
    const mean = a => a.reduce((x, y) => x + y, 0) / a.length;
    const num = v => (Math.abs(v) < 100 ? +v.toFixed(1) : Math.round(v));

    // 기간 첫해 → 마지막 해 월평균 (전체 입도객)
    function change(M, s) {
      const [f, l] = span(M, s), a = M.G(f, s), b = M.G(l, s);
      return { f, l, one: f === l, p: pct(b.pd, a.pd), a: a.pd, b: b.pd };   // one = 기간 안에 이 계절이 한 해뿐 → 증감 비교 없음
    }

    /* ── 상관분석 부품 (2026-12-22 최글라라) — r 은 서버(correlation_service.py)가 그 계절 달만으로 계산 ── */
    const NEG = '#ff9e80', POS = '#7de8da', rc = r => (r >= 0 ? POS : NEG);
    const R = (f, S) => f.by_season[S] || {};
    const sure = r => r.raw != null && Math.abs(r.raw) >= r.chance;   // 우연 수준을 넘음
    const both = r => sure(r) && r.same_month != null && r.same_month * r.raw > 0 && Math.abs(r.same_month) >= r.chance;   // 같은 달끼리 비교해도 남음
    const hiW = f => (/℃|m\/s|%/.test(f.unit) ? ['낮은', '높은'] : ['적은', '많은']);   // 값이 작은 달 / 큰 달을 부르는 말
    // 날씨 값이 큰 절반 달 vs 작은 절반 달 입도객 차이 (가운데 값과 같은 달은 뺌) · a·b = 두 절반의 평균 입도객
    const half = pts => {
      const q = pts.filter(p => p.v != null && p.w != null), w = q.map(p => p.w).sort((a, b) => a - b), k = w.length, md = k % 2 ? w[(k - 1) / 2] : (w[k / 2 - 1] + w[k / 2]) / 2;
      const lo = q.filter(p => p.w < md), hi = q.filter(p => p.w > md);
      if (lo.length < 2 || hi.length < 2) return null;
      const a = mean(lo.map(p => p.v)), b = mean(hi.map(p => p.v));
      return { p: 100 * (b / a - 1), a, b, lo: lo.length, hi: hi.length, L: lo, H: hi };
    };

    // 날씨가 나쁜 달 입도객 (Q11 · 전체 입도객) — 월 단위, 코로나 달 제외
    const L11 = { rainy: ['비 잦은 달', '비 온 날 +3일↑'], heavy_rain: ['큰비 달', '강수 1.5배↑'], strong_wind: ['강풍 달', '순간 25m/s↑'], heat: ['폭염 달', '폭염 3일↑'] };
    function q11(S, w, h) {
      const d = Q('/api/season/weather-impact', { season: S, visitor_type: '전체' }), T = `${S} 날씨가 나쁜 달 입도객`;
      if (!d) return none(T);
      if (!d.total_months) return H(T) + note('기간 안에 같은 달이 두 해 이상 있어야 비교할 수 있어요 (코로나 2020~2023 제외) — 기간을 넓혀 보세요');
      const cs = d.conditions.filter(c => c.months > 0 && c.vs_expected_pct != null && c.months < d.total_months), all = d.conditions.find(c => c.months === d.total_months);
      const cats = cs.map(c => ({ label: L11[c.condition][0], sub: `${L11[c.condition][1]} · ${c.months}달`, c }));
      const lo = cs.length ? cs.reduce((a, c) => (c.vs_expected_pct < a.vs_expected_pct ? c : a)) : null;
      return H(T, `${d.total_months}달`, '같은 달 다른 해 평균보다 몇 % 많고 적었나 · 코로나(2020~2023) 달 제외 · 3달 미만은 참고만')
        + (cs.length ? gbars(cats, [{ c: HEX[S], vals: cs.map(c => c.vs_expected_pct), tip: (c, v) => `${c.c.label}\n같은 달 평균보다 ${v > 0 ? '+' : ''}${v}% (${c.c.months}달)` }], { w, h }) : note('기간 안에 비교할 수 있는 나쁜 날씨 달이 없어요'))
        + (lo && lo.vs_expected_pct < 0 ? so(`가장 많이 빠진 때는 <b>${L11[lo.condition][0]}</b> ${lo.vs_expected_pct}%${lo.months < 3 ? ` (${lo.months}달뿐이라 참고만)` : ''}`) : lo ? so('날씨가 나쁜 달에도 같은 달 평균보다 줄지 않았어요') : '')
        + (all ? note(`${S}은 비교한 달이 모두 ${L11[all.condition][0]}이라 그 날씨는 비교할 수 없어요`) : '');
    }
    /* ── '종합 비교' 를 켰을 때: 고른 계절 = 계절색, 종합(기간 안 모든 달) = 흰색 ── */
    const ALLC = 'rgba(255,255,255,.88)', BASE = '전체';
    // 점 그래프: 종합의 모든 달은 옅은 점, 계절 달은 계절색. 추세선도 두 개
    function dots2(P, f, S, w, h) {
      const only = R(f, BASE).raw == null, q = P.filter(p => p.v != null && p.w != null && (!only || p.s === S)), mineP = q.filter(p => p.s === S);
      if (q.length < 2) return svg(w, h, tx(w / 2, h / 2, '점이 모자라요'));
      const pad = { l: 44, r: 10, t: 10, b: 32 }, iw = w - pad.l - pad.r, ih = h - pad.t - pad.b, xs = q.map(p => p.w), ys = q.map(p => p.v);
      const xa = Math.min(...xs), xb = Math.max(...xs), ya = Math.min(...ys) * 0.95, yb = Math.max(...ys) * 1.04, X = v => pad.l + iw * (v - xa) / (xb - xa || 1), Y = v => pad.t + ih - ih * (v - ya) / (yb - ya || 1);
      const line = (d, c, dash) => {
        if (d.length < 3) return '';
        const mx = mean(d.map(p => p.w)), my = mean(d.map(p => p.v)), k = d.reduce((s, p) => s + (p.w - mx) * (p.v - my), 0) / (d.reduce((s, p) => s + (p.w - mx) ** 2, 0) || 1), l = Math.min(...d.map(p => p.w)), r = Math.max(...d.map(p => p.w));
        return `<line x1="${X(l)}" y1="${Y(my + k * (l - mx))}" x2="${X(r)}" y2="${Y(my + k * (r - mx))}" stroke="${c}" stroke-width="3" stroke-linecap="round"${dash ? ' stroke-dasharray="2 7"' : ''} pointer-events="none"/>`;
      };
      let g = [ya, (ya + yb) / 2, yb].map(v => gl(pad.l, w - pad.r, Y(v)) + tx(pad.l - 5, Y(v) + 4, man(v), 'end')).join('') + [xa, (xa + xb) / 2, xb].map((v, i) => tx(X(v), h - 16, num(v) + f.unit, ['start', 'middle', 'end'][i])).join('') + tx(pad.l + iw / 2, h - 2, `${f.label} →`, 'middle', 'font-size:11px');
      const dot = p => `<circle cx="${X(p.w).toFixed(1)}" cy="${Y(p.v).toFixed(1)}" r="${p.s === S ? 5 : 3.8}" fill="${p.s === S ? HEX[S] : '#fff'}" opacity="${p.s === S ? 1 : 0.38}"${p.s === S ? ' stroke="rgba(10,34,51,.6)"' : ''} data-tip="${esc(`${p.ym.replace('-', '.')} · ${p.s}\n${f.label} ${num(p.w)}${f.unit}\n입도객 ${fmt(p.v)}명`)}"/>`;
      g += q.filter(p => p.s !== S).map(dot).join('') + (only ? '' : line(q, '#fff', true)) + mineP.map(dot).join('') + line(mineP, HEX[S]);
      return svg(w, h, g);
    }
    function q11both(S, w, h) {
      const T = `날씨가 나쁜 달엔 얼마나 줄까?`, dq = s => Q('/api/season/weather-impact', { season: s, visitor_type: '전체' }), A = dq(S), B = dq(BASE);
      if (!A || !B) return none(T);
      if (!B.total_months) return H(T) + note('기간 안에 같은 달이 두 해 이상 있어야 비교할 수 있어요 (코로나 2020~2023 제외) — 기간을 넓혀 보세요');
      const get = (d, k) => d.conditions.find(c => c.condition === k && c.months > 0 && c.vs_expected_pct != null && c.months < d.total_months), ks = Object.keys(L11).filter(k => get(A, k) || get(B, k));
      const cats = ks.map(k => { const a = get(A, k), b = get(B, k); return { label: L11[k][0], sub: `${a ? a.months : 0}달 · ${b ? b.months : 0}달`, a, b }; });
      const ser = (key, t, c) => ({ c, vals: cats.map(x => (x[key] ? x[key].vs_expected_pct : null)), tip: (x, v) => `${x.label} · ${t}\n같은 달 평균보다 ${v > 0 ? '+' : ''}${v}% (${x[key].months}달)` });
      const two = cats.filter(x => x.a && x.b).sort((x, y) => x.a.vs_expected_pct - y.a.vs_expected_pct)[0], pt = v => `${v > 0 ? '+' : ''}${v}%`;
      return H(T, legend(S), `같은 달 다른 해 평균보다 몇 % 많고 적었나 · 막대 밑 숫자 = ${S} 달 수 · 종합 달 수 · 코로나(2020~2023) 달 제외`) + (cats.length ? gbars(cats, [ser('a', S, HEX[S]), ser('b', '종합', ALLC)], { w, h }) : note('기간 안에 비교할 수 있는 나쁜 날씨 달이 없어요'))
        + (two ? so(`<b>${two.label}</b>에 ${S}은 ${pt(two.a.vs_expected_pct)}, 종합은 ${pt(two.b.vs_expected_pct)}${two.a.months < 3 ? ` (${S} ${two.a.months}달뿐이라 참고만)` : ''}`) : cats.length ? note(`${S}에는 견줄 만한 나쁜 날씨 달이 없어 종합만 보여요`) : '');
    }
    const legend = S => `<i class="sk-sw" style="background:${HEX[S]}"></i>${S} <i class="sk-sw" style="background:${ALLC}"></i>종합`;

    /* ── 비교 분석 틀 (2026-12-23 최글라라, 다시 구성) ──
       보는 사람 = 제주관광공사 같은 기관. 화면마다 질문 하나에 답함
         1 무슨 일이 있었나  : 입도객과 날씨 여러 개를 같은 달끼리 줄 맞춰 비교 → 달을 누르면 왜 그랬는지
         2 어떤 날씨가 얼마나 흔드나 : 상관 · 같은 달끼리 상관 · 실제 입도객 차이를 한 줄에
         3 그래서 어느 달에 무엇을   : 달마다 수요 · 흐름 · 조심할 날씨 · 제안
       '종합 비교' 를 누르면 같은 세 화면이 1~12월 기준으로 바뀜 */
    const COV = '2023-12', cov = ym => ym <= COV;   // 코로나 = 2020-01 ~ 2023-12 (팀 결정). '같은 달 평균' 입도객에서는 뺌 (서버 weather-impact 와 같은 기준)
    const GRP = { 기온: ['avg_temp_c', 'min_temp_c', 'freezing_days', 'chill_days', 'heatwave_days', 'tropical_night_days'], 비: ['rain_mm', 'rain_days', 'monsoon_days'], 바람: ['avg_wind_ms', 'max_gust_ms'], 햇빛: ['sunshine_hr'], 습도: ['avg_humidity_pct'], 일교차: ['temp_range_c'] };
    const mvals = (C, f, list) => list.map(p => f.values[p.i]).filter(v => v != null);
    const avgOf = a => (a.length ? mean(a) : null);
    const sd = a => { const m = mean(a); return Math.sqrt(mean(a.map(v => (v - m) ** 2))) || 1; };
    // 비슷한 날씨(예: 평균기온·영하인 날)는 하나만 → 같은 이야기를 두 번 세지 않게. rf = 순위에 쓸 r
    const picks = (C, S, rf) => Object.values(GRP).map(ks => C.factors.filter(f => ks.includes(f.key) && f.by_season[S]).sort((a, b) => Math.abs(rf(b) || 0) - Math.abs(rf(a) || 0))[0]).filter(Boolean).sort((a, b) => Math.abs(rf(b) || 0) - Math.abs(rf(a) || 0));
    // 그 날씨가 입도객을 늘리는 쪽(+) / 줄이는 쪽(-) 이었나. z = 평균에서 벗어난 정도, 0 = 평소와 비슷하거나 관계가 약함
    const side = (r, z) => (r == null || z == null || Math.abs(r) < 0.2 || Math.abs(z) < 0.35 ? 0 : Math.sign(r * z));

    // 달마다: 입도객 · 같은 달 평균 · 날씨 여러 개
    function monthBoard(S, M, C) {
      const pts = M.MON.filter(r => r.s === S).map(r => ({ ym: r.ym, m: +r.ym.slice(5), sy: r.sy, v: r.pd, i: C.months.indexOf(r.ym) })).filter(p => p.i >= 0);
      const base0 = p => { const q = pts.filter(x => x.m === p.m), n = q.filter(x => !cov(x.ym)), u = n.length > 1 ? n : q; return u.length > 1 ? mean(u.map(x => x.v)) : null; };
      const same = pts.every(p => base0(p) != null), avg = mean(pts.map(p => p.v));   // 같은 달이 한 번뿐이면 그 계절 평균과 비교
      const rf = f => { const r = R(f, S); return same && r.same_month != null ? r.same_month : r.raw; };
      const fs = picks(C, S, rf), strong = fs.filter(f => Math.abs(rf(f) || 0) >= 0.2), use = (strong.length >= 3 ? strong : fs.slice(0, 4)).slice(0, 6);
      const cols = pts.map((p, k) => ({ k: p.ym, p, lab: mlab(p.ym), v: p.v, base: same ? base0(p) : avg, cov: cov(p.ym), gap: k && pts[k - 1].sy !== p.sy, c: HEX[S] }));
      cols.forEach(c => { c.dev = 100 * (c.v / c.base - 1); });
      const rows = use.map(f => {
        const b = p => avgOf(mvals(C, f, same ? pts.filter(x => x.m === p.m) : pts)), raw = pts.map(p => ({ w: f.values[p.i], base: b(p) })), d = raw.map(x => (x.w == null || x.base == null ? null : x.w - x.base)), s = sd(d.filter(v => v != null).concat(0));
        return { f, r: rf(f), cells: raw.map((x, k) => ({ w: x.w, base: x.base, z: d[k] == null ? null : d[k] / s })) };
      });
      cols.forEach((c, k) => { const t = rows.map(x => side(x.r, x.cells[k].z)); c.neg = t.filter(x => x < 0).length; c.pos = t.filter(x => x > 0).length; });
      return { cols, rows, same, bl: same ? '같은 달 평균' : `${S} 평균`, rl: same ? '같은 달끼리 r' : '상관 r', S };
    }
    // 종합: 1~12월 평균끼리 (고른 계절만 색)
    function allBoard(S, M, C) {
      const pts = M.MON.map(r => ({ m: +r.ym.slice(5), s: r.s, v: r.pd, i: C.months.indexOf(r.ym) })).filter(p => p.i >= 0), base = mean(pts.map(p => p.v)), ms = [...Array(12)].map((_, i) => pts.filter(p => p.m === i + 1)).filter(q => q.length);
      const fs = picks(C, BASE, f => R(f, BASE).raw).filter(f => R(f, BASE).raw != null).slice(0, 6);
      return { S, all: true, bl: '1년 평균', rl: '상관 r', cols: ms.map(q => { const v = mean(q.map(p => p.v)); return { lab: `${q[0].m}월`, m: q[0].m, v, base, dev: 100 * (v / base - 1), c: q[0].s === S ? HEX[S] : 'rgba(255,255,255,.34)', mine: q[0].s === S }; }),
        rows: fs.map(f => { const a = ms.map(q => avgOf(mvals(C, f, q))), b = avgOf(mvals(C, f, pts)), s = sd(a.filter(v => v != null).map(v => v - b).concat(0)); return { f, r: R(f, BASE).raw, cells: a.map(w => ({ w, base: b, z: w == null ? null : (w - b) / s })) }; }) };
    }
    // 그리기: 위 = 입도객 막대(흰 선 = 평균), 아래 = 날씨 줄. 칸 색 = 입도객이 줄던 쪽(주황) / 늘던 쪽(청록), 칸 숫자 = 실제 값 (▲▼ = 평균보다 높고 낮음)
    function board(B, w, h) {
      const nameW = small() ? 74 : 94, rW = small() ? 0 : 46, n = B.cols.length, gaps = B.cols.filter(c => c.gap).length * 6, cw = (w - nameW - rW - gaps) / n, VH = small() ? 130 : Math.min(210, h * 0.42), ly = VH + 18, top = ly + 14, rowH = Math.min(46, (h - top) / B.rows.length);
      let x = nameW; const X = B.cols.map(c => { if (c.gap) x += 6; const v = x; x += cw; return v; }), mx = Math.max(...B.cols.map(c => Math.max(c.v, c.base))), Y = v => VH - (VH - 24) * v / mx, end = top + B.rows.length * rowH, big = cw >= 44;
      let g = tx(4, VH - 22, B.all ? '월평균 입도객' : '입도객', 'start', 'fill:#fff;font-weight:800;font-size:13px') + tx(4, VH - 6, `흰 선 = ${B.bl}`, 'start', 'fill:rgba(255,255,255,.8);font-size:10.5px') + `<line x1="${nameW}" x2="${w - rW}" y1="${VH}" y2="${VH}" stroke="rgba(255,255,255,.45)"/>`;
      if (rW) g += tx(w - rW / 2 + 4, top - 5, B.rl, 'middle', 'fill:rgba(255,255,255,.85);font-size:10.5px');
      B.cols.forEach((c, k) => {
        const m = Math.max(Math.min(5, cw * 0.08), (cw - 64) / 2);   // 달이 적어도 막대가 뚱뚱해지지 않게
        g += `<rect x="${(X[k] + m).toFixed(1)}" y="${Y(c.v).toFixed(1)}" width="${(cw - 2 * m).toFixed(1)}" height="${(VH - Y(c.v)).toFixed(1)}" rx="4" fill="${c.c}" opacity="${c.cov ? 0.45 : 0.95}"/>`
          + `<line x1="${(X[k] + 2).toFixed(1)}" x2="${(X[k] + cw - 2).toFixed(1)}" y1="${Y(c.base).toFixed(1)}" y2="${Y(c.base).toFixed(1)}" stroke="#fff" stroke-width="2.4"/>`
          + tx((X[k] + cw / 2).toFixed(1), (Math.min(Y(c.v), Y(c.base)) - 6).toFixed(1), `${Math.round(c.dev) > 0 ? '+' : ''}${Math.round(c.dev) || 0}${big ? '%' : ''}`, 'middle', `fill:#fff;font-weight:800;font-size:${big ? 13 : 10.5}px`)
          + (cw >= 30 ? tx((X[k] + cw / 2).toFixed(1), VH - 8, big ? man(c.v) : Math.round(c.v / 10000), 'middle', `fill:${c.cov || c.c[0] === 'r' ? '#fff' : '#0a2233'};font-weight:700;font-size:${big ? 11.5 : 10}px`) : '')
          + tx((X[k] + cw / 2).toFixed(1), ly - 2, cw < 30 ? c.lab.replace("'", '') : c.lab, 'middle', `fill:#fff;font-weight:${c.mine ? 800 : 500};font-size:${big ? 12 : cw < 30 ? 9 : 9.5}px`);
      });
      B.rows.forEach((r, j) => {
        const y = top + j * rowH, cy = y + rowH / 2;
        g += `<g data-skpop="wx:${esc(r.f.key)}" tabindex="0" role="button" aria-label="${esc(r.f.label)} 자세히" style="cursor:pointer" data-tip="${esc(`${r.f.label} · ${B.rl} ${SK.rTxt(r.r)}\n누르면 자세히`)}"><rect x="0" y="${y + 2}" width="${nameW - 6}" height="${rowH - 4}" rx="6" fill="rgba(255,255,255,.08)"/>`
          + tx(6, cy + (small() ? 4 : -1), esc(r.f.label), 'start', `fill:#fff;font-weight:700;font-size:${small() ? 11 : 12.5}px`) + (small() ? '' : tx(6, cy + 13, `단위 ${r.f.unit}`, 'start', 'fill:rgba(255,255,255,.75);font-size:10px')) + '</g>';
        r.cells.forEach((c, k) => {
          const s = side(r.r, c.z), op = s ? Math.min(0.92, 0.3 + 0.32 * Math.abs(c.z)) : 0.09, dark = s && op > 0.55, up = c.z == null || Math.abs(c.z) < 0.35 ? '' : c.z > 0 ? '▲' : '▼';
          g += `<rect x="${(X[k] + 1.5).toFixed(1)}" y="${(y + 2).toFixed(1)}" width="${(cw - 3).toFixed(1)}" height="${(rowH - 4).toFixed(1)}" rx="4" fill="${s < 0 ? NEG : s > 0 ? POS : '#fff'}" opacity="${op.toFixed(2)}"/>`
            + (cw >= 24 ? tx((X[k] + cw / 2).toFixed(1), cy + 4, c.w == null ? '–' : (big && up ? up + ' ' : '') + num(c.w), 'middle', `fill:${dark ? '#0a2233' : '#fff'};font-weight:${s ? 800 : 500};font-size:${big ? 12 : 9.5}px;pointer-events:none`) : '');
        });
        if (rW) g += tx(w - rW / 2 + 4, cy + 5, SK.rTxt(r.r), 'middle', 'fill:#fff;font-weight:800;font-size:13px');
      });
      // 달 하나를 통째로 누르거나 가리킴
      B.cols.forEach((c, k) => {
        const t = `${c.k ? ymK(c.k) : c.lab} · 입도객 ${fmt(c.v)}명\n${B.bl}보다 ${sgn(c.dev)}${c.cov ? ' · 코로나 기간' : ''}${c.part && c.part < 3 ? ` · ${c.part}달만` : ''}\n${B.rows.map(r => `${r.f.label} ${r.cells[k].w == null ? '-' : num(r.cells[k].w) + r.f.unit} (평균 ${r.cells[k].base == null ? '-' : num(r.cells[k].base)})`).join('\n')}\n누르면 자세히`;
        g += `<rect x="${X[k].toFixed(1)}" y="0" width="${cw.toFixed(1)}" height="${end.toFixed(1)}" fill="transparent" data-tip="${esc(t)}"  data-skpop="${c.k ? 'mo:' + c.k : 'm:' + c.m}" tabindex="0" role="button" aria-label="${c.k ? ymK(c.k) : c.lab} 자세히" style="cursor:pointer"/>`;
      });
      return svg(w, Math.ceil(end + 2), g);
    }
    // 첫 화면 오른쪽 반: 왼쪽 그래프를 글로 풀어 준 설명 (2026-12-23). 어느 달이 튀었나 → 날씨 때문인가 → 무엇을 할까
    function explain(B, S, M, C, ms) {
      const blk = (t, x) => `<div><h4>${t}</h4>${x.filter(Boolean).map(v => `<p>${v}</p>`).join('')}</div>`, KW = { 높은: '높음', 낮은: '낮음', 많은: '많음', 적은: '적음' }, bs = B.all ? BASE : S;
      const cs = B.cols.filter(c => !c.cov), q = (cs.length > 1 ? cs : B.cols).slice().sort((a, b) => b.dev - a.dev), hi = q[0], lo = q[q.length - 1], nr = B.rows.some(r => r.r != null), k = c => B.cols.indexOf(c);
      const wx = c => { const t = B.rows.map(r => ({ r, x: r.cells[k(c)] })).filter(o => o.x.z != null && Math.abs(o.x.z) >= .35).sort((a, b) => Math.abs(b.x.z) - Math.abs(a.x.z)).slice(0, 3); return t.length ? `그달 날씨: ${t.map(o => `${esc(o.r.f.label)} ${KW[hiW(o.r.f)[o.x.z > 0 ? 1 : 0]]}(${num(o.x.w)}${o.r.f.unit})`).join(' · ')}` : '그달 날씨는 평소와 비슷했어요'; };
      const prev = c => { const p = M.MON.find(r => r.ym === `${+c.k.slice(0, 4) - 1}${c.k.slice(4)}`); return p ? ` · 전년보다 ${sgn(100 * (c.v / p.pd - 1))}` : ''; };
      const one = (c, t) => blk(t, [`<b>${ymK(c.k)}, ${man(c.v)} 명</b> — ${B.bl}보다 ${sgn(c.dev)}${prev(c)}`, wx(c)]);
      // 입도객이 줄던 쪽 날씨 = r 이 - 면 그 날씨가 센 달, + 면 약한 달
      const weak = B.rows.filter(r => Math.abs(r.r || 0) >= .2).sort((a, b) => Math.abs(b.r) - Math.abs(a.r)).slice(0, 3).map(r => `${esc(r.f.label)}${iga(r.f.label)} ${hiW(r.f)[r.r < 0 ? 1 : 0]} 달`);
      const wxT = !nr ? [`${S}이 ${B.cols.length}달뿐이라 날씨 때문인지 아직 말할 수 없어요.`, `위 달력에서 기간을 넓혀 ${S}이 6달을 넘으면 날씨 칸에 색이 들어가요.`]
        : [weak.length ? `입도객이 적었던 쪽: <b>${weak.join(' · ')}</b>` : '입도객과 뚜렷하게 같이 움직인 날씨가 없어요.',
          B.all || lo.dev > -2 ? '' : lo.neg > lo.pos ? `${ymK(lo.k)}에도 이런 날씨가 겹쳤어요 — 날씨 영향일 수 있어요.` : `${ymK(lo.k)}은 ${lo.neg && lo.neg === lo.pos ? '줄던 쪽과 늘던 쪽 날씨가 섞여 있어' : '이런 날씨와 잘 맞지 않아'} 날씨만으로는 설명하기 어려워요 — 항공편·연휴 같은 다른 이유도 찾아봐야 해요.`,
          B.all ? '휴가철·방학 영향도 섞여 있어서, 날씨만의 효과라고 볼 수는 없어요.' : B.rows.some(r => sure(R(r.f, bs))) ? '같이 움직인 정도일 뿐, 원인이라는 뜻은 아니에요.' : '달 수가 적어 우연일 수도 있으니 참고만 하세요.'];
      const act = m => { const x = monthInfo(m, M, C); return `<b>${m}월</b> — ${x.tier.a}${x.wx ? `, ${WACT[x.wx.f.key]}` : ''}`; }, top = ms[ms.length - 1], low = ms[0];
      const head = B.all ? blk('가장 붐비는 달 · 가장 한산한 달', [`<b>${hi.lab} ${man(hi.v)} 명</b> (${sgn(hi.dev)}) ↔ <b>${lo.lab} ${man(lo.v)} 명</b> (${sgn(lo.dev)})`, `두 달의 차이는 한 달에 <b>${man(hi.v - lo.v)} 명</b>이에요.`])
          + blk(`${S}은 1년 중 어디쯤`, [B.cols.filter(c => c.mine).sort((a, b) => a.m % 12 - b.m % 12).map(c => `${c.lab} <b>${q.indexOf(c) + 1}번째</b>`).join(' · ') + ` <small>(많이 온 순서, ${q.length}달 중)</small>`])
        : hi === lo ? one(hi, '이 달은') : one(hi, '평소보다 가장 많이 온 달') + one(lo, '평소보다 가장 적게 온 달');
      return `<div class="sk-ex${B.cols.length > 12 ? ' sm' : ''}">${head}${blk('날씨 때문일까?', wxT)}${blk('그래서 할 일', (top === low ? [low] : [low, top]).map(x => act(x.m)))}</div>`;
    }
    const more = id => ` <button type="button" class="sk-more" data-skpop="${id}">자세히</button>`;
    const ymK = ym => `${ym.slice(0, 4)}년 ${+ym.slice(5)}월`;
    const legendB = B => `<div class="sk-legend"><span><i class="sk-sw" style="background:${NEG}"></i>입도객이 줄던 쪽 날씨</span><span><i class="sk-sw" style="background:${POS}"></i>늘던 쪽 날씨</span><span>▲▼ 평균보다 높음·낮음</span>${B.cols.some(c => c.cov) ? '<span>옅은 막대 = 코로나 기간</span>' : ''}</div>`;
    const tone = s => (s < 0 ? `<b class="sk-eff" style="background:${NEG}">줄이는 쪽</b>` : s > 0 ? `<b class="sk-eff" style="background:${POS}">늘리는 쪽</b>` : '<span class="sk-eff no">영향 약함</span>');
    const wxTable = (heads, rows) => `<table class="sk-cmp"><thead><tr>${heads.map(t => `<th scope="col">${t}</th>`).join('')}</tr></thead><tbody>${rows.map(r => `<tr><th scope="row">${r[0]}</th>${r.slice(1).map(t => `<td>${t}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
    // 고른 달: 왜 많았나 / 적었나 — 날씨가 겹쳤는지, 날씨 말고 다른 이유를 찾아야 하는지
    function why(B, k, M) {
      const c = B.cols[k], prev = M.MON.find(r => r.ym === `${+c.k.slice(0, 4) - 1}${c.k.slice(4)}`), d = c.dev, wd = d < -2 ? '적었나' : d > 2 ? '많았나' : '비슷했나', nr = B.rows.some(r => r.r != null);
      const pick = s => B.rows.filter(r => side(r.r, r.cells[k].z) === s).map(r => r.f.label).slice(0, 3).join(' · ');
      const v = !nr ? '달 수가 적어 날씨와의 관계는 아직 계산할 수 없어요. 기간을 넓혀 보세요.'
        : c.cov ? '코로나 기간이라 날씨보다 코로나 영향을 먼저 봐야 해요.'
        : d < -2 ? (c.neg > c.pos ? `입도객이 줄던 쪽 날씨(<b>${pick(-1)}</b>)가 겹쳤어요. <b>날씨 영향일 수 있는 달</b>이에요.` : '날씨만으로는 줄어든 이유를 설명하기 어려워요. <b>항공편·연휴·행사 같은 다른 이유</b>도 찾아봐야 해요.')
        : d > 2 ? (c.pos > c.neg ? `늘던 쪽 날씨(<b>${pick(1)}</b>)가 받쳐 줬어요.` : '날씨 도움이 크지 않았는데 늘었어요. <b>그때 한 홍보·행사</b>를 다시 볼 만해요.')
        : c.neg > c.pos ? '날씨는 좋지 않았지만 입도객은 평소만큼 왔어요.' : '입도객도 날씨도 평소와 비슷했어요.';
      return H(`${ymK(c.k)}, 왜 ${wd}?`, '', `줄이는 쪽/늘리는 쪽 = 그 날씨와 입도객의 관계(r)로 본 방향 · 같이 움직인 정도이고 원인이라는 뜻은 아니에요`)
        + `<div class="sk-big"><b>${sgn(d)}</b><span>${B.bl}(${man(c.base)} 명)보다<br>입도객 ${man(c.v)} 명${prev ? ` · 전년 같은 달 ${sgn(100 * (c.v / prev.pd - 1))}` : ''}</span></div>`
        + wxTable(['날씨', '이 달', '평균', '입도객을'], B.rows.map(r => { const x = r.cells[k]; return [esc(r.f.label), x.w == null ? '–' : `${num(x.w)}${r.f.unit}`, x.base == null ? '–' : num(x.base), tone(side(r.r, x.z))]; })) + so(v) + others(B, k);
    }
    // 많이 빠진 달 · 많이 늘어난 달을 모아, 날씨와 방향이 같았는지 비교 (누르면 그 달로)
    function others(B, k) {
      const q = B.cols.map((c, i) => ({ c, i })).filter(x => !x.c.cov && Math.abs(x.c.dev) >= 2).sort((a, b) => a.c.dev - b.c.dev), lo = q.filter(x => x.c.dev < 0).slice(0, 3), hi = q.filter(x => x.c.dev > 0).slice(-2).reverse();
      if (lo.length + hi.length < 2) return '';
      const say = c => (c.neg === c.pos ? '뚜렷하지 않음' : (c.neg > c.pos) === (c.dev < 0) ? '날씨와 같은 방향' : '<b>날씨와 반대</b>');
      return `<div class="sk-sub">크게 달라진 달끼리 비교</div>` + wxTable(['달', '입도객', '날씨 (불리 · 유리)', '읽기'], lo.concat(hi).map(({ c, i }) => [`<button type="button" class="sk-mo${i === k ? ' on' : ''}" data-skpop="mo:${c.k}">${c.k.replace('-', '.')}</button>`, sgn(c.dev), `${c.neg} · ${c.pos}`, say(c)]));
    }
    function whyAll(S, M, C, B) {
      const m = M.MON.filter(r => r.s === S), a = mean(m.map(r => r.pd)), b = mean(M.MON.map(r => r.pd)), d = 100 * (a / b - 1), idx = m.map(r => ({ i: C.months.indexOf(r.ym) }));
      const rs = B.rows.map(r => { const w = avgOf(mvals(C, r.f, idx)), base = r.cells[0].base, s = sd(r.cells.filter(c => c.w != null).map(c => c.w - base).concat(0)); return { r, w, base, s: side(r.r, w == null ? null : (w - base) / s) }; }), neg = rs.filter(x => x.s < 0), pos = rs.filter(x => x.s > 0);
      return H(`${S}은 1년과 무엇이 다른가?`, '', `종합 = 고른 기간의 모든 달 평균 · 계절 차이에는 휴가철·방학 같은 성수기 영향도 섞여 있어요`)
        + `<div class="sk-big"><b>${sgn(d)}</b><span>종합(${man(b)} 명)보다<br>${S} 월평균 ${man(a)} 명</span></div>`
        + wxTable(['날씨', S, '종합', '입도객을'], rs.map(x => [esc(x.r.f.label), x.w == null ? '–' : `${num(x.w)}${x.r.f.unit}`, num(x.base), tone(x.s)]))
        + so(d < 0 ? (neg.length > pos.length ? `${S} 날씨는 <b>${neg.slice(0, 3).map(x => x.r.f.label).join(' · ')}</b>에서 줄이는 쪽이에요. 한산한 것과 방향이 같지만, 휴가철·방학 영향도 섞여 있어요.` : '날씨는 나쁘지 않은 계절이에요. 한산한 건 휴가철 같은 다른 이유가 커 보여요 — <b>손님을 늘릴 여지</b>가 있어요.')
          : (pos.length > neg.length ? `<b>${pos.slice(0, 3).map(x => x.r.f.label).join(' · ')}</b>${iga(pos[Math.min(2, pos.length - 1)].r.f.label)} 받쳐 주는 계절이에요.` : '날씨가 불리한데도 많이 오는 계절이에요. 날씨 안내와 실내 코스가 더 중요해요.'))
        + `<div class="sk-sub">4계절끼리 비교</div>` + wxTable(['계절', '월평균', '종합보다', '해마다'], ['봄', '여름', '가을', '겨울'].filter(x => M.MON.some(r => r.s === x)).map(x => { const v = mean(M.MON.filter(r => r.s === x).map(r => r.pd)), c = change(M, x); return [x === S ? `<b class="sk-me">${x}</b>` : x, `${man(v)} 명`, sgn(100 * (v / b - 1)), c.one ? '–' : `${sgn(c.p)} <small>${c.f}→${c.l}</small>`]; }));
    }

    // 화면 2 왼쪽: 상자 수염 (2026-12-23 최글라라). 날씨마다 그 날씨가 약한 절반 달(흰색) / 강한 절반 달(주황·청록)의 입도객 분포
    //   상자 = 가운데 절반의 달, 굵은 선 = 중앙값, 수염 = 가장 적은 달 ~ 가장 많은 달, 점 = 한 달. 종합 비교를 켜면 기간 안 모든 달로 그리고 고른 계절만 계절색 점
    const qt = (a, p) => { const s = [...a].sort((x, y) => x - y), i = (s.length - 1) * p, k = Math.floor(i); return s[k] + ((s[k + 1] ?? s[k]) - s[k]) * (i - k); };
    function boxes(list, S, w, h, cmp) {
      const sm = small(), nameW = sm ? 88 : 128, x0 = nameW + (sm ? 38 : 104), x1 = w - (cmp && !sm ? 122 : 58), top = 30, rowH = Math.min(70, (h - top - 20) / list.length), bh = Math.min(sm ? 11 : 17, rowH * 0.3);
      const rows = list.map(f => { const all = cmp && R(f, BASE).raw != null; return { f, all, d: half(Pof(f, all ? BASE : S)), m: half(Pof(f, S)) }; }), vs = rows.flatMap(x => (x.d ? x.d.L.concat(x.d.H).map(p => p.v) : []));
      if (!vs.length) return note('비교할 달이 모자라요');
      const lo = Math.min(...vs), hi = Math.max(...vs), X = v => x0 + (x1 - x0) * (v - lo) / (hi - lo || 1), hd = (x, t, a = 'middle') => tx(x, 13, t, a, 'fill:rgba(255,255,255,.9);font-weight:700;font-size:11.5px'), P1 = d => (d ? sgn(d.p) : '–');
      let g = hd(4, '날씨 · 상관 r', 'start') + hd((x0 + x1) / 2, sm ? '입도객' : '적은 입도객 ←  상자 = 가운데 절반의 달  → 많은 입도객') + hd(w - 2, cmp && !sm ? `${S} / 종합` : '차이', 'end');
      [lo, (lo + hi) / 2, hi].forEach((v, i) => { g += `<line x1="${X(v)}" x2="${X(v)}" y1="${top - 6}" y2="${top + list.length * rowH}" stroke="rgba(255,255,255,.2)"/>` + tx(X(v), top + list.length * rowH + 14, man(v) + (i === 2 ? ' 명' : ''), 'middle', 'font-size:11px'); });
      rows.forEach(({ f, all, d, m }, i) => {
        const r = R(f, S), b = R(f, BASE), y = top + i * rowH, cy = y + rowH / 2, [wl, wh] = hiW(f), word = r.raw == null ? '달 부족' : both(r) ? '확실한 편' : sure(r) ? '성수기 섞임' : '우연일 수 있음', c = !d || d.p < 0 ? NEG : POS;
        const one = (q, yy, col, t) => {
          const v = q.map(p => p.v), a = Math.min(...v), z = Math.max(...v), q1 = qt(v, .25), q2 = qt(v, .5), q3 = qt(v, .75);
          return (sm ? '' : tx(x0 - 12, yy + 4, `${t} 달`, 'end', 'fill:rgba(255,255,255,.85);font-size:11px'))
            + `<line x1="${X(a).toFixed(1)}" x2="${X(z).toFixed(1)}" y1="${yy}" y2="${yy}" stroke="${col}" stroke-width="1.8"/>` + [a, z].map(k => `<line x1="${X(k).toFixed(1)}" x2="${X(k).toFixed(1)}" y1="${yy - bh * .32}" y2="${yy + bh * .32}" stroke="${col}" stroke-width="1.8"/>`).join('')
            + `<rect x="${X(q1).toFixed(1)}" y="${yy - bh / 2}" width="${Math.max(2, X(q3) - X(q1)).toFixed(1)}" height="${bh}" rx="3" fill="${col}" fill-opacity=".45" stroke="${col}" stroke-width="1.4"/>`
            + q.map(p => `<circle cx="${X(p.v).toFixed(1)}" cy="${yy}" r="${sm ? 1.8 : 2.6}" fill="${all && p.s === S ? HEX[S] : '#fff'}" opacity="${all && p.s !== S ? .5 : .95}"/>`).join('')
            + `<line x1="${X(q2).toFixed(1)}" x2="${X(q2).toFixed(1)}" y1="${yy - bh / 2}" y2="${yy + bh / 2}" stroke="#fff" stroke-width="3"/>`
            + (k => `<path d="M${(k - 6).toFixed(1)},${yy}L${k.toFixed(1)},${yy - 6}L${(k + 6).toFixed(1)},${yy}L${k.toFixed(1)},${yy + 6}Z" fill="#0a2233" stroke="#fff" stroke-width="1.6"/>`)(X(mean(v)));   // ◆ = 평균 (오른쪽 '차이'는 평균끼리)
        };
        g += `<g data-skpop="wx:${esc(f.key)}" tabindex="0" role="button" aria-label="${esc(`${f.label} 상관 ${SK.rTxt(r.raw)}, 차이 ${P1(m)}`)}" style="cursor:pointer" data-tip="${esc(`${f.label} · ${word}\n${S} r ${SK.rTxt(r.raw)}${b.raw == null ? '' : ` · 종합 r ${SK.rTxt(b.raw)}`}${d ? `\n${wl} ${d.lo}달 평균 ${man(d.a)} · 중앙값 ${man(qt(d.L.map(p => p.v), .5))} 명\n${wh} ${d.hi}달 평균 ${man(d.b)} · 중앙값 ${man(qt(d.H.map(p => p.v), .5))} 명` : ''}\n누르면 자세히`)}"><rect x="0" y="${y + 1}" width="${w}" height="${rowH - 2}" rx="6" fill="rgba(255,255,255,.05)"/>`
          + tx(6, cy - 2, esc(f.label), 'start', `fill:#fff;font-weight:700;font-size:${sm ? 11.5 : 13}px`) + tx(6, cy + 13, `r ${SK.rTxt(r.raw)}${sm ? '' : ' · ' + word}`, 'start', 'fill:rgba(255,255,255,.82);font-size:10.5px')
          + (d ? one(d.L, cy - bh * .72, '#ffffff', wl) + one(d.H, cy + bh * .72, c, wh) : tx((x0 + x1) / 2, cy + 4, '값이 같은 달이 많아 반으로 나눌 수 없어요', 'middle', 'font-size:11.5px'))
          + (cmp && !sm ? tx(w - 60, cy + 4, P1(m), 'end', `fill:${HEX[S]};font-weight:800;font-size:13px`) + tx(w - 2, cy + 4, all ? P1(d) : '–', 'end', 'fill:#fff;font-weight:700;font-size:13px') : tx(w - 2, cy + 4, P1(d), 'end', 'fill:#fff;font-weight:800;font-size:13px')) + '</g>';
      });
      return svg(w, Math.ceil(top + list.length * rowH + 20), g);
    }
    // 화면 2 오른쪽: 방사형. 입도객이 많았던 절반 달 / 적었던 절반 달의 날씨를 겹쳐 봄. 점선 고리 = 평균, 바깥 = 평균보다 큰 값
    function shape2(C, key) {
      const q0 = Pof(C.factors[0], key), nc = q0.filter(p => !cov(p.ym)), q = (nc.length >= 6 ? nc : q0).map(p => ({ ...p, i: C.months.indexOf(p.ym) })), md = qt(q.map(p => p.v), .5), H = q.filter(p => p.v > md), L = q.filter(p => p.v < md);
      if (q.length < 6 || H.length < 2 || L.length < 2) return null;
      const ax = fs => fs.map(f => { const v = mvals(C, f, q), m = mean(v), s = sd(v), a = avgOf(mvals(C, f, H)), b = avgOf(mvals(C, f, L)); return { f, m, a, b, za: a == null ? 0 : (a - m) / s, zb: b == null ? 0 : (b - m) / s }; });
      return { n: q.length, out: nc.length >= 6 && nc.length < q0.length, ax };
    }
    function radar(A, w, h, t) {
      const n = A.length, cx = w / 2, cy = h / 2 + 4, rr = Math.min(w / 2 - 74, h / 2 - 32), mx = Math.max(1, ...A.flatMap(x => [Math.abs(x.za), Math.abs(x.zb)])) * 1.08, at = (i, k) => { const a = -Math.PI / 2 + 2 * Math.PI * i / n; return [cx + rr * k * Math.cos(a), cy + rr * k * Math.sin(a)]; }, K = z => .52 + .48 * z / mx;
      const pg = f => A.map((x, i) => at(i, f(x)).map(v => v.toFixed(1)).join(',')).join(' ');
      let g = [.28, .52, .76, 1].map(k => `<polygon points="${pg(() => k)}" fill="none" stroke="rgba(255,255,255,${k === .52 ? .8 : .2})"${k === .52 ? ' stroke-dasharray="4 4"' : ''}/>`).join('') + A.map((x, i) => { const p = at(i, 1); return `<line x1="${cx}" y1="${cy}" x2="${p[0].toFixed(1)}" y2="${p[1].toFixed(1)}" stroke="rgba(255,255,255,.2)"/>`; }).join('');
      g += `<polygon points="${pg(x => K(x.zb))}" fill="${NEG}" fill-opacity=".25" stroke="${NEG}" stroke-width="2.6" stroke-dasharray="7 4" stroke-linejoin="round"/><polygon points="${pg(x => K(x.za))}" fill="${POS}" fill-opacity=".25" stroke="${POS}" stroke-width="2.8" stroke-linejoin="round"/>`;
      A.forEach((x, i) => {
        const [lx, ly] = at(i, 1.1), c = Math.cos(-Math.PI / 2 + 2 * Math.PI * i / n), an = c > .2 ? 'start' : c < -.2 ? 'end' : 'middle', dy = Math.abs(c) < .2 ? (ly < cy ? -8 : 10) : 0;
        g += [[x.zb, NEG], [x.za, POS]].map(([z, col]) => { const p = at(i, K(z)); return `<circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="4" fill="${col}" stroke="#0a2233" stroke-width="1"/>`; }).join('')
          + `<g data-skpop="wx:${esc(x.f.key)}" tabindex="0" role="button" aria-label="${esc(x.f.label)} 자세히" style="cursor:pointer" data-tip="${esc(`${x.f.label}\n많이 온 달 ${num(x.a)}${x.f.unit}\n적게 온 달 ${num(x.b)}${x.f.unit}\n평균 ${num(x.m)}${x.f.unit}\n누르면 자세히`)}">` + tx(lx.toFixed(1), (ly + dy).toFixed(1), esc(x.f.label), an, 'fill:#fff;font-weight:700;font-size:12.5px') + tx(lx.toFixed(1), (ly + dy + 14).toFixed(1), `${num(x.a)} / ${num(x.b)}${x.f.unit}`, an, 'font-size:11px') + '</g>';
      });
      return svg(w, h, (t ? tx(2, 16, t, 'start', 'fill:#fff;font-weight:800;font-size:14px') : '') + g);
    }
    function radarCell(S, C, cmp) {
      const a = shape2(C, S), b = cmp && shape2(C, BASE), T = `많이 온 달과 적게 온 달, 날씨가 어떻게 달랐나`, bad = `<div class="sk-note">비·강풍·폭염이 심했던 달만 따로 보려면${more('bad')}</div>`;
      const fs = picks(C, cmp ? BASE : S, f => R(f, cmp ? BASE : S).raw).filter(f => R(f, cmp ? BASE : S).raw != null).slice(0, 6);
      if ((!a && !b) || fs.length < 3) return H(T) + note(`${S} 달이 6달 이상이어야 비교할 수 있어요 — 위 달력에서 기간을 넓혀 보세요`) + bad;
      const A = a && a.ax(fs), top = A && [...A].sort((x, y) => Math.abs(y.za - y.zb) - Math.abs(x.za - x.zb)).slice(0, 2), W = f => (hiW(f)[1] === '높은' ? ['높', '낮'] : ['많', '적']), up = x => x.za > x.zb;
      const say = top && `많이 온 ${S} 달은 적게 온 달보다 <b>${top[0].f.label}${iga(top[0].f.label)} ${W(top[0].f)[up(top[0]) ? 0 : 1]}고</b>, <b>${top[1].f.label}${iga(top[1].f.label)} ${W(top[1].f)[up(top[1]) ? 0 : 1]}${{ 높: '았', 낮: '았', 많: '았', 적: '었' }[W(top[1].f)[up(top[1]) ? 0 : 1]]}어요</b>.`;
      return H(T, '', `입도객이 많았던 절반 달과 적었던 절반 달의 날씨 평균을 겹쳐 그림 · 흰 점선 = 평균 · 바깥으로 갈수록 평균보다 큰 값 · 두 모양이 많이 벌어진 날씨일수록 입도객과 관계가 커요 · 숫자 = 많이 온 달 / 적게 온 달${(a && a.out) || (b && b.out) ? ' · 이 그래프는 코로나 기간(2020~2023) 달을 뺌' : ''}`)
        + `<div class="sk-legend"><span><i class="sk-sw" style="background:${POS}"></i>많이 온 달</span><span><i class="sk-sw" style="background:${NEG}"></i>적게 온 달 (끊긴 선)</span></div>`
        + (cmp ? (a ? radar(A, cw_(W5), small() ? 230 : 262, `${S} ${a.n}달`) : note(`${S} 달이 모자라 종합만 보여요`)) + (b ? radar(b.ax(fs), cw_(W5), small() ? 230 : 262, `종합 ${b.n}달`) : '') : radar(A, cw_(W5), small() ? 270 : 440))
        + (say ? so(`${say}${a.n < 12 ? ` ${a.n}달뿐이라 참고만 하세요.` : ''}`) : '') + bad;
    }

    // 화면 3: 달마다 판단표. 붐빔·한산 = 종합 월평균보다 5% 넘게 많고 적음
    const RISK = { 봄: ['max_gust_ms', 'rain_days'], 여름: ['rain_days', 'heatwave_days', 'tropical_night_days'], 가을: ['max_gust_ms', 'rain_mm'], 겨울: ['freezing_days', 'max_gust_ms', 'rain_days'] };
    const WACT = { freezing_days: '실내·온천·동백 상품 앞세우기', max_gust_ms: '결항 대비 일정 변경 안내', rain_days: '우천 할인·실내 코스 안내', rain_mm: '우천 할인·실내 코스 안내', heatwave_days: '물놀이·폭염 안전 안내', tropical_night_days: '야간 관광 늘리기' };
    // 달 하나의 판단 재료 (화면 3 의 칸과 팝업이 같이 씀)
    function monthInfo(m, M, C) {
      const q = M.MON.filter(r => +r.ym.slice(5) === m).map(r => ({ ym: r.ym, v: r.pd, i: C.months.indexOf(r.ym), cov: cov(r.ym) }));
      if (!q.length) return null;
      const s = SK.seasonOf(m), avA = mean(M.MON.map(r => r.pd)), v = mean(q.map(p => p.v)), d = 100 * (v / avA - 1), sea = M.MON.filter(r => r.s === s).map(r => ({ i: C.months.indexOf(r.ym) }));
      const rk = RISK[s].map(k => C.factors.find(f => f.key === k)).filter(Boolean).map(f => { const a = avgOf(mvals(C, f, q)), b = avgOf(mvals(C, f, sea)); return { f, a, b, k: a == null || !b ? 0 : a / b }; }).filter(r => r.a != null).sort((x, y) => y.k - x.k);
      return { m, q, s, v, d, avA, rk, wx: rk[0] && rk[0].k > 1.03 ? rk[0] : null,
        tier: d >= 5 ? { t: '붐비는 달', c: 'hi', a: '다른 달·덜 붐비는 곳으로 나누기', b: '손님 나누기' } : d <= -5 ? { t: '한산한 달', c: '', a: '할인·패키지로 손님 늘리기', b: '손님 늘리기' } : { t: '보통', c: '', a: '지금 수준 지키고 오래 머물게', b: '오래 머물게' } };
    }
    // 해마다 막대 + 흰 점선(종합 평균). q = [{lab, v, cov, tip}]
    function yBars(q, w, h, c, base) {
      const mx = Math.max(base || 0, ...q.map(p => p.v)) * 1.02, t = 6, b = 18, Y = v => t + (h - t - b) * (1 - v / mx), bw = w / q.length, g = Math.min(26, bw * 0.36);
      return svg(w, h, q.map((p, i) => { const x = bw * (i + .5); return `<rect x="${(x - g).toFixed(1)}" y="${Y(p.v).toFixed(1)}" width="${(2 * g).toFixed(1)}" height="${(h - b - Y(p.v)).toFixed(1)}" rx="4" fill="${c}" opacity="${p.cov ? 0.45 : 0.95}" data-tip="${esc(p.tip)}"/>` + (bw >= 20 ? tx(x, h - b - 7, bw >= 44 ? man(p.v) : Math.round(p.v / 10000), 'middle', `fill:${p.cov ? '#fff' : '#0a2233'};font-weight:700;font-size:${bw >= 34 ? 12 : 9.5}px`) : '') + tx(x, h - 4, p.lab, 'middle', 'fill:#fff;font-size:11.5px'); }).join('')
        + (base ? `<line x1="0" x2="${w}" y1="${Y(base)}" y2="${Y(base)}" stroke="#fff" stroke-width="1.8" stroke-dasharray="4 4" pointer-events="none"/>` : ''));
    }
    // 해마다 꺾은선 + 흰 점선(종합 평균). 세로축은 0부터가 아니라 가장 적은 달 근처부터 (변화를 보는 그래프)
    function yLine(q, w, h, c, base, r) {
      const [lo, hi] = r, t = 26, b = 22, Y = v => t + (h - t - b) * (1 - (v - lo) / (hi - lo || 1)), X = i => w / q.length * (i + .5), wide = w / q.length >= 40;
      return `<line x1="0" x2="${w}" y1="${Y(base).toFixed(1)}" y2="${Y(base).toFixed(1)}" stroke="#fff" stroke-width="1.8" stroke-dasharray="4 4"/>` + q.map((p, i) => (i ? `<line x1="${X(i - 1).toFixed(1)}" y1="${Y(q[i - 1].v).toFixed(1)}" x2="${X(i).toFixed(1)}" y2="${Y(p.v).toFixed(1)}" stroke="${c}" stroke-width="3.2" stroke-linecap="round"/>` : '')).join('')
        + q.map((p, i) => { const dn = i && q[i - 1].v > p.v && (i === q.length - 1 || q[i + 1].v > p.v); return `<circle cx="${X(i).toFixed(1)}" cy="${Y(p.v).toFixed(1)}" r="6.5" fill="${p.cov ? '#33475c' : c}" stroke="${p.cov ? c : '#0a2233'}" stroke-width="${p.cov ? 2.4 : 1}" data-tip="${esc(p.tip)}"/>` + (wide ? tx(X(i).toFixed(1), (Y(p.v) + (dn ? 22 : -12)).toFixed(1), man(p.v), 'middle', 'fill:#fff;font-weight:800;font-size:13px;paint-order:stroke;stroke:rgba(30,50,70,.75);stroke-width:3px') : '') + tx(X(i).toFixed(1), h - 4, p.lab, 'middle', 'fill:#fff;font-size:12px'); }).join('');
    }
    // 그래프 밑에 그 해 날씨를 줄 맞춰 (주황 = 그 달 중 가장 심했던 해). rows = [{f, vals}]
    function yRows(q, w, h, c, base, rows, rg) {
      const nm = small() ? 84 : 96, rh = small() ? 24 : 30, cw = (w - nm) / q.length, bh = h - rows.length * rh - 8;
      let g = `<g transform="translate(${nm} 0)">${yLine(q, w - nm, bh, c, base, rg)}</g>`;
      rows.forEach((x, j) => {
        const y = bh + 8 + j * rh, ok = x.vals.filter(v => v != null), top = Math.max(...ok), dif = top > Math.min(...ok);
        g += tx(0, y + rh / 2 + 3, esc(x.f.label), 'start', 'fill:#fff;font-weight:700;font-size:12px');
        x.vals.forEach((v, k) => { const on = dif && v === top; g += `<rect x="${(nm + cw * k + 1.5).toFixed(1)}" y="${y + 1.5}" width="${(cw - 3).toFixed(1)}" height="${rh - 3}" rx="4" fill="${on ? NEG : '#fff'}" opacity="${on ? 0.9 : 0.12}"/>` + tx((nm + cw * (k + .5)).toFixed(1), y + rh / 2 + 3, v == null ? '–' : num(v) + (cw > 56 ? x.f.unit : ''), 'middle', `fill:${on ? '#0a2233' : '#fff'};font-weight:${on ? 800 : 600};font-size:${cw < 36 ? 9.5 : 12}px`); });
      });
      return svg(w, h, g);
    }
    const byYr = q => q.map(p => ({ lab: `'${p.ym.slice(2, 4)}`, v: p.v, cov: p.cov, tip: `${ymK(p.ym)}\n입도객 ${fmt(p.v)}명${p.cov ? ' · 코로나 기간' : ''}` }));
    // 화면 3: 달마다 한 칸 — 해마다 꺾은선 + 그해 날씨 · 붐빔/한산 · 조심할 날씨 · 할 일 한 줄. 누르면 팝업
    function plan(S, M, C) {
      const ms = { 봄: [3, 4, 5], 여름: [6, 7, 8], 가을: [9, 10, 11], 겨울: [12, 1, 2] }[S].map(m => monthInfo(m, M, C)).filter(Boolean), all = ms.flatMap(x => x.q.map(p => p.v)).concat(ms[0].avA), lo = Math.min(...all), hi = Math.max(...all), pad = (hi - lo) * .08;
      return `<div class="sk-mg">${ms.map(x => `<button type="button" class="sk-mc on" data-skpop="m:${x.m}" aria-label="${x.m}월 자세히"><span class="hd">${x.m}월 <span class="sk-tier ${x.tier.c}">${x.tier.t}</span><small>${sgn(x.d)}</small></span>${yRows(byYr(x.q), small() ? 330 : cw_(W12) / 3 - 40, small() ? 240 : 470, HEX[S], x.avA, x.rk.map(k => ({ f: k.f, vals: x.q.map(p => k.f.values[p.i]) })), [lo - pad, hi + pad])}`
        + `<span class="ln"><b>조심할 날씨</b> ${x.wx ? `${x.wx.f.label} ${num(x.wx.a)}${x.wx.f.unit}` : '특별히 없음'}</span><span class="ln"><b>할 일</b> ${x.tier.a}${x.wx ? `, ${WACT[x.wx.f.key]}` : ''}</span></button>`).join('')}</div>`;
    }
    // 화면 3 종합 비교: 12달 원형. 고리(종합 평균)보다 바깥 = 붐빔, 안쪽 = 한산. 달을 누르면 팝업
    function clock(S, M, C, w, h) {
      const ms = [...Array(12)].map((_, i) => monthInfo(i + 1, M, C)).filter(Boolean), sm = small(), cx = w / 2, cy = h / 2, R1 = Math.min(w / 2 - (sm ? 40 : 110), h / 2 - 34), R0 = R1 * .7, r0 = R1 * .36, mx = Math.max(6, ...ms.map(x => Math.abs(x.d))), rad = d => R0 + (d > 0 ? (R1 - R0) : (R0 - r0)) * d / mx;
      const pt = (r, a) => `${(cx + r * Math.cos(a)).toFixed(1)},${(cy + r * Math.sin(a)).toFixed(1)}`, arc = (a, b, r1, r2) => `M${pt(r1, a)}A${r1.toFixed(1)},${r1.toFixed(1)} 0 0 1 ${pt(r1, b)}L${pt(r2, b)}A${r2.toFixed(1)},${r2.toFixed(1)} 0 0 0 ${pt(r2, a)}Z`;
      let g = `<circle cx="${cx}" cy="${cy}" r="${R1.toFixed(1)}" fill="rgba(255,255,255,.05)" stroke="rgba(255,255,255,.2)"/>`;
      ms.forEach(x => {
        const m0 = -Math.PI / 2 + (x.m - 1) * Math.PI / 6, a = m0 - Math.PI / 12 + .025, b = m0 + Math.PI / 12 - .025, r = rad(x.d), hi = Math.max(r, R0), lo = Math.min(r, R0), c = Math.cos(m0), s = Math.sin(m0), an = c > .3 ? 'start' : c < -.3 ? 'end' : 'middle', lx = cx + (R1 + 12) * c, ly = cy + (R1 + 12) * s + (Math.abs(c) < .3 ? (s < 0 ? -12 : 10) : 0), nr = x.d > 0 ? Math.max(R0 + 14, (hi + lo) / 2) : R0 - 15;
        g += `<g data-skpop="m:${x.m}" tabindex="0" role="button" aria-label="${x.m}월 ${x.tier.t}, 종합보다 ${sgn(x.d)}. 자세히" style="cursor:pointer" data-tip="${esc(`${x.m}월 · ${x.tier.t}\n월평균 ${man(x.v)} 명 · 종합보다 ${sgn(x.d)}\n조심할 날씨 ${x.wx ? `${x.wx.f.label} ${num(x.wx.a)}${x.wx.f.unit}` : '특별히 없음'}\n누르면 자세히`)}">`
          + `<path d="${arc(a, b, R1, r0 * .8)}" fill="rgba(255,255,255,.04)"/><path d="${arc(a, b, hi + .5, lo - .5)}" fill="${x.s === S ? HEX[S] : '#fff'}" opacity="${x.s === S ? 1 : .55}"/>`
          + tx((cx + nr * c).toFixed(1), (cy + nr * s + 4).toFixed(1), `${Math.round(x.d) > 0 ? '+' : ''}${Math.round(x.d) || 0}`, 'middle', `fill:#fff;font-weight:800;font-size:${sm ? 10 : 13}px;paint-order:stroke;stroke:rgba(20,40,60,.85);stroke-width:3.4px`)
          + tx(lx.toFixed(1), (ly + (sm ? 4 : -1)).toFixed(1), `${x.m}월`, an, `fill:#fff;font-weight:${x.s === S ? 800 : 600};font-size:${sm ? 12 : 14}px`) + (sm ? '' : tx(lx.toFixed(1), (ly + 14).toFixed(1), x.wx ? `${x.wx.f.label} ${num(x.wx.a)}${x.wx.f.unit}` : '', an, 'font-size:11.5px')) + '</g>';
      });
      g += `<circle cx="${cx}" cy="${cy}" r="${R0.toFixed(1)}" fill="none" stroke="#fff" stroke-width="2.2" stroke-dasharray="5 4" pointer-events="none"/>` + tx(cx, cy - 6, '종합 월평균', 'middle', `font-size:${sm ? 9.5 : 12}px`) + tx(cx, cy + 14, `${man(ms[0].avA)} 명`, 'middle', `fill:#fff;font-weight:800;font-size:${sm ? 12 : 17}px`);
      return svg(w, h, g);
    }
    // 원형 옆: 붐비는 달 / 보통 / 한산한 달로 묶어 할 일 비교
    function groups(M, C) {
      const ms = [...Array(12)].map((_, i) => monthInfo(i + 1, M, C)).filter(Boolean);
      return `<div class="sk-gp">${['붐비는 달', '보통', '한산한 달'].map(t => ms.filter(x => x.tier.t === t)).filter(q => q.length).map(q => { const wx = [...new Set(q.filter(x => x.wx).map(x => WACT[x.wx.f.key]))]; return `<div><div class="hd"><span class="sk-tier ${q[0].tier.c}">${q[0].tier.t}</span>${q.map(x => `<button type="button" class="sk-more" data-skpop="m:${x.m}">${x.m}월</button>`).join(' ')}</div><ul><li><b>${q[0].tier.a}</b></li>${wx.length ? `<li>날씨 대비: ${wx.join(' · ')}</li>` : ''}</ul></div>`; }).join('')}</div>`;
    }

    /* ── 팝업 (2026-12-23 최글라라): 자세한 숫자·표는 화면에 두지 않고 누르면 보여 줌 ──
       mo:2025-02 그 달이 왜 · m:7 달마다 판단 · wx:rain_mm 날씨 하나 · bad 날씨가 나쁜 달 · se 4계절끼리 · yr 해마다 */
    let ctx = null, popFrom = null;
    const Pof = (f, s) => ctx.M.MON.filter(r => s === BASE || r.s === s).map(r => ({ ym: r.ym, s: r.s, v: r.pd, w: f.values[ctx.C.months.indexOf(r.ym)] }));
    const popW = () => (small() ? 320 : 508);
    const POP = {
      mo(ym) { const B = monthBoard(ctx.S, ctx.M, ctx.C), k = B.cols.findIndex(c => c.k === ym); return k < 0 ? '' : why(B, k, ctx.M); },
      m(m) {
        const x = monthInfo(+m, ctx.M, ctx.C); if (!x) return '';
        return H(`${x.m}월은 ${x.tier.t}`, '', '흰 점선 = 고른 기간의 모든 달 평균(종합) · 옅은 막대 = 코로나 기간 · 할 일은 자료를 보고 만든 제안이에요')
          + `<div class="sk-big"><b>${sgn(x.d)}</b><span>종합(${man(x.avA)} 명)보다<br>${x.m}월 평균 ${man(x.v)} 명</span></div>` + yBars(byYr(x.q), popW(), 170, HEX[x.s], x.avA)
          + wxTable(['조심할 날씨', `${x.m}월`, `${x.s} 평균`, '견주면'], x.rk.map(r => [r.f.label, `${num(r.a)}${r.f.unit}`, num(r.b), r.k > 1.03 ? '<b>더 심함</b>' : r.k < 0.97 ? '덜함' : '비슷']))
          + so(x.tier.a, x.wx ? WACT[x.wx.f.key] : '');
      },
      wx(key) {
        const f = ctx.C.factors.find(x => x.key === key); if (!f) return '';
        const { S } = ctx, r = R(f, S), b = R(f, BASE), P = Pof(f, S), d = half(P), db = half(Pof(f, BASE)), [lo, hi] = hiW(f), cmp = cmpOn(S, 'wx') && b.raw != null, n = P.filter(p => p.w != null).length;
        const col = (x, h) => [x.raw == null ? '–' : `${x.n}달`, SK.rTxt(x.raw), SK.rTxt(x.same_month), h ? `${man(h.a)} 명` : '–', h ? `${man(h.b)} 명` : '–', h ? `<b>${sgn(h.p)}</b>` : '–'], a1 = col(r, d), a2 = col(b, db);
        const read = r.raw == null ? `상관은 ${S} 달이 6달 이상이어야 계산해요 (지금 ${n}달).` : both(r) ? '같은 달끼리 비교해도 관계가 남아 <b>믿고 볼 만해요</b>.' : sure(r) ? '같은 달끼리 비교하면 약해져서 <b>성수기 영향이 섞여</b> 있어요.' : `${r.n}달로는 우연일 수도 있어 <b>참고만</b> 하세요.`;
        return H(`${f.label} × 입도객`, cmp ? legend(S) : `${S} ${n}달`, cmp ? `점 하나 = 한 달 · ${S} 추세(색 선)와 종합 추세(흰 점선)의 기울기를 비교하세요` : '점 하나 = 한 달 · 점선 = 추세')
          + (cmp ? dots2(Pof(f, BASE), f, S, popW(), 240) : SK.wxScatter(P, { w: popW(), h: 240, lab: n <= 12 ? mlab : null, vlab: '입도객', vfmt: v => fmt(v) + '명', vax: man, wlab: f.label, wunit: f.unit }))
          + wxTable(['', S, '종합'], ['비교한 달', '상관 r', '같은 달끼리 r', `${lo} 절반 달 입도객`, `${hi} 절반 달 입도객`, '차이'].map((t, i) => [t, a1[i], a2[i]]))
          + so(d ? `${f.label}${iga(f.label)} ${hi} ${S} 달은 입도객이 <b>${Math.abs(d.p).toFixed(1)}% ${d.p > 0 ? '많았어요' : '적었어요'}</b>.` : '', read, r.raw != null && b.raw != null && r.raw * b.raw < 0 ? `종합과 <b>방향이 반대</b>예요. 종합만 보면 ${S}을 잘못 읽을 수 있어요.` : '');
      },
      bad() { return cmpOn(ctx.S, 'wx') ? q11both(ctx.S, popW(), 250) : q11(ctx.S, popW(), 250); },
      se() { return whyAll(ctx.S, ctx.M, ctx.C, allBoard(ctx.S, ctx.M, ctx.C)); },
      yr() {
        const { S, M } = ctx, ys = [...new Set(M.MON.filter(r => r.s === S).map(r => r.sy))].map(y => { const a = M.MON.filter(r => r.s === S && r.sy === y); return { y, n: a.length, v: mean(a.map(r => r.pd)), cov: y <= 2023 }; }).filter(x => x.n === 3), c = change(M, S);
        return H(`${S}끼리, 해마다 얼마나 달라졌나?`, '', `석 달이 다 있는 해만 · 월평균 입도객 · 옅은 막대 = 코로나 기간${S === '겨울' ? ' · 2024 겨울 = 2024.12~2025.02' : ''}`)
          + (ys.length ? yBars(ys.map(x => ({ lab: `'${String(x.y).slice(2)}`, v: x.v, cov: x.cov, tip: `${x.y} ${S} 월평균 ${fmt(x.v)}명` })), popW(), 210, HEX[S]) + wxTable(['해', '월평균', '한 해 전보다'], ys.map((x, i) => [`${x.y}`, `${man(x.v)} 명`, i ? sgn(100 * (x.v / ys[i - 1].v - 1)) : '–'])) : note(`석 달이 다 있는 ${S}이 없어요`))
          + (c.one ? '' : so(`${c.f} → ${c.l}년 <b>${sgn(c.p)}</b>${c.f <= 2023 ? ' (코로나로 줄었던 해와 견준 값이라 회복분이 들어 있어요)' : ''}`));
      }
    };
    const pw = document.createElement('div'); pw.className = 'sk-pw'; pw.hidden = true;
    JejuDom.set(pw, '<div class="sk-pb" role="dialog" aria-modal="true" aria-label="자세히 보기" tabindex="-1"><button type="button" class="sk-px" aria-label="닫기">×</button><div class="sk-pin" style="display:contents"></div></div>');
    document.querySelector('.ui').appendChild(pw);
    const shut = () => { if (pw.hidden) return; pw.hidden = true; const b = popFrom && document.querySelector(`#tiles [data-skpop="${popFrom}"]`); if (b) b.focus({ preventScroll: true }); };
    function pop(id) {
      const [k, v] = id.split(':'), html = ctx && POP[k] && POP[k](v); if (!html) return;
      if (pw.hidden) popFrom = id;   // 닫으면 처음 누른 자리로 돌아감
      JejuDom.set(pw.querySelector('.sk-pin'), html); pw.hidden = false; pw.firstElementChild.scrollTop = 0; pw.querySelector('.sk-px').focus({ preventScroll: true });
    }
    document.addEventListener('click', e => {
      if (e.target === pw || (e.target.closest && e.target.closest('.sk-px'))) return shut();
      const b = e.target.closest && e.target.closest('[data-skpop]'); if (b) pop(b.dataset.skpop);
    });
    document.addEventListener('keydown', e => {
      if (e.key === 'Escape') return shut();
      const b = (e.key === 'Enter' || e.key === ' ') && e.target.closest && e.target.closest('g[data-skpop],rect[data-skpop]'); if (b) { e.preventDefault(); return pop(b.dataset.skpop); }
      if (e.key === 'Tab' && !pw.hidden) { const f = [...pw.querySelectorAll('button')], a = f.indexOf(document.activeElement); if (e.shiftKey ? a <= 0 : a === f.length - 1) { e.preventDefault(); f[e.shiftKey ? f.length - 1 : 0].focus(); } }   // 팝업 안에서만 돌기
    });

    /* ── 페이지 ── */
    const lead = (t, xs) => ({ col: 6, cls: 'kpi sk-lead', html: () => `<div class="lb">${t}</div>${xs.filter(Boolean).map(x => `<p>${x}</p>`).join('')}` });
    const kp2 = (...a) => Object.assign(kp(...a), { col: 2 });
    function page(S, M) {
      const PT = ptxt(M), C = Q('/api/season/correlation', {}), c = change(M, S), c1 = cmpOn(S, 'mon'), c2 = cmpOn(S, 'wx'), c3 = cmpOn(S, 'plan');   // 화면마다 따로
      if (ctx && ctx.S !== S) { popFrom = null; shut(); }
      ctx = C && { S, M, C };
      if (!C) return { screens: [{ t: '무슨 일이 있었나', cells: [cell(12, none(`${S} 입도객과 날씨`))] }] };
      const mon = M.MON.filter(r => r.s === S), n = mon.length, avg = mean(mon.map(r => r.pd)), avA = mean(M.MON.map(r => r.pd)), dA = 100 * (avg / avA - 1), many = M.MON.length > n;
      const by = {}; mon.forEach(r => { const m = +r.ym.slice(5); (by[m] = by[m] || []).push(r.pd); });
      const ms = Object.entries(by).map(([m, a]) => ({ m: +m, v: mean(a) })).sort((x, y) => x.v - y.v), low = ms[0];
      const B = monthBoard(S, M, C), byR = (f, s) => Math.abs(R(f, s).raw || 0), list = C.factors.filter(f => R(f, S).raw != null || (c2 && f.by_season[S] && R(f, BASE).raw != null)).sort((a, b) => byR(b, S) - byR(a, S) || byR(b, BASE) - byR(a, BASE));
      // 한 줄 결론: 크게 줄어든 달 가운데 날씨도 나빴던 달이 몇 번인가
      const drop = B.cols.filter(x => !x.cov && x.dev <= -3), wxDrop = drop.filter(x => x.neg > x.pos), t1 = list.find(f => R(f, S).raw != null), hf = t1 && half(Pof(t1, S));
      const kpis = [
        lead(`${PT} ${S}, 한 줄로 보면`, [
          many ? `${S}은 1년 평균보다 <b>${Math.abs(dA).toFixed(1)}% ${dA < 0 ? '한산하고' : '붐비고'}</b>, ${ms.length > 1 ? `그중 <b>${low.m}월</b>이 가장 비어요.` : `${low.m}월 자료만 있어요.`}` : `${S} 안에서는 <b>${low.m}월</b>이 가장 비어요.`,
          !t1 ? `날씨와의 관계는 ${S} 달이 6달 이상이어야 볼 수 있어요 (지금 ${n}달).`
            : drop.length ? `${B.bl}보다 3% 넘게 줄어든 달 ${drop.length}번 중 <b>${wxDrop.length}번은 날씨도 나빴${drop.length === wxDrop.length ? '어요' : '고'}</b>${drop.length === wxDrop.length ? '.' : `, ${drop.length - wxDrop.length}번은 다른 이유를 봐야 해요.`}`
            : `${B.bl}보다 3% 넘게 줄어든 달이 없어요.`
        ]),
        kp2('users', `${S} 월평균`, `${man(avg)}<i>명</i>`, many ? `종합보다 ${sgn(dA)}${more('se')}` : `${n}달 평균`),
        kp2('up', c.one ? '해마다 변화' : `${c.f} → ${c.l}`, c.one ? '-' : `${c.p > 0 ? '+' : ''}${c.p.toFixed(1)}<i>%</i>`, c.one ? `${S}이 한 번뿐이에요` : `월평균 입도객${more('yr')}`),
        kp2('cal', '관계 큰 날씨', t1 ? `<span style="font-size:.72em">${esc(t1.label)}</span>` : '-', t1 ? `${hf ? `${hiW(t1)[1]} 달 ${sgn(hf.p)}` : ''}${more('wx:' + t1.key)}` : '6달 이상 필요')
      ];
      const dsc = '칸 숫자 = 실제 값 · 칸 색 = 그 날씨가 입도객을 줄이던 쪽인지 늘리던 쪽인지 (진할수록 평소와 많이 다름) · 비슷한 날씨는 하나로 묶음 · 달이나 날씨를 누르면 팝업으로 자세히', BB = c1 ? allBoard(S, M, C) : B, sp = BB.cols.length > 12 ? 7 : 6;   // 반은 그래프, 반은 설명 (달이 12개를 넘으면 숫자가 보이게 그래프를 조금 넓게)
      const screens = [{ t: '무슨 일이 있었나', kpis, cells: [cell(sp, H(c1 ? `1년 중 ${S}은 어디쯤? — 입도객과 날씨 나란히 보기` : `${S} 달과 해마다 — 입도객과 날씨 나란히 보기`, viewSeg(S, 'mon'), `${c1 ? `${PT}의 달마다 평균 · 흰 선 = 종합 평균 ${man(avA)} 명` : `${PT} 안의 ${S} 달만 · 흰 선 = ${B.bl}${B.same ? ' (코로나 2020~2023 제외)' : ''}`} · ${dsc}`) + legendB(BB) + board(BB, cw_(sp === 7 ? W7 : W6), small() ? 420 : 450)),
        cell(12 - sp, H('그래프를 풀어 보면', '', '왼쪽 그래프를 글로 정리한 설명이에요 · 평소 = 흰 선 · 할 일은 자료를 보고 만든 제안이에요') + explain(BB, S, M, C, ms))] }];
      if (list.length) screens.push({ t: '어떤 날씨가 흔드나', cells: [
        cell(7, H(`${S}엔 어떤 날씨와 관계있나`, viewSeg(S, 'wx'), `날씨마다 달을 반씩 나눠 입도객 분포를 비교 · 상자 = 가운데 절반의 달 · 굵은 흰 선 = 중앙값(가운데 달) · ◆ = 평균 · 수염 = 가장 적은 달 ~ 가장 많은 달 · 점 = 한 달 · 두 상자가 멀리 떨어질수록 그 날씨에 따라 입도객이 많이 달랐다는 뜻 · r = 같이 움직인 정도(-1~+1) · 차이 = 두 ◆(평균)의 차이 · 날씨를 누르면 팝업으로 자세히`)
          + `<div class="sk-legend"><span><i class="sk-sw" style="background:#fff"></i>그 날씨가 약한 달</span><span><i class="sk-sw" style="background:${NEG}"></i>강한 달 (덜 옴)</span><span><i class="sk-sw" style="background:${POS}"></i>강한 달 (더 옴)</span><span>◆ 평균</span>${c2 ? `<span><i class="sk-sw" style="background:${HEX[S]};border-radius:50%"></i>${S} 달 (상자는 종합 ${M.MON.length}달)</span>` : ''}</div>` + boxes(list, S, cw_(W7), small() ? 480 : 620, c2)),
        cell(5, radarCell(S, C, c2))
      ] });
      const T3 = `붐비는 달·한산한 달 = 종합보다 5% 넘게 많고 적은 달 · 조심할 날씨 = 그 계절 평균보다 심한 날씨 · 할 일은 자료를 보고 만든 제안이에요 · 월별 자료라 하루하루 날씨의 영향은 보이지 않아요${S === '겨울' ? ' · 제주에는 한파일(최저 -12℃ 이하)이 없어 영하인 날로 추위를 봐요' : ''} · 달을 누르면 팝업으로 자세히`;
      screens.push({ t: '어느 달에 무엇을', cells: c3 ? [
        cell(7, H('1년 열두 달, 언제 붐비고 언제 비나', viewSeg(S, 'plan'), `흰 점선 고리 = 종합 월평균 ${man(avA)} 명 · 고리보다 바깥 = 붐빔, 안쪽 = 한산 · 숫자 = 종합보다 몇 % · 달 옆 글자 = 조심할 날씨 · 색 = ${S} · ${T3}`) + clock(S, M, C, cw_(W7), small() ? 330 : 640)),
        cell(5, H('그래서 달마다 무엇을 할까', '', T3) + groups(M, C))
      ] : [cell(12, H(`그래서 ${S} 어느 달에 무엇을 할까`, viewSeg(S, 'plan'), `꺾은선 = 해마다 그 달 입도객 (세로축은 0부터가 아니에요) · 흰 점선 = 종합 월평균 ${man(avA)} 명 · 빈 점 = 코로나 기간 · 주황 칸 = 그 날씨가 가장 심했던 해 · ${T3}`) + plan(S, M, C))] });
      return { meta: '달·날씨를 누르면 자세히 · 아래로 내리면 다음 화면', screens };
    }
    if (!document.getElementById('sk-when-css')) {
      const st2 = document.createElement('style'); st2.id = 'sk-when-css';
      st2.textContent = `.sk-lead{justify-content:center;gap:calc(4*var(--u))}
        .kpi.sk-lead .lb{color:var(--accent);font-weight:700}
        .sk-lead p{margin:0;font-size:calc(15*var(--u));line-height:1.45;color:rgba(255,255,255,.92)}
        .sk-big{display:flex;align-items:center;gap:calc(12*var(--u))}
        .sk-big b{font-size:calc(34*var(--u));letter-spacing:-.02em;line-height:1;white-space:nowrap}
        .sk-big span{font-size:calc(12.5*var(--u));line-height:1.45;color:rgba(255,255,255,.88)}
        .sk-cmp{width:100%;border-collapse:collapse;font-size:calc(13*var(--u));color:#fff;font-variant-numeric:tabular-nums}
        .sk-cmp th,.sk-cmp td{padding:calc(6*var(--u)) calc(4*var(--u));text-align:right;border-bottom:1px solid rgba(255,255,255,.16);white-space:nowrap}
        .sk-cmp th:first-child{text-align:left}
        .sk-cmp thead th{font-size:calc(11.5*var(--u));font-weight:600;color:rgba(255,255,255,.8)}
        .sk-eff{display:inline-block;padding:calc(2*var(--u)) calc(7*var(--u));border-radius:calc(9*var(--u));color:#0a2233;font-size:calc(11.5*var(--u))}
        .sk-eff.no{color:rgba(255,255,255,.75);padding-right:0}
        .sk-mg{flex:1;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:calc(14*var(--u)) calc(28*var(--u))}
        .sk-mc{display:flex;flex-direction:column;gap:calc(10*var(--u));min-width:0;padding:calc(10*var(--u)) calc(6*var(--u));border:0;border-top:calc(3*var(--u)) solid rgba(255,255,255,.3);background:none;color:#fff;font:inherit;text-align:left;cursor:pointer}
        .sk-mc.on{border-top-color:var(--accent)}
        .sk-mc:hover{background:rgba(255,255,255,.1)}
        .sk-mc:focus-visible{outline:2px solid #fff;outline-offset:-2px}
        .sk-mc .hd{display:flex;align-items:center;gap:calc(10*var(--u));font-size:calc(26*var(--u));font-weight:700;line-height:1}
        .sk-mc .hd small{margin-left:auto;font-size:calc(14*var(--u));font-weight:700}
        .sk-mc .ln{display:block;font-size:calc(14.5*var(--u));line-height:1.5}
        .sk-mc .ln b{color:var(--accent)}
        .sk-tier{padding:calc(4*var(--u)) calc(11*var(--u));border-radius:calc(12*var(--u));border:1px solid rgba(255,255,255,.5);font-size:calc(12.5*var(--u));font-weight:700;white-space:nowrap}
        .sk-tier.hi{background:#fff;color:#0a2233}
        .sk-ex{flex:1;display:flex;flex-direction:column;justify-content:space-between;gap:calc(10*var(--u))}
        .sk-ex>div{border-top:1px solid rgba(255,255,255,.25);padding-top:calc(9*var(--u))}
        .sk-ex h4{margin:0 0 calc(4*var(--u));font-size:calc(16*var(--u));color:var(--accent)}
        .sk-ex p{margin:0;font-size:calc(15.5*var(--u));line-height:1.6;color:rgba(255,255,255,.92)}
        .sk-ex.sm{gap:calc(6*var(--u))}.sk-ex.sm>div{padding-top:calc(7*var(--u))}.sk-ex.sm h4{font-size:calc(14.5*var(--u));margin-bottom:calc(2*var(--u))}.sk-ex.sm p{font-size:calc(14*var(--u));line-height:1.48}
        .sk-ex b{color:#fff}.sk-ex small{font-size:calc(12.5*var(--u));color:rgba(255,255,255,.8)}
        .sk-gp{flex:1;display:flex;flex-direction:column;justify-content:space-evenly;gap:calc(14*var(--u))}
        .sk-gp>div{border-top:1px solid rgba(255,255,255,.25);padding-top:calc(14*var(--u))}
        .sk-gp .hd{display:flex;flex-wrap:wrap;align-items:center;gap:calc(8*var(--u)) calc(12*var(--u));font-size:calc(17*var(--u))}
        .sk-gp ul{margin:calc(10*var(--u)) 0 0;padding-left:calc(18*var(--u));font-size:calc(15*var(--u));line-height:1.65}
        .sk-more{border:0;padding:0;background:none;color:#fff;font:inherit;font-weight:700;cursor:pointer;text-decoration:underline;text-underline-offset:calc(3*var(--u))}
        .sk-more:focus-visible{outline:2px solid #fff;outline-offset:2px}
        .sk-pw{position:absolute;inset:0;z-index:60;display:flex;align-items:center;justify-content:center;background:rgba(6,18,30,.45)}
        .sk-pw[hidden]{display:none}
        .sk-pb{position:relative;display:flex;flex-direction:column;gap:calc(12*var(--u));width:calc(560*var(--u));max-width:94%;max-height:88%;overflow:auto;padding:calc(24*var(--u)) calc(26*var(--u));border-radius:calc(24*var(--u));color:#fff;background:linear-gradient(180deg,rgba(14,38,56,.94),rgba(10,28,42,.96));backdrop-filter:blur(calc(22*var(--u))) saturate(1.2);-webkit-backdrop-filter:blur(calc(22*var(--u))) saturate(1.2);border:1px solid rgba(255,255,255,.28);overscroll-behavior:contain}
        .sk-pb .tile-h{padding-right:calc(34*var(--u))}
        .sk-pb svg.ch{display:block;width:100%;height:auto;overflow:visible}
        .sk-pb svg.ch text{fill:rgba(255,255,255,.88);font-size:12px}
        .sk-pb .sk-px{position:absolute;top:calc(14*var(--u));right:calc(16*var(--u));width:calc(32*var(--u));height:calc(32*var(--u));border:0;border-radius:50%;background:rgba(255,255,255,.14);color:#fff;font-size:calc(19*var(--u));line-height:1;cursor:pointer}
        .sk-pb .sk-px:hover{background:rgba(255,255,255,.28)}.sk-pb .sk-px:focus-visible{outline:2px solid #fff}
        @media (max-width:860px){.sk-mg{grid-template-columns:minmax(0,1fr)}.sk-pw{position:fixed}.sk-pb{padding:calc(18*var(--u)) calc(16*var(--u));max-height:84%}.sk-lead p{font-size:calc(14*var(--u))}}
        .sk-sub{margin-top:calc(8*var(--u));font-size:calc(13*var(--u));font-weight:700;color:var(--accent)}
        .sk-mo{border:0;padding:0;background:none;color:#fff;font:inherit;font-weight:700;cursor:pointer;text-decoration:underline;text-underline-offset:calc(3*var(--u))}
        .sk-mo.on,.sk-me{color:var(--accent)}
        .sk-mo:focus-visible{outline:2px solid #fff;outline-offset:2px}
        .sk-cmp small{font-size:calc(10.5*var(--u));color:rgba(255,255,255,.75);font-weight:400}
        g[data-skpop]:focus-visible,rect[data-skpop]:focus-visible{outline:2px solid #fff;outline-offset:-2px;border-radius:6px}
        rect[data-skpop]:hover{fill:rgba(255,255,255,.1)}`;
      document.head.appendChild(st2);
    }

    SK.page('when', { need, page });
    // AI 인사이트 = 상단 검색창 드롭다운 (누게 오맨·뭐에 쓰젠과 같은 모양, season_kit.js 에서 그림 · 2026-12-22 최글라라)
    //   답 = 핵심 | 근거 데이터(고른 기간 안 숫자, '그래프 보기'로 그 칸 이동) | 기관 제안 · 질문은 고른 기간으로
    const AIQ = ko => [`${ko} 입도객과 가장 관계있는 날씨는?`, `${ko} 날씨 예보를 보고 무엇을 준비해야 하나?`, '날씨가 나쁜 달 관광객 감소에 어떻게 대비하나?'];
    if (window.JejuSearch) JejuSearch.use(SK.aiDrop('when', AIQ));   // 내 파일(season_kit.js)의 드롭다운 · /api/season/insight
  }
})();
