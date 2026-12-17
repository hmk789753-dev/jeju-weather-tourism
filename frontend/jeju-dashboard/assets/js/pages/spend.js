/* ─────────────────────────────────────────────────────────────
   무에 쓰젠 (spend.html) — 무엇에 쓰나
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
  var D = JEJU, P = JejuSub.parts;
  var VT = '외국인';         // 업종별 지수를 볼 방문객 구분 (와이어프레임 기본값)
  var JUMP = '2026-03';      // 이 달부터 외국인 소비 집계가 급증 → 비교에서 뺌

  function load() {
    // 계절과 상관없이 4계절이 모두 들어 있는 API → 처음 한 번만 부르고 이후엔 기억한 값 사용
    return Promise.all([
      JejuAPI.get('/api/spending/season/trend'),
      JejuAPI.get('/api/spending/season/decompose'),
      JejuAPI.get('/api/spending/season/per-visitor'),
      JejuAPI.get('/api/spending/season', { visitor_type: VT })
    ]).then(function (r) {
      return { trend: r[0], dec: r[1], per: r[2], ind: r[3] };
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

    return [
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
        return P.head('업종별 ' + ko + ' 계절 지수 — ' + VT, '그 업종 1년 평균 = 100 · 최근 3년') + P.hbars(inds.map(function (it) {
          return { n: it.industry_large, v: it.index[ko], label: Math.round(it.index[ko]), on: it.index[ko] >= 100 };
        }), iMax * 1.05);
      } },
      { col: 5, row: '2', html: function () {
        return P.head('1인당 관광 소비 · 내국인', '최근 3년 계절 평균 · 만 원') + P.hbars(perBy.map(function (x) {
          return { n: x.season, v: x.domestic_krw, label: man(x.domestic_krw), on: x.season === ko };
        }), perMax * 1.05);
      } },
      { col: 5, row: '3', html: function () {
        return P.head(ko + ' 하루 평균 관광 소비, 해마다', '억 원/일 · 2020–22 코로나') + P.vbars(T.map(function (p) {
          return { n: "'" + String(p.season_year).slice(2), v: p.daily_avg_krw, label: (p.daily_avg_krw / 1e8).toFixed(0), on: p === lp };
        }));
      } }
    ];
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

  JejuSub.page('spend', { load: load, tiles: tiles });
})();
