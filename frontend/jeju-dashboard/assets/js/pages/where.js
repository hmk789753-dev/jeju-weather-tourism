/* ─────────────────────────────────────────────────────────────
   어디 감나 (where.html) — 담당: 최글라라
   · 2026-12-17 최글라라: 홍미경 님 와이어프레임 톤(유리 패널·흰 글자·한 화면 고정)은 그대로 두고,
     내용을 최글라라 v3 기관용 '어디 가나'(dashboard/season/v3.html)의 구성·문장으로 바꿈.
     (12-17 밤) '보기' 탭 → 누게 오맨처럼 한 페이지 스크롤: 1줄 숫자 카드 4개, 2줄부터 한 줄에 칸 1~2개
       지도 + 검색 Top 5(순위 막대) → 순위 흐름(bump) → 관심 지역 변화(Q7) → 이 계절에만 뜨는 곳·유형(도넛)
       → 연령대별 Top 3 → 중심 관광지(내비 동선, 2026-12-21 유료관광지 입장객 대신) → 날씨 × 유형(Q12) → 4계절 한눈에 → AI 인사이트 자리
     지도 핀·읍면 이름을 누르면 오른쪽에 지역 살펴보기(/api/season/region)가 열림
   · 2026-12-17 최글라라 (1차 회의 수정사항 반영):
     - 분석 기간 = 상단 기간 달력(홍미경 period.js, api.js 가 start·end 를 붙임). 비교는 '코로나 전' 대신 '기간 첫해 → 마지막 해'
       (where 의 span·rank_first·region.first/last, region-change 는 늘 첫해 → 마지막 해)
     - 코로나 내용 축소: 추이 그래프의 2020~23 '코로나' 띠만 남김 · 목록은 Top 5 · 외지인·현지인 보기는 뺌
   · 데이터: 팀 백엔드 /api/season/*  (backend/app/routers/season_trend.py, 명세 docs/04_API_명세.md)
       /where · /region-change(Q7) · /weather-kind(Q12) · /region · /center-spots · /card-region
   · 인기관광지는 '검색 수' 기준 관심도이며 실제 방문객 수가 아님
   · 계산·차트·스타일은 season_kit.js (이 파일이 불러옴). 서버가 꺼지면 season_sd*.js 값으로 그림
   ───────────────────────────────────────────────────────────── */
