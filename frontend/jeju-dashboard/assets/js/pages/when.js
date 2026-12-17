/* ─────────────────────────────────────────────────────────────
   언제 왔섬 (when.html) — 월별·계절별 입도객
   · 데이터: 팀 백엔드 /api/season/*  (backend/app/routers/season_trend.py, 명세 docs/04_API_명세.md)
       /when            월별 입도객 (dom 내국인 · fgn 외국인)
       /recovery        Q2 코로나 전 대비 계절별 회복률 (4계절 모두)
       /offpeak         Q1 가장 붐비는 달 ÷ 가장 한산한 달
       /weather-impact  Q11 날씨가 나쁜 날 입도객 (같은 연·월·요일 평균 대비 %)
   · 서버가 꺼져 있으면 data 가 null → 아래 fallback() 이 data.js 예시값으로 그림
   ───────────────────────────────────────────────────────────── */
(function () {
  var D = JEJU, P = JejuSub.parts;

  function load(key) {
    var ko = JejuAPI.ko(key);
    return Promise.all([
      JejuAPI.get('/api/season/when', { season: ko }),
      JejuAPI.get('/api/season/recovery'),
      JejuAPI.get('/api/season/offpeak'),
      JejuAPI.get('/api/season/weather-impact', { season: ko })
    ]).then(function (r) {
      return { when: r[0], recovery: r[1], offpeak: r[2], impact: r[3] };
    });
  }

  /* ── API 데이터로 그리기 ── */
  function tiles(s, d) {
    if (!d) return fallback(s);

    var rec = d.recovery.seasons.filter(function (x) { return x.season === s.ko; })[0];
    var slowest = d.recovery.slowest === s.ko;
    var off = d.offpeak, rain = d.impact.conditions.filter(function (x) { return x.condition === 'heavy_rain'; })[0];
    var y0 = d.when.recent[0], y1 = d.when.recent[1];

    // 최근 3년 1~12월 월평균 입도객(만 명)
    var sum = [], cnt = [];
    d.when.monthly.forEach(function (r) {
      var y = +r.ym.slice(0, 4), m = +r.ym.slice(5) - 1;
      if (y < y0 || y > y1) return;
      sum[m] = (sum[m] || 0) + r.dom + r.fgn; cnt[m] = (cnt[m] || 0) + 1;
    });
    var MV = sum.map(function (v, i) { return v / cnt[i] / 10000; });

    // 계절 순서대로 회복률 결과 정리 (API는 회복률 낮은 순으로 줌)
    var bySeason = D.seasonOrder.map(function (k) {
      var ko = D.seasons[k].ko;
      return d.recovery.seasons.filter(function (x) { return x.season === ko; })[0];
    });
    var maxPd = Math.max.apply(null, bySeason.map(function (x) { return x.per_day; }));

    return [
      P.kpi('users', s.ko + ' 1일 평균 입도객', P.fmt(rec.per_day), '명',
        rec.latest_season_year + ' ' + s.ko + ' · 전년 대비 ' + (rec.vs_prev_pct == null ? '--' : P.sgn(rec.vs_prev_pct) + '%')),
      P.kpi('up', '코로나 전 대비 회복률', P.f1(rec.recovery_pct), '%',
        rec.base_season_year + ' ' + s.ko + ' = 100' + (slowest ? ' · 4계절 중 가장 느림' : '')),
      P.kpi('chart', '붐비는 달 ÷ 한산한 달', off.latest.peak_low_ratio.toFixed(2), '배',
        off.latest.year + '년 · ' + off.base.year + '년엔 ' + off.base.peak_low_ratio.toFixed(2) + '배'),
      rain && rain.days > 0
        ? P.kpi('rain', '큰비(30mm↑) 온 날 입도객', P.sgn(rain.vs_expected_pct), '%',
            s.ko + ' ' + rain.days + '일 · 평소 대비' + (rain.days < 10 ? ' · 참고만' : ''))
        : P.kpi('rain', '큰비(30mm↑) 온 날 입도객', '--', '', s.ko + '엔 해당 날 없음', true),

      { col: 8, row: '2 / 4', cls: 'tall', html: function () {
        return P.head('월별 입도객', y0 + '–' + y1 + ' 월평균 · 만 명 · ' + s.ko + ' 강조') + P.vbars(MV.map(function (v, i) {
          return { n: (i + 1) + '월', v: v, label: P.f1(v), on: s.months.indexOf(i + 1) > -1 };
        }));
      } },
      { col: 4, row: '2', html: function () {
        return P.head('계절별 1일 평균 입도객', '가장 최근 계절 · 만 명') + P.hbars(bySeason.map(function (x) {
          return { n: x.season + ' (' + x.latest_season_year + ')', v: x.per_day, label: (x.per_day / 10000).toFixed(2), on: x.season === s.ko };
        }), maxPd * 1.05);
      } },
      { col: 4, row: '3', html: function () {
        return P.head(s.ko + ' 1일 평균 추이', '계절연도별 · 만 명 · 2020–22 코로나') + P.vbars(rec.series.map(function (x) {
          return { n: "'" + String(x.season_year).slice(2), v: x.per_day, label: (x.per_day / 10000).toFixed(1), on: x.season_year === rec.latest_season_year };
        }));
      } }
    ];
  }

  /* ── 서버가 꺼져 있을 때: data.js 예시값 ── */
  function fallback(s) {
    var MV = D.monthlyVisitors, max = Math.max.apply(null, MV), min = Math.min.apply(null, MV);
    return [
      P.kpi('users', s.ko + ' 월평균 입도객', P.f1(s.visitors), '만 명', '연평균 대비 ' + s.vsAvg),
      P.kpi('up', '가장 많이 오는 달', (MV.indexOf(max) + 1) + '월', '', '월평균 ' + max + '만 명'),
      P.kpi('cal', '가장 적게 오는 달', (MV.indexOf(min) + 1) + '월', '', '월평균 ' + min + '만 명'),
      P.kpi('chart', '많은 달 – 적은 달 차이', P.f1(max - min), '만 명', '최다 월과 최소 월 비교'),
      { col: 8, row: '2 / 4', cls: 'tall', html: function () {
        return P.head('월별 입도객', '1–12월 월평균 · 만 명 · ' + s.ko + ' 강조') + P.vbars(MV.map(function (v, i) {
          return { n: (i + 1) + '월', v: v, on: s.months.indexOf(i + 1) > -1 };
        }));
      } },
      { col: 4, row: '2', html: function () {
        return P.head('계절별 월평균 입도객', '만 명') + P.hbars(P.seasonRows(s, function (x) { return x.visitors; }), 125);
      } },
      { col: 4, row: '3', html: function () { return P.head('연도별 입도객 추이', '2018–2026') + P.empty('연도별 합계', '/api/season/recovery'); } }
    ];
  }

  JejuSub.page('when', { load: load, tiles: tiles });
})();
