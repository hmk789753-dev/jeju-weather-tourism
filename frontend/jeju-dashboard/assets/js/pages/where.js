/* ─────────────────────────────────────────────────────────────
   어디 감나 (where.html) — 담당: 최글라라
   · 2026-12-17 최글라라: 홍미경 님 와이어프레임 톤(유리 패널·흰 글자·한 화면 고정)은 그대로 두고,
     내용을 최글라라 v3 기관용 '어디 가나'(dashboard/season/v3.html)의 구성·문장으로 바꿈.
     v3 칸이 많아서 패널 안에 '보기' 탭 5개로 나눔 (오른쪽 위 버튼, 이름·폭 고정)
       지도            검색 Top 10 지도(★ = 이 계절에만 뜨는 곳, 4계절 전환) · Top 10 표 + 그래서(Q9·Q7)
       지역 변화       Q7 관심이 늘어난·줄어든 지역 · Top 10 순위 변화표
       특화·연령       이 계절에만 뜨는 곳 · 연령대별 Top 3 · 관광지 유형 비중 추이 + 자동 요약
       4계절 비교      계절별 Top 5 · 계절 특화 · 유형 비중 · Q7(전체)
       날씨 × 유형     Q12 날씨에 따라 찾는 관광지 유형이 바뀌나
       입장객          유료관광지 실제 입장객 (한국관광 데이터랩, 2018~, /api/season/attractions)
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
  const files = ['season_sd.js', 'season_sd3.js', 'season_kit.js'];
  (function next(i) {
    if (i === files.length) return start();
    const s = document.createElement('script');
    s.src = dir + files[i]; s.onload = s.onerror = () => next(i + 1);
    document.head.appendChild(s);
  })(0);

  function start() {
    const { SS, HEX, KC, fmt, pp, esc, st, Q, stack, dbars, mlines, svg, tx, H, T, K, so, auto, note, none, rail, ptxt } = SK;
    const N = 5;   // 회의: 항목이 많으면 Top 5
    const ages = ['20대', '30대', '40대', '50대', '60대이상'];

    const RC = S => ['/api/season/region-change', { season: S, limit: '5', compare: '기간 처음' }];
    const AT = (S, v) => ['/api/season/attractions', { season: S, visitor_type: v, limit: String(N) }];
    const need = S => [RC(S), RC('전체'), ['/api/season/weather-kind', { weather: st.wkm }], AT(S, '전체'), AT(S, '외국인')];
    const views = () => [['map', '지도', 's'], ['change', '지역 변화', 's'], ['kind', '특화·연령', 's'], ['all', '4계절 비교', 'all'], ['q12', '날씨 × 유형', 'all'], ['visit', '입장객', 's']];   // 이름 고정 → 탭 폭·위치가 안 바뀜
    const opts = v => ({ meta: v === 'all' || v === 'q12' ? '4계절 비교 (검색 수 기준)' : v === 'visit' ? '실제 입장객 · 한국관광 데이터랩' : '위 계절 버튼으로 계절 변경 · 읍면 이름을 누르면 지역 정보' });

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
      if (W.coast) g += `<path d="${smooth(W.coast)}" fill="rgba(255,255,255,.13)" stroke="#fff" stroke-width="1.4" stroke-linejoin="round"/>`;
      else g += tx(MAPW / 2, 16, '해안선 모양 파일(season_sd.js · 로컬 전용)이 없어 섬 윤곽 없이 표시해요', 'middle', 'fill:rgba(255,255,255,.75);font-size:10px');
      (W.islets || []).forEach(r => { g += `<path d="${smooth(r)}" fill="rgba(255,255,255,.13)" stroke="#fff" stroke-width="1"/>`; });
      [[126.272, 33.170, 4.5, 4.5, '가파도'], [126.267, 33.118, 3, 4, '마라도']].forEach(([lo, la, rx, ry, n]) => { g += `<ellipse cx="${PX(lo)}" cy="${PY(la)}" rx="${rx}" ry="${ry}" fill="rgba(255,255,255,.13)" stroke="#fff" stroke-width="1"/>` + tx(PX(lo) + rx + 3, PY(la) + 3, n, 'start', 'font-size:9px'); });
      const hx = PX(126.5331), hy = PY(33.3617);
      g += `<ellipse cx="${hx}" cy="${hy}" rx="34" ry="16" fill="none" stroke="rgba(255,255,255,.55)" stroke-dasharray="3 3"/>` + tx(hx, hy + 4, '한라산', 'middle', 'fill:rgba(255,255,255,.85);font-size:10px');
      const towns = Object.assign({}, W.towns); delete towns['우도면'];
      Object.entries(towns).forEach(([n, [la, lo]]) => { g += `<text data-rg="${n}" x="${PX(lo)}" y="${PY(la)}" text-anchor="middle" style="fill:rgba(255,255,255,.62);font-size:10px;font-weight:600;cursor:pointer">${n}</text>`; });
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

    // Q7 관심이 늘어난·줄어든 지역 (차트 + 그래서)
    function q7(S, col, row, w, h, n = 5) {
      const r = Q(...RC(S));
      if (!r) return { tile: T(col, row, none('Q7')), so: '', r: null };
      const it = [...r.rising.slice(0, n), ...r.falling.slice(0, n).reverse()].map(x => ({ label: x.region_name, v: x.change_pp, tip: `${x.region_name}${S === '전체' ? '' : ' · ' + S}\n첫해 ${x.base_share_pct}% → 마지막 해 ${x.share_pct}%` }));
      const t = r.top3_share_pct, fa = r.falling[0], ri = r.rising[0];
      const tile = T(col, row, H(`Q7 관심이 늘어난·줄어든 지역${S === '전체' ? '' : ` — ${S}`}`, '이름을 누르면 지역 정보', `읍면동별 검색 비중 변화 (%p) · 기간 첫해 → 마지막 해 (${S === '전체' ? SS.map(s => `${s} ${FL(s)}`).join(', ') : FL(S)})${n < 5 ? ` · 늘어난·줄어든 곳 ${n}개씩 (5개씩은 계절별 \'변화\' 보기)` : ''}`)
        + dbars(it, { w, h }) + note(`상위 3개 지역 비중 첫해 ${t.base}% → 마지막 해 ${t.recent}% (${t.recent < t.base ? '조금 분산' : '더 쏠림'}) · ${r.note}`));
      const sotx = so(fa ? `관심이 줄어든 <b>${fa.region_name}</b>(${fa.change_pp}%p)은 새 관광 소재·재방문 홍보 검토` : '줄어든 지역 없음', ri ? `늘어난 <b>${ri.region_name}</b>(+${ri.change_pp}%p)은 교통·주차 등 수용 여건 점검` : '늘어난 지역 없음');
      return { tile, so: sotx, r };
    }

    /* 계절별 공통 계산 */
    let MM = null;   // tiles 에서 받음 (기간 달력의 연도 M.VY)
    function seasonInfo(S) {
      const hist = W.rank_hist[S], hy = Object.keys(Object.values(hist)[0] || {}).map(Number).sort().filter(y => MM.VY.includes(y));   // 기간 달력의 연도만
      const yrs = MM.VY.filter(y => ksh(y, S));
      const a0 = ksh(F(S), S), a1 = ksh(L(S), S);
      const moved = a0 && a1 && !ONE(S) ? W.kinds.slice(0, 5).map(k => ({ k, d: a1[k] - a0[k] })).sort((a, b) => Math.abs(b.d) - Math.abs(a.d))[0] : { k: '-', d: null };
      const newIn = ONE(S) ? [] : W.top[S].slice(0, N).filter(x => !firstR(S, x.name) || firstR(S, x.name) > N);   // 첫해엔 Top 5 밖
      return { hist, hy, yrs, moved, newIn };
    }
    const q9so = (S, newIn) => so(ONE(S) ? `Q9 기간이 1년이라 순위 변화는 비교하지 않아요 (기간 달력에서 2년 이상 고르면 비교)` : newIn.length ? `Q9 기간 첫해(${F(S)} ${S})엔 Top 5 밖이던 <b>${newIn.map(x => x.name).join(' · ')}</b>이(가) ${L(S)}에 Top 5로 올라왔어요 → ${S} 홍보 소재 · 안내 지도에 추가를 검토해요` : `Q9 ${S} Top 5가 기간 첫해(${F(S)})와 같아요 → 기존 대표 관광지 중심 홍보를 유지해요`,
      `${S}에만 뜨는 <b>${W.lift[S].slice(0, 2).map(x => `${x.name}(×${x.lift.toFixed(1)})`).join(' · ')}</b> 등은 ${S} 직전에 집중 홍보하고, 다른 계절엔 비중을 낮춰도 돼요`);

    /* ── 보기 1: ○ 지도 ── */
    function viewMap(S) {
      const { newIn } = seasonInfo(S), t1 = W.top[S][0], r1 = firstR(S, t1.name), hot = W.lift[S][0];
      const rc = Q(...RC(S)), up = rc && rc.rising[0], dn = rc && rc.falling[0];
      const q = q7(S, 1, '2', 10, 10);
      const ms = st.mapAll ? '전체' : S;
      return [
        K('pin', `${S} 검색 1위 관광지`, `<span style="font-size:.8em">${t1.name}</span>`, `${t1.kind} · ${t1.region}${ONE(S) ? '' : ` · ${F(S)} ${r1 ? r1 + '위' : '순위 밖'}`}`),
        K('up', '관심이 가장 늘어난 지역', up ? up.region_name : '--', up ? `${pp(up.change_pp)} · ${FL(S)} ${up.base_share_pct}% → ${up.share_pct}%` : '비교할 변화 없음', 'up'),
        K('chart', '관심이 가장 줄어든 지역', dn ? dn.region_name : '--', dn ? `${pp(dn.change_pp)} · ${FL(S)} ${dn.base_share_pct}% → ${dn.share_pct}%` : '비교할 변화 없음', 'down'),
        K('leaf', `${S}에만 뜨는 곳`, `<span style="font-size:${hot.name.length > 9 ? '.55em' : '.8em'}">${hot.name}</span>`, `1년 평균 대비 ×${hot.lift.toFixed(1)} · ${hot.kind} · ${hot.region}`),
        T(5, '2 / 4', H(st.mapAll ? '계절 따라 제주 한 바퀴' : `${S}에 찾는 제주`, `<span class="sk-chips"><button type="button" data-skmap="0" class="${st.mapAll ? '' : 'on'}">${S}</button><button type="button" data-skmap="1" class="${st.mapAll ? 'on' : ''}">4계절</button></span>`,
          `${st.mapAll ? '● 늘 인기인 곳 Top 3 · ★ 계절마다 뜨는 곳' : `● ${S} 검색 Top ${N} · ★ ${S}에만 뜨는 곳`} · ${PT} 검색 · 핀에 마우스 = 순위·검색 수 · 핀·읍면 이름을 누르면 지역 정보`) + jejuMap(ms), 'tall'),
        T(4, '2 / 4', H(`D-1 ${S} 검색 Top ${N}`, ONE(S) ? '' : `오른쪽 = ${F(S)} ${S} 순위`, `${PT} 검색 수 합계${ONE(S) ? '' : ` · 기간 첫해(${F(S)}) 순위와 비교`}`)
          + `<table class="sk-t"><tr><th>순위 · 관광지</th><th>지역</th><th class="r">검색 수</th>${ONE(S) ? '' : `<th class="r">${F(S)}</th>`}</tr>${W.top[S].slice(0, N).map((x, i) => { const rf = firstR(S, x.name); return `<tr><td>${i + 1}. ${esc(x.name)}${kpill(x.kind)}</td><td class="m">${rgCell(x.region)}</td><td class="r">${fmt(x.n)}</td>${ONE(S) ? '' : `<td class="r">${rf ? rf + '위' : '<b>새로 진입</b>'}</td>`}</tr>`; }).join('')}</table>`
          + note(`★ ${S}에만 뜨는 곳: ${W.lift[S].slice(0, N).map(x => `${esc(x.name)} ×${x.lift.toFixed(1)}`).join(' · ')}`), 'tall'),
        rail(q9so(S, newIn) + q.so)
      ];
    }

    /* ── 보기 2: ○ 변화 ── */
    function viewChange(S) {
      const { hist, hy, moved, newIn } = seasonInfo(S);
      const q = q7(S, 4, '2 / 4', 270, 280);
      const rg = Object.entries(W.region[S].recent).sort((a, b) => b[1] - a[1]);
      return [
        K('up', `첫해엔 Top ${N} 밖 → 새로 진입`, ONE(S) ? '-' : `${newIn.length}<small>곳</small>`, ONE(S) ? '기간이 1년이라 비교 없음' : newIn.length ? newIn.map(x => x.name).join(' · ') : `${F(S)} ${S}과 Top ${N} 같음`),
        K('map', '상위 3개 지역 검색 비중', q.r ? `${q.r.top3_share_pct.recent}<small>%</small>` : '--', q.r ? `${FL(S)} ${q.r.top3_share_pct.base}% → ${q.r.top3_share_pct.recent}% (${q.r.top3_share_pct.recent < q.r.top3_share_pct.base ? '조금 분산' : q.r.top3_share_pct.recent > q.r.top3_share_pct.base ? '더 쏠림' : '같음'})` : ''),
        K('pin', `${S} 검색 비중 1위 지역`, rg[0][0], `${PT} 검색의 ${rg[0][1]}% · 2위 ${rg[1][0]} ${rg[1][1]}%`),
        K('chart', '가장 크게 변한 유형', `<span style="font-size:.8em">${moved.k}</span><small>${moved.d == null ? '' : pp(moved.d)}</small>`, `${S} ${FL(S)}`),
        Object.assign(q.tile, { cls: 'tall' }),
        T(5, '2 / 4', H(`D-6 ${S} Top ${N}의 순위 변화`, '진할수록 상위 · 빈칸 = 순위권 밖', `${PT} 계절연도별 그 계절 검색 순위${hy.some(y => y >= 2020 && y <= 2022) ? ' (2020~22는 코로나로 검색 감소)' : ''}`)
          + `<table class="sk-t"><tr><th>관광지</th>${hy.map(y => `<th class="r">${String(y).slice(2)}</th>`).join('')}</tr>${W.top[S].slice(0, N).map(x => `<tr><td>${esc(x.name)}</td>${hy.map(y => { const r = hist[x.name] && hist[x.name][y]; const a = r ? Math.max(0.06, 1 - (r - 1) / 25) : 0; return `<td class="r" style="background:${r ? `rgba(255,255,255,${(a * 0.55).toFixed(2)})` : 'transparent'};color:${r && r <= 8 ? '#0a2233' : '#fff'};font-weight:${r && r <= 3 ? 700 : 500}">${r || ''}</td>`; }).join('')}</tr>`).join('')}</table>`, 'tall'),
        rail(q.so + note(moved.d == null ? '기간이 1년이라 유형 변화는 비교하지 않아요' : `가장 크게 변한 유형: <b>${moved.k}</b> ${pp(moved.d)} (${S} ${FL(S)})`)
          + note(ONE(S) ? '기간이 1년이라 순위 비교는 하지 않아요' : newIn.length ? `기간 첫해(${F(S)} ${S})엔 Top ${N} 밖이었다가 새로 들어온 곳: ${newIn.map(x => x.name).join(', ')}` : `Top ${N}는 기간 첫해(${F(S)} ${S})와 같음`))
      ];
    }

    /* ── 보기 3: ○ 특화·연령 ── */
    function viewKind(S, M) {
      const { yrs, moved, newIn } = seasonInfo(S), Wt = M.D.weather[S] || {};
      return [
        K('therm', `${S} 평균기온`, `${Wt.temp ?? '-'}<small>℃</small>`, `${PT} · 제주 관측소 4곳 평균`),
        K('rain', `${S} 월 강수량`, `${Wt.rain}<small>mm</small>`, `월 강수일수 ${Wt.rain_days}일`),
        K('leaf', `${S}에만 뜨는 곳 1위`, `<span style="font-size:${W.lift[S][0].name.length > 9 ? '.55em' : '.8em'}">${W.lift[S][0].name}</span>`, `1년 평균 대비 ×${W.lift[S][0].lift.toFixed(1)}`),
        K('chart', '가장 크게 변한 유형', `<span style="font-size:.8em">${moved.k}</span><small>${moved.d == null ? '' : pp(moved.d)}</small>`, `${S} ${FL(S)}`),
        T(3, '2 / 4', H(`D-2 ★ ${S}에만 뜨는 곳`, '', '1년 평균 대비 이 계절 검색 비중 배수')
          + `<table class="sk-t">${W.lift[S].slice(0, N).map(x => `<tr><td>${esc(x.name)}${kpill(x.kind)}<div class="m" style="font-size:.9em">${rgCell(x.region)}</div></td><td class="r"><b>×${x.lift.toFixed(1)}</b></td></tr>`).join('')}</table>`, 'tall'),
        T(3, '2 / 4', H(`D-3 연령대별 ${S} Top 3`, '', PT + ' 검색 수 합계')
          + `<table class="sk-t">${ages.map(a => `<tr><td style="vertical-align:top"><b>${a}</b></td><td style="white-space:normal">${W.by_age[S][a].join('<br>')}</td></tr>`).join('')}</table>`, 'tall'),
        T(3, '2 / 4', H(`D-4 ${S} 관광지 유형 비중 추이`, '', '계절연도별 검색 수 비중 · 흐린 막대 = 일부 기간 · 회색 = 코로나로 감소') + legendK()
          + stack(yrs.map(y => ({ label: String(y).slice(2), covid: y >= 2020 && y <= 2022, part: ksh(y, S).months < 3, v: ksh(y, S) })), W.kinds, KC, { w: 272, h: 250, tipOf: (c, k, v) => `20${c.label} ${S} · ${k}\n${v.toFixed(1)}%` })
          + note(moved.d == null ? '기간이 1년이라 유형 변화는 비교하지 않아요' : `가장 크게 변한 유형: <b>${moved.k}</b> ${pp(moved.d)} (${FL(S)})`), 'tall'),
        rail(auto(`어디 가나 — 자동 요약 (${S})`, [
          `${S} 검색 1~3위: ${W.top[S].slice(0, 3).map(x => x.name).join(', ')}`,
          `${S}에만 뜨는 곳: ${W.lift[S].slice(0, 3).map(x => `${x.name}(×${x.lift.toFixed(1)})`).join(', ')}`,
          ONE(S) ? '기간이 1년이라 순위 비교 없음' : newIn.length ? `기간 첫해(${F(S)} ${S})엔 Top ${N} 밖이었다가 새로 들어온 곳: ${newIn.map(x => x.name).join(', ')}` : `Top ${N}는 기간 첫해(${F(S)} ${S})와 같음`,
          moved.d == null ? '유형 변화는 기간이 2년 이상일 때 비교' : `유형 비중은 ${moved.k}이(가) ${pp(moved.d)}로 가장 크게 변함 (${FL(S)})`]))
      ];
    }

    /* ── 보기 4: 4계절 비교 ── */
    function viewAll(S, M) {
      const avg = Object.fromEntries(SS.map(s => [s, kindAvg(s)]));
      const peak = W.kinds.slice(0, 5).map(k => ({ k, s: SS.slice().sort((a, b) => avg[b][k] - avg[a][k])[0] }));
      const q = q7('전체', 4, '3', 378, 84, 3), Wt = M.D.weather;
      return [
        ...SS.map(s => K(s === '봄' ? 'spring' : s === '여름' ? 'sun' : s === '가을' ? 'leaf' : 'snow', `${s}에만 뜨는 곳`, `<span style="font-size:${W.lift[s][0].name.length > 9 ? '.55em' : '.75em'};color:${HEX[s]}">${W.lift[s][0].name}</span>`, `×${W.lift[s][0].lift.toFixed(1)} · ${W.lift[s][0].region} · ${W.lift[s][0].kind}`, s === S ? 'on' : '')),
        T(5, '2', H('D-1 계절별 Top 5', `${PT} 검색 수 합계`) + `<div class="sk-cols">${SS.map(s => `<div><h4 style="color:${HEX[s]}">${s}</h4><table class="sk-t">${W.top[s].slice(0, 5).map((x, i) => `<tr><td style="white-space:normal" data-tip="${esc(`${s} ${i + 1}위 · ${x.name}\n${x.region} · ${x.kind}`)}">${i + 1}. ${esc(x.name)}</td></tr>`).join('')}</table></div>`).join('')}</div>`),
        T(4, '2', H('D-2 ★ 계절에만 뜨는 곳', '×2.0 = 1년 평균의 2배') + `<div class="sk-cols">${SS.map(s => `<div><h4 style="color:${HEX[s]}">${s}</h4><table class="sk-t">${W.lift[s].slice(0, 4).map(x => `<tr><td style="white-space:normal">${esc(x.name)} <b>×${x.lift.toFixed(1)}</b></td></tr>`).join('')}</table></div>`).join('')}</div>`),
        rail(auto('어디 가나 — 자동 요약 (전체)', [
          `계절과 상관없이 상위권: ${W.top['봄'].slice(0, 3).map(x => x.name).join(', ')}`,
          `계절 특화 관광지: ${SS.map(s => `${s} ${W.lift[s][0].name}`).join(', ')}`,
          `유형별 강한 계절: ${peak.map(x => `${x.k} ${x.s}`).join(', ')}`]) + q.so
          + note('★ 기준: 4계절 합계 상위 60곳. 1~3위(성산일출봉·함덕·협재)는 계절과 거의 무관해서 따로 봄')),
        T(5, '3', H('D-3 계절별 관광지 유형 비중', `${PT} 평균 · 검색 수 기준`) + legendK()
          + stack(SS.map(s => ({ label: s, v: avg[s] })), W.kinds, KC, { w: 485, h: 84, tipOf: (c, k, v) => `${c.label} · ${k}\n${v.toFixed(1)}%` })
          + note(`유형별로 가장 강한 계절: ${peak.map(x => `${x.k} → ${x.s}`).join(' · ')} · <b>날씨 (${PT} 평균)</b> ${SS.map(s => `${s} ${(Wt[s] || {}).temp ?? '-'}℃`).join(' · ')} — 해변은 더운 여름, 오름·숲은 선선한 계절에 검색 비중이 높음`)),
        q.tile
      ];
    }

    /* ── 보기 5: 날씨 × 유형 (Q12) ── */
    function viewQ12(S, M) {
      const k = Q('/api/season/weather-kind', { weather: st.wkm }), Wt = M.D.weather;
      if (!k) return [T(12, '1 / 4', none('Q12'))];
      const MM = { avg_temp_c: '기온', rain_mm: '강수량', max_gust_ms: '순간풍속' };
      const xl = k.months.map((m, i) => [`${m}월`, `${k.monthly_weather[i]}${k.unit}`]);
      // 계절 효과를 빼도 같은 방향(|r| 0.2 이상)인 것만 "날씨 영향"으로 말함
      const real = x => x.r_dev != null && Math.abs(x.r_dev) >= 0.2 && (x.r_dev > 0) === (x.per_step_pp > 0) && Math.abs(x.per_step_pp) > 0.5;
      const pos = k.kinds.filter(x => real(x) && x.per_step_pp > 0).map(x => x.kind), neg = k.kinds.filter(x => real(x) && x.per_step_pp < 0).map(x => x.kind);
      const mixed = k.kinds.filter(x => Math.abs(x.per_step_pp) > 0.5 && !real(x)).map(x => x.kind);
      return [
        ...SS.map(s => K(s === '봄' ? 'spring' : s === '여름' ? 'sun' : s === '가을' ? 'leaf' : 'snow', `${s} 날씨`, `${(Wt[s] || {}).temp ?? '-'}<small>℃</small>`, `${PT} · 월 강수량 ${(Wt[s] || {}).rain ?? '-'}mm`, s === S ? 'on' : '')),
        T(9, '2', H('Q12 날씨에 따라 찾는 관광지 유형이 바뀌나', `<span class="sk-chips">${Object.entries(MM).map(([v, n]) => `<button type="button" data-skwk="${v}" class="${v === st.wkm ? 'on' : ''}">${n}</button>`).join('')}</span>`,
          `월별 날씨(제주 관측소 4곳 평균)와 유형별 검색 비중 · 코로나 제외 ${k.n_months}개월의 1~12월 평균`)
          + mlines(k.kinds.map(x => ({ key: x.kind, c: kc(x.kind), vals: x.monthly_share_pct })), xl, { w: 939, h: 118 })),
        rail(so(...[pos.length || neg.length ? `계절 효과를 빼도 ${[pos.length && `${k.label}이 높을수록 ${pos.join('·')}`, neg.length && `${k.label}이 낮을수록 ${neg.join('·')}`].filter(Boolean).join(', ')} 검색 비중이 커요 → 날씨 예보에 맞춰 홍보 소재·추천 코스를 바꿀 수 있어요` : `계절 효과를 빼면 ${k.label}과 뚜렷하게 같이 움직이는 유형이 없어요 → 이 지표로는 홍보 소재를 바꿀 근거가 약해요`,
          ...(mixed.length ? [`${mixed.join('·')} 유형은 ${k.label}과 함께 움직여 보이지만 계절(휴가철)이 겹친 결과라 날씨 영향으로 단정하지 않아요`] : [])])),
        T(5, '3', H(`유형별 — ${k.label} ${k.step}${k.unit} 오를 때`, '')
          + `<table class="sk-t"><tr><th>유형</th><th class="r">${k.label} ${k.step}${k.unit} 오를 때</th><th class="r">계절 패턴 r</th><th class="r">계절 효과 뺀 r</th></tr>${k.kinds.map(x => `<tr><td><i style="display:inline-block;width:.7em;height:.7em;border-radius:2px;background:${kc(x.kind)};margin-right:.4em"></i>${x.kind}</td><td class="r"><b>${x.per_step_pp > 0 ? '+' : ''}${x.per_step_pp}%p</b></td><td class="r">${x.r_season ?? '-'}</td><td class="r">${x.r_dev ?? '-'}</td></tr>`).join('')}</table>`),
        T(4, '3', H('읽는 법', '') + note(`${k.summary}.`) + note('"계절 효과 뺀 r"이 0에 가까우면 날씨보다 휴가철 같은 계절 요인일 수 있어요.') + legendK())
      ];
    }

    /* ── 보기 6: 입장객 (한국관광 데이터랩 유료관광지 실제 입장객, 2018~) ── */
    const sgp = v => (v == null ? '--' : `${v >= 0 ? '+' : ''}${v.toFixed(1)}%`);
    const man = v => `${(v / 10000).toFixed(v >= 100000 ? 0 : 1)}만`;
    // 계절연도별 입장객 막대 (기간 안 = 계절 색, 코로나 = 흐린 흰색 + '코로나로 감소', 그 밖 = 흰색, 석 달이 안 되는 계절은 흐리게)
    function ybars(rows, S, span, { w, h }) {
      const pad = { l: 6, r: 6, t: 18, b: 16 }, iw = w - pad.l - pad.r, ih = h - pad.t - pad.b;
      const mx = Math.max(...rows.map(r => r.visitors)) || 1, bw = iw / rows.length, cv = rows.map((r, i) => r.is_covid ? i : -1).filter(i => i >= 0);
      let g = '';
      if (cv.length) g += `<rect x="${pad.l + cv[0] * bw}" y="${pad.t - 12}" width="${bw * cv.length}" height="${ih + 12}" fill="rgba(255,255,255,.08)"/>` + tx(pad.l + (cv[0] + cv.length / 2) * bw, pad.t - 3, '코로나로 감소', 'middle', 'font-size:9.5px');
      rows.forEach((r, i) => {
        const bh = ih * r.visitors / mx, x = pad.l + i * bw, y = pad.t + ih - bh, inP = span && r.season_year >= span[0] && r.season_year <= span[1];
        const c = inP ? HEX[S] : r.is_covid ? 'rgba(255,255,255,.3)' : 'rgba(255,255,255,.7)';
        g += `<rect x="${x + bw * 0.18}" y="${y}" width="${bw * 0.64}" height="${bh}" rx="2" fill="${c}" opacity="${r.months < 3 ? 0.4 : 1}"
          data-tip="${esc(`${r.season_year} ${S}${r.is_covid ? ' · 코로나로 감소' : ''}${r.months < 3 ? ` (${r.months}개월만)` : ''}\n입장객 ${fmt(r.visitors)}명\n보고한 관광지 ${r.n_places}곳`)}"/>`;
        g += tx(x + bw / 2, h - 3, String(r.season_year).slice(2), 'middle', 'font-size:10px');
        if (!r.is_covid || bh > 14) g += tx(x + bw / 2, y - 3, Math.round(r.visitors / 10000), 'middle', 'font-size:9.5px;fill:#fff');
      });
      return svg(w, h, g);
    }
    function viewVisit(S) {
      const a = Q(...AT(S, '전체')), f = Q(...AT(S, '외국인')), A = a && a.seasons[S], Fo = f && f.seasons[S];
      if (!A || !A.span) return [T(12, '1 / 4', none('유료관광지 입장객 (데이터랩)'))];
      const sp = A.span, one = sp[0] === sp[1], SP = one ? `${sp[0]}` : `${sp[0]} → ${sp[1]}`, t1 = A.top[0], ri = A.rising[0], fa = A.falling[0];
      const chg = r => `<tr><td>${esc(r.name)}</td><td class="r">${man(r.first)} → ${man(r.last)}</td><td class="r"><b>${sgp(r.change_pct)}</b></td></tr>`;
      return [
        K('pin', `${S} 입장객 1위`, `<span style="font-size:${t1.name.length > 9 ? '.55em' : '.8em'}">${esc(t1.name)}</span>`, `${PT} ${S} 평균 ${man(t1.visitors)} 명`),
        K('chart', `유료관광지 입장객 (${S})`, one ? '-' : sgp(A.total_change_pct), one ? '기간이 1년이라 비교 없음' : `${SP} · 두 해 모두 있는 ${A.n_both}곳 합계`, A.total_change_pct >= 0 ? 'up' : 'down'),
        K('globe', `외국인 입장객 (${S})`, one || !Fo ? '-' : sgp(Fo.total_change_pct), one || !Fo ? '' : `${SP} · ${Fo.n_both}곳 합계`, Fo && Fo.total_change_pct >= 0 ? 'up' : 'down'),
        K('up', '입장객이 가장 늘어난 곳', ri ? `<span style="font-size:${ri.name.length > 9 ? '.55em' : '.8em'}">${esc(ri.name)}</span>` : '--', ri ? `${SP} ${sgp(ri.change_pct)} (${man(ri.first)} → ${man(ri.last)})` : '비교할 곳 없음'),
        T(3, '2 / 4', H(`${S} 입장객 Top ${N}`, '', `${PT} · 그 계절 평균 입장객`)
          + `<table class="sk-t"><tr><th>순위 · 관광지</th><th class="r">입장객</th></tr>${A.top.map((r, i) => `<tr><td>${i + 1}. ${esc(r.name)}</td><td class="r">${man(r.visitors)}</td></tr>`).join('')}</table>`
          + (Fo && Fo.top.length ? `<div class="tile-h" style="margin-top:calc(10*var(--u))"><h3>외국인 Top ${N}</h3></div><table class="sk-t">${Fo.top.map((r, i) => `<tr><td>${i + 1}. ${esc(r.name)}</td><td class="r">${man(r.visitors)}</td></tr>`).join('')}</table>` : ''), 'tall'),
        T(6, '2', H(`유료관광지 ${S} 입장객 추이`, '만 명', '계절연도별 합계 · 계절 색 = 분석 기간 · 입장객을 보고한 관광지 수가 해마다 달라 합계는 흐름만 참고') + ybars(A.yearly, S, sp, { w: 560, h: 118 })),
        T(6, '3', H(`입장객이 늘어난·줄어든 곳 (${SP})`, '', `기간 첫해 계절 입장객 3천 명 이상 · 두 해 모두 있는 곳`)
          + (one ? note('기간이 1년이라 비교하지 않아요. 기간 달력에서 2년 이상 골라 주세요.') : `<div class="sk-cols"><table class="sk-t">${A.rising.slice(0, 3).map(chg).join('')}</table><table class="sk-t">${A.falling.slice(0, 3).map(chg).join('')}</table></div>`)),
        rail(so(
          `${S} 실제 입장객 1위는 <b>${esc(t1.name)}</b> (계절 평균 ${man(t1.visitors)} 명) — 검색 1위 ${esc(W.top[S][0].name)}와 ${W.top[S].slice(0, N).some(x => x.name === t1.name) ? '겹쳐요' : '달라요 → 검색 관심과 실제 방문을 함께 봐야 해요'}`,
          one ? '기간을 2년 이상 고르면 늘어난·줄어든 곳을 비교해요' : `${SP} 유료관광지 입장객 <b>${sgp(A.total_change_pct)}</b>${Fo && Fo.total_change_pct != null ? ` (외국인 ${sgp(Fo.total_change_pct)})` : ''}${ri ? ` · 늘어난 <b>${esc(ri.name)}</b>(${sgp(ri.change_pct)})은 수용 여건 점검` : ''}${fa && fa.change_pct < 0 ? `, 줄어든 <b>${esc(fa.name)}</b>(${sgp(fa.change_pct)})은 새 콘텐츠·홍보 검토` : ''}`)
          + note(a.note))
      ];
    }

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
      need, views, opts,
      foot: '출처: 제주관광빅데이터플랫폼 인기관광지 검색 순위(월별 연령대별 Top 30) · 지도 = 관광지 실제 좌표 + 통계청 2013 시도 경계',
      tiles: (v, S, M) => {
        W = M.W; PT = ptxt(M); MM = M;
        const changed = curS !== S; curS = S;
        if (changed && openRg) setTimeout(() => showRegion(openRg), 0);   // 계절을 바꾸면 열린 지역도 다시 조회
        return (v === 'map' ? viewMap : v === 'change' ? viewChange : v === 'kind' ? viewKind : v === 'all' ? viewAll : v === 'visit' ? viewVisit : viewQ12)(S, M);
      }
    });
  }
})();