(function () {
  const dir = document.currentScript.src.replace(/[^/]*$/, '');
  const files = ['jeju_coast.js', 'jeju_emd.js', 'season_sd.js', 'season_sd3.js', 'season_kit.js'];   // jeju_emd.js = 읍면동 경계 (2026-12-22 홍미경)
  (function next(i) {
    if (i === files.length) return start();
    const s = document.createElement('script');
    s.src = dir + files[i] + '?v=20261222e'; s.onload = s.onerror = () => next(i + 1);
    document.head.appendChild(s);
  })(0);

  function start() {
    const { SS, HEX, KC, UP, DOWN, fmt, pp, esc, st, Q, stack, dbars, mlines, svg, tx, H, so, auto, note, none, ptxt, hrank, rchip, donut, ring, bump, kp, cell, big, band, itable } = SK;
    const sec = (id, title, q, cells) => cells;   // 섹션 = 한 줄 (제목은 칸마다)
    const N = 5;   // 회의: 항목이 많으면 Top 5
    const ages = ['20대', '30대', '40대', '50대', '60대이상'];
    const W12 = 1220, W7 = 690, W6 = 585, W5 = 480;   // 칸 너비 (기준 화면 · 12칸 중 7 / 6 / 5)
    const RANKC = ['#ffffff', '#ffd54f', '#a6e88f', '#8fd0ff', '#ffa07a'];   // 순위 흐름 선 색 (1~5위)
    // 고른 기간 안에 검색 자료가 있는 계절이 하나뿐이면 '그 계절에만 뜨는 곳'(1년 평균 대비)은 의미 없음
    const oneSeason = () => SS.filter(s => (W.top[s] || []).length).length < 2;
    const RC = S => ['/api/season/region-change', { season: S, limit: '5' }];
    // 2026-12-21: 유료관광지 입장객 → 데이터랩 중심 관광지 (내비게이션 동선의 중심, 2020-01~2026-10)
    const CS = S => ['/api/season/center-spots', { season: S, limit: String(N) }];
    const CR = S => ['/api/season/card-region', { season: S, limit: String(N) }];   // 2026-12-21 BC카드 읍면동 매출
    const need = S => [RC(S), ['/api/season/weather-kind', { weather: st.wkm }], CS(S), CR(S)];
    // 지도 레이어 (검색 · 소비 · 동선 중심) — 기본은 셋 다 켬
    const LY = { search: true, card: true, visit: true };
    const MLY = [['search', '검색'], ['card', '소비'], ['visit', '동선 중심']];
    let W = null, PT = '', curS = '봄';
    const kc = k => KC[W.kinds.indexOf(k)] || 'rgba(255,255,255,.5)';
    const kpill = k => `<span class="sk-pill" style="border-color:${kc(k)};color:${kc(k)}">${k}</span>`;
    const ksh = (sy, s) => W.kind_share.find(x => x.sy === sy && x.season === s);
    // 기간 첫해 · 마지막 해 (그 계절 석 달이 다 있는 계절연도, API 의 span)
    const SPN = S => (W.span && W.span[S]) || [];
    const F = S => SPN(S)[0], L = S => SPN(S)[SPN(S).length - 1], ONE = S => SPN(S).length < 2;
    const FL = S => (ONE(S) ? `${L(S) || '-'}` : `${F(S)} → ${L(S)}`);
    // 유형 비중 평균: 기간 안 해 (석 달 다 찬 해가 없으면 진행 중인 해)
    const kindAvg = s => { const xs = W.kind_share.filter(x => x.season === s && (SPN(s).includes(x.sy) || (!SPN(s).length && MM && MM.has(x.sy, s)))); return Object.fromEntries(W.kinds.map(k => [k, xs.reduce((a, x) => a + x[k], 0) / (xs.length || 1)])); };
    const firstR = (S, n) => (W.rank_first && W.rank_first[S] || {})[n];   // 기간 첫해 순위
    const legendK = () => `<div class="sk-leg">${W.kinds.map(k => `<span><i style="background:${kc(k)}"></i>${k}</span>`).join('')}</div>`;
    const rgCell = (name, extra = '') => `<span data-rg="${esc(name)}" style="cursor:pointer;text-decoration:underline dotted rgba(255,255,255,.4)"${extra}>${esc(name)}</span>`;

    /* ── 제주 지도 (2026-12-21 다시 그림) ──
       · 실제 해안선(jeju_coast.js) + 관광지 실제 좌표 · 위도/경도 비율 맞춤(경도 1도 = 위도 1도 × cos 33.4°)
       · ● 검색 Top 5 (번호) · ★ 이 계절에만 뜨는 곳 · 읍면 이름 색 = 관심 변화(늘어남 주황 ▲ / 줄어듦 파랑 ▼)
       · 이름표는 핀·다른 이름표와 겹치지 않는 자리를 찾고, 멀리 밀려나면 핀과 가는 선으로 이음 */
    const MAPW = 660, MAPH = 408;
    const PX = lo => 30 + (lo - 126.14) * 694, PY = la => 26 + (33.575 - la) * 831;
    // 2026-12-22 최글라라: 아래 '동 지역 확대' 지도 2개는 없애고, 큰 지도를 확대·끌어서 보게 바꿈 (zoomMap)
    let DPOLY = {}, EPOLY = {};   // EPOLY: 읍면 이름 → { rs: 칸 경계, cand: 칸 안 이름 자리 후보 } (이름이 기호를 비켜 칸 안에서 옮겨 감)   // 동 이름 → { rs: 칸 경계(지도 좌표), cand: 칸 안 이름 자리 후보 [x, y, 경계까지 거리] }
    const pip = (rs, x, y) => { let c = false; rs.forEach(r => { for (let i = 0, j = r.length - 1; i < r.length; j = i++) { const [xi, yi] = r[i], [xj, yj] = r[j]; if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) c = !c; } }); return c; };
    const segD = (x, y, [ax, ay], [bx, by]) => { const dx = bx - ax, dy = by - ay, L = dx * dx + dy * dy, t = L ? Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / L)) : 0; return Math.hypot(x - ax - t * dx, y - ay - t * dy); };
    function jejuMap(S, rc) {
      const all = S === '전체', XY = W.spot_xy, col = all ? '#fff' : HEX[S];
      const C = window.JEJU_COAST || {}, coast = W.coast || C.coast, islets = W.islets || C.islets || [];
      let pins = [];
      if (all) {
        W.top['봄'].slice(0, 3).forEach((x, i) => pins.push({ name: x.name, rg: x.region, kind: 'top', no: i + 1, c: '#fff', tip: `${x.name}\n계절과 상관없이 늘 상위권\n${x.region}` }));
        SS.filter(s => (W.lift[s] || []).length).forEach(s => W.lift[s].filter(x => !pins.some(p => p.name === x.name)).slice(0, 2).forEach(x => pins.push({ name: x.name, rg: x.region, kind: 'lift', c: HEX[s], season: s, tip: `${x.name} · ${s}에 뜨는 곳\n1년 평균 대비 ×${x.lift.toFixed(1)}\n${x.region} · ${x.kind}` })));
      } else if (LY.search) {
        W.top[S].slice(0, N).forEach((x, i) => pins.push({ name: x.name, rg: x.region, kind: 'top', no: i + 1, c: col, tip: `${S} ${i + 1}위 · ${x.name}\n검색 ${fmt(x.n)}회 (${PT} 합계)\n${x.region} · ${x.kind}` }));
        (oneSeason() ? [] : W.lift[S]).filter(x => !pins.some(p => p.name === x.name)).slice(0, 3).forEach(x => pins.push({ name: x.name, rg: x.region, kind: 'lift', c: col, season: S, tip: `${x.name} · ${S}에만 뜨는 곳\n1년 평균 대비 ×${x.lift.toFixed(1)}\n${x.region} · ${x.kind}` }));
      }
      pins = pins.filter(p => XY[p.name]).map(p => Object.assign({}, p, { x: PX(XY[p.name][1]), y: PY(XY[p.name][0]) }));
      // 소비(BC카드 읍면동 매출 Top 5): 읍면동 중심에 원 · 크기 = 매출
      const CRd = !all && LY.card && Q(...CR(S)), CT = CRd && CRd.seasons[S] ? CRd.seasons[S].top : [];
      const cmax = Math.max(1, ...CT.map(x => x.sales_eok));
      CT.filter(x => W.region_xy && W.region_xy[x.region_name]).forEach((x, i) => {
        const [la, lo] = W.region_xy[x.region_name];
        pins.unshift({ name: `${x.region_name} ${fmt(Math.round(x.sales_eok))}억`, rg: x.region_name, kind: 'card', no: i + 1, x: PX(lo), y: PY(la), r: 8 + 16 * Math.sqrt(x.sales_eok / cmax),
          tip: `소비 ${i + 1}위 · ${x.region_name}${x.is_airport ? ' (공항)' : ''}\n${S} 관광객 카드 매출 ${fmt(x.sales_eok)}억 원 (계절 평균)` });
      });
      // 동선 중심(데이터랩 중심 관광지 Top 5): 실제 좌표에 마름모
      const AVd = !all && LY.visit && Q(...CS(S)), AV = AVd && AVd.seasons[S] ? AVd.seasons[S].top : [];
      AV.filter(x => x.latlon).forEach((x, i) => pins.push({ name: `${x.name.length > 9 ? x.name.slice(0, 9) + '…' : x.name}`, spot: x.name, kind: 'visit', no: i + 1,
        x: PX(x.latlon[1]), y: PY(x.latlon[0]), tip: `동선 중심 ${i + 1}위 · ${x.name}\n${x.sigungu || ''} · ${x.kind || ''}\n다른 관광지와 이어지는 정도(내비) · ${PT}` }));
      // 글자 자리 찾기용 상자: 핀 기호 · 범례 · 한라산 · 읍면 이름
      const boxes = pins.map(p => ({ x0: p.x - 9, x1: p.x + 9, y0: p.y - 9, y1: p.y + 9 }));
      const legW = all ? 312 : 8 + (LY.search ? 196 : 0) + 120 + (LY.card ? 56 : 0) + (LY.visit ? 76 : 0);
      boxes.push({ x0: 0, x1: legW, y0: 0, y1: 26 });   // 왼쪽 위 범례 (바다)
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
      else g += tx(MAPW / 2, 16, '해안선 파일(jeju_coast.js)을 불러오지 못해 섬 윤곽 없이 표시해요', 'middle', 'fill:rgba(255,255,255,.75);font-size:11px');
      islets.forEach(r => { g += JI ? JI.svg(smooth(r), { depth: 4, stroke: 1 }) : `<path d="${smooth(r)}" fill="rgba(255,255,255,.16)" stroke="#fff" stroke-width="1"/>`; });
      [[126.272, 33.170, 4.5, 4.5, '가파도'], [126.267, 33.118, 3, 4, '마라도']].forEach(([lo, la, rx, ry, n]) => { g += `<ellipse cx="${PX(lo)}" cy="${PY(la)}" rx="${rx}" ry="${ry}" fill="rgba(255,255,255,.16)" stroke="#fff" stroke-width="1"/>` + `<text class="sk-lb" data-p="1" data-fs="10" data-sw="2.4" x="${PX(lo) + rx + 4}" y="${PY(la) + 4}" text-anchor="start">${n}</text>`; });
      // 2026-12-22 홍미경: 읍면동 칸 나누기 (jeju_emd.js 경계 42곳) · 칸 색 진하기 = 검색 비중(제주 전체 검색 중 그 읍면동 몫)
      //   '4계절'은 네 계절 평균 · 검색 Top 30 관광지가 없는 읍면동은 0 으로 가장 연하게 · 누른 칸은 노랗게(.sk-rgon)
      const EMD = window.JEJU_EMD;
      if (EMD && coast) {
        const RS = s => (((W.region || {})[s] || {}).recent) || {};
        const share = n => (all ? SS.reduce((a, s) => a + (RS(s)[n] || 0), 0) / SS.length : RS(S)[n] || 0);
        const vmax = Math.max(1, ...Object.keys(EMD).map(share));
        const line = ring => ring.map(([la, lo], i) => `${i ? 'L' : 'M'}${PX(lo).toFixed(1)},${PY(la).toFixed(1)}`).join('') + 'Z';
        g += `<clipPath id="skEmdClip"><path d="${smooth(coast)}${islets.map(smooth).join('')}"/></clipPath><g clip-path="url(#skEmdClip)">`;
        Object.entries(EMD).forEach(([n, rings]) => {
          const v = share(n), op = (0.04 + 0.8 * Math.pow(v / vmax, 0.7)).toFixed(2);
          g += `<path class="sk-emd${n === openRg ? ' sk-rgon' : ''}" data-rg="${esc(n)}" d="${rings.map(line).join('')}" fill="${col}" fill-opacity="${op}" fill-rule="evenodd"
            data-tip="${esc(`${n}${/^(송산|정방|중앙|천지)동$/.test(n) ? ' (서귀동 일대)' : ''} · ${all ? '4계절 평균 ' : S + ' '}검색 비중 ${v ? v.toFixed(1) + '%' : '자료 적음 (Top 30 관광지 없음)'}\n누르면 지역 정보`)}"/>`;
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
      const chg = {}; if (rc && !all) { rc.rising.forEach(x => { chg[x.region_name] = x.change_pp; }); rc.falling.forEach(x => { chg[x.region_name] = x.change_pp; }); }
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
      // 범례 (왼쪽 아래 바다 위)
      let lg = '', lx = 0;
      if (all || LY.search) {
        lg += `<circle cx="${lx + 7}" cy="0" r="6" fill="${col}"/>${tx(lx + 17, 4, all ? '늘 인기' : `검색 Top ${N}`, 'start', 'fill:#fff;font-size:10.5px')}`; lx += all ? 68 : 86;
        lg += `<circle cx="${lx + 6}" cy="0" r="6" fill="rgba(10,34,51,.82)" stroke="${col}" stroke-width="1.4"/>${tx(lx + 6, 3.5, '★', 'middle', `fill:${col};font-size:8.5px`)}${tx(lx + 16, 4, all ? '계절마다 뜨는 곳' : '이 계절에만 뜨는 곳', 'start', 'fill:#fff;font-size:10.5px')}`; lx += all ? 110 : 118;
      }
      if (!all) {
        lg += `${tx(lx, 4, '▲', 'start', `fill:${UP};font-size:10px`)}${tx(lx + 12, 4, '관심↑', 'start', 'fill:#fff;font-size:10.5px')}${tx(lx + 52, 4, '▼', 'start', `fill:${DOWN};font-size:10px`)}${tx(lx + 64, 4, '관심↓', 'start', 'fill:#fff;font-size:10.5px')}`; lx += 112;
        if (LY.card) { lg += `<circle cx="${lx + 7}" cy="0" r="6.5" fill="rgba(255,255,255,.2)" stroke="#fff" stroke-dasharray="3 2"/>${tx(lx + 17, 4, '소비', 'start', 'fill:#fff;font-size:10.5px')}`; lx += 56; }
        if (LY.visit) { lg += `<rect x="${lx + 2}" y="-5" width="10" height="10" rx="1.5" transform="rotate(45 ${lx + 7} 0)" fill="#fff"/>${tx(lx + 17, 4, '동선 중심', 'start', 'fill:#fff;font-size:10.5px')}`; }
      }
      fx += `<rect class="sk-zbg" x="0" y="0" width="${legW}" height="26" rx="8" fill="rgba(12,30,44,.72)" style="display:none"/><g transform="translate(6 13)">${lg}</g>`;
      return `<div class="sk-mapw">${svg(MAPW, MAPH, `<g class="sk-zg">${g}</g>${fx}`)}<div class="sk-zb"><button type="button" data-skz="in" aria-label="확대">+</button><button type="button" data-skz="out" aria-label="축소">−</button><button type="button" data-skz="0" aria-label="처음 크기로" title="처음 크기로">⟲</button></div></div>`;
    }


    /* 계절별 공통 계산 */
    let MM = null;
    function seasonInfo(S) {
      const hist = W.rank_hist[S], hy = Object.keys(Object.values(hist)[0] || {}).map(Number).sort().filter(y => MM.VY.includes(y));
      const yrs = MM.VY.filter(y => ksh(y, S));
      const a0 = ksh(F(S), S), a1 = ksh(L(S), S);
      const moved = a0 && a1 && !ONE(S) ? W.kinds.slice(0, 5).map(k => ({ k, d: a1[k] - a0[k] })).sort((a, b) => Math.abs(b.d) - Math.abs(a.d))[0] : { k: '-', d: null };
      const newIn = ONE(S) ? [] : W.top[S].slice(0, N).filter(x => !firstR(S, x.name) || firstR(S, x.name) > N);
      return { hist, hy, yrs, moved, newIn };
    }
    const sgp = v => (v == null ? '--' : `${v >= 0 ? '+' : ''}${v.toFixed(1)}%`);
    const man = v => `${(v / 10000).toFixed(v >= 100000 ? 0 : 1)}만`;
    /* ── 검색 Top 5 ↔ 동선 중심 Top 5 나란히 (같은 곳은 곡선으로 이음) ── */
    function vsList(S, srch, vis, w) {
      const rh = 42, h = rh * 5 + 26, cw = (w - 90) / 2, lx = 0, rx = w - cw, sn = srch.map(x => x.name), vn = vis.map(x => x.name);
      let g = tx(lx, 12, '검색 Top 5 (관심)', 'start', 'font-size:11.5px') + tx(w, 12, '동선 중심 Top 5 (내비)', 'end', 'font-size:11.5px');
      const Y = i => 26 + i * rh + rh / 2;
      sn.forEach((n, i) => { const j = vn.indexOf(n); if (j >= 0) g += `<path d="M${cw + 4},${Y(i)} C${w / 2},${Y(i)} ${w / 2},${Y(j)} ${rx - 4},${Y(j)}" fill="none" stroke="${HEX[S]}" stroke-width="2" opacity=".9"/>`; });
      const row = (x, i, right, on) => {
        const y = Y(i), x0 = right ? rx : lx, nm = x.name.length > 9 ? x.name.slice(0, 8) + '…' : x.name;
        let s = `<rect x="${x0}" y="${y - rh / 2 + 4}" width="${cw}" height="${rh - 8}" rx="9" fill="${on ? 'rgba(255,255,255,.16)' : 'rgba(255,255,255,.05)'}" stroke="${on ? HEX[S] : 'rgba(255,255,255,.15)'}"/>`;
        const cx = right ? x0 + cw - 16 : x0 + 16;
        s += `<circle cx="${cx}" cy="${y}" r="10" fill="${on ? HEX[S] : 'rgba(255,255,255,.18)'}"/>` + tx(cx, y + 4, i + 1, 'middle', `fill:${on ? '#0a2233' : '#fff'};font-weight:800;font-size:11px`);
        s += tx(right ? x0 + cw - 32 : x0 + 32, y - 1, esc(nm), right ? 'end' : 'start', `fill:${on ? '#fff' : 'rgba(255,255,255,.7)'};font-weight:700;font-size:13.5px`);
        s += tx(right ? x0 + cw - 32 : x0 + 32, y + 13, x.lab, right ? 'end' : 'start', 'font-size:11px');
        return `<g data-tip="${esc(x.tip)}">${s}</g>`;
      };
      srch.forEach((x, i) => { g += row(x, i, false, vn.includes(x.name)); });
      vis.forEach((x, i) => { g += row(x, i, true, sn.includes(x.name)); });
      return svg(w, h, g);
    }

    /* ── 한 페이지 (스크롤) — 2026-12-21 데이터 구성 개선 ──
       ① 어디를 찾나(+순위 흐름은 접어 둠) ② 검색 vs 실제 방문 ③ 지역 관심 변화 ④ 이 계절의 특징 ⑤ 누가 어디를 ⑥ 날씨·4계절 ⑦ 그래서 무엇을 할까 */
    function page(S, M) {
      const { hist, hy, moved, newIn } = seasonInfo(S), t1 = W.top[S][0], hot = oneSeason() ? null : W.lift[S][0];
      const rc = Q(...RC(S)), ri = rc && rc.rising[0], fa = rc && rc.falling[0];
      const a = Q(...CS(S)), A = a && a.seasons[S], v1 = A && A.top[0];
      const kpis = [
        kp('pin', `${S} 검색 1위 관광지`, `<span style="font-size:.78em">${esc(t1.name)}</span>`, `${t1.kind} · ${t1.region}${ONE(S) ? '' : ` · ${F(S)} ${firstR(S, t1.name) ? firstR(S, t1.name) + '위' : '순위 밖'}`}`),
        kp('users', `${S} 동선 중심 1위`, v1 ? `<span style="font-size:${v1.name.length > 7 ? '.62em' : '.78em'}">${esc(v1.name)}</span>` : '--', v1 ? `${v1.kind || '-'} · 내비 동선의 중심 · ${v1.name === t1.name ? '검색 1위와 같아요' : '<b style="color:#ffd54f">검색 1위와 달라요</b>'}` : '중심 관광지 자료 없음'),
        !hot ? kp('leaf', `${S}에만 뜨는 곳`, '--', `기간 안에 ${S}만 있어 1년 평균과 비교할 수 없어요`) : kp('leaf', `${S}에만 뜨는 곳`, `<span style="font-size:${hot.name.length > 7 ? '.62em' : '.78em'}">${esc(hot.name)}</span>`, `1년 평균보다 ×${hot.lift.toFixed(1)} 많이 찾음 · ${hot.region}`),
        kp('up', '관심이 가장 늘어난 지역', ri ? ri.region_name : '--', ri ? `${pp(ri.change_pp)} · ${FL(S)} 검색 비중 ${ri.base_share_pct}% → ${ri.share_pct}%` : '비교할 변화 없음', 'up')
      ];
      const rows = [];
      // ① 어디를 찾나
      const top5 = W.top[S].slice(0, N).map((x, i) => ({ name: x.name, sub: `${x.region} · ${x.kind}`, v: x.n, vlab: `${(x.n / 10000).toFixed(1)}만`, c: HEX[S], rg: x.region,
        chip: ONE(S) ? null : rchip(i + 1, firstR(S, x.name) && firstR(S, x.name) <= 30 ? firstR(S, x.name) : null), tip: `${S} ${i + 1}위 · ${x.name}\n검색 ${fmt(x.n)}회 (${PT})${ONE(S) ? '' : `\n${F(S)} 순위 ${firstR(S, x.name) || '30위 밖'}`}\n누르면 ${x.region} 지역 정보` }));
      rows.push([
        cell(7, H(st.mapAll ? '계절 따라 제주 한 바퀴' : `${S} 지도`, `<span class="sk-chips">${st.mapAll ? '' : MLY.map(([k, l]) => `<button type="button" data-skly="${k}" class="${LY[k] ? 'on' : ''}" aria-pressed="${LY[k]}">${l}</button>`).join('') + '<i class="sk-csep"></i>'}<button type="button" data-skmap="0" class="${st.mapAll ? '' : 'on'}">${S}</button><button type="button" data-skmap="1" class="${st.mapAll ? 'on' : ''}">4계절</button></span>`,
          `${st.mapAll ? '늘 인기인 곳 Top 3 · 계절마다 뜨는 곳' : [LY.search && `검색 Top ${N} · ${S}에만 뜨는 곳`, LY.card && `관광객 카드 매출 Top ${N}(원 크기 = 매출)`, LY.visit && `동선 중심 관광지 Top ${N}(내비)`, '칸 색 = 검색 비중 · 이름 ▲▼ = 관심 변화'].filter(Boolean).join(' · ')} · 휠·＋−로 확대, 끌어서 이동 (확대할수록 동 이름이 더 보임) · 칸·기호를 누르면 지역 정보`) + jejuMap(st.mapAll ? '전체' : S, rc)),
        cell(5, H(`${S} 검색 Top ${N}`, ONE(S) ? '' : `칩 = ${F(S)} 대비 순위 변화`, `${PT} 검색 수 합계 · 실제 방문객 수가 아님`) + hrank(top5, { w: W5, rowH: 50, nameW: 150, c: HEX[S] })
          + so(ONE(S) ? '기간이 1년이라 순위 변화는 비교하지 않아요' : newIn.length ? `기간 첫해엔 Top ${N} 밖이던 <b>${newIn.map(x => esc(x.name)).join(' · ')}</b>이(가) 올라왔어요` : `${S} Top ${N}가 기간 첫해(${F(S)})와 같아요`))
      ]);
      if (hy.length > 1) {
        const rnk = W.top[S].slice(0, N).map((x, i) => ({ name: x.name, c: RANKC[i], ranks: Object.fromEntries(hy.map(y => [y, (hist[x.name] || {})[y]])) }));
        rows.push([cell(12, `<details class="sk-more"><summary>해마다 순위 보기 — ${S} Top ${N}는 해마다 몇 위였나?</summary>${H('', '숫자 = 그해 순위 · 아래 빈 원 = 12위 밖', `${PT} · 선을 따라가면 한 관광지의 순위 변화`)}${bump(rnk, hy, { w: W12, h: 260, cap: 12 })}</details>`)]);
      }
      // ② 검색 vs 실제 동선 (2026-12-21: 유료관광지 입장객 → 데이터랩 중심 관광지)
      if (A && A.span && A.top.length) {
        const sp2 = A.span, one = sp2[0] === sp2[1], SP = one ? `${sp2[0]}` : `${sp2[0]} → ${sp2[1]}`;
        const srch = W.top[S].slice(0, N).map(x => ({ name: x.name, lab: `검색 ${(x.n / 10000).toFixed(1)}만 · ${x.kind}`, tip: `${x.name}\n검색 ${fmt(x.n)}회` }));
        const vis = A.top.slice(0, N).map(r => ({ name: r.name, lab: `${r.kind || '-'} · ${r.sigungu || ''}`, tip: `${r.name}\n동선 중심 ${r.rank}위 (${PT})\n연결 점수 ${r.score}` }));
        const onlyS = srch.filter(x => !vis.some(v => v.name === x.name)).map(x => x.name);
        const chg = [...A.rising.slice(0, 3), ...A.falling.slice(0, 3).reverse()].map(x => ({ label: x.name.length > 7 ? x.name.slice(0, 7) + '…' : x.name, v: x.rank_change, tip: `${x.name}\n${sp2[0]} ${x.first_rank}위 → ${sp2[1]} ${x.last_rank}위` }));
        rows.push([
          cell(7, H('관심 받는 곳 = 실제로 가는 곳?', '선 = 두 목록에 모두 있는 곳', `왼쪽 검색 수(${PT}) · 오른쪽 동선 중심 관광지 = 내비게이션 목적지 중 다른 관광지와 가장 많이 이어지는 곳 (방문객 수 아님 · 공항·항구·숙박 제외)`) + vsList(S, srch, vis, W7)
            + note(onlyS.length ? `검색 Top ${N} 중 <b>${onlyS.map(esc).join(' · ')}</b>은(는) 동선 중심 Top ${N}에 없어요 — 많이 찾아보지만 다른 곳과 함께 들르는 경로의 중심은 아니에요 (이름 표기가 달라 빠졌을 수도 있어요)` : '검색 상위와 동선 중심 상위가 같아요')),
          cell(5, H('동선 중심 순위가 오른 · 내린 곳', SP, '기간 첫해 → 마지막 해 순위 변화 · 두 해 중 한 번은 30위 안') + (one || !chg.length ? note('기간 안에 석 달이 다 있는 같은 계절이 두 해 이상 있어야 비교해요') : dbars(chg, { w: W5, h: chg.length * 26 + 10, vf: v => `${v > 0 ? '+' : ''}${v}계단` }))
            + `<div class="sk-stats">${stat('새로 Top ' + N, one ? '-' : String(A.new_in_top.length), one ? '' : '곳')}${stat(`${S} 1위`, `<span style="font-size:.62em">${esc(v1.name)}</span>`)}</div>`)
        ]);
      } else rows.push([cell(12, A ? note(`고른 기간(${PT})에는 ${S} 동선 중심 관광지 자료가 없어요`) : none('동선 중심 관광지 (한국관광 데이터랩)'))]);
      // ③ 어느 지역 관심이 늘었나
      if (rc) {
        const it = [...rc.rising.slice(0, N), ...rc.falling.slice(0, N).reverse()].map(x => ({ label: x.region_name, v: x.change_pp, tip: `${x.region_name} · ${S}\n첫해 ${x.base_share_pct}% → 마지막 해 ${x.share_pct}%` }));
        const t = rc.top3_share_pct;
        rows.push([
          cell(7, H(`읍면동별 관심 변화 — ${S}`, '%p · 이름을 누르면 지역 정보', `제주 전체 검색 중 그 지역 몫 · ${FL(S)} · 기관 질문 Q7`) + (it.length ? dbars(it, { w: W7, h: Math.max(140, it.length * 28) }) : note('기간이 1년이라 비교할 변화가 없어요'))),
          cell(5, H('상위 3개 지역 쏠림', ONE(S) ? '' : FL(S), '제주 전체 검색 중 상위 3개 읍면동 몫') + `<div class="sk-stats">${stat(ONE(S) ? '-' : String(F(S)), t.base, '%')}${stat(String(L(S) || ''), t.recent, '%')}</div>`
            + so(`상위 3개 지역 몫이 ${t.recent < t.base ? `<b>${pp(t.recent - t.base)}</b> 줄어 관심이 조금 <b>분산</b>됐어요` : t.recent > t.base ? `<b>${pp(t.recent - t.base)}</b> 커져 <b>더 쏠렸어요</b>` : '같아요'}`))
        ]);
      }
      // ③-2 실제로 돈 쓴 지역 (BC카드 읍면동 매출 · 2026-12-21 최글라라) — 검색 관심도와 나란히
      const cr = Q(...CR(S)), C = cr && cr.seasons[S];
      if (C && C.top.length) {
        const csp = C.span, cone = csp[0] === csp[1], CSP = cone ? `${csp[0]}` : `${csp[0]} → ${csp[1]}`;
        const t1c = C.top.find(x => !x.is_airport) || C.top[0];
        const ranked = C.regions.filter(x => x.search_rank && !x.is_airport);
        const hid = ranked.filter(x => x.gap > 0).sort((a, b) => b.gap - a.gap).slice(0, 3);     // 관심보다 돈을 더 씀
        const low = ranked.filter(x => x.gap < 0).sort((a, b) => a.gap - b.gap).slice(0, 3);     // 관심보다 돈을 덜 씀
        const grow = r => ({ icon: r.gap > 0 ? 'wallet' : 'map', name: rgCell(r.region_name), sub: r.main_industry ? `${esc(r.main_industry)} ${r.main_industry_pct}%` : '',
          cells: [`${r.rank}위`, `${r.search_rank}위`, `<span style="color:${r.gap > 0 ? '#ffd0c2' : '#cde9ff'}">${r.gap > 0 ? '+' : ''}${r.gap}</span>`] });
        rows.push([
          cell(5, H(`${S} 관광객이 돈 쓴 지역 Top ${N}`, `${PT} · 계절 평균`, 'BC카드 내국인 관광객 매출 · 지역 자료에는 외국인 없음')
            + big(`${fmt(Math.round(t1c.sales_eok))}억`, `${esc(t1c.region_name)} · 공항 빼고 1위`)
            + hrank(C.top.map(x => ({ name: x.region_name + (x.is_airport ? ' (공항)' : ''), sub: `${x.main_industry} ${x.main_industry_pct}%`, v: x.sales_eok, vlab: `${fmt(Math.round(x.sales_eok))}억`,
              c: x.is_airport ? 'rgba(255,255,255,.45)' : HEX[S], rg: x.region_name, tip: `${x.region_name}\n${S} 관광객 카드 매출 ${fmt(x.sales_eok)}억 원 (계절 평균)\n제주 전체의 ${x.share_pct}%${x.is_airport ? '\n제주국제공항이 있어 공항 소비 포함' : ''}` })), { w: W5, rowH: 40, nameW: 170, chipW: 0 })
            + band(C.industries.slice(0, 3).map(x => [`${x.share_pct}%`, x.industry]))),
          cell(7, H('관심(검색) 순위 vs 실제 소비(카드) 순위', `${PT}`, '차이 = 검색 순위 − 카드 순위 · + 면 관심보다 돈을 더 씀 · 검색 Top 30 관광지가 있는 지역만')
            + (hid.length || low.length ? itable(['지역', '카드', '검색', '차이'], [...hid, ...low].map(grow)) : note('비교할 지역이 없어요'))
            + so(hid[0] ? `<b>${esc(hid[0].region_name)}</b>은 검색 ${hid[0].search_rank}위인데 카드 ${hid[0].rank}위 → 머무는 곳(${esc(hid[0].main_industry)})이라 관광지 홍보보다 체류 상품과 묶기` : '관심보다 돈을 더 쓰는 지역 없음',
              low[0] ? `<b>${esc(low[0].region_name)}</b>은 검색 ${low[0].search_rank}위인데 카드 ${low[0].rank}위 → 보러는 오지만 돈은 안 씀 → 주변 식당·상점 연계 검토` : '관심보다 돈을 덜 쓰는 지역 없음',
              cone || C.total_change_pct == null ? `${S} 관광객 카드 매출 계절 평균 ${fmt(Math.round(C.total_eok))}억 원` : `${S} 관광객 카드 매출 ${CSP} <b>${sgp(C.total_change_pct)}</b>`))
        ]);
      }
      // ④ 이 계절의 특징
      const ka = kindAvg(S), ks = W.kinds.map((k, i) => ({ k, v: ka[k] || 0, c: KC[i] })).sort((x, y) => y.v - x.v);
      rows.push([
        cell(6, H(`${S}에만 뜨는 곳`, '× = 1년 평균 대비', `${S} 검색 비중 ÷ 1년 평균 · 클수록 ${S}에 유독 많이 찾음`) + (!hot ? note(`고른 기간 안에 ${S}만 있어 1년 평균과 비교할 수 없어요 — 다른 계절이 들어가게 기간을 넓히세요`) : hrank(W.lift[S].slice(0, N).map(x => ({ name: x.name, sub: `${x.region} · ${x.kind}`, v: x.lift, vlab: `×${x.lift.toFixed(1)}`, c: HEX[S], rg: x.region, tip: `${x.name}\n${S} 검색 비중이 1년 평균의 ${x.lift.toFixed(1)}배` })), { w: W6, rowH: 46, nameW: 200, chipW: 0 }))),
        cell(6, H(`${S}에 어떤 유형을 찾나?`, '많은 순', `${PT} 평균 · 검색 수 기준 비중`) + hrank(ks.map(x => ({ name: x.k, v: x.v, vlab: `${x.v.toFixed(0)}%`, c: x.c, tip: `${x.k} ${x.v.toFixed(1)}%` })), { w: W6, rowH: 40, nameW: 110, chipW: 0 })
          + note(moved.d == null ? '기간이 1년이라 유형 변화는 비교하지 않아요' : `가장 크게 변한 유형: <b>${moved.k}</b> ${pp(moved.d)} (${FL(S)})`))
      ]);
      // ⑤ 누가 어디를
      rows.push([cell(12, H(`연령대마다 어디를 찾나? — ${S}`, `${PT} 검색 수 기준 Top 3`) + `<div class="sk-ages">${ages.map(ag => `<div class="sk-age"><h4>${ag}</h4><ol>${(W.by_age[S][ag] || []).map((n, i) => `<li><i>${i + 1}</i>${esc(n)}</li>`).join('')}</ol></div>`).join('')}</div>`)]);
      // ⑥ 날씨 · 4계절 비교 (계절 버튼과 무관)
      const k = Q('/api/season/weather-kind', { weather: st.wkm });
      if (!k) rows.push([cell(12, H('날씨에 따라 찾는 유형이 바뀌나?', '') + note('고른 기간에 코로나(2020~2023) 뒤 1~12월 자료가 모두 있어야 볼 수 있어요 · 기간을 2024년 이후가 1년 넘게 들어가게 골라 주세요'))]);
      if (k) {
        const MMk = { avg_temp_c: '기온', rain_mm: '강수량', max_gust_ms: '순간풍속' };
        const xl = k.months.map((m, i) => [`${m}월`, `${k.monthly_weather[i]}${k.unit}`]);
        rows.push([
          cell(7, H('날씨에 따라 찾는 유형이 바뀌나?', `<span class="sk-chips">${Object.entries(MMk).map(([v, n]) => `<button type="button" data-skwk="${v}" class="${v === st.wkm ? 'on' : ''}">${n}</button>`).join('')}</span>`, `제주 관측소 4곳 평균 · 코로나 제외 ${k.n_months}개월의 1~12월 평균 · 기관 질문 Q12 · 계절 버튼과 무관`)
            + mlines(k.kinds.map(x => ({ key: x.kind, c: kc(x.kind), vals: x.monthly_share_pct })), xl, { w: W7, h: 260 })),
          cell(5, H(`${k.label} ${k.step}${k.unit} 오를 때 검색 비중`, '%p · 계절 효과 뺀 뒤') + dbars(k.kinds.map(x => ({ label: x.kind, v: x.per_step_pp, tip: `${k.label} ${k.step}${k.unit} 오를 때 ${x.kind} ${x.per_step_pp}%p\n계절 효과 뺀 r ${x.r_dev ?? '-'}` })).sort((p, q) => q.v - p.v), { w: W5, h: k.kinds.length * 30 + 10 }))
        ]);
      }
      // 고른 기간 안에 검색 자료가 있는 계절만 (예: 9월만 고르면 가을뿐)
      const SW = SS.filter(s => (W.top[s] || []).length && (W.lift[s] || []).length);
      const avg = Object.fromEntries(SW.map(s => [s, kindAvg(s)]));
      const peak = W.kinds.slice(0, 5).map(kk => ({ k: kk, s: SW.slice().sort((p, q) => avg[q][kk] - avg[p][kk])[0] }));
      rows.push([
        cell(6, H('계절별 관광지 유형 비중', `${PT} 평균 · 계절 버튼과 무관`) + legendK() + stack(SW.map(s => ({ label: s, v: avg[s] })), W.kinds, KC, { w: W6, h: 170, tipOf: (c, kk, v) => `${c.label} · ${kk}\n${v.toFixed(1)}%` })
          + note(SW.length < 2 ? `기간 안에 ${SW.join('')}만 있어 계절끼리 비교할 수 없어요` : `유형별로 가장 강한 계절: ${peak.map(x => `${x.k} → <b>${x.s}</b>`).join(' · ')}`)),
        cell(6, H('계절별 Top 3 · ★ 그 계절에만 뜨는 곳', '') + `<div class="sk-cols">${SW.map(s => `<div><h4 style="color:${HEX[s]}">${s}</h4><div class="sk-age"><ol>${W.top[s].slice(0, 3).map((x, i) => `<li><i>${i + 1}</i>${esc(x.name)}</li>`).join('')}${hot ? `<li><i style="border-color:${HEX[s]};color:${HEX[s]}">★</i>${esc(W.lift[s][0].name)}</li>` : ''}</ol></div></div>`).join('')}</div>`)
      ]);
      // ⑦ 그래서 무엇을 할까
      const todo = [
        ['홍보 소재', `${hot ? `${S}에만 뜨는` : `${S} 검색 상위`} <b>${(hot ? W.lift[S] : W.top[S]).slice(0, 2).map(x => esc(x.name)).join('·')}</b>을(를) 계절 홍보·안내 지도에${newIn.length ? ` · 새로 Top ${N}에 든 <b>${esc(newIn[0].name)}</b>` : ''}`],
        ['관심 vs 동선', A && A.top.length ? (() => { const on = A.top.filter(r => !W.top[S].slice(0, N).some(x => x.name === r.name)).map(r => r.name); return on.length ? `동선의 중심인데 검색 Top ${N}엔 없는 <b>${on.slice(0, 2).map(esc).join('·')}</b> — 많이 지나는 곳이니 주변 관광지 연계 안내·홍보 거점으로` : '검색 상위와 동선 중심 상위가 같아요'; })() : '동선 중심 자료 없음'],
        ['수용 여건', ri ? `관심이 늘어난 <b>${ri.region_name}</b>(${pp(ri.change_pp)}) — 교통·주차 점검${fa ? ` / 줄어든 <b>${fa.region_name}</b>은 새 소재 검토` : ''}` : '-'],
        ['날씨 대응', '기온이 오를수록 <b>해변</b> 검색 비중이 커지고 비 오는 달엔 <b>문화·체험</b>이 늘어요 — 예보에 맞춰 추천 코스 바꾸기']
      ];
      rows.push([cell(12, H('그래서 무엇을 할까', `${S} 기준`) + `<div class="sk-todo">${todo.map(([h, t]) => `<div><h4>${h}</h4><p>${t}</p></div>`).join('')}</div>` + note('AI 해설 자리 — 팀 토큰 규칙을 정한 뒤 연결'))]);
      return { kpis, rows, meta: '아래로 스크롤하면 자세한 분석 · 검색 수 = 관심도 (실제 방문객 아님)' };
    }
    if (!document.getElementById('sk-todo-css')) {
      const st2 = document.createElement('style'); st2.id = 'sk-todo-css';
      st2.textContent = `.sk-todo{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:calc(16*var(--u))}
        .sk-todo>div{border-top:1px solid rgba(255,255,255,.25);padding-top:calc(8*var(--u))}
        .sk-todo h4{margin:0 0 calc(4*var(--u));font-size:calc(13*var(--u));color:var(--accent)}
        .sk-todo p{margin:0;font-size:calc(12.5*var(--u));line-height:1.5;color:rgba(255,255,255,.9)}
        .sk-todo b{color:#fff}
        .sk-more summary{cursor:pointer;list-style:none;display:flex;align-items:center;gap:calc(8*var(--u));font-size:calc(13.5*var(--u));font-weight:600;padding:calc(4*var(--u)) 0}
        .sk-more summary::-webkit-details-marker{display:none}
        .sk-more summary::before{content:"";width:calc(7*var(--u));height:calc(7*var(--u));border-right:2px solid currentColor;border-bottom:2px solid currentColor;transform:rotate(-45deg);transition:transform .2s}
        .sk-more[open] summary::before{transform:rotate(45deg)}
        .sk-more summary:focus-visible{outline:2px solid #fff;outline-offset:2px;border-radius:6px}
        .sk-more svg.ch{margin-top:calc(8*var(--u))}
        @media (max-width:860px){.sk-todo{grid-template-columns:1fr 1fr}}`;
      document.head.appendChild(st2);
    }

    const stat = (l, n, u = '') => `<div class="sk-stat"><div class="l">${l}</div><div class="n">${n}${u ? `<small>${u}</small>` : ''}</div></div>`;

    /* ── 지역 살펴보기 (읍면 이름을 누르면 오른쪽에 열림) ── */
    const drawer = document.createElement('aside');
    drawer.className = 'card sk-drawer';
    drawer.innerHTML = '<button type="button" class="sk-x" data-skclose aria-label="닫기">×</button><div class="sk-din"></div>';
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
      .sk-drawer h2{margin:0;font-size:calc(22*var(--u));font-weight:600}
      .sk-drawer .sk-x{position:absolute;top:calc(10*var(--u));right:calc(14*var(--u));border:0;background:none;color:#fff;font-size:calc(22*var(--u));cursor:pointer}
      .sk-din{display:flex;flex-direction:column;gap:calc(10*var(--u))}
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
      .sk-mapw{position:relative;flex:1;min-height:0;display:flex;flex-direction:column;border-radius:calc(12*var(--u));overflow:hidden}
      .sk-mapw svg.ch{overflow:hidden;cursor:grab;touch-action:none;user-select:none}.sk-mapw.drag svg.ch{cursor:grabbing}
      .sk-zg path,.sk-zg ellipse,.sk-zg circle,.sk-zg rect{vector-effect:non-scaling-stroke}.sk-lb.off{display:none}
      .sk-zb{position:absolute;right:calc(6*var(--u));top:calc(34*var(--u));display:flex;flex-direction:column;gap:calc(4*var(--u))}
      .sk-zb button{width:calc(28*var(--u));height:calc(28*var(--u));border-radius:calc(8*var(--u));border:1px solid rgba(255,255,255,.35);background:rgba(255,255,255,.14);backdrop-filter:blur(10px);color:#fff;font-size:calc(16*var(--u));line-height:1;cursor:pointer}
      .sk-zb button:hover{background:rgba(255,255,255,.26)}
      .sk-dn{fill:#fff;font-size:9px;font-weight:600;cursor:pointer;paint-order:stroke;stroke:rgba(10,24,36,.55);stroke-width:2.6px}
      .sk-emd.sk-rgon{fill:#ffd36b;fill-opacity:.85;stroke:#fff;stroke-width:2}
      @media (max-width:860px){.sk-drawer{position:fixed;left:calc(12*var(--u));right:calc(12*var(--u));top:auto;bottom:calc(90*var(--u));width:auto;max-height:70vh}}`;
    document.head.appendChild(dcss);
    let openRg = null;
    const closeRg = () => { drawer.classList.remove('open'); openRg = null; document.querySelectorAll('.sk-rgon').forEach(x => x.classList.remove('sk-rgon')); };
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
        ${SK.wxCombo(pts, Object.assign({ w: 340, h: 150 }, o))}
        ${SK.wxScatter(pts, Object.assign({ w: 340, h: 150 }, o))}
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
      openRg = '@' + name; drawer.classList.add('open');
      document.querySelectorAll('.sk-rgon').forEach(x => x.classList.remove('sk-rgon'));
      const S = curS;
      din.innerHTML = `<h2>${esc(name)}</h2><div class="sk-note">${S} · 불러오는 중…</div>`;
      JejuAPI.get('/api/season/spot', { spot_name: name, season: S }).then(r => {
        if (openRg !== '@' + name || curS !== S) return;
        lastRg = { r, S };
        const bs = r.by_season || {}, ce = r.center, yl = r.yearly || [];
        din.innerHTML = `<h2>${esc(r.name)}</h2><div class="sk-note">${r.kind ? kpill(r.kind) + ' ' : ''}${r.sigungu || ''}${r.region_name ? ` · ${rgCell(r.region_name)}` : ''} · <b style="color:${HEX[S] || '#fff'}">${S}</b></div>
          <div class="sk-rk2">${r.rank ? `<div class="sk-rk"><b>${r.rank}<small>위</small></b><span>${S} 검색 순위 · 관광지 ${r.spot_count}곳 중<br>검색 ${fmt(r.search)}회 (${PT} 합계)</span></div>`
            : `<div class="sk-rk none"><span>${r.search ? `${S} 검색 ${fmt(r.search)}회 · 공항·항구는 관광지 순위에서 빼서 순위가 없어요` : `${S}엔 검색 Top 30에 든 적이 없어요`}</span></div>`}
            ${ce && ce.months ? `<div class="sk-rk sub"><b>${ce.avg_rank}<small>위</small></b><span>내비 동선 중심 평균 순위 · ${ce.of_months}달 중 ${ce.months}달 Top 100 (최고 ${ce.best_rank}위)</span></div>` : ce ? `<div class="sk-rk sub"><span>${S} 달엔 동선 중심 Top 100에 든 적이 없어요</span></div>` : ''}</div>
          ${Object.keys(bs).length ? `<div><div class="tile-h"><h3>계절마다 검색 순위</h3><small>${PT} · 어느 계절에 뜨나</small></div><div class="sk-ss">${SS.map(x => `<div class="${x === S ? 'on' : ''}" style="--c:${HEX[x]}"><span>${x}</span><b>${bs[x] && bs[x].rank ? bs[x].rank + '위' : '-'}</b><small>${bs[x] && bs[x].search ? fmt(bs[x].search) + '회' : '없음'}</small></div>`).join('')}</div></div>` : ''}
          ${(r.by_age || []).length ? `<div><div class="tile-h"><h3>연령대마다 순위 — ${S}</h3><small>그 연령대 검색 중 순위</small></div><table class="sk-t sk-rt"><thead><tr><th>연령대</th><th class="r">순위</th><th class="r">검색 수</th></tr></thead><tbody>${r.by_age.map(a => `<tr><td>${a.age}</td><td class="r">${a.rank ? a.rank + '위' : '-'}</td><td class="r">${a.search ? fmt(a.search) : '-'}</td></tr>`).join('')}</tbody></table></div>` : ''}
          ${yl.length > 1 ? `<div><div class="tile-h"><h3>해마다 순위</h3><small>${S === '전체' ? '계절연도 · 계절' : S + ' · 계절연도'}</small></div><div class="sk-yr">${yl.map(y => `<span><small>${y.year}${S === '전체' ? ' ' + y.season : ''}</small><b>${y.rank ? y.rank + '위' : '밖'}</b></span>`).join('')}</div></div>` : ''}
          ${spWx(r, S)}
          ${note('GET /api/season/spot · 검색 수 기준이며 실제 방문객 수가 아님')}`;
      }, () => {
        if (openRg === '@' + name) din.innerHTML = `<h2>${esc(name)}</h2><div class="sk-note">${S}</div><div class="empty"><b>관광지 자료를 불러오지 못함</b><code>backend 서버를 켜면 조회돼요 · /api/season/spot</code></div>`;
      });
    }
    const reopen = () => { if (!openRg) return; openRg[0] === '@' ? showSpot(openRg.slice(1)) : showRegion(openRg); };
    // 법정동 이름으로 찾는 사람을 위해 (지도 칸은 행정동): 서귀동 = 송산·정방·중앙·천지동에 나뉨
    //   출처: 제주특별자치도 '제주의 마을' 마을약사 (1981-07-01 서귀포시 승격 때 행정동 구성)
    //   송산동 = 서귀동 일부 + 토평동 일부 + 동홍동 일부 + 보목동 · 정방동 = 옛 서귀1·2리 · 중앙동 = 서귀동 · 천지동 = 서귀리 일부 + 서홍동 일부
    const LEGAL = { 송산동: '서귀동 일부·보목동·토평동 일부·동홍동 일부', 정방동: '서귀동 일부', 중앙동: '서귀동 일부', 천지동: '서귀동 일부·서홍동 일부' };
    let lastRg = null;
    function showRegion(name) {
      openRg = name; drawer.classList.add('open');
      document.querySelectorAll('.sk-emd').forEach(p => p.classList.toggle('sk-rgon', p.dataset.rg === name));   // 지도에서 고른 칸 노랗게
      const S = curS;
      din.innerHTML = `<h2>${esc(name)}</h2><div class="sk-note">${S} · 불러오는 중…</div>`;
      JejuAPI.get('/api/season/region', { region_name: name, season: S }).then(r => {
        if (openRg !== name || curS !== S) return;
        lastRg = { r, S };
        const ks = Object.entries(r.kind_share).sort((a, b) => b[1] - a[1]);
        const RG = W.region[S] || {}, f0 = RG.first && RG.first[name], l0 = RG.last && RG.last[name];
        const d = !ONE(S) && f0 != null && l0 != null ? l0 - f0 : null;
        din.innerHTML = `<h2>${esc(r.region_name)}</h2>${LEGAL[r.region_name] ? `<div class="sk-note">법정동 ${LEGAL[r.region_name]} 일대 (행정동 ${esc(r.region_name)})</div>` : ''}<div class="sk-note">${r.sigungu || ''}${r.coastal_type ? ' · ' + r.coastal_type : ''} · <b style="color:${HEX[S]}">${S}</b></div>
          <div class="sk-rk2">${r.arrivals && r.arrivals.rank ? `<div class="sk-rk"><b>${r.arrivals.rank}<small>위</small></b><span>${S} 찾아간 차량(내비 도착) 순위 · 읍면동 ${r.arrivals.count}곳 중<br>${fmt(r.arrivals.total)}대 · 제주 전체의 ${r.arrivals.share_pct}%</span></div>` : ''}
            <div class="sk-rk sub">${r.search_rank ? `<b>${r.search_rank}<small>위</small></b><span>관심(검색) 순위 · 검색된 ${r.region_count}곳 중</span>` : `<span>검색 Top 30 관광지가 없어 관심(검색) 순위는 없어요</span>`}</div></div>
          <div class="sk-dk"><div><div class="sk-note">제주 전체 검색 중 비중</div><div class="v">${r.search_share_pct ?? '-'}<small>%</small></div><div class="sk-note">${PT}${d != null ? ` · ${FL(S)} ${f0}% → ${l0}% <b>${pp(d)}</b>` : ''}</div></div>
            <div><div class="sk-note">${S} 날씨 (${PT})</div><div class="v">${r.weather.avg_temp_c ?? '-'}<small>℃</small></div><div class="sk-note">월 강수량 ${r.weather.rain_mm ?? '-'}mm</div></div></div>
          <div><div class="tile-h"><h3>${esc(r.region_name)} 관광지 순위 — ${S}</h3></div>
            ${r.spots.length ? `<div class="sk-rh">검색 인기 · 검색 수 ${PT} 합계</div><table class="sk-t sk-rt"><thead><tr><th>동네 순위</th><th class="r">검색 수</th><th class="r">제주 전체</th></tr></thead><tbody>${r.spots.map(x => `<tr><td><i class="sk-no${x.rank_in_region === 1 ? ' on' : ''}">${x.rank_in_region}</i>${esc(x.name)}${kpill(x.kind)}</td><td class="r">${fmt(x.search)}</td><td class="r">${x.rank_all ? x.rank_all + '위' : '-'}</td></tr>`).join('')}</tbody></table>` : ''}
            ${(r.center_spots || []).length ? `<div class="sk-rh">내비로 많이 찾아가는 곳 · 동선 중심 관광지 Top 100 (${r.center_scope === 'period' ? `${S} 달엔 없어 ${PT} 모든 달` : `${PT} ${S} 달`} · 숙박·공항·항구 제외)</div><table class="sk-t sk-rt"><thead><tr><th>동네 순위</th><th class="r">평균 순위</th><th class="r">든 달</th></tr></thead><tbody>${r.center_spots.map((x, i) => `<tr><td><i class="sk-no${i === 0 ? ' on' : ''}">${i + 1}</i>${esc(x.name)}${x.kind ? `<small class="sk-kd">${esc(x.kind)}</small>` : ''}</td><td class="r">${x.avg_rank}위</td><td class="r">${x.months}/${x.of_months}</td></tr>`).join('')}</tbody></table>` : ''}
            ${!r.spots.length && !(r.center_spots || []).length ? `<div class="sk-rk none"><span>이 동네엔 순위를 매길 관광지 자료가 없어요 — 검색 인기 관광지 Top 30, 내비 동선 중심 관광지 Top 100 어디에도 든 곳이 없어요 (${PT}). 위의 찾아간 차량 순위와 아래 그래프로 보세요.</span></div>` : ''}</div>
          ${ks.length ? `<div><div class="tile-h"><h3>관광지 유형 비중</h3><small>이 지역 검색 수 기준</small></div>${ks.map(([k, v]) => `<div style="display:flex;gap:calc(8*var(--u));align-items:center;margin:calc(5*var(--u)) 0;font-size:calc(12*var(--u))"><span style="width:calc(84*var(--u))">${k}</span><div class="sk-bar"><i style="width:${v}%;background:${kc(k)}"></i></div><span style="width:calc(38*var(--u));text-align:right">${v.toFixed(0)}%</span></div>`).join('')}</div>` : ''}
          ${rgWx(r, S)}
          ${note('GET /api/season/region · 검색 수 기준이며 실제 방문객 수가 아님')}`;
      }, () => {
        if (openRg === name) din.innerHTML = `<h2>${esc(name)}</h2><div class="sk-note">${S}</div><div class="empty"><b>지역 자료를 불러오지 못함</b><code>backend 서버를 켜면 조회돼요 · /api/season/region</code></div>`;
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
      const boxes = [{ x0: 0, x1: MAPW, y0: 0, y1: 26 }, { x0: MAPW - 200, x1: MAPW, y0: MAPH - 34, y1: MAPH }];   // 범례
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
        const free = (a, b) => a > R0 && a < MAPW - R0 && b > 26 + R0 && b < MAPH - R0 && !hitP(a, b)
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
      const ld = sv.querySelector('.sk-ldr'); if (ld) ld.innerHTML = lines.join('');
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
      const rwx = e.target.closest('[data-skrwx]');
      if (rwx) { st.rwx = rwx.dataset.skrwx; if (lastRg && openRg) reopen(); return; }
      const spt = e.target.closest('[data-spot]');
      if (spt) { showSpot(spt.dataset.spot); return; }
      const rg = e.target.closest('[data-rg]'), mp = e.target.closest('[data-skmap]'), wk = e.target.closest('[data-skwk]');
      if (rg) showRegion(rg.dataset.rg);
      else if (e.target.closest('[data-skclose]') || (openRg && !e.target.closest('.sk-drawer') && e.target.closest('.panel'))) closeRg();
      else if (mp) { st.mapAll = mp.dataset.skmap === '1'; SK.redraw(); }
      else if (wk) { st.wkm = wk.dataset.skwk; SK.redraw(); }
      else if (e.target.closest('[data-skly]')) { const k = e.target.closest('[data-skly]').dataset.skly; LY[k] = !LY[k]; SK.redraw(); }
    });

    SK.page('where', {
      need,
      after: zoomApply,   // 다시 그린 뒤에도 확대 상태·이름표 유지
      foot: '출처: 제주관광빅데이터플랫폼 인기관광지 검색 순위(월별 연령대별 Top 30) · 한국관광 데이터랩 중심 관광지(내비게이션 동선) · BC카드 읍면동 매출 · 지도 = 관광지 실제 좌표 + 통계청 2013 시도 경계',
      page: (S, M) => {
        W = M.W; PT = ptxt(M); MM = M;
        const changed = curS !== S; curS = S;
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
