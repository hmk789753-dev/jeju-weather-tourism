/* ─────────────────────────────────────────────────────────────
   어디 감나 (where.html) — 계절마다 어디로 가나
   · 와이어프레임: 최글라라 v3 '어디 가나' (docs/members/최글라라/계절대시보드_v3_설계.md)
   · 데이터: 팀 백엔드 /api/season/*  (backend/app/routers/season_trend.py, 명세 docs/04_API_명세.md)
       /spots          Q9 계절 검색 Top + 계절 특화도(lift = 1년 평균 대비 몇 배)
       /region-change  Q7 관심이 늘어난·줄어든 읍면동 (2019 → 최근 3년 검색 비중)
       /where          관광지 좌표(spot_xy: [위도, 경도])
       /region         지도에서 고른 읍면동: 인기 관광지·유형·날씨  ← 지도 핀을 누르면 부름
   · 인기관광지는 '검색 수' 기준 관심도이며 실제 방문객 수가 아님
   · 서버가 꺼져 있으면 data 가 null → 아래 fallback() 이 data.js 예시값으로 그림
   ───────────────────────────────────────────────────────────── */
(function () {
  var D = JEJU, P = JejuSub.parts, G = D.mapGeo;
  var picked = null;   // 지도에서 고른 읍면동 (없으면 검색 1위 관광지의 읍면동)
  var current = null;  // 지금 보고 있는 계절 키

  var man = function (n) { return (n / 10000).toFixed(1) + '만'; };

  function load(key) {
    var ko = JejuAPI.ko(key);
    current = key;
    return Promise.all([
      JejuAPI.get('/api/season/spots', { season: ko, limit: 5 }),
      JejuAPI.get('/api/season/region-change', { season: ko, limit: 3 }),
      JejuAPI.get('/api/season/where')   // 좌표만 씀 → 계절 없이 한 번만 부름
    ]).then(function (r) {
      var sp = r[0].seasons[ko];
      var region = picked || sp.top[0].region_name;
      return loadRegion(region, ko).then(function (rg) {
        return { spots: sp, change: r[1], xy: r[2].spot_xy, region: rg };
      });
    });
  }

  function loadRegion(name, ko) {
    return JejuAPI.get('/api/season/region', { region_name: name, season: ko })
      .catch(function () { return { region_name: name, error: true }; });
  }

  // 위도·경도 → 지도 위치(%)
  function toMap(latlon) {
    return { x: G.x0 + G.kx * (latlon[1] - G.lon0), y: G.y0 + G.ky * (latlon[0] - G.lat0) };
  }

  /* 지역 살펴보기 칸 내용 (핀을 누르면 이 부분만 다시 그림) */
  function regionHtml(rg, s) {
    if (rg.error) {
      return P.head('지역 살펴보기 — ' + rg.region_name, '') + P.empty('이 지역 자료를 불러오지 못함', '/api/season/region');
    }
    var top = rg.spots.slice(0, 3), max = top.length ? top[0].search : 1;
    var share = rg.search_share_2019_pct == null ? '' : '검색 비중 2019 ' + P.f1(rg.search_share_2019_pct) + '% → 최근 ' + P.f1(rg.search_share_pct) + '%';
    var temp = rg.weather.avg_temp_c == null ? '' : ' · ' + s.ko + ' 평균 ' + P.f1(rg.weather.avg_temp_c) + '℃';
    return P.head('지역 살펴보기 — ' + rg.region_name, [rg.sigungu, rg.coastal_type].filter(Boolean).join(' · ')) +
      P.hbars(top.map(function (x, i) { return { n: x.name, v: x.search, label: man(x.search), on: i === 0 }; }), max * 1.05) +
      '<div style="font-size:calc(12*var(--u));color:rgba(255,255,255,.78)">' + share + temp + ' · 지도 핀을 누르면 바뀜</div>';
  }

  /* ── API 데이터로 그리기 ── */
  function tiles(s, d) {
    if (!d) return fallback(s);
    var sp = d.spots, t1 = sp.top[0], up = d.change.rising[0], down = d.change.falling[0], hot = sp.seasonal[0];
    picked = d.region.region_name;

    // 지도 핀: 좌표가 있는 Top 5. 동쪽 끝은 이름표를 왼쪽으로, 가까운 핀끼리는 이름표를 아래로
    var pins = [];
    sp.top.forEach(function (t, i) {
      if (!d.xy[t.name]) return;
      var p = toMap(d.xy[t.name]), side = p.x > 80 ? 'r' : '';
      pins.forEach(function (q) { if (Math.abs(q.x - p.x) < 14 && Math.abs(q.y - p.y) < 9 && !side) side = 'b'; });
      pins.push({ x: p.x, y: p.y, side: side, label: (i + 1) + '. ' + t.name, region: t.region_name });
    });

    var kpiName = function (icon, label, name, sub) {
      return { col: 3, row: '1', cls: 'kpi', html: function () {
        return '<div class="lb">' + P.use(icon) + label + '</div><div class="v" style="font-size:calc(30*var(--u))">' + name + '</div><div class="s">' + sub + '</div>';
      } };
    };

    return [
      kpiName('pin', s.ko + ' 검색 1위 관광지', t1.name,
        t1.kind + ' · ' + t1.region_name + (t1.rank_2019 ? ' · 2019년 ' + t1.rank_2019 + '위' : ' · 2019년 순위 밖')),
      kpiName('up', '관심이 가장 늘어난 지역', up ? up.region_name : '--',
        up ? '+' + P.f1(up.change_pp) + '%p · 2019 ' + P.f1(up.base_share_pct) + '% → ' + P.f1(up.share_pct) + '%' : '자료 없음'),
      kpiName('chart', '관심이 가장 줄어든 지역', down ? down.region_name : '--',
        down ? P.f1(down.change_pp) + '%p · 2019 ' + P.f1(down.base_share_pct) + '% → ' + P.f1(down.share_pct) + '%' : '자료 없음'),
      kpiName('leaf', s.ko + '에만 뜨는 곳', hot.name, '1년 평균 대비 ×' + hot.lift.toFixed(1) + ' · ' + hot.kind),

      { col: 7, row: '2 / 4', cls: 'tall', html: function () {
        return P.head('제주 인기 관광지 Top 5', s.ko + ' · 최근 3년 검색 기준 · 핀을 누르면 지역 보기') + '<div class="map">' + mapSvg() +
          pins.map(function (p) {
            return '<div class="pin ' + p.side + (p.region === picked ? ' sel' : '') + '" data-x="' + p.x + '" data-y="' + p.y + '" data-region="' + p.region + '" role="button" tabindex="0" title="' + p.region + ' 살펴보기">' +
              '<span>' + p.label + '</span><i></i></div>';
          }).join('') + '</div>';
      } },
      { col: 5, row: '2', html: function () {
        return P.head('Top 5 관광지', '최근 3년 검색 수 · 회') + P.hbars(sp.top.map(function (t, i) {
          return { n: (i + 1) + '. ' + t.name, v: t.search, label: man(t.search), on: i === 0 };
        }), t1.search * 1.05);
      } },
      { col: 5, row: '3', html: function () { return '<div id="regionBox" style="display:contents">' + regionHtml(d.region, s) + '</div>'; } }
    ];
  }

  function mapSvg() {
    return '<svg viewBox="0 0 600 340" preserveAspectRatio="xMidYMid meet" aria-hidden="true">' +
      '<path d="M40 223 L67 174 L113 132 L167 104 L233 80 L287 70 L347 52 L413 42 L480 49 L533 77 L567 108 L553 132 L513 167 L453 209 L373 237 L307 264 L233 275 L167 282 L113 292 L80 268 L47 243 Z" fill="rgba(255,255,255,.12)" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/>' +
      '<circle cx="287" cy="180" r="30" fill="none" stroke="rgba(255,255,255,.5)" stroke-width="1.2" stroke-dasharray="4 4"/>' +
      '<text x="287" y="184" text-anchor="middle" font-size="12" fill="rgba(255,255,255,.8)">한라산</text>' +
      '<text x="190" y="150" font-size="13" fill="rgba(255,255,255,.75)">제주시</text><text x="370" y="196" font-size="13" fill="rgba(255,255,255,.75)">서귀포시</text></svg>';
  }

  /* 지도 핀 누르기 → 그 읍면동을 /api/season/region 으로 불러 '지역 살펴보기' 칸만 다시 그림 */
  function pick(pin) {
    var name = pin.dataset.region, key = current, s = D.seasons[key], box = document.getElementById('regionBox');
    if (!name || !box) return;
    picked = name;
    document.querySelectorAll('.pin[data-region]').forEach(function (p) { p.classList.toggle('sel', p.dataset.region === name); });
    loadRegion(name, s.ko).then(function (rg) {
      // 응답이 오는 사이에 다른 핀이나 계절을 눌렀으면 그리지 않음
      if (picked === name && current === key) box.innerHTML = regionHtml(rg, s);
    });
  }
  document.addEventListener('click', function (e) {
    var pin = e.target.closest('.pin[data-region]');
    if (pin) pick(pin);
  });
  document.addEventListener('keydown', function (e) {
    var pin = e.target.closest && e.target.closest('.pin[data-region]');
    if (pin && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); pick(pin); }
  });

  /* ── 서버가 꺼져 있을 때: data.js 예시값 ── */
  function fallback(s) {
    var t1 = s.top[0], cp = s.coastal / (s.coastal + s.inland) * 100;
    return [
      { col: 3, row: '1', cls: 'kpi', html: function () {
        return '<div class="lb">' + P.use('pin') + '검색 1위 관광지</div><div class="v" style="font-size:calc(30*var(--u))">' + t1[0] + '</div><div class="s">내비 검색 비율 ' + P.f1(t1[1]) + '%</div>';
      } },
      P.kpi('wave', '연안 지역 월 방문자', P.fmt(s.coastal), '만', s.ko + ' 기준'),
      P.kpi('mount', '비연안 지역 월 방문자', P.fmt(s.inland), '만', s.ko + ' 기준'),
      P.kpi('chart', '연안 방문 비중', P.f1(cp), '%', '연안 ÷ 전체 방문자'),
      { col: 7, row: '2 / 4', cls: 'tall', html: function () {
        return P.head('제주 인기 관광지 Top 5', s.ko + ' · 내비 검색 기준') + '<div class="map">' + mapSvg() +
          s.top.map(function (t, i) {
            var p = D.spots[t[0]], side = p[4] || '';
            return '<div class="pin ' + side + '" data-x="' + p[2] + '" data-y="' + p[3] + '"><span>' + (i + 1) + '. ' + t[0] + '</span><i></i></div>';
          }).join('') + '</div>';
      } },
      { col: 5, row: '2', html: function () {
        return P.head('Top 5 관광지', '내비 검색 비율') + P.hbars(s.top.map(function (t, i) { return { n: (i + 1) + '. ' + t[0], v: t[1], label: P.f1(t[1]), on: i === 0 }; }), 9, '%');
      } },
      { col: 5, row: '3', html: function () {
        return P.head('연안 vs 비연안 방문자', '월평균 · 만 명') + P.hbars([
          { n: '연안', v: s.coastal, label: P.fmt(s.coastal), on: true },
          { n: '비연안', v: s.inland, label: P.fmt(s.inland) }], 1400);
      } }
    ];
  }

  JejuSub.page('where', { load: load, tiles: tiles });
})();
