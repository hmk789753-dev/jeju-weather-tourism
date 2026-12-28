/* ─────────────────────────────────────────────────────────────
   어디 감나 (where.html) — 담당: 최글라라
   · 2026-12-17 최글라라: 홍미경 님 와이어프레임 톤(유리 패널·흰 글자·한 화면 고정)은 그대로 두고,
     내용을 최글라라 v3 기관용 '어디 가나'(dashboard/season/v3.html)의 구성·문장으로 바꿈.
     (12-17 밤) '보기' 탭 → 누게 오맨처럼 한 페이지 스크롤: 1줄 숫자 카드 4개, 2줄부터 한 줄에 칸 1~2개
       지도 + 검색 Top 5(순위 막대) → 순위 흐름(bump) → 관심 지역 변화(Q7) → 이 계절에만 뜨는 곳·유형(도넛)
       → 연령대별 Top 3 → 중심 관광지(내비 동선, 2026-12-21 유료관광지 입장객 대신) → 날씨 × 유형(Q12) → 4계절 한눈에
     지도 핀·읍면 이름을 누르면 오른쪽에 지역 살펴보기(/api/season/region)가 열림
   · 2026-12-17 최글라라 (1차 회의 수정사항 반영):
     - 분석 기간 = 상단 기간 달력(홍미경 period.js, api.js 가 start·end 를 붙임). 비교는 '코로나 전' 대신 '기간 첫해 → 마지막 해'
       (where 의 span·rank_first·region.first/last, region-change 는 늘 첫해 → 마지막 해)
     - 코로나 내용 축소: 추이 그래프의 2020~23 '코로나' 띠만 남김 · 목록은 Top 5 · 외지인·현지인 보기는 뺌
   · 데이터: 팀 백엔드 /api/season/*  (backend/app/routers/season_trend.py, 명세 docs/04_API_명세.md)
       /where · /region-change(Q7) · /weather-kind(Q12) · /region · /center-spots · /card-region
   · 2026-12-23 최글라라: 긴 스크롤 → 한 화면씩 넘기는 3개 화면 (① 어디로 가나 ② 관심과 소비 ③ 관광지 유형·할 일). 지도 옆 칸은 탭 3개(검색·동선 / 이 계절에만 / 연령대), 숫자 카드는 첫 화면에 안 보이는 내용만(누르면 그 그래프로). 틀은 season_kit.js
   · 인기관광지는 '검색 수' 기준 관심도이며 실제 방문객 수가 아님
   · 계산·차트·스타일은 season_kit.js (이 파일이 불러옴). 서버가 꺼지면 api.js 가 저장된 예시값(api_example.js)을 줌
   · AI 해설은 위쪽 AI 창에서만: /api/season/insight. '그래서' 자리의 인사이트(/insight/part)는 AI 없이 계산한 해석
   ───────────────────────────────────────────────────────────── */
