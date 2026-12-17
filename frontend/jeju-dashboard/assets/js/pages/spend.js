/* ─────────────────────────────────────────────────────────────
   뭐에 쓰젠 (spend.html) — 무엇에 쓰나
   · 와이어프레임: frontend/who_what/index.html '무엇에 쓰나' 탭 (김경철)
   · 데이터: 팀 백엔드 (backend/app/routers/season.py, 명세 docs/04_API_명세.md '계절' 절)
       /api/spending/season/trend       계절연도 × 계절 하루 평균 관광 소비 (내·외국인 카드 합계)
       /api/spending/season/decompose   2019 → 2025 소비 변화를 입도객·1인당·물가로 나눔
       /api/spending/season/per-visitor 1인당 관광 소비 (최근 3년 계절 평균)
       /api/spending/season             업종별 계절 지수 (그 업종 1년 평균 = 100, 최근 3년)
   · 데이터랩 외국인 소비가 2026.3월부터 약 1.8배로 뛰어(집계 기준 변화 의심) 해마다 비교는 2026.3월 이전 계절만 씀
   · 서버가 꺼져 있으면 data 가 null → 아래 fallback() 이 '데이터 연결 예정' 자리로 그림
   ───────────────────────────────────────────────────────────── */
(function () {
  // 화면 문구의 기간: 상단 기간 달력에서 고른 기간 (안 고르면 '최근 3년') — 2026-12-17 최글라라, 기간을 바꿔도 '최근 3년'으로 고정돼 보이던 문제
  function PT() { return window.JejuPeriod ? JejuPeriod.text() : '최근 3년'; }
  var D = JEJU, P = JejuSub.parts;
  var VT = '외국인';         // 업종별 지수를 볼 방문객 구분 (와이어프레임 기본값)
  var JUMP = '2026-03';      // 이 달부터 외국인 소비 집계가 급증 → 비교에서 뺌

  function load() {
    // 계절과 상관없이 4계절이 모두 들어 있는 API → 처음 한 번만 부르고 이후엔 기억한 값 사용
    return Promise.all([
      JejuAPI.get('/api/spending/season/trend'),
      JejuAPI.get('/api/spending/season/decompose'),
      JejuAPI.get('/api/spending/season/per-visitor'),
      JejuAPI.get('/api/spending/season', { visitor_type: VT }),
      // 아래로 스크롤하는 자세한 분석용: 내국인 업종 지수, BC카드 소비자 유형별 계절성
      JejuAPI.get('/api/spending/season', { visitor_type: '내국인' }),
      JejuAPI.get('/api/spending/season/consumer')
    ]).then(function (r) {
      return { trend: r[0], dec: r[1], per: r[2], ind: r[3], indD: r[4], con: r[5] };
    });
  }

  var eok = function (krw) { return (krw / 1e8).toFixed(1); };   // 원 → 억 원
  var man = function (krw) { return (krw / 1e4).toFixed(1); };   // 원 → 만 원
  var pct = function (n) { return n == null ? '--' : P.sgn(n) + '%'; };

  /* ── API 데이터로 그리기 ── */
  function tiles(s, d) {
    if (!d) return fallback(s);
    var ko = s.ko;

    // 해마다 비교: 석 달이 다 있고, 집계 급증 구간 이전인 계절만
    var T = d.trend.filter(function (p) { return p.season === ko && p.is_complete && p.start_month < JUMP; });
    var lp = T[T.length - 1];

    var dD = d.dec.items.filter(function (i) { return i.season === ko && i.visitor_type === '내국인'; })[0];
    var per = d.per.seasons.filter(function (x) { return x.season === ko; })[0];
    var perBy = D.seasonOrder.map(function (k) { return d.per.seasons.filter(function (x) { return x.season === D.seasons[k].ko; })[0]; });
    var perMax = Math.max.apply(null, perBy.map(function (x) { return x.domestic_krw; }));

    var inds = d.ind.items.filter(function (it) { return it.index[ko] != null; })
      .sort(function (a, b) { return b.index[ko] - a.index[ko]; });
    var iMax = Math.max.apply(null, inds.map(function (it) { return it.index[ko]; }));

    var first = [
      P.kpi('wallet', ko + ' 하루 평균 관광 소비', eok(lp.daily_avg_krw), '억 원',
        lp.season_year + ' ' + ko + ' · 2019 대비 ' + pct(lp.vs_2019_pct)),
      dD
        ? P.kpi('chart', ko + ' 내국인 소비 (물가 반영)', P.sgn(dD.real_spending_change_pct), '%',
            d.dec.base_year + '→' + d.dec.target_year + ' · 명목 ' + pct(dD.spending_change_pct) + ' · 물가 ' + pct(dD.price_change_pct))
        : P.kpi('chart', ko + ' 내국인 소비 (물가 반영)', '--', '', '자료 없음', true),
      P.kpi('users', ko + ' 1인당 관광 소비', man(per.domestic_krw), '만 원',
        '내국인 · 외국인은 ' + man(per.foreign_krw) + '만 원'),
      P.kpi('up', ko + '에 가장 몰리는 업종', inds[0].industry_large, '',
        VT + ' · 계절 지수 ' + Math.round(inds[0].index[ko]) + ' (평소 = 100)'),

      { col: 7, row: '2 / 4', cls: 'tall', html: function () {
        return P.head('업종별 ' + ko + ' 계절 지수 — ' + VT, '그 업종 1년 평균 = 100 · ' + PT()) + P.hbars(inds.map(function (it) {
          return { n: it.industry_large, v: it.index[ko], label: Math.round(it.index[ko]), on: it.index[ko] >= 100 };
        }), iMax * 1.05);
      } },
      { col: 5, row: '2', html: function () {
        return P.head('1인당 관광 소비 · 내국인', PT() + ' 계절 평균 · 만 원') + P.hbars(perBy.map(function (x) {
          return { n: x.season, v: x.domestic_krw, label: man(x.domestic_krw), on: x.season === ko };
        }), perMax * 1.05);
      } },
      { col: 5, row: '3', html: function () {
        return P.head(ko + ' 하루 평균 관광 소비, 해마다', '억 원/일 · 2020–22 코로나') + P.vbars(T.map(function (p) {
          return { n: "'" + String(p.season_year).slice(2), v: p.daily_avg_krw, label: (p.daily_avg_krw / 1e8).toFixed(0), on: p === lp };
        }));
      } }
    ];
    return first.concat(more(ko, d));
  }

  /* ── 아래로 스크롤: 자세한 분석 (frontend/who_what '무엇에 쓰나' 탭을 유리 디자인으로 옮김) ── */
  var C4 = ['관광총소비', '숙박업', '식음료업', '쇼핑업', '여가서비스업', '운송업', '여행업'];
  var AIQ = ['물가를 빼면 실제로 성장했나?', '비수기 지원이 필요한 업종은?', '비수기 소비를 늘릴 방법은?'];
  function more(ko, d) {
    var C = JejuCharts, st = C.state, SOFT = 'rgba(255,255,255,.45)';
    var dec = d.dec.items, dS = dec.filter(function (i) { return i.season === ko; });
    var wv = [0]; dS.forEach(function (x) { wv.push(x.visitors_change_pct, x.spending_change_pct, x.real_spending_change_pct); });
    var wt = C.nice(Math.min.apply(null, wv) - 6, Math.max.apply(null, wv) + 8, 5);
    var wdom = [Math.min(wt[0], Math.min.apply(null, wv) - 6), Math.max(wt[wt.length - 1], Math.max.apply(null, wv) + 8)];
    var indOf = function () { return st.ind && C4.indexOf(st.ind) >= 0 ? st.ind : '관광총소비'; };
    var trendOf = function (ind) { return ind === '관광총소비' ? d.trend : C.lazy('ind', '/api/spending/season/trend', { industry_large: ind }); };

    var tiles = [
      { col: 12, row: '4', cls: 'more', html: function () {
        return '<div class="jc-sec"><h2>더 자세히</h2><small>아래로 스크롤 · 막대·점에 마우스를 올리면 수치 · <b>강조색</b> = 물가 반영·2019 비교</small></div>';
      } }
    ];
    [['내국인'], ['외국인']].forEach(function (a, k) {
      var x = dS.filter(function (i) { return i.visitor_type === a[0]; })[0];
      tiles.push({ col: 6, row: '5', cls: 'more', html: function () {
        return P.head(ko + ' 관광 소비, 실제로 늘었나 — ' + a[0], x ? x.base_range + ' → ' + x.target_range : '') +
          (k === 0 ? C.how('왼쪽부터 쌓아 갑니다. 사람이 늘어난 몫 + 1인당 씀씀이가 변한 몫 = 카드 매출 변화. 여기서 물가 오른 몫을 빼면 실제 변화(강조색)입니다.')
            : C.how('두 그림은 같은 눈금입니다. 물가 = 제주 외식 메뉴 8개 평균 가격(근사치).')) +
          C.legend([['sw', '늘린 요인', '#fff'], ['open', '줄인 요인'], ['sw', '명목 합계', 'rgba(255,255,255,.62)'], ['sw', '실질 합계', 'var(--accent)']]) +
          (x ? C.waterfall(x, wdom) : P.empty('소비 분해', '/api/spending/season/decompose'));
      } });
    });
    tiles.push(
      { col: 7, row: '6', cls: 'more', html: function () {
        return P.head('계절별 소비 변화: 명목 → 물가 반영', d.dec.base_year + ' → ' + d.dec.target_year + ' · 0 왼쪽 = 2019보다 줄어듦') +
          C.legend([['ring', '명목 (카드 결제액 그대로)'], ['sw', '물가 반영', 'var(--accent)']]) +
          C.dumbbell(C.SEASONS.reduce(function (acc, x, k) {
            ['내국인', '외국인'].forEach(function (vt, m) {
              var i = dec.filter(function (q) { return q.season === x && q.visitor_type === vt; })[0];
              if (i) acc.push({ label: x + ' · ' + vt, a: i.spending_change_pct, b: i.real_spending_change_pct, strong: x === ko, sep: k > 0 && m === 0,
                tip: x + ' ' + vt + '\n명목 ' + C.pct(i.spending_change_pct) + ' → 물가 반영 ' + C.pct(i.real_spending_change_pct) + '\n입도객 ' + C.pct(i.visitors_change_pct) + ' · 1인당 ' + C.pct(i.per_capita_change_pct) });
            });
            return acc;
          }, [])) +
          C.table(['계절·구분', '소비', '입도객', '1인당', '물가', '1인당(실질)', '소비(실질)'], dec.map(function (i) { return [i.season + ' ' + i.visitor_type, C.pct(i.spending_change_pct), C.pct(i.visitors_change_pct), C.pct(i.per_capita_change_pct), C.pct(i.price_change_pct), C.pct(i.real_per_capita_change_pct), C.pct(i.real_spending_change_pct)]; }));
      } },
      { col: 5, row: '6', cls: 'more', html: function () {
        return P.head('1인당 관광 소비 — 내국인 vs 외국인', PT() + ' 계절 평균 · 만 원') +
          C.how('많이 오는 계절과 1인당 많이 쓰는 계절은 다릅니다.') +
          C.legend([['sw', '내국인', SOFT], ['sw', '외국인', '#fff']]) +
          C.groupBars(C.SEASONS.map(function (x) { return { label: x, sel: x === ko }; }), [['내국인', 'domestic_krw', SOFT], ['외국인', 'foreign_krw', '#fff']].map(function (a) {
            return { name: a[0], col: a[2], vals: C.SEASONS.map(function (x) { var p = d.per.seasons.filter(function (q) { return q.season === x; })[0]; return { v: p[a[1]] / 1e4, tip: a[0] + ' · ' + x + ': 1인당 ' + (p[a[1]] / 1e4).toFixed(1) + '만 원' }; }) };
          }), { w: 480, h: 260, unit: '만' });
      } },
      { col: 6, row: '7', cls: 'more', html: function () {
        return C.live('ind', function () {
          var ind = indOf(), T = trendOf(ind);
          var head = P.head('1년 소비 중 계절별 몫 — ' + ind, '계절연도 · %') + C.chips('ind', C4.map(function (x) { return [x, x]; }), ind);
          if (!T) return head + '<div class="jc-how">불러오는 중…</div>';
          if (T.error) return head + P.empty('계절별 소비', '/api/spending/season/trend');
          var g = function (y, x) { return T.filter(function (p) { return p.season_year === y && p.season === x; })[0]; };
          var ys = []; T.forEach(function (p) { if (p.share_pct != null && p.season_year <= 2025 && ys.indexOf(p.season_year) < 0) ys.push(p.season_year); });
          var sly = ys[ys.length - 1];
          return head + C.how('25% 점선보다 높으면 그 업종의 성수기. 표식(2019)보다 막대가 높아졌으면 그 계절 비중이 커진 것.') +
            C.legend([['sw', sly + ' 계절연도', '#fff'], ['mk', '2019'], ['dash', '25% = 고르게']]) +
            C.groupBars(C.SEASONS.map(function (x) { return { label: x, sel: x === ko }; }), [{ name: ind, col: SOFT, vals: C.SEASONS.map(function (x) {
              var p = g(sly, x), b = g(2019, x);
              return { v: p ? p.share_pct : null, m: b ? b.share_pct : null, col: x === ko ? '#fff' : SOFT, tip: ind + ' · ' + sly + ' ' + x + ': ' + (p ? p.share_pct : '--') + '% · 하루 ' + (p ? (p.daily_avg_krw / 1e8).toFixed(1) : '--') + '억 원\n2019: ' + (b ? b.share_pct : '--') + '%' };
            }) }], { ref: 25, unit: '%' });
        });
      } },
      { col: 6, row: '7', cls: 'more', html: function () {
        return C.live('ind:year', function () {
          var ind = indOf(), T = trendOf(ind);
          var head = P.head(ko + ' 하루 평균 관광 소비, 해마다 — ' + ind, '억 원/일 · 점선 = 2019');
          if (!T || T.error) return head + '<div class="jc-how">' + (T ? '자료를 불러오지 못했습니다.' : '불러오는 중…') + '</div>';
          var ys = []; T.forEach(function (p) { if (p.season === ko && ys.indexOf(p.season_year) < 0) ys.push(p.season_year); });
          return head + C.how('점선(2019)보다 높아도 물가(외식 +28%)를 감안하면 실제로는 제자리일 수 있습니다. 점선 막대 = 일부 달만, 또는 2026.3~ 외국인 소비 집계 급증 구간.') +
            C.yearBars(ys, function (y) {
              var p = T.filter(function (q) { return q.season_year === y && q.season === ko; })[0];
              return p ? { v: p.daily_avg_krw / 1e8, open: !p.is_complete || p.start_month >= JUMP, tip: y + ' ' + ko + ' (' + p.start_month + '~' + p.end_month + '): 하루 ' + (p.daily_avg_krw / 1e8).toFixed(1) + '억 원' + (p.vs_2019_pct != null ? '\n2019 대비 ' + C.pct(p.vs_2019_pct) : '') + (p.start_month >= JUMP ? '\n2026.3~ 외국인 소비 집계 급증 구간' : '') } : null;
            }, { fmt: function (v) { return v.toFixed(0); } });
        });
      } },
      { col: 6, row: '8', cls: 'more', html: function () {
        var items = d.indD.items.filter(function (it) { return it.index[ko] != null; }).sort(function (a, b) { return b.index[ko] - a.index[ko]; });
        var mx = Math.max.apply(null, items.map(function (it) { return it.index[ko]; }));
        return P.head('업종별 ' + ko + ' 계절 지수 — 내국인', '그 업종 1년 평균 = 100 · ' + PT()) +
          C.how('위 첫 화면은 외국인 기준입니다. 내국인은 업종 사이 차이가 훨씬 작습니다.') +
          P.hbars(items.map(function (it) { return { n: it.industry_large, v: it.index[ko], label: Math.round(it.index[ko]), on: it.index[ko] >= 100 }; }), mx * 1.05);
      } },
      { col: 6, row: '8', cls: 'more', html: function () {
        var items = d.con.items.slice().sort(function (a, b) { return b.spread - a.spread; });
        var mx = Math.max.apply(null, items.map(function (i) { return i.spread; }));
        return P.head('계절은 관광객이 만든다 — 관광객 vs 도민', 'BC카드 · 쏠림 = 가장 센 계절 − 가장 약한 계절') +
          C.how('도민의 카드 소비는 계절을 거의 타지 않습니다. 계절 차이를 만드는 건 관광객, 특히 외국인입니다.') +
          P.hbars(items.map(function (i) { return { n: i.consumer_type, v: i.spread, label: i.spread.toFixed(1), on: i.consumer_type === '외국인 관광객' }; }), mx * 1.05) +
          C.table(['구분'].concat(C.SEASONS), items.map(function (i) { return [i.consumer_type].concat(C.SEASONS.map(function (x) { return Math.round(i.index[x]); })); }));
      } },
      { col: 12, row: '9', cls: 'more', html: function () { return C.live('ai', function () { return C.aiPanel('what', ko, AIQ); }); } },
      { col: 12, row: '10', cls: 'more', html: function () {
        return '<div class="jc-note"><b>해석할 때 주의</b> · 금액은 카드 결제 기준 명목값입니다(현금·일부 해외카드 제외). · \'물가 반영\'은 제주 외식 메뉴 8개 평균 가격으로 나눈 근사치이며 숙박·교통 물가는 반영하지 못합니다. · 2019 겨울(2019.12~2020.02)에는 코로나 초기 영향이 섞여 있습니다. · 데이터랩 외국인 소비는 2026년 3월부터 약 1.8배로 뛰었는데(같은 기간 입도객 1.2배) 집계 기준 변화일 수 있어, 비교 기준 해는 2025 계절연도(2025.03~2026.02)까지로 잡았습니다.<br>출처: 한국관광 데이터랩 업종별 관광 소비(2018~), BC카드 소비자 유형별 소비(2020~), 제주관광공사 외식 가격·입도객 · API /api/spending/season/*</div>';
      } }
    );
    return tiles;
  }

  /* ── 서버가 꺼져 있을 때: 데이터 연결 예정 자리 ── */
  function fallback(s) {
    var cats = ['숙박', '음식점', '쇼핑', '교통', '레저·관광지'].map(function (n) { return { n: n, v: null }; });
    return [
      P.kpi('wallet', s.ko + ' 하루 평균 관광 소비', '--', '억 원', '카드 매출 기준', true),
      P.kpi('chart', s.ko + ' 내국인 소비 (물가 반영)', '--', '%', '2019 대비', true),
      P.kpi('users', '1인당 관광 소비', '--', '만 원', '관광 소비 ÷ 입도객', true),
      P.kpi('up', '가장 몰리는 업종', '--', '', '업종별 계절 지수', true),
      { col: 7, row: '2 / 4', cls: 'tall', html: function () {
        return P.head('업종별 계절 지수', s.ko + ' · 서버 연결 시 표시') + P.hbars(cats, 1);
      } },
      { col: 5, row: '2', html: function () { return P.head('1인당 관광 소비', '계절별') + P.empty('1인당 소비', '/api/spending/season/per-visitor'); } },
      { col: 5, row: '3', html: function () { return P.head('하루 평균 관광 소비, 해마다', '억 원/일') + P.empty('계절별 소비 추이', '/api/spending/season/trend'); } }
    ];
  }

  JejuSub.page('spend', { load: load, tiles: tiles, long: true });
})();
