/* ─────────────────────────────────────────────────────────────
   기관 브리핑 (briefing.html) — 관광 정책 담당자용 '다음 3개월 준비' (담당: 홍미경, 2026-12-23)
   · 화면: 숫자 카드 4 → ① 운영 · 인력 준비(달별 붐빔 · 날씨 위험 · 몰릴 곳 · 성수기 준비) + ② 축제 · 행사 적기(추천 달 · 1년 달력)
           → (아래로 스크롤) ④ 외국인 수요 · 안내 언어 ⑤ 요일별 붐빔 ⑥ 야간 관광 (2026-12-23)
   · 데이터: /api/briefing (backend/app/routers/briefing.py — 예측 · 평소 대비 붐빔 · 평년 날씨 · 행사 적합도 계산)
             /api/season/spots (계절별 검색 상위 관광지 → '사람이 몰릴 곳')
   · 계절 버튼: 아래 1년 달력에서 그 계절의 달을 강조 (브리핑 숫자는 계절과 상관없이 '오늘 기준 다음 3개월')
   · 인력 '몇 명'은 계산하지 않음 (자료 없음) → '평소 대비 붐빔 %'로 판단 근거만
   · 서버가 꺼져 있으면 data 가 null → 안내 문구만 (예시값 저장본에 /api/briefing 이 들어가면 그 값으로 그려짐)
   ───────────────────────────────────────────────────────────── */