(function () {
  const dir = document.currentScript.src.replace(/[^/]*$/, '');
  const files = ['jeju_coast.js', 'jeju_emd.js', 'season_kit.js'];   // jeju_emd.js = 읍면동 경계 (2026-12-22 홍미경)
  (function next(i) {
    if (i === files.length) return start();
    const s = document.createElement('script');
    s.src = dir + files[i] + '?v=20261223r13'; s.onload = s.onerror = () => next(i + 1);
    document.head.appendChild(s);
  })(0);

  function start() {
    const { SS, HEX, KC, UP, DOWN, fmt, pp, esc, st, Q, svg, tx, H, so, note, none, ptxt, kp, cell } = SK;
    const sec = (id, title, q, cells) => cells;   // 섹션 = 한 줄 (제목은 칸마다)
    const N = 5;   // 회의: 항목이 많으면 Top 5
    const ages = ['20대', '30대', '40대', '50대', '60대이상'];
    const W7 = 690, W6 = 585, W5 = 480, W4 = 400;   // 칸 너비 (기준 화면 · 12칸 중 7 / 6 / 5 / 4)
    const small = () => innerWidth <= 860, cw_ = w => (small() ? 400 : SK.fitW(w));   // 휴대폰은 좁은 폭으로 그려 글자가 작아지지 않게
    // 고른 기간 안에 검색 자료가 있는 계절이 하나뿐이면 '그 계절에만 뜨는 곳'(1년 평균 대비)은 의미 없음
    const oneSeason = () => SS.filter(s => (W.top[s] || []).length).length < 2;
    const RC = S => ['/api/season/region-change', { season: S, limit: '4' }];
    // 2026-12-21: 유료관광지 입장객 → 데이터랩 중심 관광지 (내비게이션 동선의 중심, 2020-01~2026-10)
    const CS = S => ['/api/season/center-spots', { season: S, limit: String(N) }];
    const CR = S => ['/api/season/card-region', { season: S, limit: String(N) }];   // 2026-12-21 BC카드 읍면동 매출
    const WK = ['avg_temp_c', 'rain_mm', 'max_gust_ms'].map(w => ['/api/season/weather-kind', { weather: w }]);   // 기온 · 강수량 · 순간풍속
    const need = S => [RC(S), ...WK, CS(S), CR(S)];
    // 지도 기호: 지도 위 기호 줄(범례)을 누르면 하나씩 켜지고 꺼짐 (2026-12-23 최글라라: 위쪽 칩과 범례를 하나로 합침)
    //   4계절 = 네 계절의 '그 계절에만 뜨는 곳' ★ 을 계절 색으로 함께 표시 (처음엔 꺼 둠)
    const LY = { top: true, lift: true, chg: true, card: true, visit: true, four: false };
    const lySvg = b => `<svg viewBox="-8 -8 16 16" aria-hidden="true">${b}</svg>`, lyStar = (c, x = 0, z = 9) => `<text x="${x}" y="${z * 0.36}" text-anchor="middle" style="fill:${c};font-size:${z}px;font-weight:800">★</text>`;
    const lyBar = S => {
      const c = HEX[S], items = [
        ['top', `검색 Top ${N}`, lySvg(`<circle r="6.5" fill="${c}"/>`), `번호 원 = ${S}에 많이 검색한 관광지`],
        ...(oneSeason() ? [] : [['lift', '이 계절에만 뜨는 곳', lySvg(`<circle r="6.8" fill="rgba(10,34,51,.85)" stroke="${c}" stroke-width="1.4"/>${lyStar(c)}`), `★ = 다른 계절보다 ${S}에 유난히 많이 찾는 곳`]]),
        ['chg', '관심 변화', lySvg(`<path d="M-7,3 L-3.5,-4 L0,3Z" fill="${UP}"/><path d="M0,-3 L7,-3 L3.5,4Z" fill="${DOWN}"/>`), '동네 이름 옆 ▲ = 관심 늘어남 · ▼ = 줄어듦'],
        ['card', '소비', lySvg('<circle r="6.8" fill="rgba(255,255,255,.2)" stroke="#fff" stroke-width="1.2" stroke-dasharray="3 2"/>'), '점선 원 = 관광객 카드 매출 Top 5 동네 (클수록 많음)'],
        ['visit', '동선 중심', lySvg('<rect x="-4.8" y="-4.8" width="9.6" height="9.6" rx="1.5" transform="rotate(45)" fill="#fff"/>'), '마름모 = 다른 관광지와 많이 이어지는 곳'],
        ...(oneSeason() ? [] : [['four', '4계절', `<svg class="w" viewBox="-20 -8 40 16" aria-hidden="true">${SS.map((x, i) => lyStar(HEX[x], -15 + i * 10, 11)).join('')}</svg>`, '★ 색 = 봄·여름·가을·겨울에 뜨는 곳을 한 지도에']])
      ];
      return `<div class="sk-ly" role="group" aria-label="지도에 표시할 기호 고르기">${items.map(([k, l, ic, t]) => `<button type="button" data-skly="${k}" class="${LY[k] ? 'on' : ''}" aria-pressed="${LY[k]}" data-tip="${esc(`${t}\n누르면 ${LY[k] ? '꺼져요' : '켜져요'}`)}">${ic}${l}</button>`).join('')}</div>`;
    };
    let W = null, PT = '', curS = '봄';
    const kc = k => KC[W.kinds.indexOf(k)] || 'rgba(255,255,255,.5)';
    const kpill = k => `<span class="sk-pill" style="border-color:${kc(k)};color:${kc(k)}">${esc(k)}</span>`;
    const ksh = (sy, s) => W.kind_share.find(x => x.sy === sy && x.season === s);
    // 기간 첫해 · 마지막 해 (그 계절 석 달이 다 있는 계절연도, API 의 span)
    const SPN = S => (W.span && W.span[S]) || [];
    const F = S => SPN(S)[0], L = S => SPN(S)[SPN(S).length - 1], ONE = S => SPN(S).length < 2;
    const FL = S => (ONE(S) ? `${L(S) || '-'}` : `${F(S)} → ${L(S)}`);
    // 유형 비중 평균: 기간 안 해 (석 달 다 찬 해가 없으면 진행 중인 해)
    const kindAvg = s => { const xs = W.kind_share.filter(x => x.season === s && (SPN(s).includes(x.sy) || (!SPN(s).length && MM && MM.has(x.sy, s)))); return Object.fromEntries(W.kinds.map(k => [k, xs.reduce((a, x) => a + x[k], 0) / (xs.length || 1)])); };
    const firstR = (S, n) => (W.rank_first && W.rank_first[S] || {})[n];   // 기간 첫해 순위
    const rgCell = (name, extra = '') => `<span data-rg="${esc(name)}" style="cursor:pointer;text-decoration:underline dotted rgba(255,255,255,.4)"${extra}>${esc(name)}</span>`;

    /* ── 제주 지도 (2026-12-21 다시 그림) ──
       · 실제 해안선(jeju_coast.js) + 관광지 실제 좌표 · 위도/경도 비율 맞춤(경도 1도 = 위도 1도 × cos 33.4°)
       · ● 검색 Top 5 (번호) · ★ 이 계절에만 뜨는 곳 · 읍면 이름 색 = 관심 변화(늘어남 주황 ▲ / 줄어듦 파랑 ▼)
       · 이름표는 핀·다른 이름표와 겹치지 않는 자리를 찾고, 멀리 밀려나면 핀과 가는 선으로 이음 */
    const MAPW = 660, MAPH = 412;   // 범례를 지도 밖 버튼으로 옮겨서 위쪽을 줄임
    const PX = lo => 30 + (lo - 126.14) * 694, PY = la => 14 + (33.575 - la) * 831;
    // 2026-12-22 최글라라: 아래 '동 지역 확대' 지도 2개는 없애고, 큰 지도를 확대·끌어서 보게 바꿈 (zoomMap)
    let DPOLY = {}, EPOLY = {};   // EPOLY: 읍면 이름 → { rs: 칸 경계, cand: 칸 안 이름 자리 후보 } (이름이 기호를 비켜 칸 안에서 옮겨 감)   // 동 이름 → { rs: 칸 경계(지도 좌표), cand: 칸 안 이름 자리 후보 [x, y, 경계까지 거리] }
    const pip = (rs, x, y) => { let c = false; rs.forEach(r => { for (let i = 0, j = r.length - 1; i < r.length; j = i++) { const [xi, yi] = r[i], [xj, yj] = r[j]; if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) c = !c; } }); return c; };
    const segD = (x, y, [ax, ay], [bx, by]) => { const dx = bx - ax, dy = by - ay, L = dx * dx + dy * dy, t = L ? Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / L)) : 0; return Math.hypot(x - ax - t * dx, y - ay - t * dy); };
    function jejuMap(S, rc) {
      const XY = W.spot_xy, col = HEX[S];
      const C = window.JEJU_COAST || {}, coast = W.coast || C.coast, islets = W.islets || C.islets || [];
      let pins = [];
      if (LY.top) W.top[S].slice(0, N).forEach((x, i) => pins.push({ name: x.name, rg: x.region, kind: 'top', no: i + 1, c: col, tip: `${S} ${i + 1}위 · ${x.name}\n검색 ${fmt(x.n)}회 (${PT} 합계)\n${x.region} · ${x.kind}` }));
      if (!oneSeason()) (LY.four ? [S, ...SS.filter(x => x !== S)] : LY.lift ? [S] : []).forEach(s => (W.lift[s] || []).filter(x => !pins.some(p => p.name === x.name)).slice(0, s === S ? 3 : 2)
        .forEach(x => pins.push({ name: x.name, rg: x.region, kind: 'lift', c: HEX[s], season: s, tip: `${x.name} · ${s}에만 뜨는 곳\n1년 평균 대비 ×${x.lift.toFixed(1)}\n${x.region} · ${x.kind}` })));
      pins = pins.filter(p => XY[p.name]).map(p => Object.assign({}, p, { x: PX(XY[p.name][1]), y: PY(XY[p.name][0]) }));
      // 소비(BC카드 읍면동 매출 Top 5): 읍면동 중심에 원 · 크기 = 매출
      const CRd = LY.card && Q(...CR(S)), CT = CRd && CRd.seasons[S] ? CRd.seasons[S].top : [];
      const cmax = Math.max(1, ...CT.map(x => x.sales_eok));
      CT.filter(x => W.region_xy && W.region_xy[x.region_name]).forEach((x, i) => {
        const [la, lo] = W.region_xy[x.region_name];
        pins.unshift({ name: `${x.region_name} ${fmt(Math.round(x.sales_eok))}억`, rg: x.region_name, kind: 'card', no: i + 1, x: PX(lo), y: PY(la), r: 8 + 16 * Math.sqrt(x.sales_eok / cmax),
          tip: `소비 ${i + 1}위 · ${x.region_name}${x.is_airport ? ' (공항)' : ''}\n${S} 관광객 카드 매출 ${fmt(x.sales_eok)}억 원 (계절 평균)` });
      });
      // 동선 중심(데이터랩 중심 관광지 Top 5): 실제 좌표에 마름모
      const AVd = LY.visit && Q(...CS(S)), AV = AVd && AVd.seasons[S] ? AVd.seasons[S].top : [];
      AV.filter(x => x.latlon).forEach((x, i) => pins.push({ name: `${x.name.length > 9 ? x.name.slice(0, 9) + '…' : x.name}`, spot: x.name, kind: 'visit', no: i + 1,
        x: PX(x.latlon[1]), y: PY(x.latlon[0]), tip: `동선 중심 ${i + 1}위 · ${x.name}\n${x.sigungu || ''} · ${x.kind || ''}\n다른 관광지와 이어지는 정도(내비) · ${PT}` }));
      // 글자 자리 찾기용 상자: 핀 기호 · 범례 · 한라산 · 읍면 이름
      const boxes = pins.map(p => ({ x0: p.x - 9, x1: p.x + 9, y0: p.y - 9, y1: p.y + 9 }));
      { const hx0 = PX(126.5331), hy0 = PY(33.3617); boxes.push({ x0: hx0 - 26, x1: hx0 + 26, y0: hy0 - 8, y1: hy0 + 20 }); }   // 한라산 글자
      Object.entries(W.towns).forEach(([n, [la, lo]]) => { if (n === '우도면') return; const tw = n.length * 11 + 16; boxes.push({ x0: PX(lo) - tw / 2, x1: PX(lo) + tw / 2, y0: PY(la) - 11, y1: PY(la) + 3 }); });   // 읍면 이름
      const hit = b => boxes.some(o => b.x0 < o.x1 && b.x1 > o.x0 && b.y0 < o.y1 && b.y1 > o.y0);
      // 2026-12-22 최글라라: 지도엔 기호만 (관광지 이름표 없앰 → 이름은 마우스를 올리면) · 빈 자리에 읍면동 이름
      const smooth = ring => {
        let q = ring.map(([la, lo]) => [PX(lo), PY(la)]);
        if (q.length > 2 && Math.hypot(q[0][0] - q[q.length - 1][0], q[0][1] - q[q.length - 1][1]) < 0.3) q = q.slice(0, -1);
        const n = q.length, P = i => q[(i + n) % n]; let d = `M${P(0)[0].toFixed(1)},${P(0)[1].toFixed(1)}`;
        for (let i = 0; i < n; i++) { const p0 = P(i - 1), p1 = P(i), p2 = P(i + 1), p3 = P(i + 2);
          d += `C${(p1[0] + (p2[0] - p0[0]) / 6).toFixed(1)},${(p1[1] + (p2[1] - p0[1]) / 6).toFixed(1)} ${(p2[0] - (p3[0] - p1[0]) / 6).toFixed(1)},${(p2[1] - (p3[1] - p1[1]) / 6).toFixed(1)} ${p2[0].toFixed(1)},${p2[1].toFixed(1)}`; }
        return d + 'Z';
      };
      let fx = '';   // 확대해도 제자리에 있는 것 (범례)
      let g = `<defs><radialGradient id="skLand" cx="50%" cy="48%" r="60%"><stop offset="0" stop-color="rgba(255,255,255,.24)"/><stop offset="1" stop-color="rgba(255,255,255,.1)"/></radialGradient></defs>`;
      // 섬: 누게 오맨 지도와 같은 3D 유리 모양(홍미경 island3d.js), 없으면 평면 모양
      const JI = window.JejuIsland;
      if (coast) g += JI ? JI.svg(smooth(coast)) : `<path d="${smooth(coast)}" fill="url(#skLand)" stroke="#fff" stroke-width="1.5" stroke-linejoin="round"/>`;
      else g += tx(MAPW / 2, 16, '섬 윤곽을 불러오지 못해 기호만 표시해요', 'middle', 'fill:rgba(255,255,255,.75);font-size:11px');
      islets.forEach(r => { g += JI ? JI.svg(smooth(r), { depth: 4, stroke: 1 }) : `<path d="${smooth(r)}" fill="rgba(255,255,255,.16)" stroke="#fff" stroke-width="1"/>`; });
      [[126.272, 33.170, 4.5, 4.5, '가파도'], [126.267, 33.118, 3, 4, '마라도']].forEach(([lo, la, rx, ry, n]) => { g += `<ellipse cx="${PX(lo)}" cy="${PY(la)}" rx="${rx}" ry="${ry}" fill="rgba(255,255,255,.16)" stroke="#fff" stroke-width="1"/>` + `<text class="sk-lb" data-p="1" data-fs="10" data-sw="2.4" x="${PX(lo) + rx + 4}" y="${Math.min(PY(la) + 4, MAPH - 7)}" text-anchor="start">${n}</text>`; });
      // 2026-12-22 홍미경: 읍면동 칸 나누기 (jeju_emd.js 경계 42곳) · 칸 색 진하기 = 검색 비중(제주 전체 검색 중 그 읍면동 몫)
      //   검색 Top 30 관광지가 없는 읍면동은 0 으로 가장 연하게 · 누른 칸은 노랗게(.sk-rgon)
      const EMD = window.JEJU_EMD;
      if (EMD && coast) {
        const RS = s => (((W.region || {})[s] || {}).recent) || {};
        const share = n => RS(S)[n] || 0;
        const vmax = Math.max(1, ...Object.keys(EMD).map(share));
        const line = ring => ring.map(([la, lo], i) => `${i ? 'L' : 'M'}${PX(lo).toFixed(1)},${PY(la).toFixed(1)}`).join('') + 'Z';
        g += `<clipPath id="skEmdClip"><path d="${smooth(coast)}${islets.map(smooth).join('')}"/></clipPath><g clip-path="url(#skEmdClip)">`;
        Object.entries(EMD).forEach(([n, rings]) => {
          const v = share(n), op = (0.04 + 0.8 * Math.pow(v / vmax, 0.7)).toFixed(2);
          g += `<path class="sk-emd${n === sideRg ? ' sk-rgon' : ''}" data-rg="${esc(n)}" d="${rings.map(line).join('')}" fill="${col}" fill-opacity="${op}" fill-rule="evenodd"
            data-tip="${esc(`${n}${/^(송산|정방|중앙|천지)동$/.test(n) ? ' (서귀동 일대)' : ''} · ${S} 검색 비중 ${v ? v.toFixed(1) + '%' : '자료 적음 (Top 30 관광지 없음)'}\n누르면 지역 정보`)}"/>`;
        });
        g += '</g>';
        // 칸 색 범례 (오른쪽 아래 바다 위): 적음 → 많음
        const ex = MAPW - 196, ey = MAPH - 22;
        fx += `<rect class="sk-zbg" x="${ex - 8}" y="${ey - 13}" width="204" height="26" rx="8" fill="rgba(12,30,44,.72)" style="display:none"/>`;
        fx += `<defs><linearGradient id="skEmdLg"><stop offset="0" stop-color="${col}" stop-opacity=".05"/><stop offset="1" stop-color="${col}" stop-opacity=".84"/></linearGradient></defs>`
          + tx(ex, ey + 4, '검색 비중', 'start', 'fill:#fff;font-size:10.5px') + tx(ex + 56, ey + 4, '적음', 'start', 'font-size:10px')
          + `<rect x="${ex + 82}" y="${ey - 5}" width="76" height="10" rx="5" fill="url(#skEmdLg)" stroke="rgba(255,255,255,.6)" stroke-width=".8"/>`
          + tx(ex + 164, ey + 4, '많음', 'start', 'font-size:10px');
      }
      // 한라산: 등고선 느낌의 점선 타원 3겹
      const hx = PX(126.5331), hy = PY(33.3617);
      [[58, 26, .22], [38, 17, .32], [20, 9, .5]].forEach(([rx, ry, op]) => { g += `<ellipse cx="${hx}" cy="${hy}" rx="${rx}" ry="${ry}" fill="none" stroke="rgba(255,255,255,${op})" stroke-dasharray="3 4"/>`; });
      g += `<path d="M${hx - 5},${hy + 3} L${hx},${hy - 5} L${hx + 5},${hy + 3}Z" fill="rgba(255,255,255,.7)"/>` + `<text class="sk-lb" data-p="0" data-fs="10.5" data-sw="2.4" x="${hx}" y="${hy + 16}" text-anchor="middle" style="fill:rgba(255,255,255,.8)">한라산</text>`;
      // 읍면 이름 (관심 변화 색)
      const chg = {}; if (rc && LY.chg) { rc.rising.forEach(x => { chg[x.region_name] = x.change_pp; }); rc.falling.forEach(x => { chg[x.region_name] = x.change_pp; }); }
      const towns = Object.assign({}, W.towns); delete towns['우도면'];
      Object.entries(towns).forEach(([n, [la, lo]]) => {
        const d = chg[n], cc = d == null ? 'rgba(255,255,255,.8)' : d > 0 ? UP : DOWN;   // 3D 섬 위에서도 읽히게 (홍미경 글자 테두리)
        g += `<text class="sk-lb" data-p="0" data-fs="11" data-sw="3" data-rg="${n}" x="${PX(lo)}" y="${PY(la)}" text-anchor="middle" style="fill:${cc};font-weight:${d == null ? 600 : 800};cursor:pointer;paint-order:stroke;stroke:rgba(10,24,36,.35)"${d != null ? ` data-tip="${esc(`${n} · 관심 ${pp(d)}\n누르면 지역 정보`)}"` : ''}>${n}${d == null ? '' : d > 0 ? ' ▲' : ' ▼'}</text>`;
      });
      if (!pins.some(p => p.name === '우도')) g += `<text class="sk-lb" data-p="1" data-fs="10" data-sw="2.4" data-rg="우도면" x="${PX(126.953)}" y="${PY(33.53)}" text-anchor="middle" style="cursor:pointer">우도</text>`;
      // 동 이름 (2026-12-22 최글라라): 이름은 반드시 자기 동 칸 안에만 → 칸 안 넓은 자리 후보를 미리 찾아 두고,
      //   zoomApply 가 화면 크기에서 글자 상자가 칸 안에 다 들어가고 다른 이름·기호와 안 겹치는 자리를 고름 (자리가 없으면 확대했을 때 나옴)
      DPOLY = {}; EPOLY = {};
      if (EMD) {
        Object.entries(EMD).filter(([n]) => /[읍면]$/.test(n)).forEach(([n, rings]) => {
          const rs = rings.map(r => r.map(([la, lo]) => [PX(lo), PY(la)]));
          let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9; rs.flat().forEach(([x, y]) => { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); });
          const cand = [], G = 24;
          for (let a = 0; a <= G; a++) for (let b = 0; b <= G; b++) { const x = x0 + (x1 - x0) * a / G, y = y0 + (y1 - y0) * b / G; if (pip(rs, x, y)) cand.push([x, y]); }
          EPOLY[n] = { rs, cand };
        });
        Object.entries(EMD).filter(([n]) => /동$/.test(n)).forEach(([n, rings]) => {
          const rs = rings.map(r => r.map(([la, lo]) => [PX(lo), PY(la)]));
          let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9; rs.flat().forEach(([x, y]) => { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); });
          const cand = [], G = 18;
          for (let a = 0; a <= G; a++) for (let b = 0; b <= G; b++) {
            const x = x0 + (x1 - x0) * a / G, y = y0 + (y1 - y0) * b / G;
            if (!pip(rs, x, y)) continue;
            let d = 1e9; rs.forEach(r => r.forEach((p, k) => { const q = r[(k + 1) % r.length]; d = Math.min(d, segD(x, y, p, q)); }));
            cand.push([x, y, d]);
          }
          cand.sort((a, b) => b[2] - a[2]);
          DPOLY[n] = { rs, cand: cand.slice(0, 24) };
          const [cx, cy] = cand.length ? cand[0] : [(x0 + x1) / 2, (y0 + y1) / 2];
          g += `<text class="sk-dn sk-lb" data-p="${2 + Math.round(1000 - (cand[0] ? cand[0][2] : 0))}" data-fs="9.5" data-sw="2.6" data-rg="${esc(n)}" x="${cx.toFixed(1)}" y="${cy.toFixed(1)}" text-anchor="middle" dominant-baseline="central">${esc(n)}</text>`;
        });
      }
      pins.filter(p => p.kind === 'card').forEach(p => { g += `<circle class="sk-pz" data-cn="${esc(p.rg)}" data-x="${p.x}" data-y="${p.y}" cx="${p.x}" cy="${p.y}" r="${p.r.toFixed(1)}" fill="rgba(255,255,255,.18)" stroke="#fff" stroke-width="1.2" stroke-dasharray="3 2" pointer-events="none"/>`; });
      // 기호만: 검색 Top = 번호 원 · 이 계절에만 뜨는 곳 = ★ 원 · 소비 = 점선 원(크기 = 매출) · 동선 중심 = 번호 마름모 (이름·숫자는 마우스를 올리면)
      g += `<g class="sk-ldr"></g>`;   // 겹친 기호를 떼어 놓을 때 원래 자리와 잇는 지시선 (zoomApply 가 채움)
      pins.forEach(p => {
        // 2026-12-22 최글라라: 관광지 기호를 누르면 그 관광지 정보 (소비 원만 읍면동 정보)
        const lift = p.kind === 'lift', sp = p.kind === 'card' ? null : (p.spot || p.name);
        const at = `data-tip="${esc(p.tip + (sp ? '\n누르면 관광지 정보' : p.rg ? '\n누르면 ' + p.rg + ' 지역 정보' : ''))}"${sp ? ` data-spot="${esc(sp)}"` : p.rg ? ` data-rg="${esc(p.rg)}"` : ''} class="sk-pin sk-pz" data-k="${p.kind}" data-x="${p.x}" data-y="${p.y}" style="cursor:pointer"`;
        if (p.kind === 'card') { g += `<g ${at}><circle cx="${p.x}" cy="${p.y}" r="${Math.max(p.r, 9).toFixed(1)}" fill="transparent"/><circle cx="${p.x}" cy="${p.y}" r="3.5" fill="#fff"/></g>`; return; }
        if (p.kind === 'visit') { g += `<g ${at}><rect x="${p.x - 7}" y="${p.y - 7}" width="14" height="14" rx="2" transform="rotate(45 ${p.x} ${p.y})" fill="#fff" stroke="rgba(10,34,51,.7)" stroke-width="1.2"/><text x="${p.x}" y="${p.y + 3.3}" text-anchor="middle" style="fill:#0a2233;font-size:9px;font-weight:800">${p.no}</text></g>`; return; }
        g += `<g ${at}><circle cx="${p.x}" cy="${p.y}" r="9" fill="${lift ? 'rgba(10,34,51,.85)' : p.c}" stroke="${lift ? p.c : 'rgba(10,34,51,.7)'}" stroke-width="1.8"/>
          <text x="${p.x}" y="${p.y + 3.8}" text-anchor="middle" style="fill:${lift ? p.c : '#0a2233'};font-size:${lift ? 11 : 10}px;font-weight:800">${lift ? '★' : p.no}</text></g>`;
      });
      return `<div class="sk-mapw">${svg(MAPW, MAPH, `<g class="sk-zg">${g}</g>${fx}`)}<div class="sk-zb"><button type="button" data-skz="in" aria-label="확대">+</button><button type="button" data-skz="out" aria-label="축소">−</button><button type="button" data-skz="0" aria-label="처음 크기로" title="처음 크기로">⟲</button></div></div>`;
    }


    // 2026-12-22 최글라라: popular_spot_monthly 의 2023-04 ~ 08 에는 아래 관광지가 빠져 있음 (2022·2024 같은 달엔 늘 Top 30, 같은 달 내비 자료엔 있음).
    //   인기가 떨어진 것이 아니라 자료가 빈 것 → 2023 봄·여름과 비교하는 문장·선에서 빼고 '참고만' 표시. 원본이 채워지면 이 줄들을 지우면 됨
    const GAPSPOT = ['협재해수욕장', '곽지해수욕장', '이호테우해변', '한라산둘레길사려니숲길', '천지연폭포', '월정리해변', '정방폭포', '표선해수욕장', '중문색달해변', '금오름', '새별오름'];
    const gapS = S => S === '봄' || S === '여름', gapAt = (S, n, y) => gapS(S) && +y === 2023 && GAPSPOT.includes(n);
    const gapCmp = S => gapS(S) && !ONE(S) && (F(S) === 2023 || L(S) === 2023);   // 2023 봄·여름이 비교의 한쪽
    const GAPTX = '2023년 4~8월 검색 자료에 협재·곽지·이호테우 등 11곳이 빠져 있어 <b>참고만</b> 하세요';
    /* 계절별 공통 계산 */
    let MM = null;
    function seasonInfo(S) {
      const hist = W.rank_hist[S], hy = Object.keys(Object.values(hist)[0] || {}).map(Number).sort().filter(y => MM.VY.includes(y));
      const yrs = MM.VY.filter(y => ksh(y, S));
      const a0 = ksh(F(S), S), a1 = ksh(L(S), S);
      const moved = a0 && a1 && !ONE(S) ? W.kinds.slice(0, 5).map(k => ({ k, d: a1[k] - a0[k] })).sort((a, b) => Math.abs(b.d) - Math.abs(a.d))[0] : { k: '-', d: null };
      const newIn = ONE(S) ? [] : W.top[S].slice(0, N).filter(x => !gapAt(S, x.name, F(S)) && (!firstR(S, x.name) || firstR(S, x.name) > N));
      return { hist, hy, yrs, moved, newIn };
    }
    /* ── 검색 Top 5 ↔ 동선 중심 Top 5 나란히 (같은 곳은 곡선으로 이음) ── */
    function vsList(S, srch, vis, w) {
      const rh = small() ? 54 : 57, h = rh * 5 + 26, cw = (w - (small() ? 40 : 90)) / 2, lx = 0, rx = w - cw, sn = srch.map(x => x.name), vn = vis.map(x => x.name);
      let g = tx(lx, 12, '검색 Top 5 (관심)', 'start', 'font-size:11.5px') + tx(w, 12, '동선 중심 Top 5 (내비)', 'end', 'font-size:11.5px');
      const Y = i => 26 + i * rh + rh / 2;
      sn.forEach((n, i) => { const j = vn.indexOf(n); if (j >= 0) g += `<path d="M${cw + 4},${Y(i)} C${w / 2},${Y(i)} ${w / 2},${Y(j)} ${rx - 4},${Y(j)}" fill="none" stroke="${HEX[S]}" stroke-width="2" opacity=".9"/>`; });
      const row = (x, i, right, on) => {
        const y = Y(i), x0 = right ? rx : lx, nm = x.name.length > 9 ? x.name.slice(0, 8) + '…' : x.name;
        let s = `<rect x="${x0}" y="${y - rh / 2 + 4}" width="${cw}" height="${rh - 8}" rx="9" fill="${on ? 'rgba(255,255,255,.16)' : 'rgba(255,255,255,.05)'}" stroke="${on ? HEX[S] : 'rgba(255,255,255,.15)'}"/>`;
        const cx = right ? x0 + cw - 16 : x0 + 16;
        s += `<circle cx="${cx}" cy="${y}" r="10" fill="${on ? HEX[S] : 'rgba(255,255,255,.18)'}"/>` + tx(cx, y + 4, i + 1, 'middle', `fill:${on ? '#0a2233' : '#fff'};font-weight:800;font-size:11px`);
        s += tx(right ? x0 + cw - 32 : x0 + 32, y - 1, esc(nm), right ? 'end' : 'start', `fill:${on ? '#fff' : 'rgba(255,255,255,.7)'};font-weight:700;font-size:13.5px`);
        s += tx(right ? x0 + cw - 32 : x0 + 32, y + 13, esc(x.lab), right ? 'end' : 'start', 'font-size:11px');
        return `<g data-spot="${esc(x.name)}" style="cursor:pointer" data-tip="${esc(x.tip)}">${s}</g>`;
      };
      srch.forEach((x, i) => { g += row(x, i, false, vn.includes(x.name)); });
      vis.forEach((x, i) => { g += row(x, i, true, sn.includes(x.name)); });
      return svg(w, h, g);
    }

    /* ── 어디 감나 그래프 (2026-12-22 최글라라) — 21st.dev 의 Rank Slope · Dumbbell · Bubble · Bullet 모양을 참고해 SVG 로 직접 그림.
       칸마다 다른 모양을 써서 무엇을 비교하는지 구분되게 함 ── */
    // 글자가 서로·동그라미와 안 겹치는 자리 찾기 (오른쪽 → 왼쪽 → 위 → 아래)
    function placeLabels(ps, w, h) {
      const box = [], hit = b => box.some(o => b.x < o.x + o.w && b.x + b.w > o.x && b.y < o.y + o.h && b.y + b.h > o.y), out = b => b.x < 0 || b.x + b.w > w || b.y < 0 || b.y + b.h > h;
      ps.forEach(p => box.push({ x: p.x - p.r, y: p.y - p.r, w: 2 * p.r, h: 2 * p.r }));
      return ps.map(p => {
        const lw = p.name.length * 12.5 + 2, c = [[p.x + p.r + 4, p.y + 4, 'start'], [p.x - p.r - 4, p.y + 4, 'end'], [p.x, p.y - p.r - 5, 'middle'], [p.x, p.y + p.r + 13, 'middle']]
          .map(([x, y, a]) => ({ lx: x, ly: y, a, b: { x: a === 'start' ? x : a === 'end' ? x - lw : x - lw / 2, y: y - 11, w: lw, h: 14 } }));
        const ok = c.find(q => !hit(q.b) && !out(q.b)) || c.find(q => !out(q.b)) || c[0];
        box.push(ok.b);
        return ok;
      });
    }
    // 지역: 검색 순위 × 카드 순위 (대각선 = 관심만큼 돈도 씀, 위 = 돈을 더 씀) · 원 크기 = 카드 매출
    function rankBubble(ps, { w, h }) {
      const n = ps.length, pad = { l: 46, r: 24, t: 24, b: 34 }, iw = w - pad.l - pad.r, ih = h - pad.t - pad.b, mx = Math.max(...ps.map(p => p.sales));
      const X = r => pad.l + iw * (n - r) / (n - 1), Y = r => pad.t + ih * (r - 1) / (n - 1);
      let g = `<polygon points="${pad.l},${pad.t} ${w - pad.r},${pad.t} ${pad.l},${h - pad.b}" fill="${UP}" opacity=".08"/><polygon points="${w - pad.r},${h - pad.b} ${w - pad.r},${pad.t} ${pad.l},${h - pad.b}" fill="${DOWN}" opacity=".08"/>`;
      g += `<line x1="${X(n)}" y1="${Y(n)}" x2="${X(1)}" y2="${Y(1)}" stroke="#fff" stroke-dasharray="5 4" opacity=".6"/>`;
      g += tx(pad.l + 8, pad.t + 14, '관심보다 돈을 더 씀', 'start', `fill:${UP};font-weight:700;font-size:12px`) + tx(w - pad.r - 8, h - pad.b - 8, '관심보다 돈을 덜 씀', 'end', `fill:${DOWN};font-weight:700;font-size:12px`);
      [1, Math.round((n + 1) / 2), n].forEach(r => { g += tx(pad.l - 8, Y(r) + 4, r + '위', 'end') + tx(X(r), h - pad.b + 16, r + '위'); });
      g += tx(pad.l + iw / 2, h - 3, '검색 순위 (오른쪽일수록 관심 많음) →', 'middle', 'font-size:11.5px') + tx(4, 12, '↑ 카드 순위 (위일수록 돈을 많이 씀)', 'start', 'font-size:11.5px');
      const q = ps.map(p => ({ ...p, x: X(p.s), y: Y(p.c), r: w < 500 ? 4 + 8 * Math.sqrt(p.sales / mx) : 5 + 13 * Math.sqrt(p.sales / mx) })), lb = placeLabels(q, w, h - pad.b + 4);
      q.forEach((p, i) => {
        const c = Math.abs(p.gap) <= 2 ? '#fff' : p.gap > 0 ? UP : DOWN;
        g += `<g data-rg="${esc(p.name)}" style="cursor:pointer" data-tip="${esc(p.tip)}"><circle cx="${p.x}" cy="${p.y}" r="${p.r.toFixed(1)}" fill="${c}" fill-opacity=".55" stroke="${c}" stroke-width="1.4"/>${tx(lb[i].lx, lb[i].ly, esc(p.name), lb[i].a, 'fill:#fff;font-weight:700;font-size:12px')}</g>`;
      });
      return svg(w, h, g);
    }
    // 첫해 ○ → 마지막 해 ● (Dumbbell)
    function dumbbell(rows, { w, rowH = 32, y0, y1, on }) {
      const l = 74, r = 84, h = rows.length * rowH + 24, mx = Math.max(...rows.flatMap(x => [x.a, x.b])) || 1, X = v => l + (w - l - r) * v / mx;
      let g = `<circle cx="${l + 5}" cy="9" r="4.5" fill="rgba(10,34,51,.75)" stroke="#fff" stroke-width="1.6"/>` + tx(l + 14, 13, y0, 'start', 'fill:#fff;font-size:12px') + `<circle cx="${l + 65}" cy="9" r="5" fill="#fff"/>` + tx(l + 75, 13, y1, 'start', 'fill:#fff;font-size:12px');
      rows.forEach((x, i) => {
        const y = 24 + i * rowH + rowH / 2, c = x.b >= x.a ? UP : DOWN;
        g += `<g data-rg="${esc(x.name)}" style="cursor:pointer" data-tip="${esc(x.tip)}"><rect x="0" y="${y - rowH / 2 + 1}" width="${w}" height="${rowH - 2}" rx="6" fill="${x.name === on ? 'rgba(255,255,255,.16)' : 'transparent'}"/><line x1="${l}" x2="${w - r}" y1="${y}" y2="${y}" stroke="rgba(255,255,255,.12)"/>`
          + tx(l - 10, y + 4, esc(x.name), 'end', 'fill:#fff;font-weight:700;font-size:13px') + `<line x1="${X(x.a)}" x2="${X(x.b)}" y1="${y}" y2="${y}" stroke="${c}" stroke-width="5" opacity=".6"/>`
          + `<circle cx="${X(x.a)}" cy="${y}" r="5.5" fill="rgba(10,34,51,.75)" stroke="${c}" stroke-width="1.8"/><circle cx="${X(x.b)}" cy="${y}" r="6.5" fill="${c}"/>` + tx(w, y + 4, `${x.b >= x.a ? '▲' : '▼'} ${pp(x.b - x.a)}`, 'end', 'fill:#fff;font-weight:700;font-size:12.5px') + '</g>';
      });
      return svg(w, h, g);
    }
    // 첫해 순위 ↔ 마지막 해 순위 (Rank Slope)
    function rankSlope(rows, { w, h, y0, y1 }) {
      const mx = Math.max(...rows.flatMap(x => [x.a, x.b])), pt = 26, Y = r => pt + (h - pt - 12) * (r - 1) / (mx - 1 || 1), xl = w * 0.36, xr = w * 0.64;
      const spread = k => { const a = rows.map((x, i) => ({ i, y: Y(x[k]) })).sort((p, q) => p.y - q.y); a.forEach((p, j) => { if (j && p.y < a[j - 1].y + 17) p.y = a[j - 1].y + 17; }); const over = a.length ? a[a.length - 1].y - (h - 6) : 0; if (over > 0) for (let j = a.length - 1, lim = h - 6; j >= 0; j--, lim -= 17) a[j].y = Math.min(a[j].y, lim); return Object.fromEntries(a.map(p => [p.i, p.y])); };
      const L = spread('a'), R = spread('b'), cut = s => (s.length > 9 ? s.slice(0, 8) + '…' : s);
      let g = tx(xl, 12, y0, 'middle', 'fill:#fff;font-weight:700') + tx(xr, 12, y1, 'middle', 'fill:#fff;font-weight:700') + [xl, xr].map(x => `<line x1="${x}" x2="${x}" y1="${pt - 6}" y2="${h - 4}" stroke="rgba(255,255,255,.3)"/>`).join('');
      rows.forEach((x, i) => {
        const c = x.b < x.a ? UP : DOWN;
        g += `<g data-spot="${esc(x.name)}" style="cursor:pointer" data-tip="${esc(x.tip)}"><line x1="${xl}" y1="${L[i]}" x2="${xr}" y2="${R[i]}" stroke="${c}" stroke-width="2.6" opacity=".9"/><circle cx="${xl}" cy="${L[i]}" r="4" fill="${c}"/><circle cx="${xr}" cy="${R[i]}" r="5" fill="${c}"/>`
          + tx(xl - 10, L[i] + 4, `${esc(cut(x.name))} <tspan style="fill:#fff;font-weight:700">${x.a}위</tspan>`, 'end', 'font-size:12px') + tx(xr + 10, R[i] + 4, `<tspan style="fill:#fff;font-weight:800">${x.b}위</tspan> ${esc(cut(x.name))}`, 'start', 'fill:#fff;font-weight:700;font-size:12px') + '</g>';
      });
      return svg(w, h, g);
    }
    // 유형 비중: 막대 = 고른 계절. cmp 면 그 아래에 종합(4계절 평균) 막대와 차이. 순서·눈금은 두 보기가 같음
    function kindBars(rows, S, { w, cmp, on }) {
      const l = 92, r = cmp ? 118 : 62, rh = small() ? 48 : cmp ? 49 : 58, bh = small() ? (cmp ? 13 : 18) : (cmp ? 18 : 26), h = rows.length * rh + 4, mx = Math.max(...rows.map(x => x.max)) || 1, X = v => (w - l - r) * v / mx;
      let g = '';
      rows.forEach((x, i) => {
        const y = 2 + i * rh + rh / 2, bs = cmp ? [[x.v, HEX[S], y - bh - 1], [x.avg, 'rgba(255,255,255,.85)', y + 1]] : [[x.v, HEX[S], y - bh / 2]];
        g += `<g${x.pick ? ` data-skkd="${esc(x.k)}" tabindex="0" role="button" aria-pressed="${x.k === on}" aria-label="${esc(x.k)} 달마다 보기" style="cursor:pointer"` : ''} data-tip="${esc(`${x.k}\n${S} ${x.v.toFixed(1)}%${x.avg == null ? '' : `\n종합 ${x.avg.toFixed(1)}% (4계절 평균)`}`)}"><rect x="0" y="${y - rh / 2 + 2}" width="${w}" height="${rh - 4}" rx="8" fill="${x.k === on ? 'rgba(255,255,255,.1)' : 'transparent'}" stroke="${x.k === on ? 'rgba(255,255,255,.75)' : 'none'}" stroke-width="1.4"/>` + tx(8, y + 5, esc(x.k), 'start', 'fill:#fff;font-weight:700;font-size:13px')
          + bs.map(([v, c, y0]) => `<rect x="${l}" y="${y0}" width="${w - l - r}" height="${bh}" rx="4" fill="rgba(255,255,255,.08)"/><rect x="${l}" y="${y0}" width="${Math.max(2, X(v)).toFixed(1)}" height="${bh}" rx="4" fill="${c}"/>`
            + tx(w - r + 44, y0 + bh / 2 + 5, `${Math.round(v)}%`, 'end', `fill:#fff;font-weight:800;font-size:${cmp ? 13 : 15}px`)).join('')
          + (cmp ? tx(w - 6, y + 5, Math.abs(x.v - x.avg) < 0.5 ? '비슷' : pp(x.v - x.avg), 'end', 'fill:#fff;font-size:12.5px;font-weight:700') : '') + '</g>';
      });
      return svg(w, h, g);
    }
    // 유형 하나의 12달 비중(막대) + 기온(선) · 고른 계절의 달만 색
    function kindMonths(T, q, wt, { w, h }) {
      const pad = { l: 8, r: 8, t: 26, b: 22 }, n = wt.months.length, bw = (w - pad.l - pad.r) / n, ih = h - pad.t - pad.b, mx = Math.max(...q.monthly_share_pct) || 1, tm = wt.monthly_weather, t0 = Math.min(...tm), t1 = Math.max(...tm);
      const X = i => pad.l + bw * (i + .5), Y = v => pad.t + ih * (1 - .86 * v / mx), YT = v => pad.t + 8 + (ih - 44) * (1 - (v - t0) / (t1 - t0 || 1));
      let g = '';
      wt.months.forEach((m, i) => {
        const v = q.monthly_share_pct[i], on = SK.seasonOf(m) === T;
        g += `<g data-tip="${esc(`${m}월 · ${q.kind}\n검색 비중 ${v.toFixed(1)}%\n평균기온 ${tm[i]}℃`)}"><rect x="${(X(i) - bw * .38).toFixed(1)}" y="${Y(v).toFixed(1)}" width="${(bw * .76).toFixed(1)}" height="${(pad.t + ih - Y(v)).toFixed(1)}" rx="4" fill="${on ? HEX[T] : 'rgba(255,255,255,.24)'}"/>`
          + tx(X(i), pad.t + ih - 7, `${Math.round(v)}${small() ? '' : '%'}`, 'middle', `fill:${on ? '#0a2233' : '#fff'};font-weight:700;font-size:12px`) + tx(X(i), h - 5, `${m}월`, 'middle', `fill:#fff;font-weight:${on ? 800 : 500};font-size:${small() ? 11 : 12}px`) + '</g>';
      });
      g += `<path d="${tm.map((v, i) => `${i ? 'L' : 'M'}${X(i).toFixed(1)},${YT(v).toFixed(1)}`).join('')}" fill="none" stroke="#fff" stroke-width="2.4" stroke-linejoin="round" pointer-events="none"/>`;
      tm.forEach((v, i) => { g += `<circle cx="${X(i).toFixed(1)}" cy="${YT(v).toFixed(1)}" r="3.2" fill="#fff" pointer-events="none"/>`; });
      [tm.indexOf(t0), tm.indexOf(t1)].forEach(i => { g += tx(X(i), YT(tm[i]) - 9, `${Math.round(tm[i])}℃`, 'middle', 'fill:#fff;font-weight:700;font-size:12px'); });
      return svg(w, h, g);
    }
    // 1년 평균(×1)에서 얼마나 멀리 (Lollipop)
    function lollipop(rows, { w, rowH = small() ? 48 : 66 }) {
      const l = 168, r = 26, h = rows.length * rowH + 22, mx = Math.max(...rows.map(x => x.v), 2), X = v => l + (w - l - r) * (v - 1) / (mx - 1);
      let g = `<line x1="${X(1)}" x2="${X(1)}" y1="16" y2="${h}" stroke="rgba(255,255,255,.55)" stroke-dasharray="4 3"/>` + tx(X(1), 11, '1년 평균', 'middle', 'font-size:11.5px');
      rows.forEach((x, i) => {
        const y = 22 + i * rowH + rowH / 2, nm = x.name.length > 11 ? x.name.slice(0, 10) + '…' : x.name;
        g += `<g data-spot="${esc(x.name)}" style="cursor:pointer" data-tip="${esc(x.tip)}"><rect x="0" y="${y - rowH / 2}" width="${w}" height="${rowH}" fill="transparent"/>` + tx(0, y - 1, esc(nm), 'start', 'fill:#fff;font-weight:700;font-size:13.5px') + tx(0, y + 14, esc(x.sub), 'start', 'font-size:11px')
          + `<line x1="${X(1)}" x2="${X(x.v)}" y1="${y}" y2="${y}" stroke="${x.c}" stroke-width="3" opacity=".7"/><circle cx="${X(x.v)}" cy="${y}" r="18" fill="${x.c}"/>` + tx(X(x.v), y + 4, `×${x.v.toFixed(1)}`, 'middle', 'fill:#0a2233;font-weight:800;font-size:12px') + '</g>';
      });
      return svg(w, h, g);
    }
    // 관광지 × 연령대: 원 = 그 연령대 Top 3 (숫자 = 순위, 클수록 위)
    function ageDots(by, w) {
      const names = [...new Set(ages.flatMap(a => by[a] || []))], sc = n => ages.reduce((t, a) => { const i = (by[a] || []).indexOf(n); return t + (i < 0 ? 0 : 3 - i); }, 0), rows = names.sort((a, b) => sc(b) - sc(a));
      const l = w < 500 ? 136 : 170, mc = w < 500 ? 9 : 11, rh = small() ? 36 : Math.min(42, 300 / rows.length), h = rows.length * rh + 28, cw = (w - l) / ages.length;
      let g = ages.map((a, j) => tx(l + cw * (j + .5), 13, a, 'middle', 'fill:#fff;font-weight:700;font-size:13px')).join('');
      rows.forEach((n, i) => {
        const y = 26 + i * rh + rh / 2, on = ages.map(a => (by[a] || []).indexOf(n));
        g += `<g data-spot="${esc(n)}" style="cursor:pointer"><rect x="0" y="${y - rh / 2}" width="${w}" height="${rh}" fill="${i % 2 ? 'transparent' : 'rgba(255,255,255,.05)'}"/>` + tx(6, y + 4, esc(n.length > mc ? n.slice(0, mc - 1) + '…' : n), 'start', 'fill:#fff;font-weight:700;font-size:13px');
        on.forEach((k, j) => { const x = l + cw * (j + .5); g += k < 0 ? `<circle cx="${x}" cy="${y}" r="2.5" fill="rgba(255,255,255,.35)"/>` : `<g data-tip="${esc(`${ages[j]} ${k + 1}위\n${n}`)}"><circle cx="${x}" cy="${y}" r="${15 - k * 2.5}" fill="${HEX[curS]}" fill-opacity="${[1, .7, .4][k]}"/>${tx(x, y + 4, k + 1, 'middle', `fill:${k < 2 ? '#0a2233' : '#fff'};font-weight:800;font-size:12px`)}</g>`; });
        g += '</g>';
      });
      return { svg: svg(w, h, g), rows, all: rows.filter(n => ages.every(a => (by[a] || []).includes(n))), solo: ages.map(a => [a, (by[a] || []).filter(n => sc(n) && ages.filter(b => (by[b] || []).includes(n)).length === 1)]).filter(x => x[1].length) };
    }

    /* ── 한 페이지 (스크롤) — 2026-12-21 데이터 구성 개선 ──
       2026-12-22: 겹치던 칸을 합치고(17칸 → 11칸), 같이 볼 자료를 한 그래프에 둠
       ① 지도 + 검색↔동선 ②③ 검색 × 카드(누르면 읍면동별 관심 변화 팝업) + 동선 중심 변화 ④ 유형: 4계절 + 날씨 상관 ⑤⑥ 이 계절에만 뜨는 곳 + 연령대 + 그래서 무엇을 할까 */
    let chgHtml = null, chgPs = [];   // 관심 변화 팝업 내용 (page 가 채움)
    function page(S, M) {
      const { newIn } = seasonInfo(S), hot = oneSeason() ? null : W.lift[S][0];
      const rc = Q(...RC(S)), ri = rc && rc.rising[0], fa = rc && rc.falling[0];
      const a = Q(...CS(S)), A = a && a.seasons[S];
      const NOK = '<span style="font-size:.7em">자료 없음</span>', RS = W.region[S] || {};
      const rTop = Object.entries(RS.recent || RS.last || {}).sort((x, y) => y[1] - x[1])[0];   // #11: 1년만 골라 변화를 못 볼 때 '--' 대신
      // ① 지도 + 검색 Top 5 ↔ 동선 중심 Top 5
      const was = n => (ONE(S) ? '' : gapAt(S, n, F(S)) ? ' · 2023년 자료 빔' : ` · ${F(S)}년 ${firstR(S, n) && firstR(S, n) <= 30 ? firstR(S, n) + '위' : '30위 밖'}`);
      const srch = W.top[S].slice(0, N).map(x => ({ name: x.name, lab: `검색 ${(x.n / 10000).toFixed(1)}만${was(x.name)}`, tip: `${x.name} · ${x.kind} · ${x.region}\n검색 ${fmt(x.n)}회 (${PT})\n누르면 관광지 정보` }));
      const vis = (A ? A.top : []).slice(0, N).map(r => ({ name: r.name, lab: `${r.kind || '-'} · ${r.sigungu || ''}`, tip: `${r.name}\n동선 중심 ${r.rank}위 (${PT})\n연결 점수 ${r.score}\n누르면 관광지 정보` }));
      const both = srch.filter(x => vis.some(v => v.name === x.name)).map(x => x.name);
      const mapC = cell(7, H(`${S} 지도`, '기호를 눌러 켜고 끄기', '칸 색 = 검색 비중 (진할수록 많이 찾음) · 휠·＋−로 확대, 끌어서 이동 · 동네나 기호를 누르면 정보') + lyBar(S) + jejuMap(S, rc));
      const topH = (H(vis.length ? `${S} 검색 Top ${N} ↔ 동선 중심 Top ${N}` : `${S} 검색 Top ${N}`, '', `왼쪽 = 많이 찾아본 곳 · 오른쪽 = 내비게이션에서 다른 관광지와 많이 이어지는 곳 (방문객 수 아님) · 선 = 둘 다 든 곳`) + vsList(S, srch, vis, cw_(W5))
          + SK.soAi('spots', S, {}, !vis.length ? `고른 기간에는 ${S} 동선 중심 자료가 없어요` : both.length ? `<b>${both.map(esc).join(' · ')}</b> — 관심도 많고 실제 동선의 중심이에요` : '검색 상위와 동선 중심이 하나도 안 겹쳐요'));
      // ② 지역: 관심(검색)과 소비(카드)를 한 그래프에 + 관심 변화
      const cr = Q(...CR(S)), C = cr && cr.seasons[S], rowR = [], CHB = '<button type="button" class="sk-morebtn" data-skchg>관심 변화 보기</button>';
      chgPs = [];
      const both2 = C ? C.regions.filter(x => x.search_rank && !x.is_airport) : [];
      if (both2.length >= 4) {
        // 두 자료에 다 있는 동네끼리 다시 순위 매김 (1위 ~ n위)
        const n = both2.length, rk = k => { const o = both2.slice().sort((a, b) => a[k] - b[k]); return x => o.indexOf(x) + 1; }, rs = rk('search_rank'), rcd = rk('rank');
        const ps = both2.map(x => { const s1 = rs(x), c1 = rcd(x); return { name: x.region_name, s: s1, c: c1, gap: s1 - c1, sales: x.sales_eok, ind: x.main_industry, tip: `${x.region_name}\n검색 ${s1}위 (제주의 ${x.search_share_pct}%)\n카드 ${c1}위 · ${fmt(Math.round(x.sales_eok))}억 원\n주 업종 ${x.main_industry} ${x.main_industry_pct}%\n누르면 지역 정보` }; });
        const rho = 1 - 6 * ps.reduce((t, p) => t + p.gap ** 2, 0) / (n * (n * n - 1)), sig = Math.abs(rho) >= 1.96 / Math.sqrt(n);
        const hi = ps.slice().sort((a, b) => b.gap - a.gap)[0], lo = ps.slice().sort((a, b) => a.gap - b.gap)[0];
        rowR.push(cell(7, H('관심 많은 동네에서 돈도 쓸까?', CHB, `BC카드 내국인 관광객 · 자료가 다 있는 ${n}곳(공항 제외) · 원 크기 = 카드 매출 · 점선 = 관심만큼 돈도 쓰는 곳`) + `<div class="sk-chg" data-skchg>${rankBubble(ps, { w: cw_(W7), h: small() ? 330 : 425 })}</div>`
          + SK.soAi('card', S, {}, `${sig ? `관심이 많은 동네일수록 돈도 ${rho > 0 ? '많이' : '적게'} 쓰는 편이에요` : '관심 순위와 소비 순위의 관계가 뚜렷하지 않아요 (우연일 수 있는 크기)'} (r ${SK.rTxt(rho)})`,
            hi.gap > 2 ? `<b>${esc(hi.name)}</b>: 검색 ${hi.s}위 · 카드 ${hi.c}위 — 관심보다 돈을 더 쓰는 곳 (${esc(hi.ind)})` : '', lo.gap < -2 ? `<b>${esc(lo.name)}</b>: 검색 ${lo.s}위 · 카드 ${lo.c}위 — 찾아보지만 돈은 덜 쓰는 곳` : '')));
        chgPs = ps;
      } else rowR.push(cell(7, H('관심 많은 동네에서 돈도 쓸까?', CHB) + note(C ? '검색과 카드 자료가 다 있는 동네가 모자라 비교할 수 없어요' : '고른 기간에는 지역 카드 자료가 없어요')));
      // 읍면동별 관심 변화 = 팝업 (버블 그래프나 '관심 변화' 버튼을 누르면). 누른 동네가 많이 변한 8곳에 없으면 맨 위에 넣어 줌
      chgHtml = name => {
        const T = `<h2>읍면동별 관심 변화</h2><div class="sk-note"><b style="color:${HEX[S]}">${S}</b>${rc ? ` · ${FL(S)}` : ''} · 제주 전체 검색 중 그 동네 몫</div>`, p = chgPs.find(x => x.name === name);
        const me = p ? `<div class="sk-rk2"><div class="sk-rk sub"><span><b class="sk-chn">${esc(name)}</b> 검색 ${p.s}위 · 카드 ${p.c}위 · 매출 ${fmt(Math.round(p.sales))}억 원<br>${p.gap > 2 ? '관심보다 돈을 더 쓰는 곳' : p.gap < -2 ? '찾아보지만 돈은 덜 쓰는 곳' : '관심만큼 돈도 쓰는 곳'} · 주 업종 ${esc(p.ind)}</span></div></div>` : '';
        const more = name ? `<button type="button" class="sk-morebtn" data-rg="${esc(name)}">${esc(name)} 정보 보기</button>` : '';
        if (!rc) return T + me + note(`관심 변화는 기간 안에 석 달이 다 있는 ${S}이 두 번 이상 있어야 비교해요`) + more;
        const row = (n, a, b) => ({ name: n, a, b, tip: `${n} · ${S}\n${F(S)}년 ${a}% → ${L(S)}년 ${b}%\n누르면 지역 정보` }), it = [...rc.rising, ...rc.falling.slice().reverse()].map(x => row(x.region_name, x.base_share_pct, x.share_pct));
        const RG = W.region[S] || {}, a = RG.first && RG.first[name], b = RG.last && RG.last[name];
        if (name && !it.some(x => x.name === name) && (a != null || b != null)) it.unshift(row(name, a || 0, b || 0));
        const t = rc.top3_share_pct, d3 = t.recent - t.base;
        return T + me + (it.length ? dumbbell(it, { w: 400, rowH: 34, y0: `${F(S)}년`, y1: `${L(S)}년`, on: name }) : note('달라진 동네가 없어요')) + (gapCmp(S) ? note(GAPTX) : '')
          + so(`상위 3개 동네 몫 ${t.base}% → ${t.recent}% — ${Math.abs(d3) < 0.05 ? '그대로예요' : d3 < 0 ? `관심이 ${d3 > -5 ? '조금 ' : ''}<b>분산</b>됐어요` : '관심이 <b>더 쏠렸어요</b>'}`) + more;
      };
      // ③ 동선 중심 순위 변화 (검색 Top 5 의 해마다 순위 그래프는 2026-12-22 뺌 — 첫해 순위는 ① 목록에 있음)
      const sp2 = A && A.span, chg = sp2 && sp2[0] !== sp2[1] ? [...A.rising.slice(0, 4), ...A.falling.slice(0, 4)] : [];
      rowR.push(cell(5, H('동선 중심 순위가 오른 · 내린 곳', '', '내비게이션 동선의 중심 순위 · 두 해 중 한 번은 30위 안이던 곳') + (chg.length ? rankSlope(chg.map(x => ({ name: x.name, a: x.first_rank, b: x.last_rank, tip: `${x.name}\n${sp2[0]}년 ${x.first_rank}위 → ${sp2[1]}년 ${x.last_rank}위\n누르면 관광지 정보` })), { w: cw_(W5), h: small() ? 270 : 560, y0: `${sp2[0]}년`, y1: `${sp2[1]}년` }) : note(`기간 안에 석 달이 다 있는 ${S}이 두 번 이상 있어야 비교해요`))));
      // ④ 어떤 유형을 찾나 — 4계절 + 날씨 상관 (예전의 유형 순위·계절별 비중·날씨 선 그래프를 합침)
      const SW = SS.filter(s => (W.top[s] || []).length), avg = Object.fromEntries(SW.map(s => [s, kindAvg(s)])), ws = WK.map(q => Q(...q)), okW = ws.every(Boolean);
      const cAll = okW ? ws.flatMap(x => x.kinds.map(q => ({ k: q.kind, w: x.label, r: q.r_season, d: q.r_dev }))).filter(x => x.r != null) : [], MINR = okW ? 1.96 / Math.sqrt(ws[0].n_months) : 1;
      const left = cAll.filter(x => x.d != null && Math.abs(x.d) >= MINR && x.d * x.r > 0);   // 같은 달끼리 비교해도 남는 관계
      const TS = S, cmpK = SW.length === 4 && SK.cmpOn(S, 'kind'), SK4 = okW ? ws[0].kinds.map(q => q.kind) : [], KD = SK4.includes(st.kd) ? st.kd : SK4.slice().sort((a, b) => avg[TS][b] - avg[TS][a])[0];
      const yr = k => (SW.length < 4 ? null : SW.reduce((a, s) => a + avg[s][k], 0) / SW.length);
      const kr = W.kinds.map(k => ({ k, v: avg[TS][k] || 0, avg: yr(k), max: Math.max(...SW.map(s => avg[s][k] || 0)), pick: SK4.includes(k) })).filter(x => x.max >= 3);
      const kt = kr.slice().sort((a, b) => b.v - a.v)[0], kd = kr.filter(x => x.avg != null).sort((a, b) => (b.v - b.avg) - (a.v - a.avg)), up = kd[0], dn = kd[kd.length - 1];
      const bat = t => (t.charCodeAt(t.length - 1) - 0xAC00) % 28 > 0;
      const wr = okW ? ws.map(x => Object.assign({ w: { avg_temp_c: '기온', rain_mm: '강수량', max_gust_ms: '바람' }[x.params.weather] }, x.kinds.find(q => q.kind === KD))) : [], R12 = 1.96 / Math.sqrt(12), t0 = wr[0];
      const wd = (w, r) => (r == null || Math.abs(r) < R12 ? `${w} · 관계 뚜렷하지 않음` : `${w}${bat(w) ? '이' : '가'} ${w === '강수량' ? '많을' : w === '바람' ? '셀' : '높을'}수록 ${r > 0 ? '많이' : '적게'} 찾음`);
      const ms = okW ? ws[0].kinds.find(q => q.kind === KD).monthly_share_pct : [], mi = f => { const i = ms.indexOf(f(...ms)); return `${ws[0].months[i]}월(${Math.round(ms[i])}%)`; };
      const mixC = cell(6, H(`${TS}에 어떤 유형을 찾나?`, SW.length === 4 ? SK.viewSeg(S, 'kind') : '', `검색 100번 중 몇 번인가 · ${PT} · 종합 = 봄·여름·가을·겨울의 평균${okW ? " · 막대를 누르면 옆 '날씨에 따라' 그래프가 그 유형으로 바뀌어요" : ''}`) + (cmpK ? `<div class="sk-legend"><span><i class="sk-sw" style="background:${HEX[S]}"></i>${S}</span><span><i class="sk-sw" style="background:#fff"></i>종합 (4계절 평균)</span></div>` : '') + kindBars(kr, S, { w: cw_(W6), cmp: cmpK, on: okW ? KD : '' })
          + SK.soAi('kind', S, { cmp: cmpK }, `${TS}엔 <b>${kt.k}</b>${bat(kt.k) ? '을' : '를'} 가장 많이 찾아요 (${Math.round(kt.v)}%)`, cmpK && up && up.v - up.avg >= 1 ? `종합보다 더 찾는 건 <b>${up.k}</b> (${pp(up.v - up.avg)})${dn.v - dn.avg <= -1 ? `, 덜 찾는 건 <b>${dn.k}</b> (${pp(dn.v - dn.avg)})` : ''}` : '')
          + (gapS(TS) && SPN(TS).includes(2023) ? note(GAPTX) : ''));
      const wxC = cell(6, H('날씨에 따라 찾는 유형이 바뀌나?', okW ? `<b>${KD}</b> · ${small() ? '위' : '왼쪽'} 막대를 누르면 바뀌어요` : '', okW ? `막대 = 달마다 <b>${KD}</b> 검색 비중 (색 = ${TS}) · 흰 선 = 평균기온 · 코로나 뒤 ${ws[0].n_months}달` : '')
          + (okW ? kindMonths(TS, ws[0].kinds.find(q => q.kind === KD), ws[0], { w: cw_(W6), h: small() ? 210 : 228 })
            + `<div class="sk-stats" style="grid-template-columns:repeat(3,minmax(0,1fr))">${wr.map(x => `<div class="sk-stat"><div class="l">${wd(x.w, x.r_season)}</div><div class="n">${SK.rTxt(x.r_season)}<small>상관 r</small></div></div>`).join('')}</div>`
            + SK.soAi('wkind', S, { kind: KD }, `<b>${KD}</b>${bat(KD) ? '은' : '는'} ${mi(Math.max)}에 가장 많이, ${mi(Math.min)}에 가장 적게 찾아요`,
              t0.r_dev == null || Math.abs(t0.r_season) < R12 ? '' : Math.abs(t0.r_dev) >= MINR && t0.r_dev * t0.r_season > 0 ? '해마다 같은 달끼리 비교해도 관계가 조금 남아요 — 기온 영향도 있어 보여요' : '해마다 같은 달끼리 비교하면 관계가 뚜렷하지 않아요 — 그달 기온보다 <b>계절(휴가철·꽃철)</b> 영향으로 보여요')
            : note('고른 기간에 코로나(2020~2023) 뒤 1~12월 자료가 모두 있어야 볼 수 있어요 · 기간을 2024년 이후가 1년 넘게 들어가게 골라 주세요')));
      // ⑤ 이 계절에만 뜨는 곳 + 연령대
      const ad = ageDots(W.by_age[S] || {}, small() ? W4 : SK.fitW(W5));
      const side = SK.tabCell(5, 'side', [
        { k: 'top', t: '검색·동선', html: topH },
        { k: 'hot', t: `${S}에만`, html: (H(`${S}에만 뜨는 곳`, '', `${S} 검색 비중이 1년 평균의 몇 배인가`) + (!hot ? note(`고른 기간 안에 ${S}만 있어 1년 평균과 비교할 수 없어요 — 다른 계절이 들어가게 기간을 넓히세요`)
          : lollipop(W.lift[S].slice(0, N).map(x => ({ name: x.name, sub: `${x.region} · ${x.kind}`, v: x.lift, c: HEX[S], tip: `${x.name}\n${S} 검색 비중이 1년 평균의 ${x.lift.toFixed(1)}배\n누르면 관광지 정보` })), { w: small() ? W4 : SK.fitW(W5) }))) },
        { k: 'age', t: '연령대', html: (H(`연령대마다 어디를 찾나?`, '', `${S} · 연령대별 검색 Top 3 · 숫자 = 그 연령대 안 순위`) + ad.svg
          + SK.soAi('age', S, {}, ad.all.length ? `모든 연령대가 찾는 곳: <b>${ad.all.map(esc).join(' · ')}</b>` : '모든 연령대가 함께 찾는 곳은 없어요', ad.solo.length ? `한 연령대만 찾는 곳: ${ad.solo.map(([a, n]) => `${a} <b>${n.map(esc).join('·')}</b>`).join(' · ')}` : '')) }
      ], 'sk-rgside');   // 동네를 누르면 이 칸에 동네 정보
      // ⑥ 그래서 무엇을 할까
      const todo = [
        ['홍보 소재', `${hot ? `${S}에만 뜨는` : `${S} 검색 상위`} <b>${(hot ? W.lift[S] : W.top[S]).slice(0, 2).map(x => esc(x.name)).join('·')}</b>을(를) 계절 홍보·안내 지도에${newIn.length ? ` · 새로 Top ${N}에 든 <b>${esc(newIn[0].name)}</b>` : ''}`],
        ['관심 vs 동선', A && A.top.length ? (() => { const on = A.top.filter(r => !W.top[S].slice(0, N).some(x => x.name === r.name)).map(r => r.name); return on.length ? `동선의 중심인데 검색 Top ${N}엔 없는 <b>${on.slice(0, 2).map(esc).join('·')}</b> — 많이 지나는 곳이니 주변 관광지 연계 안내·홍보 거점으로` : '검색 상위와 동선 중심 상위가 같아요'; })() : '동선 중심 자료 없음'],
        ['수용 여건', ri ? `관심이 늘어난 <b>${esc(ri.region_name)}</b>(${pp(ri.change_pp)}${gapCmp(S) ? ', 참고만' : ''}) — 교통·주차 점검${fa ? ` / 줄어든 <b>${esc(fa.region_name)}</b>은 새 소재 검토` : ''}`
          : rTop ? `관심이 가장 많은 <b>${esc(rTop[0])}</b>(${S} 검색의 ${rTop[1]}%) — 교통·주차 점검` : `고른 기간에 ${S} 검색 자료가 없어요`],   // #11: 한 해뿐이라 늘고 준 동네를 못 볼 때
        ['날씨 대응', !okW ? '기간이 짧아 날씨와 유형의 관계를 계산하지 못했어요' : left.length ? `${left.slice(0, 2).map(x => `<b>${x.k}</b> × ${x.w} (${SK.rTxt(x.d)})`).join(' · ')} — 같은 달끼리 비교해도 남는 관계라 예보에 맞춘 추천 코스에 참고` : '같은 달끼리 비교하면 날씨에 따른 유형 차이가 작아요 — 날씨보다 <b>계절에 맞춘</b> 추천 코스가 먼저']
      ];
      const todoC = cell(12, H('그래서 무엇을 할까', `${S} 기준`) + `<div class="sk-todo">${todo.map(([h, t]) => `<div><h4>${h}</h4><p>${t}</p></div>`).join('')}</div>`);
      // 숫자 카드: 첫 화면의 지도·순위와 겹치지 않는 네 가지. 누르면 산출 기준·근거 자료 팝업 (2026-12-23)
      const go = SK.kpop, nmv = n => `<span style="font-size:${n.length > 9 ? '.62em' : '.78em'}">${esc(n)}</span>`;
      const c1 = C && C.regions.filter(x => !x.is_airport).slice().sort((x, y) => y.sales_eok - x.sales_eok)[0], kS = W.kinds.slice().sort((x, y) => (avg[S][y] || 0) - (avg[S][x] || 0))[0];
      const kpis = [
        ri ? kp('up', '관심이 가장 늘어난 지역', esc(ri.region_name), `${pp(ri.change_pp)}${gapCmp(S) ? ' · 참고만' : ''}${go('up')}`, 'up')
          : rTop ? kp('up', '관심이 가장 많은 지역', esc(rTop[0]), `${S} 검색의 ${rTop[1]}%${go('up')}`) : kp('up', '관심이 가장 많은 지역', NOK, `고른 기간에 ${S} 검색 자료가 없어요`),
        hot ? kp('leaf', `${S}에만 뜨는 곳`, nmv(hot.name), `1년 평균보다 ×${hot.lift.toFixed(1)}${go('hot')}`) : kp('leaf', `${S}에만 뜨는 곳`, NOK, `기간 안에 ${S}만 있어 비교할 수 없어요`),
        c1 ? kp('wallet', '카드를 가장 많이 쓴 동네', esc(c1.region_name), `${fmt(Math.round(c1.sales_eok))}억 원 · ${esc(c1.main_industry)}${go('card')}`) : kp('wallet', '카드를 가장 많이 쓴 동네', NOK, '고른 기간에는 지역 카드 자료가 없어요'),
        kp('pin', '가장 많이 찾는 유형', esc(kS), `${S} 검색의 ${Math.round(avg[S][kS])}%${go('kind')}`)
      ];
      return { meta: '숫자를 누르면 산출 근거 · 아래로 내리면 다음 화면 · 검색 수 = 관심도 (실제 방문객 아님)', screens: [
        { t: '어디로 가나', kpis, cells: [mapC, side] }, { t: '관심과 소비', cells: rowR }, { t: '관광지 유형 · 할 일', cells: [mixC, wxC, todoC] }
      ] };
    }
    if (!document.getElementById('sk-todo-css')) {
      const st2 = document.createElement('style'); st2.id = 'sk-todo-css';
      st2.textContent = `.sk-todo{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:calc(18*var(--u)) calc(28*var(--u))}
        .sk-todo>div{border-top:1px solid rgba(255,255,255,.25);padding-top:calc(8*var(--u))}
        .sk-todo h4{margin:0 0 calc(4*var(--u));font-size:calc(15*var(--u));color:var(--accent)}
        .sk-todo p{margin:0;font-size:calc(14.5*var(--u));line-height:1.65;color:rgba(255,255,255,.9)}
        .sk-todo b{color:#fff}
        .sk-more summary{cursor:pointer;list-style:none;display:flex;align-items:center;gap:calc(8*var(--u));font-size:calc(13.5*var(--u));font-weight:600;padding:calc(4*var(--u)) 0}
        .sk-more summary::-webkit-details-marker{display:none}
        .sk-more summary::before{content:"";width:calc(7*var(--u));height:calc(7*var(--u));border-right:2px solid currentColor;border-bottom:2px solid currentColor;transform:rotate(-45deg);transition:transform .2s}
        .sk-more[open] summary::before{transform:rotate(45deg)}
        .sk-more summary:focus-visible{outline:2px solid #fff;outline-offset:2px;border-radius:6px}
        .sk-more svg.ch{margin-top:calc(8*var(--u))}
`;
      document.head.appendChild(st2);
    }

    /* ── 숫자 카드 근거 팝업 (2026-12-23 최글라라): 계산식 + 근거 표 + 산출 기준 · 쓴 자료 ── */
    const SM = { 봄: '3~5월', 여름: '6~8월', 가을: '9~11월', 겨울: '12~2월' }, P2 = v => (v ? v.toFixed(v < 10 ? 2 : 1) + '%' : '–'), P1 = v => (v ? (+v).toFixed(1) + '%' : '–'), NOTOP = ['– 표시', '그때 Top 30에 든 관광지가 없었다는 뜻 (검색이 0이라는 뜻은 아님)'];   // 0 = Top 30에 든 관광지가 없음
    const SRCS = '제주관광빅데이터플랫폼 인기관광지 검색 순위 (달·연령대마다 Top 30에 든 관광지의 검색 수)', CARE = '검색 수는 관심도예요. 실제 방문객 수가 아니에요';
    const ysTx = ys => (ys.length > 3 ? `${ys[0]}~${ys[ys.length - 1]}년` : ys.join('·') + '년');
    SK.pops({
      up() {
        const S = curS, rc = Q(...RC(S)), x = rc && rc.rising[0], RG = W.region[S] || {};
        if (!x) {
          const t = Object.entries(RG.recent || RG.last || {}).filter(q => q[0] !== '-').sort((a, b) => b[1] - a[1]).slice(0, 5);
          return t.length ? H(`${S}에 관심이 가장 많은 지역은?`) + SK.ptable(['동네', `${S} 검색 비중`], t.map(([n, v]) => [esc(n), `${v}%`]))
            + SK.basis([['계산', '그 동네 관광지 검색 수 ÷ 제주 전체 검색 수'], ['분석 기간', `${PT} 중 ${S}(${SM[S]})`], ['쓴 자료', SRCS], ['주의', `${CARE}. 석 달이 다 있는 ${S}이 두 번 이상 있어야 늘고 준 것을 비교할 수 있어요`]]) : '';
        }
        const row = q => [esc(q.region_name), P1(q.base_share_pct), P1(q.share_pct), `<b>${pp(q.change_pp)}</b>`], hd = t => [t, `${F(S)}년`, `${L(S)}년`, '차이'];
        return H(`${esc(x.region_name)}, 관심이 얼마나 늘었나?`)
          + SK.eq([[P1(x.share_pct), `${L(S)}년 ${S} 검색 비중`], '−', [P1(x.base_share_pct), `${F(S)}년 ${S} 검색 비중`], '=', [pp(x.change_pp), '늘어난 몫']])
          + SK.ptable(hd('늘어난 동네'), rc.rising.slice(0, 4).map(row)) + (rc.falling.length ? SK.ptable(hd('줄어든 동네'), rc.falling.slice(0, 4).map(row)) : '')
          + SK.basis([['검색 비중', '그 동네 관광지 검색 수 ÷ 제주 전체 검색 수'], ['비교', `기간 안에서 ${S}(${SM[S]}) 석 달이 다 있는 첫해 ${F(S)}년과 마지막 해 ${L(S)}년`], [...rc.rising.slice(0, 4), ...rc.falling.slice(0, 4)].some(q => !q.share_pct || !q.base_share_pct) ? NOTOP : ['', ''], ['쓴 자료', SRCS], ['주의', `${CARE}. 반올림 때문에 차이가 0.1 다를 수 있어요${gapCmp(S) ? `. ${GAPTX}` : ''}`]]);
      },
      hot() {
        const S = curS, xs = oneSeason() ? [] : W.lift[S].slice(0, 5), x = xs[0]; if (!x || x.share == null) return '';
        return H(`${esc(x.name)}, 왜 ${S}에만 뜨는 곳인가?`)
          + SK.eq([[P2(x.share), `${S} 검색 중 비중`], '÷', [P2(x.base), '1년 검색 중 비중'], '=', [`×${x.lift.toFixed(1)}`, '1년 평균의 배수']])
          + SK.ptable(['이곳의 계절별 비중', ...SS.filter(s => x.by[s] != null)], [[esc(x.name), ...SS.filter(s => x.by[s] != null).map(s => (s === S ? `<b>${P2(x.by[s])}</b>` : P2(x.by[s])))]])
          + SK.ptable([`${S}에만 뜨는 곳`, `${S} 검색 수`, `${S} 비중`, '1년 비중', '배수'], xs.map(q => [esc(q.name), `${fmt(q.n)}회`, P2(q.share), P2(q.base), `<b>×${q.lift.toFixed(1)}</b>`]))
          + SK.basis([['비교 대상', '기간 안 검색이 많은 관광지 60곳. 공항·항구·마트·면세점은 순위에서 뺌'], ['분석 기간', `${PT} · ${S} = ${SM[S]}`], SS.some(s => x.by[s] === 0) ? NOTOP : ['', ''], ['쓴 자료', SRCS], ['주의', `${CARE}. 검색이 적은 곳은 조금만 늘어도 배수가 커져요`]]);
      },
      card() {
        const S = curS, cr = Q(...CR(S)), C = cr && cr.seasons[S], xs = C ? C.regions.filter(q => !q.is_airport).sort((a, b) => b.sales_eok - a.sales_eok).slice(0, 5) : [], x = xs[0]; if (!x) return '';
        const full = C.yearly.filter(y => y.months === 3), ys = (full.length ? full : C.yearly).map(y => y.season_year), n = ys.length, ap = C.regions.find(q => q.is_airport);
        return H(`${esc(x.region_name)}, ${S}에 카드를 얼마나 썼나?`)
          + SK.eq([[`약 ${fmt(Math.round(x.sales_eok * n))}억 원`, `${ysTx(ys)} ${S} 매출 합`], '÷', [`${n}번`, `${S} 횟수`], '=', [`${fmt(Math.round(x.sales_eok))}억 원`, `${S} 한 번 평균`]])
          + SK.ptable(['동네', '매출 (평균)', '제주 전체 중', '돈을 가장 많이 쓴 업종'], xs.map(q => [esc(q.region_name), `<b>${fmt(Math.round(q.sales_eok))}억 원</b>`, P1(q.share_pct), `${esc(q.main_industry || '-')} ${q.main_industry_pct == null ? '' : Math.round(q.main_industry_pct) + '%'}`]))
          + SK.basis([['누구의 소비', '제주에 온 내국인 관광객 (BC카드)'], ['계산한 달', `${ysTx(ys)} ${S}(${full.length ? SM[S] : '기간 안에 있는 달만'})`], ['뺀 곳', ap ? `공항이 있는 ${esc(ap.region_name)}(${fmt(Math.round(ap.sales_eok))}억 원) — 공항 면세점·상점 매출이 섞여 있어 순위에서 뺌` : ''], ['쓴 자료', 'BC카드 읍면동별·업종별 매출'], ['주의', 'BC카드로 쓴 돈만이라 전체 소비보다 적어요']]);
      },
      kind() {
        const S = curS, rows = W.kind_share.filter(q => q.season === S && (SPN(S).includes(q.sy) || (!SPN(S).length && MM.has(q.sy, S)))).sort((a, b) => a.sy - b.sy), av = kindAvg(S), ks = W.kinds.slice().sort((a, b) => (av[b] || 0) - (av[a] || 0)), k = ks[0]; if (!rows.length) return '';
        const n = rows.length, ex = W.top[S].filter(q => q.kind === k).slice(0, 3).map(q => esc(q.name));
        return H(`${S}에 ${k}${(k.charCodeAt(k.length - 1) - 0xAC00) % 28 > 0 ? '을' : '를'} 얼마나 찾나?`)
          + SK.eq(n <= 3 ? [...rows.flatMap((q, i) => [...(i ? ['+'] : []), [P1(q[k]), `${q.sy}년`]]), ...(n > 1 ? [`÷ ${n}`] : []), '=', [`${av[k].toFixed(1)}%`, `${S} 평균`]] : [[`${n}년치`, `${ysTx(rows.map(q => q.sy))} ${S} 비중`], '평균', '=', [`${av[k].toFixed(1)}%`, `${S} 평균`]])
          + SK.ptable(['유형', ...rows.map(q => `${n > 4 ? "'" + String(q.sy).slice(2) : q.sy + '년'}`), '평균'], ks.map(q => [q, ...rows.map(r => (n > 4 && r[q] ? `${Math.round(r[q])}%` : P1(r[q]))), `<b>${P1(av[q])}</b>`]))
          + SK.basis([['비중', '그 유형 관광지 검색 수 ÷ 제주 전체 검색 수'], [`${k} 예`, ex.join(' · ')], ['분석 기간', `${ysTx(rows.map(q => q.sy))} ${S}(${SM[S]})`], ['쓴 자료', SRCS], ['주의', `${CARE}. 유형은 관광지 이름을 보고 나눈 임시 분류예요${gapS(S) && rows.some(q => q.sy === 2023) ? `. ${GAPTX}` : ''}`]]);
      }
    });

    const stat = (l, n, u = '') => `<div class="sk-stat"><div class="l">${l}</div><div class="n">${n}${u ? `<small>${u}</small>` : ''}</div></div>`;

    /* ── 지역 살펴보기 (읍면 이름을 누르면 오른쪽에 열림) ── */
    const drawer = document.createElement('aside');
    drawer.className = 'card sk-drawer';
    JejuDom.set(drawer, '<button type="button" class="sk-x" data-skclose aria-label="닫기">×</button><div class="sk-din"></div>');
    document.querySelector('.ui').appendChild(drawer);
    const dcss = document.createElement('style');
    dcss.textContent = `.sk-drawer{position:absolute;z-index:30;right:calc(38*var(--u));top:calc(262*var(--u));bottom:calc(46*var(--u));width:calc(370*var(--u));border-radius:calc(24*var(--u));
      padding:calc(18*var(--u));overflow:auto;transform:translateX(calc(420*var(--u)));opacity:0;pointer-events:none;transition:transform .45s var(--e-out),opacity .3s;display:flex;flex-direction:column;gap:calc(10*var(--u))}
      .sk-drawer.open{transform:none;opacity:1;pointer-events:auto}
      /* 2026-12-22 최글라라: 뒤 화면과 섞이지 않게 덜 투명한 진한 바탕 + 그림자 + 밝은 테두리 */
      .sk-drawer.card{background:linear-gradient(180deg,rgba(14,38,56,.94),rgba(10,28,42,.96));backdrop-filter:blur(22px) saturate(1.2);-webkit-backdrop-filter:blur(22px) saturate(1.2);
        border:1px solid rgba(255,255,255,.28);box-shadow:0 calc(16*var(--u)) calc(40*var(--u)) rgba(0,0,0,.3)}
      .sk-drawer.card::before,.sk-drawer.card::after{display:none}
      .sk-drawer.card.open{transform:none!important;opacity:1!important}   /* 휴대폰에서 카드 등장 애니메이션이 열린 창을 화면 밖으로 밀던 것 막음 */
      .sk-drawer.sk-fit{bottom:auto;top:calc(150*var(--u));width:calc(480*var(--u));max-height:calc(690*var(--u))}   /* 관심 변화: 내용만큼 */
      .sk-drawer h2{margin:0;font-size:calc(22*var(--u));font-weight:600}
      .sk-drawer .sk-x{position:absolute;top:calc(10*var(--u));right:calc(14*var(--u));border:0;background:none;color:#fff;font-size:calc(22*var(--u));cursor:pointer}
      .sk-din{display:flex;flex-direction:column;gap:calc(10*var(--u))}
      .sk-rgside.sk-on{position:relative}
      .sk-chg{cursor:pointer}.sk-chn{font-size:calc(15*var(--u));color:#fff}
      .sk-morebtn{font:inherit;font-size:calc(12*var(--u));font-weight:700;color:#fff;background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.4);border-radius:calc(14*var(--u));padding:calc(5*var(--u)) calc(12*var(--u));cursor:pointer;white-space:nowrap;align-self:flex-start}
      .sk-morebtn:hover{background:rgba(255,255,255,.26)}.sk-morebtn:focus-visible{outline:2px solid #fff;outline-offset:2px}
      .sk-rghd{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:calc(6*var(--u)) calc(10*var(--u));padding-right:calc(34*var(--u))}
      .sk-drawer svg.ch text{fill:rgba(255,255,255,.85);font-size:12px}
      .sk-drawer .sk-two svg.ch{display:block;width:100%;height:auto;overflow:visible}
      .sk-two{display:grid;grid-template-columns:1fr 1fr;gap:calc(8*var(--u))}
      .sk-tp{display:flex;flex-direction:column;gap:calc(10*var(--u))}.sk-tp[hidden]{display:none}
      .sk-side h2{margin:0;font-size:calc(22*var(--u));font-weight:600}
      .sk-rgside .sk-x{position:absolute;top:calc(10*var(--u));right:calc(14*var(--u));border:0;background:none;color:#fff;font-size:calc(22*var(--u));cursor:pointer;z-index:2}
      .sk-dk{display:grid;grid-template-columns:1fr 1fr;gap:calc(10*var(--u))}
      .sk-dk>div{border-top:1px solid rgba(255,255,255,.25);padding-top:calc(6*var(--u))}
      .sk-dk .v{font-size:calc(26*var(--u));font-weight:500}
      .sk-bar{height:calc(8*var(--u));border-radius:calc(4*var(--u));background:rgba(255,255,255,.14);flex:1;overflow:hidden}
      .sk-bar i{display:block;height:100%}
      .sk-emd{stroke:rgba(255,255,255,.5);stroke-width:.8;stroke-linejoin:round;cursor:pointer;transition:fill .2s,fill-opacity .2s}
      .sk-emd:hover{stroke:#fff;stroke-width:1.6}
      .sk-ldr line{stroke:rgba(255,255,255,.85);stroke-width:1.1;vector-effect:non-scaling-stroke}.sk-ldr circle{fill:#fff;stroke:rgba(10,34,51,.6);stroke-width:.8;vector-effect:non-scaling-stroke}.sk-ldr{pointer-events:none}
      .sk-rk{display:flex;align-items:baseline;gap:calc(10*var(--u));padding:calc(10*var(--u)) calc(12*var(--u));border-radius:calc(14*var(--u));background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.14)}
      .sk-rk b{font-size:calc(30*var(--u));font-weight:700;color:var(--accent);line-height:1}.sk-rk b small{font-size:calc(14*var(--u));margin-left:2px}
      .sk-rk2{display:flex;flex-direction:column;gap:calc(6*var(--u))}.sk-rk.sub{padding:calc(6*var(--u)) calc(12*var(--u))}.sk-rk.sub b{font-size:calc(18*var(--u));color:#fff}
      .sk-ss{display:grid;grid-template-columns:repeat(4,1fr);gap:calc(6*var(--u))}.sk-ss div{padding:calc(6*var(--u)) calc(8*var(--u));border-radius:calc(10*var(--u));background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.12);display:flex;flex-direction:column;gap:2px}
      .sk-ss div.on{border-color:var(--c);background:rgba(255,255,255,.12)}.sk-ss span{font-size:calc(11*var(--u));color:var(--c)}.sk-ss b{font-size:calc(17*var(--u))}.sk-ss small{font-size:calc(10*var(--u));color:rgba(255,255,255,.6)}
      .sk-yr{display:flex;flex-wrap:wrap;gap:calc(6*var(--u))}.sk-yr span{display:flex;flex-direction:column;align-items:center;padding:calc(4*var(--u)) calc(10*var(--u));border-radius:calc(10*var(--u));background:rgba(255,255,255,.06)}.sk-yr small{font-size:calc(10*var(--u));color:rgba(255,255,255,.6)}.sk-yr b{font-size:calc(14*var(--u))}
      .sk-rh{font-size:calc(11*var(--u));color:rgba(255,255,255,.7);margin:calc(8*var(--u)) 0 calc(2*var(--u))}.sk-kd{margin-left:calc(5*var(--u));font-size:calc(10*var(--u));color:rgba(255,255,255,.55)}
      .sk-rk span{font-size:calc(12*var(--u));color:rgba(255,255,255,.8)}.sk-rk.none span{color:rgba(255,255,255,.65)}
      .sk-rt th{font-size:calc(10.5*var(--u));font-weight:600;color:rgba(255,255,255,.6);text-align:left;padding-bottom:calc(4*var(--u))}.sk-rt th.r{text-align:right}
      .sk-no{display:inline-grid;place-items:center;width:calc(18*var(--u));height:calc(18*var(--u));border-radius:50%;background:rgba(255,255,255,.16);font-style:normal;font-size:calc(10.5*var(--u));font-weight:700;margin-right:calc(6*var(--u))}
      .sk-no.on{background:var(--accent);color:#0a2233}
      .sk-ly{display:flex;flex-wrap:wrap;gap:calc(6*var(--u));margin:calc(2*var(--u)) 0 calc(4*var(--u))}
      .sk-ly button{display:inline-flex;align-items:center;gap:calc(6*var(--u));height:calc(28*var(--u));padding:0 calc(11*var(--u)) 0 calc(8*var(--u));border-radius:calc(14*var(--u));border:1px solid rgba(255,255,255,.3);background:none;color:rgba(255,255,255,.72);font:inherit;font-size:calc(12.5*var(--u));font-weight:500;cursor:pointer;transition:background .2s,border-color .2s}
      .sk-ly svg{width:calc(16*var(--u));height:calc(16*var(--u));flex:none;opacity:.4}.sk-ly svg.w{width:calc(40*var(--u))}
      .sk-ly .on{background:rgba(255,255,255,.2);border-color:rgba(255,255,255,.75);color:#fff;font-weight:700}.sk-ly .on svg{opacity:1}
      .sk-ly button:hover{background:rgba(255,255,255,.28)}
      .sk-mapw{position:relative;flex:1;min-height:0;display:flex;flex-direction:column;border-radius:calc(12*var(--u));overflow:hidden}
      @media (min-width:861px){.tiles.long .tile.more .sk-mapw svg.ch{height:calc(436*var(--u))}}   /* 넓은 모니터에서도 지도가 세로로 넘치지 않게 */
      .sk-mapw svg.ch{overflow:hidden;cursor:grab;touch-action:none;user-select:none}.sk-mapw.drag svg.ch{cursor:grabbing}
      .sk-zg path,.sk-zg ellipse,.sk-zg circle,.sk-zg rect{vector-effect:non-scaling-stroke}.sk-lb.off{display:none}
      .sk-zb{position:absolute;right:calc(6*var(--u));top:calc(34*var(--u));display:flex;flex-direction:column;gap:calc(4*var(--u))}
      .sk-zb button{width:calc(28*var(--u));height:calc(28*var(--u));border-radius:calc(8*var(--u));border:1px solid rgba(255,255,255,.35);background:rgba(255,255,255,.14);backdrop-filter:blur(10px);color:#fff;font-size:calc(16*var(--u));line-height:1;cursor:pointer}
      .sk-zb button:hover{background:rgba(255,255,255,.26)}
      @media (max-width:860px){.sk-zb{position:static;flex-direction:row;justify-content:flex-end;margin-top:calc(6*var(--u))}}   /* 휴대폰: 우도를 가리지 않게 지도 아래로 */
      .sk-dn{fill:#fff;font-size:9px;font-weight:600;cursor:pointer;paint-order:stroke;stroke:rgba(10,24,36,.55);stroke-width:2.6px}
      .sk-emd.sk-rgon{fill:#ffd36b;fill-opacity:.85;stroke:#fff;stroke-width:2}
      @media (max-width:860px){.sk-todo{grid-template-columns:1fr}.sk-drawer{position:fixed;left:calc(12*var(--u));right:calc(12*var(--u));top:auto;bottom:calc(90*var(--u));width:auto;max-height:70vh}.sk-drawer.sk-fit{top:auto;bottom:calc(90*var(--u));width:auto;max-height:76vh}}`;
    document.head.appendChild(dcss);
    let openRg = null, sideRg = null;   // openRg = 팝업(관광지), sideRg = 지도 옆 칸(동네) (2026-12-22 최글라라)
    const rgOn = () => document.querySelectorAll('.sk-emd').forEach(p => p.classList.toggle('sk-rgon', !!sideRg && p.dataset.rg === sideRg));   // 지도 칸 노랗게 = 지도 옆 칸에 열린 동네만
    const closeRg = () => { drawer.classList.remove('open'); openRg = null; rgOn(); };
    document.addEventListener('keydown', e => { const k = (e.key === 'Enter' || e.key === ' ') && e.target.closest && e.target.closest('g[data-skkd]'); if (k) { e.preventDefault(); k.dispatchEvent(new MouseEvent('click', { bubbles: true })); } });   // 유형 막대는 키보드로도
    document.addEventListener('keydown', e => { if (e.key === 'Escape' && openRg) closeRg(); });   // Esc 로 닫기
    const din = drawer.querySelector('.sk-din');
    // 지역 창: 이 지역 관심(검색 비중) × 날씨 — 달마다 함께 (2026-12-22 최글라라)
    //   막대 = 그달 제주 전체 검색 중 이 지역 몫, 선 = 그달 이 지역 기온·강수량(읍면동 날씨) · 아래 = 상관 r
    const rgWx = (r, S) => {
      const k = st.rwx || 'temp', [wl, wu] = SK.WXK[k], ms = r.monthly || [];
      const pts = ms.map(x => ({ ym: x.ym, s: SK.seasonOf(+x.ym.slice(5)), v: x.arrivals, w: x[k], on: true }));   // 내비 도착 수 = 읍면동 43곳 모두 있음
      if (!pts.some(p => p.v > 0) || !pts.some(p => p.w != null)) return '';
      const o = { vlab: '내비 도착', vfmt: v => fmt(v) + '대', vax: v => (v >= 10000 ? Math.round(v / 1000) / 10 + '만' : v >= 1000 ? (v / 1000).toFixed(1) + '천' : Math.round(v)), wlab: wl, wunit: wu }, c = SK.wxCorr(pts);
      const seg = `<div class="sk-seg sm">${['temp', 'rain'].map(x => `<button data-skrwx="${x}" class="${k === x ? 'on' : ''}">${SK.WXK[x][0]}</button>`).join('')}</div>`;
      return `<div><div class="tile-h"><h3>찾아간 차량과 날씨 — 달마다</h3>${seg}</div>
        <div class="sk-note">막대 = 그달 이 동네 내비 도착 수(차량) · <span style="color:${SK.WXC}">선 = 그달 ${wl}</span> · ${S === '전체' ? '모든 달' : S + ' 달만'}</div>
        <div class="sk-two">${SK.wxCombo(pts, Object.assign({ w: 236, h: 205 }, o))}${SK.wxScatter(pts, Object.assign({ w: 236, h: 205 }, o))}</div>
        <div class="sk-note">${wl}과 내비 도착: <b>${SK.rWord(c.raw)}</b> (r ${SK.rTxt(c.raw)}, ${c.n}달). ${SK.wxRead(c, wl, '찾아간 차량')}</div></div>`;
    };
    // 관광지 창 (2026-12-22): 달마다 검색 수 × 날씨
    const spWx = (r, S) => {
      const k = st.rwx || 'temp', [wl, wu] = SK.WXK[k], ms = r.monthly || [];
      const pts = ms.map(x => ({ ym: x.ym, s: SK.seasonOf(+x.ym.slice(5)), v: x.search, w: x[k], on: true })).filter(p => p.v != null);
      if (pts.length < 3 || !pts.some(p => p.w != null)) return '';
      const o = { vlab: '검색 수', vfmt: v => fmt(v) + '회', vax: v => (v >= 10000 ? Math.round(v / 1000) / 10 + '만' : v >= 1000 ? (v / 1000).toFixed(1) + '천' : Math.round(v)), wlab: wl, wunit: wu }, c = SK.wxCorr(pts);
      const seg = `<div class="sk-seg sm">${['temp', 'rain'].map(x => `<button data-skrwx="${x}" class="${k === x ? 'on' : ''}">${SK.WXK[x][0]}</button>`).join('')}</div>`;
      return `<div><div class="tile-h"><h3>검색 수와 날씨 — 달마다</h3>${seg}</div>
        <div class="sk-note">막대 = 그달 검색 수 (Top 30에 든 달만) · <span style="color:${SK.WXC}">선 = 그달 ${esc(r.region_name || '')} ${wl}</span> · ${S === '전체' ? '모든 달' : S + ' 달만'}</div>
        ${SK.wxCombo(pts, Object.assign({ w: 340, h: 150 }, o))}
        <div class="sk-note">${wl}과 검색 수: <b>${SK.rWord(c.raw)}</b> (r ${SK.rTxt(c.raw)}, ${c.n}달). ${SK.wxRead(c, wl, '검색')}</div></div>`;
    };
    function showSpot(name) {
      openRg = '@' + name; drawer.classList.remove('sk-fit'); drawer.classList.add('open');
      rgOn();
      const S = curS;
      JejuDom.set(din, `<h2>${esc(name)}</h2><div class="sk-note">${S} · 불러오는 중…</div>`);
      JejuAPI.get('/api/season/spot', { spot_name: name, season: S }).then(SK.safe).then(r => {
        if (openRg !== '@' + name || curS !== S) return;
        lastRg = { r, S };
        const bs = r.by_season || {}, ce = r.center, yl = r.yearly || [];
        JejuDom.set(din, `<h2>${esc(r.name)}</h2><div class="sk-note">${r.kind ? kpill(r.kind) + ' ' : ''}${esc(r.sigungu || '')}${r.region_name ? ` · ${rgCell(r.region_name)}` : ''} · <b style="color:${HEX[S] || '#fff'}">${S}</b></div>
          <div class="sk-rk2">${r.rank ? `<div class="sk-rk"><b>${r.rank}<small>위</small></b><span>${S} 검색 순위 · 관광지 ${r.spot_count}곳 중<br>검색 ${fmt(r.search)}회 (${PT} 합계)</span></div>`
            : `<div class="sk-rk none"><span>${r.search ? `${S} 검색 ${fmt(r.search)}회 · 공항·항구는 관광지 순위에서 빼서 순위가 없어요` : `${S}엔 검색 Top 30에 든 적이 없어요`}</span></div>`}
            ${ce && ce.months ? `<div class="sk-rk sub"><b>${ce.avg_rank}<small>위</small></b><span>내비 동선 중심 평균 순위 · ${ce.of_months}달 중 ${ce.months}달 Top 100 (최고 ${ce.best_rank}위)</span></div>` : ce ? `<div class="sk-rk sub"><span>${S} 달엔 동선 중심 Top 100에 든 적이 없어요</span></div>` : ''}</div>
          ${Object.keys(bs).length ? `<div><div class="tile-h"><h3>계절마다 검색 순위</h3><small>${PT} · 어느 계절에 뜨나</small></div><div class="sk-ss">${SS.map(x => `<div class="${x === S ? 'on' : ''}" style="--c:${HEX[x]}"><span>${x}</span><b>${bs[x] && bs[x].rank ? bs[x].rank + '위' : '-'}</b><small>${bs[x] && bs[x].search ? fmt(bs[x].search) + '회' : '없음'}</small></div>`).join('')}</div></div>` : ''}
          ${(r.by_age || []).length ? `<div><div class="tile-h"><h3>연령대마다 순위 — ${S}</h3><small>그 연령대 검색 중 순위</small></div><table class="sk-t sk-rt"><thead><tr><th>연령대</th><th class="r">순위</th><th class="r">검색 수</th></tr></thead><tbody>${r.by_age.map(a => `<tr><td>${esc(a.age)}</td><td class="r">${a.rank ? a.rank + '위' : '-'}</td><td class="r">${a.search ? fmt(a.search) : '-'}</td></tr>`).join('')}</tbody></table></div>` : ''}
          ${yl.length > 1 ? `<div><div class="tile-h"><h3>해마다 순위</h3><small>${S === '전체' ? '계절연도 · 계절' : S + ' · 계절연도'}</small></div><div class="sk-yr">${yl.map(y => `<span><small>${y.year}${S === '전체' ? ' ' + y.season : ''}</small><b>${y.rank ? y.rank + '위' : '밖'}</b></span>`).join('')}</div></div>` : ''}
          ${spWx(r, S)}
          ${note('검색 수 기준이며 실제 방문객 수가 아님')}`);
      }, e => {
        if (openRg === '@' + name) JejuDom.set(din, `<h2>${esc(name)}</h2><div class="sk-note">${S}</div>${SK.fail(e, '관광지 자료')}`);
      });
    }
    // 읍면동별 관심 변화 팝업 (name = 버블에서 누른 동네, 없으면 전체)
    function showChange(name) {
      if (!chgHtml) return;
      openRg = '~' + (name || ''); lastRg = null; JejuDom.set(din, chgHtml(name || '')); drawer.scrollTop = 0; drawer.classList.add('open', 'sk-fit'); rgOn();
    }
    const reopen = () => { if (!openRg) return; openRg[0] === '~' ? showChange(openRg.slice(1)) : openRg[0] === '@' ? showSpot(openRg.slice(1)) : showRegion(openRg); };
    // 법정동 이름으로 찾는 사람을 위해 (지도 칸은 행정동): 서귀동 = 송산·정방·중앙·천지동에 나뉨
    //   출처: 제주특별자치도 '제주의 마을' 마을약사 (1981-07-01 서귀포시 승격 때 행정동 구성)
    //   송산동 = 서귀동 일부 + 토평동 일부 + 동홍동 일부 + 보목동 · 정방동 = 옛 서귀1·2리 · 중앙동 = 서귀동 · 천지동 = 서귀리 일부 + 서홍동 일부
    const LEGAL = { 송산동: '서귀동 일부·보목동·토평동 일부·동홍동 일부', 정방동: '서귀동 일부', 중앙동: '서귀동 일부', 천지동: '서귀동 일부·서홍동 일부' };
    let lastRg = null;
    // 동네 정보 탭 (2026-12-22): 길게 스크롤하지 않게 요약 · 관광지 · 날씨로 나눔. 고른 탭은 다른 동네를 눌러도 유지
    const RTAB = [['sum', '요약'], ['spot', '관광지'], ['wx', '날씨']];
    const rgHead = nm => `<div class="sk-rghd"><h2>${esc(nm)}</h2><div class="sk-seg sm" role="tablist" aria-label="동네 정보 고르기">${RTAB.map(([k, t]) => `<button type="button" role="tab" data-sktab="${k}" class="${(st.rgtab || 'sum') === k ? 'on' : ''}" aria-selected="${(st.rgtab || 'sum') === k}">${t}</button>`).join('')}</div></div>`;
    const pane = (k, html) => `<div class="sk-tp" role="tabpanel" data-tp="${k}"${(st.rgtab || 'sum') === k ? '' : ' hidden'}>${html}</div>`;
    const setTab = b => {
      st.rgtab = b.dataset.sktab;
      const box = b.closest('.sk-din');
      box.querySelectorAll('[data-sktab]').forEach(x => { const on = x === b; x.classList.toggle('on', on); x.setAttribute('aria-selected', on); });
      box.querySelectorAll('.sk-tp').forEach(p => { p.hidden = p.dataset.tp !== st.rgtab; });
      if (!b.closest('.sk-rgside')) drawer.scrollTop = 0;
    };
    function showRegion(name) {
      // 동네 정보는 지도 옆 칸(검색 Top 5 자리)에, 그 칸이 없을 때만 팝업
      const side = document.querySelector('.tile.sk-rgside');
      let din = drawer.querySelector('.sk-din');
      const live = () => side ? sideRg === name : openRg === name;
      if (side) {
        if (openRg) { drawer.classList.remove('open'); openRg = null; }   // 관광지 팝업은 닫음
        if (!side.classList.contains('sk-on')) { const mt = document.querySelector('.sk-mapw') && document.querySelector('.sk-mapw').closest('.tile'); side.style.minHeight = small() ? '' : (mt ? mt.offsetHeight : side.offsetHeight) + 'px'; }   // PC 는 지도 칸 높이만큼 (칸 안쪽 스크롤은 두지 않음 → 휠은 늘 페이지 전체를 내림)
        sideRg = name; side.classList.add('sk-on');
        if (!side.querySelector('.sk-side')) JejuDom.set(side, `<button type="button" class="sk-x" data-skside aria-label="동네 정보 닫기" title="검색 Top 5로 돌아가기">×</button><div class="sk-din sk-side"></div>`);
        din = side.querySelector('.sk-side');
        if (innerWidth <= 860 && side.getBoundingClientRect().top > innerHeight * 0.6) side.scrollIntoView({ behavior: 'smooth', block: 'start' });   // 휴대폰: 칸이 지도 밑이라 보이게 내려 줌
      } else { openRg = name; drawer.classList.add('open', 'sk-fit'); }   // 지도 탭이 아니면 넓은 팝업
      document.querySelectorAll('.sk-emd').forEach(p => p.classList.toggle('sk-rgon', p.dataset.rg === name));   // 지도에서 고른 칸 노랗게
      const S = curS;
      JejuDom.set(din, `<h2>${esc(name)}</h2><div class="sk-note">${S} · 불러오는 중…</div>`);
      JejuAPI.get('/api/season/region', { region_name: name, season: S }).then(SK.safe).then(r => {
        if (!live() || curS !== S) return;
        lastRg = { r, S };
        const ks = Object.entries(r.kind_share).sort((a, b) => b[1] - a[1]);
        const RG = W.region[S] || {}, f0 = RG.first && RG.first[name], l0 = RG.last && RG.last[name];
        const d = !ONE(S) && !gapCmp(S) && f0 != null && l0 != null ? l0 - f0 : null;
        JejuDom.set(din, `${rgHead(r.region_name)}${LEGAL[r.region_name] ? `<div class="sk-note">법정동 ${LEGAL[r.region_name]} 일대 (행정동 ${esc(r.region_name)})</div>` : ''}<div class="sk-note">${esc(r.sigungu || '')}${r.coastal_type ? ' · ' + esc(r.coastal_type) : ''} · <b style="color:${HEX[S]}">${S}</b></div>
          ${pane('sum', `<div class="sk-rk2">${r.arrivals && r.arrivals.rank ? `<div class="sk-rk"><b>${r.arrivals.rank}<small>위</small></b><span>${S} 찾아간 차량(내비 도착) 순위 · 읍면동 ${r.arrivals.count}곳 중<br>${fmt(r.arrivals.total)}대 · 제주 전체의 ${r.arrivals.share_pct}%</span></div>` : ''}
            <div class="sk-rk sub">${r.search_rank ? `<b>${r.search_rank}<small>위</small></b><span>관심(검색) 순위 · 검색된 ${r.region_count}곳 중</span>` : `<span>검색 Top 30 관광지가 없어 관심(검색) 순위는 없어요</span>`}</div></div>
          <div class="sk-dk"><div><div class="sk-note">제주 전체 검색 중 비중</div><div class="v">${r.search_share_pct ?? '-'}<small>%</small></div><div class="sk-note">${PT}${d != null ? ` · ${FL(S)} ${f0}% → ${l0}% <b>${pp(d)}</b>` : ''}</div></div>
            <div><div class="sk-note">${S} 날씨 (${PT})</div><div class="v">${r.weather.avg_temp_c ?? '-'}<small>℃</small></div><div class="sk-note">월 강수량 ${r.weather.rain_mm ?? '-'}mm</div></div></div>
          ${ks.length ? `<div><div class="tile-h"><h3>관광지 유형 비중</h3><small>이 지역 검색 수 기준</small></div>${ks.map(([k, v]) => `<div style="display:flex;gap:calc(8*var(--u));align-items:center;margin:calc(5*var(--u)) 0;font-size:calc(12*var(--u))"><span style="width:calc(84*var(--u))">${esc(k)}</span><div class="sk-bar"><i style="width:${v}%;background:${kc(k)}"></i></div><span style="width:calc(38*var(--u));text-align:right">${v.toFixed(0)}%</span></div>`).join('')}</div>` : ''}`)}
          ${pane('spot', `<div><div class="tile-h"><h3>${esc(r.region_name)} 관광지 순위 — ${S}</h3></div>
            ${r.spots.length ? `<div class="sk-rh">검색 인기 · 검색 수 ${PT} 합계</div><table class="sk-t sk-rt"><thead><tr><th>동네 순위</th><th class="r">검색 수</th><th class="r">제주 전체</th></tr></thead><tbody>${r.spots.map(x => `<tr><td><i class="sk-no${x.rank_in_region === 1 ? ' on' : ''}">${x.rank_in_region}</i>${esc(x.name)}${kpill(x.kind)}</td><td class="r">${fmt(x.search)}</td><td class="r">${x.rank_all ? x.rank_all + '위' : '-'}</td></tr>`).join('')}</tbody></table>` : ''}
            ${(r.center_spots || []).length ? `<div class="sk-rh">내비로 많이 찾아가는 곳 · 동선 중심 관광지 Top 100 (${r.center_scope === 'period' ? `${S} 달엔 없어 ${PT} 모든 달` : `${PT} ${S} 달`} · 숙박·공항·항구 제외)</div><table class="sk-t sk-rt"><thead><tr><th>동네 순위</th><th class="r">평균 순위</th><th class="r">든 달</th></tr></thead><tbody>${r.center_spots.slice(0, Math.max(3, 9 - r.spots.length)).map((x, i) => `<tr><td><i class="sk-no${i === 0 ? ' on' : ''}">${i + 1}</i>${esc(x.name)}${x.kind ? `<small class="sk-kd">${esc(x.kind)}</small>` : ''}</td><td class="r">${x.avg_rank}위</td><td class="r">${x.months}/${x.of_months}</td></tr>`).join('')}</tbody></table>` : ''}
            ${!r.spots.length && !(r.center_spots || []).length ? `<div class="sk-rk none"><span>이 동네엔 순위를 매길 관광지 자료가 없어요 — 검색 인기 관광지 Top 30, 내비 동선 중심 관광지 Top 100 어디에도 든 곳이 없어요 (${PT}). <b>요약</b>의 찾아간 차량 순위와 <b>날씨</b> 탭을 보세요.</span></div>` : ''}</div>`)}
          ${pane('wx', rgWx(r, S) || note('이 동네는 달마다 비교할 자료가 모자라요'))}
          ${note('검색 수 기준이며 실제 방문객 수가 아님')}`);
      }, e => {
        if (live()) JejuDom.set(din, `<h2>${esc(name)}</h2><div class="sk-note">${S}</div>${SK.fail(e, '지역 자료')}`);
      });
    }
    /* ── 지도 확대·이동 (2026-12-22 최글라라) ──
       휠 / ＋− 버튼 / 두 손가락으로 확대 · 마우스로 잡아 끌면 이동 · ⟲ 처음 크기
       기호·글자는 확대해도 같은 크기, 이름표는 화면에서 겹치지 않는 것만 보임 (확대할수록 더 많이) */
    const mz = { k: 1, x: 0, y: 0 };
    const zg = () => document.querySelector('.sk-mapw svg.ch');
    function zoomApply() {
      const sv = zg(); if (!sv) return;
      const K = mz.k; mz.x = Math.min(0, Math.max(MAPW * (1 - K), mz.x)); mz.y = Math.min(0, Math.max(MAPH * (1 - K), mz.y));
      const zgg = sv.querySelector('.sk-zg');
      zgg.setAttribute('transform', `translate(${mz.x.toFixed(1)} ${mz.y.toFixed(1)}) scale(${K})`);
      // 3D 섬 옆면·그림자(아래로 밀어 겹친 층)는 확대해도 화면에서 같은 두께로
      zgg.querySelectorAll('path[transform^="translate(0,"]').forEach(pa => {
        if (pa.dataset.ty == null) pa.dataset.ty = pa.getAttribute('transform').match(/translate\(0,([-\d.]+)\)/)[1];
        pa.setAttribute('transform', `translate(0,${(+pa.dataset.ty / K).toFixed(3)})`);
      });
      sv.querySelectorAll('.sk-zbg').forEach(r => r.style.display = K > 1.01 ? '' : 'none');   // 확대 중엔 범례 뒤에 바탕
      const S2 = (x, y) => [x * K + mz.x, y * K + mz.y];
      const boxes = [{ x0: MAPW - 200, x1: MAPW, y0: MAPH - 34, y1: MAPH }];   // 범례
      // 기호: 확대해도 같은 크기. 화면에서 다른 기호와 겹치면 빈 자리로 떼어 놓고 지시선으로 원래 자리와 이음 (2026-12-22 최글라라)
      //   기호는 실제 자리 그대로가 원칙, 기호끼리 겹칠 때만 옮김 (제자리 순서 = 검색 순위 → 이 계절에만 → 동선 중심). 소비 원은 늘 제자리
      const placed = [], lines = [], ORD = { top: 0, lift: 1, visit: 2, card: 3 };
      const pz = [...sv.querySelectorAll('.sk-pz')];
      pz.filter(p => !p.classList.contains('sk-pin')).forEach(p => {   // 소비 점선 원 (자리는 아래에서 소비 기호와 함께)
        const x = +p.dataset.x, y = +p.dataset.y;
        p.setAttribute('transform', `translate(${x} ${y}) scale(${1 / K}) translate(${-x} ${-y})`);
      });
      const anchors = pz.filter(p => p.classList.contains('sk-pin')).map(p => {
        const card = p.dataset.k === 'card', ring = card && sv.querySelector(`.sk-pz[data-cn="${CSS.escape(p.dataset.rg || '')}"]`);
        return { p, ring, x: +p.dataset.x, y: +p.dataset.y, r: card ? Math.max(9, ring ? +ring.getAttribute('r') : 9) + 1 : 10 };
      });
      anchors.forEach(o => { [o.a, o.b] = S2(o.x, o.y); });
      anchors.sort((u, v) => ORD[u.p.dataset.k] - ORD[v.p.dataset.k]).forEach(o => {
        const R0 = o.r, hitP = (a, b) => placed.some(q => Math.hypot(q[0] - a, q[1] - b) < q[2] + R0 + 1);
        const free = (a, b) => a > R0 && a < MAPW - R0 && b > R0 + 2 && b < MAPH - R0 && !hitP(a, b)
          && anchors.every(q => q === o || Math.hypot(q.a - a, q.b - b) >= R0 + 3);   // 다른 기호의 원래 자리도 가리지 않게
        let d = [0, 0];
        if (o.p.dataset.k === 'card') {   // 소비 원은 읍면 범위 표시라 늘 제자리 (다른 기호가 원 안에 있어도 됨), 이름만 원을 비켜 감
          const tf = `translate(${o.x} ${o.y}) scale(${1 / K}) translate(${-o.x} ${-o.y})`; o.p.setAttribute('transform', tf); if (o.ring) o.ring.setAttribute('transform', tf);
          boxes.push({ x0: o.a - R0, x1: o.a + R0, y0: o.b - R0, y1: o.b + R0 }); return;
        }
        if (hitP(o.a, o.b)) {   // 기호끼리 겹칠 때만 옮김 (이름은 기호를 비켜 자기 칸 안으로 옮김)
          const ang = Math.atan2(o.b - MAPH / 2, o.a - MAPW / 2);   // 섬 바깥쪽(바다)부터 찾음
          d = null;
          for (const r of [14, 24, 32, 42, 54, 68, 84].map(v => v + R0 - 10)) {
            for (let i = 0; i < 16 && !d; i++) { const t = ang + (i % 2 ? 1 : -1) * Math.ceil(i / 2) * Math.PI / 8; if (free(o.a + r * Math.cos(t), o.b + r * Math.sin(t))) d = [r * Math.cos(t), r * Math.sin(t)]; }
            if (d) break;
          }
          d = d || [0, 0];
        }
        const a = o.a + d[0], b = o.b + d[1]; placed.push([a, b, R0]);
        const nx = o.x + d[0] / K, ny = o.y + d[1] / K, tf = `translate(${nx.toFixed(2)} ${ny.toFixed(2)}) scale(${1 / K}) translate(${-o.x} ${-o.y})`;
        o.p.setAttribute('transform', tf); if (o.ring) o.ring.setAttribute('transform', tf);
        if (d[0] || d[1]) {
          const L = Math.hypot(d[0], d[1]), ex = o.x + d[0] * (1 - R0 / L) / K, ey = o.y + d[1] * (1 - R0 / L) / K;
          lines.push(`<line x1="${o.x}" y1="${o.y}" x2="${ex.toFixed(2)}" y2="${ey.toFixed(2)}"/><circle cx="${o.x}" cy="${o.y}" r="${(2.2 / K).toFixed(3)}"/>`);
        }
        boxes.push({ x0: a - R0, x1: a + R0, y0: b - R0, y1: b + R0 });
      });
      const ld = sv.querySelector('.sk-ldr'); if (ld) JejuDom.set(ld, lines.join(''));
      [...sv.querySelectorAll('.sk-lb')].sort((a, b) => a.dataset.p - b.dataset.p).forEach(t => {
        const fs = +t.dataset.fs, x = +t.getAttribute('x'), y = +t.getAttribute('y'), [a, b] = S2(x, y);
        t.style.fontSize = (fs / K) + 'px'; t.style.strokeWidth = (+t.dataset.sw / K) + 'px';
        const EP = t.dataset.p === '0' && t.dataset.rg && EPOLY[t.dataset.rg];
        if (EP) {   // 읍면 이름: 제자리가 기호에 가리면 자기 읍면 칸 안에서 가장 가까운 빈 자리로 (칸 밖으로는 안 나감)
          if (t.dataset.ox == null) { t.dataset.ox = t.getAttribute('x'); t.dataset.oy = t.getAttribute('y'); }
          const hw = (t.textContent.length * fs + 4) / 2 / K, h0 = fs / K, h1 = 3 / K, o = [+t.dataset.ox, +t.dataset.oy];
          const box = ([x, y]) => { const [sx, sy] = S2(x, y); return { x0: sx - hw * K, x1: sx + hw * K, y0: sy - fs, y1: sy + 3 }; };
          const ok = ([x, y], inPoly) => { const bx = box([x, y]);
            if (inPoly && ![[x - hw, y - h0], [x + hw, y - h0], [x - hw, y + h1], [x + hw, y + h1], [x, y - h0], [x, y + h1]].every(([u, v]) => pip(EP.rs, u, v))) return false;
            return !(bx.x1 < 0 || bx.x0 > MAPW || bx.y1 < 0 || bx.y0 > MAPH) && !boxes.some(q => bx.x0 < q.x1 && bx.x1 > q.x0 && bx.y0 < q.y1 && bx.y1 > q.y0); };
          const near = EP.cand.slice().sort((u, v) => Math.hypot(u[0] - o[0], u[1] - o[1]) - Math.hypot(v[0] - o[0], v[1] - o[1]));
          const pick = (ok(o, false) && o) || near.find(c => ok(c, true)) || near.find(c => ok(c, false)) || o;   // 칸이 좁으면 글자 가운데만 칸 안
          t.setAttribute('x', (+pick[0]).toFixed(2)); t.setAttribute('y', (+pick[1]).toFixed(2)); t.setAttribute('dx', 0); t.setAttribute('dy', 0); t.classList.remove('off');
          boxes.push(box(pick)); return;
        }
        const DP = t.classList.contains('sk-dn') && DPOLY[t.textContent];
        if (DP) {   // 동 이름: 글자 상자(화면 크기)가 자기 칸 안에 다 들어가는 후보 자리만
          const hw = (t.textContent.length * fs * 0.92 + 2) / 2 / K, hh = (fs * 0.62) / K;
          const pick = DP.cand.find(([x, y]) => {
            const pts = [[x - hw, y - hh], [x + hw, y - hh], [x - hw, y + hh], [x + hw, y + hh], [x, y - hh], [x, y + hh], [x - hw, y], [x + hw, y]];
            if (!pts.every(([u, v]) => pip(DP.rs, u, v))) return false;
            const [sx, sy] = S2(x, y), bx = { x0: sx - hw * K, x1: sx + hw * K, y0: sy - hh * K, y1: sy + hh * K };
            return !(bx.x1 < 0 || bx.x0 > MAPW || bx.y1 < 0 || bx.y0 > MAPH) && !boxes.some(o => bx.x0 < o.x1 && bx.x1 > o.x0 && bx.y0 < o.y1 && bx.y1 > o.y0);
          });
          t.classList.toggle('off', !pick);
          if (pick) { t.setAttribute('x', pick[0].toFixed(2)); t.setAttribute('y', pick[1].toFixed(2)); const [sx, sy] = S2(pick[0], pick[1]); boxes.push({ x0: sx - hw * K, x1: sx + hw * K, y0: sy - hh * K, y1: sy + hh * K }); }
          return;
        }
        const w = t.textContent.length * fs + 4, an = t.getAttribute('text-anchor'), fixed = t.dataset.p === '0';
        const at = (dx, dy) => { const x0 = (an === 'start' ? a : a - w / 2) + dx; return { x0, x1: x0 + w, y0: b - fs + dy, y1: b + 3 + dy, dx, dy }; };
        const ok = bx => !(bx.x1 < 0 || bx.x0 > MAPW || bx.y1 < 0 || bx.y0 > MAPH) && (fixed || !boxes.some(o => bx.x0 < o.x1 && bx.x1 > o.x0 && bx.y0 < o.y1 && bx.y1 > o.y0));
        // 제자리가 기호·다른 이름에 가리면 위·아래·옆으로 조금 옮겨 봄 (읍면·한라산 이름은 늘 제자리)
        const cand = fixed || K < 2 ? [at(0, 0)] :   // 2배 이상 확대했을 때만 옮김 (작을 땐 남의 칸에 들어가 헷갈림)
          [[0, 0], [0, 14], [0, -14], [w / 2 + 6, 0], [-w / 2 - 6, 0], [0, 26], [0, -26]].map(([dx, dy]) => at(dx, dy));
        const bx = cand.find(ok);
        t.classList.toggle('off', !bx);
        t.setAttribute('dx', bx ? (bx.dx / K).toFixed(2) : 0); t.setAttribute('dy', bx ? (bx.dy / K).toFixed(2) : 0);
        if (bx) boxes.push(bx);
      });
    }
    function zoomAt(f, cx = MAPW / 2, cy = MAPH / 2) {
      const k2 = Math.min(12, Math.max(1, mz.k * f)); if (k2 === mz.k) return;
      mz.x = cx - (cx - mz.x) * k2 / mz.k; mz.y = cy - (cy - mz.y) * k2 / mz.k; mz.k = k2; zoomApply();
    }
    const svgPt = (sv, e) => { const m = sv.getScreenCTM().inverse(); return [e.clientX * m.a + e.clientY * m.c + m.e, e.clientX * m.b + e.clientY * m.d + m.f]; };
    document.addEventListener('wheel', e => {
      const sv = e.target.closest && e.target.closest('.sk-mapw svg.ch'); if (!sv) return;
      if (e.deltaY > 0 && mz.k <= 1) return;   // 더 줄일 수 없으면 페이지를 내림
      e.preventDefault(); const [x, y] = svgPt(sv, e); zoomAt(e.deltaY < 0 ? 1.25 : 0.8, x, y);
    }, { passive: false });
    const ptrs = new Map(); let drag = null, moved = false;
    document.addEventListener('pointerdown', e => {
      const sv = e.target.closest && e.target.closest('.sk-mapw svg.ch'); if (!sv || e.button > 0) return;
      ptrs.set(e.pointerId, [e.clientX, e.clientY]); moved = false;
      drag = { sv, sc: sv.getScreenCTM().a, x: mz.x, y: mz.y, cx: e.clientX, cy: e.clientY, d0: null };
    });
    window.addEventListener('pointermove', e => {
      if (!drag || !ptrs.has(e.pointerId)) return;
      ptrs.set(e.pointerId, [e.clientX, e.clientY]);
      if (ptrs.size === 2) {   // 두 손가락 확대
        const [p, q] = [...ptrs.values()], d = Math.hypot(p[0] - q[0], p[1] - q[1]);
        if (drag.d0) { const [x, y] = svgPt(drag.sv, { clientX: (p[0] + q[0]) / 2, clientY: (p[1] + q[1]) / 2 }); zoomAt(d / drag.d0, x, y); }
        drag.d0 = d; moved = true; return;
      }
      const dx = e.clientX - drag.cx, dy = e.clientY - drag.cy;
      if (!moved && Math.hypot(dx, dy) < 4) return;
      moved = true; drag.sv.parentNode.classList.add('drag');
      mz.x = drag.x + dx / drag.sc; mz.y = drag.y + dy / drag.sc; zoomApply();
    });
    const endDrag = e => { ptrs.delete(e.pointerId); if (!ptrs.size && drag) { drag.sv.parentNode.classList.remove('drag'); drag = null; } else if (drag) { drag.d0 = null; } };
    window.addEventListener('pointerup', endDrag); window.addEventListener('pointercancel', endDrag);
    // 끌어서 옮긴 뒤엔 그 클릭으로 지역 창이 열리거나 닫히지 않게
    document.addEventListener('click', e => { if (moved && e.target.closest && e.target.closest('.sk-mapw')) { moved = false; e.stopPropagation(); e.preventDefault(); } }, true);
    document.addEventListener('dblclick', e => { const sv = e.target.closest && e.target.closest('.sk-mapw svg.ch'); if (sv) { const [x, y] = svgPt(sv, e); zoomAt(2, x, y); } });

    document.addEventListener('click', e => {
      const zb = e.target.closest('[data-skz]');
      if (zb) { const z = zb.dataset.skz; if (z === '0') { mz.k = 1; mz.x = mz.y = 0; zoomApply(); } else zoomAt(z === 'in' ? 1.5 : 1 / 1.5); return; }
      const kdb = e.target.closest('[data-skkd]');
      if (kdb) {
        st.kd = kdb.dataset.skkd;   // 유형 막대를 누르면 옆 '날씨에 따라' 그래프가 그 유형으로
        SK.redraw().then(() => { const nb = document.querySelector('[data-skkd][aria-pressed=true]'); if (nb) nb.focus({ preventScroll: true }); });   // 다시 그려도 키보드 자리 유지
        return;
      }
      const tb = e.target.closest('[data-sktab]');
      if (tb) { setTab(tb); return; }
      const rwx = e.target.closest('[data-skrwx]');
      if (rwx) { st.rwx = rwx.dataset.skrwx; if (lastRg && sideRg) showRegion(sideRg); else if (lastRg && openRg) reopen(); return; }
      if (e.target.closest('[data-skside]')) { sideRg = null; rgOn(); SK.redraw(); return; }
      const chb = e.target.closest('[data-skchg]');
      if (chb) { const g = e.target.closest('[data-rg]'); showChange(g ? g.dataset.rg : ''); return; }
      const spt = e.target.closest('[data-spot]');
      if (spt) { showSpot(spt.dataset.spot); return; }
      const ly = e.target.closest('[data-skly]');
      if (ly) { const k = ly.dataset.skly; LY[k] = !LY[k]; if (k === 'four' && LY.four) LY.lift = true; if (k === 'lift' && !LY.lift) LY.four = false; /* 4계절은 '이 계절에만'에 다른 계절을 더한 것 */ SK.redraw().then(() => { const b = document.querySelector(`[data-skly="${k}"]`); if (b) b.focus({ preventScroll: true }); }); return; }   // 지도 기호 켜고 끄기 (다시 그려도 키보드 자리 유지)
      const rg = e.target.closest('[data-rg]');
      if (rg) {
        showRegion(rg.dataset.rg);
        // 아래쪽에서 눌렀으면 동네 칸이 보이게 페이지를 올려 줌 (PC. 휴대폰은 showRegion 에서)
        const sd = document.querySelector('.tile.sk-rgside'), pn = sd && sd.closest('.panel');
        if (pn && !small() && sd.getBoundingClientRect().bottom < pn.getBoundingClientRect().top + sd.offsetHeight * 0.6) pn.scrollTo({ top: pn.scrollTop + sd.getBoundingClientRect().top - pn.getBoundingClientRect().top - 12, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
      }
      else if (e.target.closest('[data-skclose]') || (openRg && !e.target.closest('.sk-drawer') && e.target.closest('.panel'))) closeRg();
    });

    document.addEventListener('click', e => { if (e.target.closest && e.target.closest('[data-skai-ev]')) { sideRg = null; rgOn(); } }, true);   // 지도 옆 칸의 그래프로 갈 땐 동네 정보를 닫음
    SK.page('where', {
      need,
      after: () => { zoomApply(); if (sideRg && document.querySelector('.tile.sk-rgside')) showRegion(sideRg); },   // 다시 그린 뒤에도 확대 상태·이름표 유지
      foot: '출처: 제주관광빅데이터플랫폼 인기관광지 검색 순위(월별 연령대별 Top 30) · 한국관광 데이터랩 중심 관광지(내비게이션 동선) · BC카드 읍면동 매출 · 지도 = 관광지 실제 좌표 + 통계청 2013 시도 경계',
      page: (S, M) => {
        W = M.W; PT = ptxt(M); MM = M;
        const changed = curS !== S; curS = S;
        if (changed) SK.popShut(true);
        if (changed && openRg) setTimeout(reopen, 0);   // 계절을 바꾸면 열린 지역도 다시 조회
        return page(S, M);
      }
    });
    // AI 인사이트 = 상단 검색창 드롭다운 (누게 오맨·뭐에 쓰젠과 같은 모양, season_kit.js 에서 그림 · 2026-12-22 최글라라)
    //   관광 기관(제주관광공사·제주도 관광 부서·관광협회) 담당자가 정책·마케팅을 정할 때 묻는 질문을 예시로
    //   답 = 핵심 | 근거 데이터(고른 기간 안 숫자, '그래프 보기'로 그 칸 이동) | 기관 제안 · 질문은 고른 기간으로
    const AIQ = ko => [`${ko}에 관광객을 분산시킬 지역은?`, `${ko} 홍보 소재로 쓸 관광지는?`, '관심은 많은데 돈을 덜 쓰는 지역은 어떻게 하나?'];
    if (window.JejuSearch) JejuSearch.use(SK.aiDrop('where', AIQ));   // 내 파일(season_kit.js)의 드롭다운 · /api/season/insight
  }
})();
