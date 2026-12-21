/* ─────────────────────────────────────────────────────────────
   어디 감나 (where.html) — 담당: 최글라라
   · 2026-12-17 최글라라: 홍미경 님 와이어프레임 톤(유리 패널·흰 글자·한 화면 고정)은 그대로 두고,
     내용을 최글라라 v3 기관용 '어디 가나'(dashboard/season/v3.html)의 구성·문장으로 바꿈.
     (12-17 밤) '보기' 탭 → 누게 오맨처럼 한 페이지 스크롤: 1줄 숫자 카드 4개, 2줄부터 한 줄에 칸 1~2개
       지도 + 검색 Top 5(순위 막대) → 순위 흐름(bump) → 관심 지역 변화(Q7) → 이 계절에만 뜨는 곳·유형(도넛)
       → 연령대별 Top 3 → 실제 입장객 → 날씨 × 유형(Q12) → 4계절 한눈에 → AI 인사이트 자리
     지도 핀·읍면 이름을 누르면 오른쪽에 지역 살펴보기(/api/season/region)가 열림
   · 2026-12-17 최글라라 (1차 회의 수정사항 반영):
     - 분석 기간 = 상단 기간 달력(홍미경 period.js, api.js 가 start·end 를 붙임). 비교는 '코로나 전' 대신 '기간 첫해 → 마지막 해'
       (where 의 span·rank_first·region.first/last, region-change compare=기간 처음)
     - 코로나 내용 축소: 추이 그래프의 2020~22 '코로나로 감소' 띠만 남김 · 목록은 Top 5 · 외지인·현지인 보기는 뺌
   · 데이터: 팀 백엔드 /api/season/*  (backend/app/routers/season_trend.py, 명세 docs/04_API_명세.md)
       /where · /region-change(Q7) · /weather-kind(Q12) · /region · /attractions
   · 인기관광지는 '검색 수' 기준 관심도이며 실제 방문객 수가 아님
   · 계산·차트·스타일은 season_kit.js (이 파일이 불러옴). 서버가 꺼지면 season_sd*.js 값으로 그림
   ───────────────────────────────────────────────────────────── */