(function () {
  var P = JejuSub.parts, use = P.use, fmt = P.fmt, f1 = P.f1, sgn = P.sgn;
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); };
  var M = function (ym) { return +ym.slice(5) + '월'; };
  var YM = function (ym) { return ym.slice(0, 4) + '.' + ym.slice(5); };
  var RISK_ICON = { wind: 'wave', rain: 'rain', heat: 'sun', cold: 'snow' };
  var KIND = { outdoor: '야외', indoor: '실내 · 야간', busy: '이미 붐빔' };

  // 상단 바: 이 페이지 버튼을 '지금 페이지'로 표시
  var me = document.querySelector('.brief-link');
  if (me) me.setAttribute('aria-current', 'page');

  var cache = null;
  function load() {
    if (cache) return cache;
    cache = JejuAPI.get('/api/briefing').then(function (b) {
      // 다음 3개월에 나오는 계절마다 검색 상위 3곳 (겨울 · 봄 …)
      var seasons = b.months.map(function (m) { return m.season; }).filter(function (s, i, a) { return a.indexOf(s) === i; });
      return Promise.all(seasons.map(function (ko) {
        return JejuAPI.get('/api/season/spots', { season: ko, limit: 3 })
          .then(function (r) { return r.seasons[ko].top; }, function () { return []; });
      })).then(function (tops) {
        b.spots = {};
        seasons.forEach(function (ko, i) { b.spots[ko] = tops[i]; });
        return b;
      });
    });
    cache.catch(function () { cache = null; });   // 실패하면 다음에 다시 시도
    return cache;
  }

  /* ── 숫자 카드 4개 ── */
  function kpis(b) {
    var ms = b.months, sum = ms.reduce(function (a, m) { return a + m.predicted; }, 0);
    var acc = ms.map(function (m) { return m.accuracy_pct; });
    var top = ms.slice().sort(function (a, c) { return c.vs_usual_pct - a.vs_usual_pct; })[0];
    var risky = ms.filter(function (m) { return m.risks.length; });
    var kinds = []; risky.forEach(function (m) { m.risks.forEach(function (r) { if (kinds.indexOf(r.label.split(' (')[0]) < 0) kinds.push(r.label.split(' (')[0]); }); });
    var pick = b.festival_pick;
    return [
      P.kpi('users', '다음 3개월 입도객 (예측)', f1(sum / 10000), '만 명',
        YM(ms[0].year_month) + ' – ' + YM(ms[ms.length - 1].year_month) + ' · 정확도 ' + Math.round(Math.min.apply(null, acc)) + '~' + Math.round(Math.max.apply(null, acc)) + '%'),
      P.kpi('up', '가장 붐빌 달', M(top.year_month), esc(top.level),
        '하루 ' + fmt(top.daily_avg) + '명 · 평소 대비 ' + sgn(top.vs_usual_pct) + '%'),
      P.kpi('info', '날씨 위험', risky.length ? esc(kinds.join(' · ')) : '없음', '',
        risky.length ? risky.map(function (m) { return M(m.year_month); }).join(' · ') + ' 평년 기준 · 안전 안내 준비' : '다음 3개월 평년 날씨 무난'),
      P.kpi('cal', '행사 추천 달', pick ? M(pick.year_month) : '없음', pick ? esc(KIND[pick.kind]) : '',
        pick ? '관광객 ' + sgn(pick.crowd_pct) + '% · 비 ' + f1(pick.rain_days) + '일 · ' + f1(pick.temp_c) + '℃' : '다음 3개월은 이미 붐비는 달')
    ];
  }

  /* ── ① 운영 · 인력 준비 ── */
  function opsTile(b) {
    var max = Math.max.apply(null, b.months.map(function (m) { return m.daily_avg; }).concat([b.usual_daily])) * 1.15;
    var usualAt = b.usual_daily / max * 100;
    var rows = b.months.map(function (m, k) {
      var spots = (b.spots[m.season] || []).map(function (t) { return esc(t.name) + '<em>' + esc(t.region_name) + '</em>'; }).join(' · ');
      var risks = m.risks.map(function (r) { return '<span class="bf-tag warn">' + use(RISK_ICON[r.kind] || 'info') + esc(r.label) + '</span>'; }).join('');
      return '<div class="bf-m">' +
        '<div class="bf-mh"><b>' + M(m.year_month) + '</b><small>' + esc(m.season) + '</small></div>' +
        '<div class="bf-mbar"><span class="tr"><i style="width:' + (m.daily_avg / max * 100) + '%;--k:' + k + '"></i><u style="left:' + usualAt + '%" title="평소"></u></span>' +
          '<span class="bf-num">하루 <b>' + fmt(m.daily_avg) + '</b>명</span>' +
          '<span class="bf-lv lv-' + (m.level === '붐빔' ? 'hi' : m.level === '한산' ? 'lo' : 'mid') + '">' + esc(m.level) + ' ' + sgn(m.vs_usual_pct) + '%</span></div>' +
        '<div class="bf-mi">' + risks +
          (m.festival ? '<span class="bf-tag k-' + m.festival.kind + '">' + use('cal') + esc(m.festival.label) + '</span>' : '') +
          '<span class="bf-tag soft">작년 대비 ' + (m.yoy_pct == null ? '--' : sgn(m.yoy_pct) + '%') + '</span></div>' +
        (spots ? '<div class="bf-sp">' + use('pin') + '몰릴 곳 ' + spots + '</div>' : '') +
      '</div>';
    }).join('');
    var pk = b.peak;
    var prep = pk ? '<div class="bf-prep">' + use('arrow') + '<span><b>' + M(pk.year_month) + '부터 성수기</b> (평소 ' + sgn(pk.crowd_pct) + '%) → 안내 · 안전 · 청소 인력 준비는 <b>' + M(pk.prepare_by) + '까지</b></span></div>' : '';
    return { col: 7, row: '2 / 4', cls: 'bf-ops', html: function () {
      return P.head('① 운영 · 인력 준비 — 얼마나 붐빌까', '막대 = 예측 하루 평균 · 흰 선 = 평소(' + esc(b.usual_years) + ' ' + fmt(b.usual_daily) + '명)') +
        '<div class="bf-ms">' + rows + '</div>' + prep;
    } };
  }

  /* ── ② 축제 · 행사 적기 ── */
  function festTile(b, s) {
    var p = b.festival_pick, cal = b.festival_calendar;
    var next = b.months.map(function (m) { return +m.year_month.slice(5); });
    var lim = Math.max.apply(null, cal.map(function (c) { return Math.abs(c.crowd_pct); })) || 1;
    var box = p ? '<div class="bf-pick">' +
      '<small>다음 3개월 중 추천</small>' +
      '<div class="bf-big">' + M(p.year_month) + '<i>' + esc(KIND[p.kind]) + ' 행사</i></div>' +
      '<div class="bf-kv"><div><b>' + sgn(p.crowd_pct) + '%</b>관광객 (연평균 대비)</div><div><b>' + f1(p.rain_days) + '일</b>비 온 날</div><div><b>' + f1(p.temp_c) + '℃</b>평균 기온</div></div>' +
      '</div>' : '<div class="bf-pick"><small>다음 3개월은 이미 붐비는 달 — 행사로 분산할 필요가 적음</small></div>';
    var cols = cal.map(function (c) {
      var h = Math.abs(c.crowd_pct) / lim * 50;
      var on = s.months.indexOf(c.month) > -1, nx = next.indexOf(c.month) > -1;
      return '<div class="bf-c k-' + c.kind + (on ? ' on' : '') + (nx ? ' nx' : '') + '" title="' + c.month + '월 · ' + esc(c.label) + ' · 관광객 ' + sgn(c.crowd_pct) + '% · 비 ' + f1(c.rain_days) + '일 · ' + f1(c.temp_c) + '℃">' +
        '<span class="bar"><i style="' + (c.crowd_pct >= 0 ? 'bottom:50%' : 'top:50%') + ';height:' + h + '%"></i></span>' +
        '<b>' + c.month + '</b></div>';
    }).join('');
    return { col: 5, row: '2 / 4', cls: 'bf-fest', html: function () {
      return P.head('② 축제 · 행사 적기 — 분산 효과 + 날씨', '최근 3년 · 계절 버튼 = 그 계절 달 강조') + box +
        '<div class="bf-cal">' + cols + '</div>' +
        '<div class="bf-lg"><span class="k-outdoor"><i></i>야외 추천</span><span class="k-indoor"><i></i>실내 · 야간</span><span class="k-busy"><i></i>이미 붐빔</span><span class="nxl"><i></i>다음 3개월</span></div>' +
        '<p class="bf-rule">막대 = 그 달 관광객이 1년 평균보다 많은(위) · 적은(아래) 정도. 적은 달에 행사를 열면 관광객이 분산됩니다. 야외 = 비 온 날 11.5일 미만 · 10~25℃ · 폭염 1일 미만.</p>';
    } };
  }

  /* ── ④ 외국인 수요 · 안내 언어 ── */
  function foreignTile(b) {
    var f = b.foreign;
    var rows = f.months.map(function (m) {
      var top = m.top_countries.slice(0, 3).map(function (c) { return esc(c.country) + ' ' + Math.round(c.share_pct) + '%'; }).join(' · ');
      return '<div class="bf-line"><b>' + M(m.year_month) + '</b><span>하루 <strong>' + fmt(m.daily_avg) + '</strong>명 · 전체의 ' + f1(m.share_of_total_pct) + '%' +
        (m.yoy_pct == null ? '' : ' · 작년 ' + sgn(m.yoy_pct) + '%') + '<em>' + top + '</em></span></div>';
    }).join('');
    var langs = f.languages.slice(0, 5).map(function (l, i) { return { n: l.language, v: l.share_pct, label: f1(l.share_pct), on: i === 0 }; });
    return { col: 4, row: '4', cls: 'bf-more', html: function () {
      return P.head('④ 외국인 수요 · 안내 언어', '같은 달 최근 3년 국적 비중') + rows +
        '<div class="bf-sub">안내 언어 (다음 3개월 외국인 중 %)</div>' + P.hbars(langs, Math.max.apply(null, langs.map(function (l) { return l.v; })), '%') +
        '<p class="bf-rule">통역 · 안내소 · 외국어 안내물을 이 비중으로 준비하세요. 국적 \'기타\'는 영어로 셈.</p>';
    } };
  }

  /* ── ⑤ 요일별 붐빔 ── */
  function weekTile(b) {
    var w = b.weekdays, lim = Math.max.apply(null, w.overall.map(function (x) { return Math.abs(x.pct); })) || 1;
    var cols = w.overall.map(function (x) {
      var h = Math.abs(x.pct) / lim * 48, wk = x.weekday === '토' || x.weekday === '일' || x.weekday === '금';
      return '<div class="bf-w' + (wk ? ' we' : '') + (x.pct >= 0 ? ' up' : ' dn') + '" title="' + x.weekday + '요일 하루 평균 ' + fmt(x.avg) + '명">' +
        '<em>' + sgn(x.pct) + '%</em><span class="bar"><i style="' + (x.pct >= 0 ? 'bottom:50%' : 'top:50%') + ';height:' + h + '%"></i></span><b>' + x.weekday + '</b></div>';
    }).join('');
    var lines = w.months.map(function (m) {
      return '<div class="bf-line"><b>' + M(m.year_month) + '</b><span>가장 붐빔 <strong>' + m.busiest + '</strong> ' + sgn(m.busiest_pct) + '% · 가장 한산 <strong>' + m.quietest + '</strong> ' + sgn(m.quietest_pct) + '%</span></div>';
    }).join('');
    return { col: 4, row: '4', cls: 'bf-more', html: function () {
      return P.head('⑤ 요일별 붐빔', '같은 달 최근 3년 ' + w.days + '일 · 하루 평균 대비') +
        '<div class="bf-week">' + cols + '</div>' + lines +
        '<p class="bf-rule">금 · 토 · 일이 월 ~ 목보다 <b>' + (w.weekend_gap_pct == null ? '--' : sgn(w.weekend_gap_pct)) + '%p</b> 붐빔 → 주말에 안내 · 안전 인력을 더 두고, 가장 한산한 요일에 교육 · 휴무를 배치하세요. (입도객 = 그날 제주에 들어온 사람)</p>';
    } };
  }

  /* ── ⑥ 야간 관광 ── */
  function nightTile(b) {
    var n = b.night;
    var lines = n.months.map(function (m) {
      return '<div class="bf-line"><b>' + M(m.year_month) + '</b><span>야간 방문객 1년 평균 대비 <strong>' + (m.vs_year_pct == null ? '--' : sgn(m.vs_year_pct) + '%') + '</strong>' +
        ' · 관광객 소비 중 야간 ' + (m.spending_ratio_pct == null ? '--' : f1(m.spending_ratio_pct) + '%') + '</span></div>';
    }).join('');
    var reg = ['내국인', '외국인'].filter(function (k) { return n.regions[k]; }).map(function (k) {
      return '<div class="bf-kvl"><small>' + k + ' 야간 방문 많은 동네</small><span>' + n.regions[k].map(function (r) { return esc(r.region_name) + ' <em>' + Math.round(r.night_ratio_pct) + '%</em>'; }).join(' · ') + '</span></div>';
    }).join('');
    var indoor = b.months.filter(function (m) { return m.festival && m.festival.kind === 'indoor'; }).map(function (m) { return M(m.year_month); });
    var places = n.places.map(function (p) { return '<span class="bf-tag">' + use('pin') + esc(p.name) + '</span>'; }).join('');
    return { col: 4, row: '4', cls: 'bf-more', html: function () {
      return P.head('⑥ 야간 관광', '동네 · 장소 기간 ' + esc(n.regions_period || '')) + lines + reg +
        '<div class="bf-sub">' + (indoor.length ? indoor.join(' · ') + ' 실내 · 야간 행사 후보 장소' : '야간 인기 장소 (숙박 제외)') + '</div>' +
        '<div class="bf-tags">' + places + '</div>' +
        '<p class="bf-rule">관광객 소비의 약 ' + (n.spending_ratio_year_pct == null ? '--' : Math.round(n.spending_ratio_year_pct)) + '%가 밤에 일어납니다. 동네 % = 그 동네 방문 중 야간 비율.</p>';
    } };
  }

  function offline() {
    return [{ col: 12, row: '1 / 4', html: function () {
      return '<div class="empty"><b>서버에 연결되지 않아 브리핑을 만들 수 없습니다</b><span>잠시 뒤 다시 시도해 주세요.</span></div>';
    } }];
  }

  JejuSub.page('briefing', {
    load: load,
    long: true,   // 첫 화면(1~3줄)은 그대로, ④ ⑤ ⑥ 은 유리 박스 안에서 아래로 스크롤
    tiles: function (s, b) {
      if (!b) return offline();
      var meta = document.getElementById('briefMeta');
      if (meta) meta.innerHTML = '오늘 ' + esc(b.today.replace(/-/g, '.')) + ' 기준 다음 3개월<br>자료 ' + esc(YM(b.base_month)) + '까지 · 평소 = ' + esc(b.usual_years) + ' 하루 평균';
      var t = kpis(b).concat([opsTile(b), festTile(b, s)]);
      if (b.foreign) t.push(foreignTile(b));
      if (b.weekdays) t.push(weekTile(b));
      if (b.night) t.push(nightTile(b));
      return t;
    }
  });
})();