(function () {
  const dir = document.currentScript.src.replace(/[^/]*$/, '');
  const files = ['jeju_coast.js', 'season_sd.js', 'season_sd3.js', 'season_kit.js'];
  (function next(i) {
    if (i === files.length) return start();
    const s = document.createElement('script');
    s.src = dir + files[i]; s.onload = s.onerror = () => next(i + 1);
    document.head.appendChild(s);
  })(0);

  function start() {
    const { SS, HEX, KC, UP, DOWN, fmt, pp, esc, st, Q, stack, dbars, mlines, svg, tx, H, so, auto, note, none, ptxt, hrank, rchip, donut, ring, bump, kp, cell } = SK;
    const sec = (id, title, q, cells) => cells;   // 섹션 = 한 줄 (제목은 칸마다)
    const N = 5;   // 회의: 항목이 많으면 Top 5
    const ages = ['20대', '30대', '40대', '50대', '60대이상'];
    const W12 = 1220, W7 = 690, W6 = 585, W5 = 480;   // 칸 너비 (기준 화면 · 12칸 중 7 / 6 / 5)
    const RANKC = ['#ffffff', '#ffd54f', '#a6e88f', '#8fd0ff', '#ffa07a'];   // 순위 흐름 선 색 (1~5위)
    const RC = S => ['/api/season/region-change', { season: S, limit: '5', compare: '기간 처음' }];
    const AT = (S, v) => ['/api/season/attractions', { season: S, visitor_type: v, limit: String(N) }];
    const need = S => [RC(S), ['/api/season/weather-kind', { weather: st.wkm }], AT(S, '전체'), AT(S, '외국인')];
    let W = null, PT = '', curS = '봄';
    const kc = k => KC[W.kinds.indexOf(k)] || 'rgba(255,255,255,.5)';
    const kpill = k => `<span class="sk-pill" style="border-color:${kc(k)};color:${kc(k)}">${k}</span>`;
    const ksh = (sy, s) => W.kind_share.find(x => x.sy === sy && x.season === s);
    // 기간 첫해 · 마지막 해 (그 계절 석 달이 다 있는 계절연도, API 의 span)
    const SPN = S => (W.span && W.span[S]) || [];
    const F = S => SPN(S)[0], L = S => SPN(S)[SPN(S).length - 1], ONE = S => SPN(S).length < 2;
    const FL = S => (ONE(S) ? `${L(S) || '-'}` : `${F(S)} → ${L(S)}`);
    const kindAvg = s => { const xs = W.kind_share.filter(x => x.season === s && SPN(s).includes(x.sy)); return Object.fromEntries(W.kinds.map(k => [k, xs.reduce((a, x) => a + x[k], 0) / (xs.length || 1)])); };
    const firstR = (S, n) => (W.rank_first && W.rank_first[S] || {})[n];   // 기간 첫해 순위
    const legendK = () => `<div class="sk-leg">${W.kinds.map(k => `<span><i style="background:${kc(k)}"></i>${k}</span>`).join('')}</div>`;
    const rgCell = (name, extra = '') => `<span data-rg="${esc(name)}" style="cursor:pointer;text-decoration:underline dotted rgba(255,255,255,.4)"${extra}>${esc(name)}</span>`;

    /* ── 제주 지도 (유리 톤: 반투명 땅 + 흰 해안선 · 실제 좌표) ── */
    const MAPW = 550, MAPH = 310;
    const PX = lo => 31 + (lo - 126.14) * 575.98, PY = la => 24 + (33.575 - la) * 688.2;   // v3 지도의 절반 크기
    function jejuMap(S) {
      const all = S === '전체', XY = W.spot_xy, col = all ? '#fff' : HEX[S];
      let pins = [];
      if (all) {
        W.top['봄'].slice(0, 3).forEach((x, i) => pins.push({ name: x.name, rg: x.region, kind: 'top', no: i + 1, c: '#fff', tip: `${x.name}\n계절과 상관없이 늘 상위권\n${x.region}` }));
        SS.forEach(s => W.lift[s].filter(x => !pins.some(p => p.name === x.name)).slice(0, 3).forEach(x => pins.push({ name: x.name, rg: x.region, kind: 'lift', c: HEX[s], season: s, tip: `${x.name} · ${s}에 뜨는 곳\n1년 평균 대비 ×${x.lift.toFixed(1)}\n${x.region} · ${x.kind}` })));
      } else {
        W.top[S].slice(0, N).forEach((x, i) => pins.push({ name: x.name, rg: x.region, kind: 'top', no: i + 1, c: col, tip: `${S} ${i + 1}위 · ${x.name}\n검색 ${fmt(x.n)}회 (${PT} 합계)\n${x.region} · ${x.kind}` }));
        W.lift[S].filter(x => !pins.some(p => p.name === x.name)).slice(0, 3).forEach(x => pins.push({ name: x.name, rg: x.region, kind: 'lift', c: col, season: S, tip: `${x.name} · ${S}에만 뜨는 곳\n1년 평균 대비 ×${x.lift.toFixed(1)}\n${x.region} · ${x.kind}` }));
      }
      pins = pins.filter(p => XY[p.name]).map(p => Object.assign({}, p, { x: PX(XY[p.name][1]), y: PY(XY[p.name][0]) }));
      // 이름표 자리: 핀·다른 이름표·범례와 겹치지 않는 곳을 차례로 찾음
      const boxes = pins.map(p => ({ x0: p.x - 6, x1: p.x + 6, y0: p.y - 16, y1: p.y + 1 }));
      boxes.push({ x0: MAPW - 150, x1: MAPW, y0: MAPH - 24, y1: MAPH });
      const hit = b => boxes.some(o => b.x0 < o.x1 && b.x1 > o.x0 && b.y0 < o.y1 && b.y1 > o.y0);
      pins.forEach(p => {
        const w = p.name.length * 10.4 + (p.kind === 'lift' && all ? 24 : 10), h = 15;
        const tries = [[8, -15], [-8 - w, -15], [-w / 2, -33], [-w / 2, 4], [8, -2], [-8 - w, -2], [8, -28], [-8 - w, -28], [-w / 2, -48], [-w / 2, 18]];
        let pick = null;
        for (const [dx, dy] of tries) { const b = { x0: p.x + dx, x1: p.x + dx + w, y0: p.y + dy, y1: p.y + dy + h }; if (b.x0 > 2 && b.x1 < MAPW - 2 && b.y0 > 2 && b.y1 < MAPH - 2 && !hit(b)) { pick = b; break; } }
        if (!pick) pick = { x0: p.x + 8, x1: p.x + 8 + w, y0: p.y - 15, y1: p.y };
        boxes.push(pick); p.lb = pick;
      });
      const smooth = ring => {
        let q = ring.map(([la, lo]) => [PX(lo), PY(la)]);
        if (q.length > 2 && Math.hypot(q[0][0] - q[q.length - 1][0], q[0][1] - q[q.length - 1][1]) < 0.3) q = q.slice(0, -1);
        const n = q.length, P = i => q[(i + n) % n]; let d = `M${P(0)[0].toFixed(1)},${P(0)[1].toFixed(1)}`;
        for (let i = 0; i < n; i++) { const p0 = P(i - 1), p1 = P(i), p2 = P(i + 1), p3 = P(i + 2);
          d += `C${(p1[0] + (p2[0] - p0[0]) / 6).toFixed(1)},${(p1[1] + (p2[1] - p0[1]) / 6).toFixed(1)} ${(p2[0] - (p3[0] - p1[0]) / 6).toFixed(1)},${(p2[1] - (p3[1] - p1[1]) / 6).toFixed(1)} ${p2[0].toFixed(1)},${p2[1].toFixed(1)}`; }
        return d + 'Z';
      };
      let g = '';
      // 섬: 누게 오맨 지도와 같은 3D 유리 모양(island3d.js), 없으면 예전 평면 모양
      const JI = window.JejuIsland;
      if (W.coast) g += JI ? JI.svg(smooth(W.coast)) : `<path d="${smooth(W.coast)}" fill="rgba(255,255,255,.13)" stroke="#fff" stroke-width="1.4" stroke-linejoin="round"/>`;
      else g += tx(MAPW / 2, 16, '해안선 파일(jeju_coast.js)을 불러오지 못해 섬 윤곽 없이 표시해요', 'middle', 'fill:rgba(255,255,255,.75);font-size:10px');
      (W.islets || []).forEach(r => { g += JI ? JI.svg(smooth(r), { depth: 4, stroke: 1 }) : `<path d="${smooth(r)}" fill="rgba(255,255,255,.13)" stroke="#fff" stroke-width="1"/>`; });
      [[126.272, 33.170, 4.5, 4.5, '가파도'], [126.267, 33.118, 3, 4, '마라도']].forEach(([lo, la, rx, ry, n]) => { g += `<ellipse cx="${PX(lo)}" cy="${PY(la)}" rx="${rx}" ry="${ry}" fill="rgba(255,255,255,.13)" stroke="#fff" stroke-width="1"/>` + tx(PX(lo) + rx + 3, PY(la) + 3, n, 'start', 'font-size:9px'); });
      const hx = PX(126.5331), hy = PY(33.3617);
      g += `<ellipse cx="${hx}" cy="${hy}" rx="34" ry="16" fill="none" stroke="rgba(255,255,255,.55)" stroke-dasharray="3 3"/>` + tx(hx, hy + 4, '한라산', 'middle', 'fill:rgba(255,255,255,.85);font-size:10px');
      const towns = Object.assign({}, W.towns); delete towns['우도면'];
      Object.entries(towns).forEach(([n, [la, lo]]) => { g += `<text data-rg="${n}" x="${PX(lo)}" y="${PY(la)}" text-anchor="middle" style="fill:rgba(255,255,255,.8);font-size:10px;font-weight:600;cursor:pointer;paint-order:stroke;stroke:rgba(10,24,36,.35);stroke-width:2px">${n}</text>`; });
      g += tx(PX(126.975), PY(33.505), '우도', 'middle', 'font-size:9px');
      pins.forEach(p => {
        const b = p.lb, lift = p.kind === 'lift';
        g += `<g data-tip="${esc(p.tip + '\n누르면 ' + p.rg + ' 지역 정보')}" data-rg="${esc(p.rg)}" style="cursor:pointer">
          <rect x="${b.x0}" y="${b.y0}" width="${b.x1 - b.x0}" height="${b.y1 - b.y0}" rx="7.5" fill="rgba(255,255,255,.9)" stroke="${lift ? p.c : 'none'}" stroke-width="1.4"/>
          ${lift && all ? `<rect x="${b.x0 + 3}" y="${b.y0 + 2.5}" width="18" height="10" rx="5" fill="${p.c}"/><text x="${b.x0 + 12}" y="${b.y0 + 10.5}" text-anchor="middle" style="fill:#0a2233;font-size:7.5px;font-weight:700">${p.season}</text>` : ''}
          <text x="${lift && all ? b.x0 + 24 : b.x0 + 5}" y="${b.y0 + 11}" style="fill:#0a2233;font-size:10px;font-weight:700">${p.name}</text>
          <circle cx="${p.x}" cy="${p.y - 7}" r="6.5" fill="${lift ? 'rgba(10,34,51,.75)' : p.c}" stroke="${lift ? p.c : 'rgba(10,34,51,.6)'}" stroke-width="1.4"/>
          <text x="${p.x}" y="${p.y - 4}" text-anchor="middle" style="fill:${lift ? p.c : '#0a2233'};font-size:${lift ? 8.5 : 8}px;font-weight:800">${lift ? '★' : p.no}</text></g>`;
      });
      g += `<g transform="translate(${MAPW - 148} ${MAPH - 20})"><circle cx="7" cy="7" r="5.5" fill="${col}"/>${tx(16, 10.5, all ? '늘 인기' : '검색 순위', 'start', 'fill:#fff;font-size:9.5px')}
        <circle cx="67" cy="7" r="5.5" fill="rgba(10,34,51,.75)" stroke="${col}" stroke-width="1.3"/>${tx(67, 10, '★', 'middle', `fill:${col};font-size:7.5px`)}${tx(76, 10.5, '이 계절에 뜨는 곳', 'start', 'fill:#fff;font-size:9.5px')}</g>`;
      return svg(MAPW, MAPH, g);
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
    // 계절연도별 입장객 막대 (기간 안 = 계절 색, 코로나 = 흐린 흰색 + '코로나로 감소')
    function ybars(rows, S, span, { w, h }) {
      const pad = { l: 6, r: 6, t: 18, b: 16 }, iw = w - pad.l - pad.r, ih = h - pad.t - pad.b;
      const mx = Math.max(...rows.map(r => r.visitors)) || 1, bw = iw / rows.length, cv = rows.map((r, i) => r.is_covid ? i : -1).filter(i => i >= 0);
      let g = '';
      if (cv.length) g += `<rect x="${pad.l + cv[0] * bw}" y="${pad.t - 12}" width="${bw * cv.length}" height="${ih + 12}" fill="rgba(255,255,255,.08)"/>` + tx(pad.l + (cv[0] + cv.length / 2) * bw, pad.t - 3, '코로나로 감소', 'middle', 'font-size:9.5px');
      rows.forEach((r, i) => {
        const bh = ih * r.visitors / mx, x = pad.l + i * bw, y = pad.t + ih - bh, inP = span && r.season_year >= span[0] && r.season_year <= span[1];
        const c = inP ? HEX[S] : r.is_covid ? 'rgba(255,255,255,.3)' : 'rgba(255,255,255,.7)';
        g += `<rect x="${x + bw * 0.18}" y="${y}" width="${bw * 0.64}" height="${bh}" rx="3" fill="${c}" opacity="${r.months < 3 ? 0.4 : 1}" data-tip="${esc(`${r.season_year} ${S}${r.is_covid ? ' · 코로나로 감소' : ''}${r.months < 3 ? ` (${r.months}개월만)` : ''}\n입장객 ${fmt(r.visitors)}명\n보고한 관광지 ${r.n_places}곳`)}"/>`;
        g += tx(x + bw / 2, h - 3, String(r.season_year).slice(2), 'middle', 'font-size:10px');
        if (!r.is_covid || bh > 14) g += tx(x + bw / 2, y - 3, Math.round(r.visitors / 10000), 'middle', 'font-size:9.5px;fill:#fff');
      });
      return svg(w, h, g);
    }

    /* ── 한 페이지 (스크롤) ── */
    function page(S, M) {
      const { hist, hy, yrs, moved, newIn } = seasonInfo(S), t1 = W.top[S][0], hot = W.lift[S][0];
      const rc = Q(...RC(S)), ri = rc && rc.rising[0], fa = rc && rc.falling[0];
      const kpis = [
        kp('pin', `${S} 검색 1위 관광지`, `<span style="font-size:.78em">${esc(t1.name)}</span>`, `${t1.kind} · ${t1.region}${ONE(S) ? '' : ` · ${F(S)} ${firstR(S, t1.name) ? firstR(S, t1.name) + '위' : '순위 밖'}`}`),
        kp('up', '관심이 가장 늘어난 지역', ri ? ri.region_name : '--', ri ? `${pp(ri.change_pp)} · ${FL(S)} 검색 비중 ${ri.base_share_pct}% → ${ri.share_pct}%` : '비교할 변화 없음', 'up'),
        kp('chart', '관심이 가장 줄어든 지역', fa ? fa.region_name : '--', fa ? `${pp(fa.change_pp)} · ${fa.base_share_pct}% → ${fa.share_pct}%` : '비교할 변화 없음', 'down'),
        kp('leaf', `${S}에만 뜨는 곳`, `<span style="font-size:${hot.name.length > 9 ? '.6em' : '.78em'}">${esc(hot.name)}</span>`, `1년 평균보다 ×${hot.lift.toFixed(1)} 많이 찾음 · ${hot.kind} · ${hot.region}`)
      ];
      const rows = [];
      // 01 지도 + Top 5
      const top5 = W.top[S].slice(0, N).map((x, i) => ({ name: x.name, sub: `${x.region} · ${x.kind}`, v: x.n, vlab: `${(x.n / 10000).toFixed(1)}만`, c: HEX[S], rg: x.region,
        chip: ONE(S) ? null : rchip(i + 1, firstR(S, x.name) && firstR(S, x.name) <= 30 ? firstR(S, x.name) : null), tip: `${S} ${i + 1}위 · ${x.name}\n검색 ${fmt(x.n)}회 (${PT})${ONE(S) ? '' : `\n${F(S)} 순위 ${firstR(S, x.name) || '30위 밖'}`}\n누르면 ${x.region} 지역 정보` }));
      rows.push(sec('map', `${S}에 어디를 찾나`, `${S} 검색이 많은 관광지와 그 계절에만 뜨는 곳 (핀·이름을 누르면 지역 정보)`, [
        cell(7, H(st.mapAll ? '계절 따라 제주 한 바퀴' : `${S} 검색 지도`, `<span class="sk-chips"><button type="button" data-skmap="0" class="${st.mapAll ? '' : 'on'}">${S}</button><button type="button" data-skmap="1" class="${st.mapAll ? 'on' : ''}">4계절</button></span>`,
          `${st.mapAll ? '● 늘 인기인 곳 Top 3 · ★ 계절마다 뜨는 곳' : `● ${S} 검색 Top ${N} · ★ ${S}에만 뜨는 곳`} · ${PT}`) + jejuMap(st.mapAll ? '전체' : S)),
        cell(5, H(`${S} 검색 Top ${N}`, ONE(S) ? '' : `칩 = ${F(S)} 대비 순위 변화`, `${PT} 검색 수 합계 · 실제 방문객 수가 아님`) + hrank(top5, { w: W5, rowH: 46, nameW: 150, c: HEX[S] })
          + so(ONE(S) ? '기간이 1년이라 순위 변화는 비교하지 않아요 (기간 달력에서 2년 이상 고르면 비교)' : newIn.length ? `기간 첫해엔 Top ${N} 밖이던 <b>${newIn.map(x => esc(x.name)).join(' · ')}</b>이(가) 올라왔어요 → ${S} 홍보 소재 · 안내 지도에 추가 검토` : `${S} Top ${N}가 기간 첫해(${F(S)})와 같아요 → 기존 대표 관광지 중심 홍보 유지`), 'box')
      ]));
      // 02 순위 흐름
      if (hy.length > 1) {
        const rnk = W.top[S].slice(0, N).map((x, i) => ({ name: x.name, c: RANKC[i], ranks: Object.fromEntries(hy.map(y => [y, (hist[x.name] || {})[y]])) }));
        rows.push(sec('rank', `${S} Top ${N}의 순위 흐름`, '지금의 인기 관광지는 해마다 몇 위였나?', [
          cell(7, H(`${S} Top ${N}는 해마다 몇 위였나?`, '숫자 = 그해 순위 · 아래 빈 원 = 12위 밖', `${PT} · 선을 따라가면 한 관광지의 순위 변화`) + bump(rnk, hy, { w: W7, h: 300, cap: 12 })),
          cell(5, H('순위 변화 요약', `${hy[0]} → ${hy[hy.length - 1]}`) + `<div class="sk-stats">${stat('새로 Top 5 진입', newIn.length, '곳')}${stat('가장 크게 변한 유형', moved.d == null ? '-' : esc(moved.k), moved.d == null ? '' : pp(moved.d))}</div>`
            + so(newIn.length ? `새로 올라온 곳: <b>${newIn.map(x => esc(x.name)).join(', ')}</b>` : `Top ${N}는 기간 내내 큰 변화 없이 상위권`, `${hy[0]} → ${hy[hy.length - 1]} 1위 <b>${esc(t1.name)}</b>${(hist[t1.name] || {})[hy[0]] ? ` (${hy[0]} ${(hist[t1.name] || {})[hy[0]]}위)` : ''}`) + note('2020~22는 코로나로 검색 자체가 줄어든 해라 순위만 봅니다'), 'box')
        ]));
      }
      // 03 지역 변화 (Q7)
      if (rc) {
        const it = [...rc.rising.slice(0, N), ...rc.falling.slice(0, N).reverse()].map(x => ({ label: x.region_name, v: x.change_pp, tip: `${x.region_name} · ${S}\n첫해 ${x.base_share_pct}% → 마지막 해 ${x.share_pct}%` }));
        const t = rc.top3_share_pct;
        rows.push(sec('region', '관심이 늘어난 · 줄어든 지역', `${S} 관광지 검색을 읍면동으로 모으면, 어느 지역 관심이 커졌나? (기관 질문 Q7)`, [
          cell(7, H(`어느 지역 관심이 늘었나? (Q7 · ${FL(S)})`, '%p · 이름을 누르면 지역 정보') + (it.length ? dbars(it, { w: W7, h: Math.max(140, it.length * 30) }) : note('기간이 1년이라 비교할 변화가 없어요'))),
          cell(5, H('상위 3개 지역 쏠림', '제주 전체 검색 중 상위 3개 읍면동 몫') + `<div class="sk-rings">${ring(t.base, { size: 104, c: 'rgba(255,255,255,.7)', label: t.base + '%', sub: ONE(S) ? '' : String(F(S)) })}<span class="ar">→</span>${ring(t.recent, { size: 104, c: HEX[S], label: t.recent + '%', sub: String(L(S) || '') })}</div>`
            + so(fa ? `관심이 줄어든 <b>${fa.region_name}</b>(${pp(fa.change_pp)})은 새 관광 소재·재방문 홍보 검토` : '줄어든 지역 없음', ri ? `늘어난 <b>${ri.region_name}</b>(${pp(ri.change_pp)})은 교통·주차 등 수용 여건 점검` : '늘어난 지역 없음', `상위 3개 지역 몫이 ${t.recent < t.base ? '줄어 관심이 조금 <b>분산</b>됐어요' : t.recent > t.base ? '커져 <b>더 쏠렸어요</b>' : '같아요'}`), 'box')
        ]));
      }
      // 04 이 계절에만 뜨는 곳 · 유형
      const ka = kindAvg(S);
      rows.push(sec('kind', `${S}에만 뜨는 곳 · 관광지 유형`, `1년 평균보다 ${S}에 유독 많이 찾는 곳과, 어떤 유형을 찾나?`, [
        cell(6, H(`★ ${S}에만 뜨는 곳`, '× = 1년 평균 대비 검색 비중', `${S} 검색 비중 ÷ 1년 평균 · 클수록 ${S}에 유독 많이 찾음`) + hrank(W.lift[S].slice(0, N).map(x => ({ name: x.name, sub: `${x.region} · ${x.kind}`, v: x.lift, vlab: `×${x.lift.toFixed(1)}`, c: kc(x.kind), rg: x.region, tip: `${x.name}\n${S} 검색 비중이 1년 평균의 ${x.lift.toFixed(1)}배` })), { w: W6, rowH: 46, nameW: 220, chipW: 0 })),
        cell(6, H(`${S}에 어떤 유형을 찾나?`, `${PT} 평균`) + donut(W.kinds.map(k => ({ k, v: ka[k] || 0, c: kc(k) })), { w: W6, h: 220, center: [`${(Math.max(...W.kinds.map(k => ka[k] || 0))).toFixed(0)}%`, W.kinds.slice().sort((a, b) => (ka[b] || 0) - (ka[a] || 0))[0]] }) + note(moved.d == null ? '기간이 1년이라 유형 변화는 비교하지 않아요' : `가장 크게 변한 유형: <b>${moved.k}</b> ${pp(moved.d)} (${FL(S)})`))
      ]));
      // 05 연령대별
      rows.push(sec('age', '연령대별 Top 3', `${S}에 연령대마다 가장 많이 찾는 곳은?`, [cell(12,
        H(`연령대마다 어디를 찾나? — ${S}`, `${PT} 검색 수 기준`) + `<div class="sk-ages">${ages.map(a => `<div class="sk-age"><h4>${a}</h4><ol>${(W.by_age[S][a] || []).map((n, i) => `<li><i>${i + 1}</i>${esc(n)}</li>`).join('')}</ol></div>`).join('')}</div>`
        + note(`${PT} 검색 수 기준 · 20대는 ${esc((W.by_age[S]['20대'] || [])[0] || '-')}, 60대 이상은 ${esc((W.by_age[S]['60대이상'] || [])[0] || '-')}을(를) 가장 많이 찾음 → 연령별 홍보 채널·코스를 나눠 볼 만해요`))]));
      // 06 실제 입장객
      const a = Q(...AT(S, '전체')), f = Q(...AT(S, '외국인')), A = a && a.seasons[S], Fo = f && f.seasons[S];
      if (A && A.span) {
        const sp2 = A.span, one = sp2[0] === sp2[1], SP = one ? `${sp2[0]}` : `${sp2[0]} → ${sp2[1]}`, tp = A.top[0];
        const chg = [...A.rising.slice(0, 3), ...A.falling.slice(0, 3).filter(x => x.change_pct < 0).reverse()].map(x => ({ label: x.name.length > 7 ? x.name.slice(0, 7) + '…' : x.name, v: x.change_pct, tip: `${x.name}\n${man(x.first)} → ${man(x.last)} (${sgp(x.change_pct)})` }));
        rows.push(sec('visit', '실제 입장객 (유료관광지)', '검색 말고 실제로 들어간 사람은 어디가 많고, 늘었나?', [
          cell(5, H(`${S} 입장객 Top ${N}`, `${PT} · 그 계절 평균`) + hrank(A.top.map(r => ({ name: r.name, v: r.visitors, vlab: man(r.visitors), c: HEX[S], tip: `${r.name}\n${S} 평균 입장객 ${fmt(r.visitors)}명` })), { w: W5, rowH: 38, nameW: 150, chipW: 0 })
            + (Fo && Fo.top.length ? note(`외국인 Top 3: ${Fo.top.slice(0, 3).map((r, i) => `${i + 1}. ${esc(r.name)} ${man(r.visitors)}`).join(' · ')}`) : '')),
          cell(7, H(`${S} 입장객 추이`, '만 명 · 계절 색 = 분석 기간', '계절연도별 합계 · 보고한 관광지 수가 해마다 달라 흐름만 참고') + ybars(A.yearly, S, sp2, { w: W7, h: 200 })
            + `<div class="sk-stats">${stat(`전체 ${SP}`, one ? '-' : sgp(A.total_change_pct))}${stat(`외국인 ${SP}`, one || !Fo ? '-' : sgp(Fo.total_change_pct))}</div>`)
        ]));
        // 4칸을 한 줄에 넣어 칸이 겹치던 문제 → 두 줄로 나눔 (2026-12-17)
        rows.push(sec('visit2', '입장객 변화', '', [
          cell(7, H(`입장객이 늘어난 · 줄어든 곳 (${SP})`, '%', '기간 첫해 계절 입장객 3천 명 이상 · 두 해 모두 있는 곳') + (one || !chg.length ? note('기간이 1년이라 비교하지 않아요') : dbars(chg.map(x => Object.assign(x, { label: x.label })), { w: W7, h: chg.length * 26 + 10 }).replace(/%p</g, '%<'))),
          cell(5, so(`${S} 실제 입장객 1위 <b>${esc(tp.name)}</b> (계절 평균 ${man(tp.visitors)}) — 검색 1위 ${esc(t1.name)}와 ${W.top[S].slice(0, N).some(x => x.name === tp.name) ? '겹쳐요' : '달라요 → 검색 관심과 실제 방문을 함께 봐야 해요'}`,
            one ? '기간을 2년 이상 고르면 늘어난·줄어든 곳을 비교해요' : `${SP} 입장객 <b>${sgp(A.total_change_pct)}</b>${Fo && Fo.total_change_pct != null ? ` (외국인 ${sgp(Fo.total_change_pct)})` : ''}`) + note(a.note), 'box')
        ]));
      } else {
        rows.push(sec('visit', '실제 입장객 (유료관광지)', '검색 말고 실제로 들어간 사람은 어디가 많고, 늘었나?', [cell(12, none('유료관광지 입장객 (한국관광 데이터랩)'))]));
      }
      // 07 날씨 × 유형 (Q12)
      const k = Q('/api/season/weather-kind', { weather: st.wkm });
      if (k) {
        const MMk = { avg_temp_c: '기온', rain_mm: '강수량', max_gust_ms: '순간풍속' };
        const xl = k.months.map((m, i) => [`${m}월`, `${k.monthly_weather[i]}${k.unit}`]);
        const real = x => x.r_dev != null && Math.abs(x.r_dev) >= 0.2 && (x.r_dev > 0) === (x.per_step_pp > 0) && Math.abs(x.per_step_pp) > 0.5;
        const pos = k.kinds.filter(x => real(x) && x.per_step_pp > 0).map(x => x.kind), neg = k.kinds.filter(x => real(x) && x.per_step_pp < 0).map(x => x.kind);
        rows.push(sec('q12', '날씨 × 관광지 유형', '날씨에 따라 찾는 관광지 유형이 바뀌나? (기관 질문 Q12 · 4계절 공통)', [
          cell(7, H('날씨에 따라 찾는 유형이 바뀌나? (Q12)', `<span class="sk-chips">${Object.entries(MMk).map(([v, n]) => `<button type="button" data-skwk="${v}" class="${v === st.wkm ? 'on' : ''}">${n}</button>`).join('')}</span>`, `제주 관측소 4곳 평균 · 코로나 제외 ${k.n_months}개월의 1~12월 평균`)
            + mlines(k.kinds.map(x => ({ key: x.kind, c: kc(x.kind), vals: x.monthly_share_pct })), xl, { w: W7, h: 260 })),
          cell(5, H(`${k.label} ${k.step}${k.unit} 오를 때 검색 비중`, '%p · 계절 효과 뺀 뒤') + dbars(k.kinds.map(x => ({ label: x.kind, v: x.per_step_pp, tip: `${k.label} ${k.step}${k.unit} 오를 때 ${x.kind} ${x.per_step_pp}%p\n계절 효과 뺀 r ${x.r_dev ?? '-'}` })).sort((a, b) => b.v - a.v), { w: W5, h: k.kinds.length * 30 + 10 })
            + so(pos.length || neg.length ? `계절 효과를 빼도 ${[pos.length && `${k.label}이 높을수록 <b>${pos.join('·')}</b>`, neg.length && `낮을수록 <b>${neg.join('·')}</b>`].filter(Boolean).join(', ')} 검색 비중이 커요 → 예보에 맞춰 홍보 소재·추천 코스 변경` : `계절 효과를 빼면 ${k.label}과 뚜렷하게 같이 움직이는 유형이 없어요`), 'box')
        ]));
      }
      // 08 4계절 한눈에
      const avg = Object.fromEntries(SS.map(s => [s, kindAvg(s)]));
      const peak = W.kinds.slice(0, 5).map(kk => ({ k: kk, s: SS.slice().sort((a, b) => avg[b][kk] - avg[a][kk])[0] }));
      rows.push(sec('all', '4계절 한눈에', '계절마다 찾는 곳과 유형은 어떻게 다른가?', [
        cell(6, H('계절별 관광지 유형 비중', `${PT} 평균`) + legendK() + stack(SS.map(s => ({ label: s, v: avg[s] })), W.kinds, KC, { w: W6, h: 150, tipOf: (c, kk, v) => `${c.label} · ${kk}\n${v.toFixed(1)}%` })
          + note(`유형별로 가장 강한 계절: ${peak.map(x => `${x.k} → <b>${x.s}</b>`).join(' · ')}`)),
        cell(6, H('계절별 Top 3 · ★ 그 계절에만 뜨는 곳', '') + `<div class="sk-cols">${SS.map(s => `<div><h4 style="color:${HEX[s]}">${s}</h4><div class="sk-age"><ol>${W.top[s].slice(0, 3).map((x, i) => `<li><i>${i + 1}</i>${esc(x.name)}</li>`).join('')}<li><i style="border-color:${HEX[s]};color:${HEX[s]}">★</i>${esc(W.lift[s][0].name)}</li></ol></div></div>`).join('')}</div>`, 'box')
      ]));
      rows.push(sec('ai', 'AI 인사이트', '숫자로 만든 자동 요약 (AI 해설은 팀 토큰 규칙을 정한 뒤 연결)', [cell(12, auto(`어디 가나 — ${S}`, [
        `${S} 검색 1~3위: ${W.top[S].slice(0, 3).map(x => esc(x.name)).join(', ')}`,
        `${S}에만 뜨는 곳: ${W.lift[S].slice(0, 3).map(x => `${esc(x.name)}(×${x.lift.toFixed(1)})`).join(', ')}`,
        ri ? `관심이 가장 늘어난 지역 ${ri.region_name}(${pp(ri.change_pp)}), 줄어든 지역 ${fa ? fa.region_name + '(' + pp(fa.change_pp) + ')' : '-'}` : '지역 변화 비교 없음']))]));
      return { kpis, rows, meta: '아래로 스크롤하면 자세한 분석 · 검색 수 = 관심도 (실제 방문객 아님)' };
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
      .sk-drawer h2{margin:0;font-size:calc(22*var(--u));font-weight:600}
      .sk-drawer .sk-x{position:absolute;top:calc(10*var(--u));right:calc(14*var(--u));border:0;background:none;color:#fff;font-size:calc(22*var(--u));cursor:pointer}
      .sk-din{display:flex;flex-direction:column;gap:calc(10*var(--u))}
      .sk-dk{display:grid;grid-template-columns:1fr 1fr;gap:calc(10*var(--u))}
      .sk-dk>div{border-top:1px solid rgba(255,255,255,.25);padding-top:calc(6*var(--u))}
      .sk-dk .v{font-size:calc(26*var(--u));font-weight:500}
      .sk-bar{height:calc(8*var(--u));border-radius:calc(4*var(--u));background:rgba(255,255,255,.14);flex:1;overflow:hidden}
      .sk-bar i{display:block;height:100%}
      @media (max-width:860px){.sk-drawer{position:fixed;left:calc(12*var(--u));right:calc(12*var(--u));top:auto;bottom:calc(90*var(--u));width:auto;max-height:70vh}}`;
    document.head.appendChild(dcss);
    let openRg = null;
    const closeRg = () => { drawer.classList.remove('open'); openRg = null; document.querySelectorAll('.sk-rgon').forEach(x => x.classList.remove('sk-rgon')); };
    document.addEventListener('keydown', e => { if (e.key === 'Escape' && openRg) closeRg(); });   // Esc 로 닫기
    const din = drawer.querySelector('.sk-din');
    function showRegion(name) {
      openRg = name; drawer.classList.add('open');
      const S = curS;
      din.innerHTML = `<h2>${esc(name)}</h2><div class="sk-note">${S} · 불러오는 중…</div>`;
      JejuAPI.get('/api/season/region', { region_name: name, season: S }).then(r => {
        if (openRg !== name || curS !== S) return;
        const ks = Object.entries(r.kind_share).sort((a, b) => b[1] - a[1]);
        const RG = W.region[S] || {}, f0 = RG.first && RG.first[name], l0 = RG.last && RG.last[name];
        const d = !ONE(S) && f0 != null && l0 != null ? l0 - f0 : null;
        din.innerHTML = `<h2>${esc(r.region_name)}</h2><div class="sk-note">${r.sigungu || ''}${r.coastal_type ? ' · ' + r.coastal_type : ''} · <b style="color:${HEX[S]}">${S}</b></div>
          <div class="sk-dk"><div><div class="sk-note">제주 전체 검색 중 비중</div><div class="v">${r.search_share_pct ?? '-'}<small>%</small></div><div class="sk-note">${PT}${d != null ? ` · ${FL(S)} ${f0}% → ${l0}% <b>${pp(d)}</b>` : ''}</div></div>
            <div><div class="sk-note">${S} 날씨 (${PT})</div><div class="v">${r.weather.avg_temp_c ?? '-'}<small>℃</small></div><div class="sk-note">월 강수량 ${r.weather.rain_mm ?? '-'}mm</div></div></div>
          <div><div class="tile-h"><h3>${S} 인기 관광지</h3><small>검색 수 · ${PT} 합계</small></div>
            ${r.spots.length ? `<table class="sk-t">${r.spots.map(x => `<tr><td>${x.rank_in_region}. ${esc(x.name)}${kpill(x.kind)}</td><td class="r">${fmt(x.search)}</td></tr>`).join('')}</table>` : note('인기관광지 Top 30에 든 곳이 없어요.')}</div>
          ${ks.length ? `<div><div class="tile-h"><h3>관광지 유형 비중</h3><small>이 지역 검색 수 기준</small></div>${ks.map(([k, v]) => `<div style="display:flex;gap:calc(8*var(--u));align-items:center;margin:calc(5*var(--u)) 0;font-size:calc(12*var(--u))"><span style="width:calc(84*var(--u))">${k}</span><div class="sk-bar"><i style="width:${v}%;background:${kc(k)}"></i></div><span style="width:calc(38*var(--u));text-align:right">${v.toFixed(0)}%</span></div>`).join('')}</div>` : ''}
          ${note('GET /api/season/region · 검색 수 기준이며 실제 방문객 수가 아님')}`;
      }, () => {
        if (openRg === name) din.innerHTML = `<h2>${esc(name)}</h2><div class="sk-note">${S}</div><div class="empty"><b>지역 자료를 불러오지 못함</b><code>backend 서버를 켜면 조회돼요 · /api/season/region</code></div>`;
      });
    }
    document.addEventListener('click', e => {
      const rg = e.target.closest('[data-rg]'), mp = e.target.closest('[data-skmap]'), wk = e.target.closest('[data-skwk]');
      if (rg) showRegion(rg.dataset.rg);
      else if (e.target.closest('[data-skclose]') || (openRg && !e.target.closest('.sk-drawer') && e.target.closest('.panel'))) closeRg();
      else if (mp) { st.mapAll = mp.dataset.skmap === '1'; SK.redraw(); }
      else if (wk) { st.wkm = wk.dataset.skwk; SK.redraw(); }
    });

    SK.page('where', {
      need,
      foot: '출처: 제주관광빅데이터플랫폼 인기관광지 검색 순위(월별 연령대별 Top 30) · 한국관광 데이터랩 유료관광지 입장객 · 지도 = 관광지 실제 좌표 + 통계청 2013 시도 경계',
      page: (S, M) => {
        W = M.W; PT = ptxt(M); MM = M;
        const changed = curS !== S; curS = S;
        if (changed && openRg) setTimeout(() => showRegion(openRg), 0);   // 계절을 바꾸면 열린 지역도 다시 조회
        return page(S, M);
      }
    });
  }
})();
