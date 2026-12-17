/* 메인 대시보드(index.html) 화면 그리기 */
(function () {
  var D = JEJU, MV = D.monthlyVisitors;
  var $ = function (id) { return document.getElementById(id); };
  var use = function (n) { return '<svg class="ic"><use href="#i-' + n + '"/></svg>'; };
  var fmt = function (n) { return n.toLocaleString('ko-KR'); };

  // 차트 y좌표 (viewBox 0 0 835 230) — 값 90~130만을 y 200~50으로 변환
  var MY = MV.map(function (v) { return 200 - (v - 90) / 40 * 150; });

  // 곡선 path 생성 (Catmull-Rom → 베지어). 데이터가 바뀌면 곡선도 자동으로 바뀜
  (function drawWave() {
    var W = 835 / 12, P = MY.map(function (y, i) { return [(i + .5) * W, y]; });
    P.unshift([0, MY[0]]); P.push([835, MY[11]]);
    var d = 'M' + P[0][0] + ',' + P[0][1].toFixed(1);
    for (var i = 0; i < P.length - 1; i++) {
      var p0 = P[Math.max(i - 1, 0)], p1 = P[i], p2 = P[i + 1], p3 = P[Math.min(i + 2, P.length - 1)];
      d += ' C' + (p1[0] + (p2[0] - p0[0]) / 6).toFixed(1) + ',' + (p1[1] + (p2[1] - p0[1]) / 6).toFixed(1) +
           ' ' + (p2[0] - (p3[0] - p1[0]) / 6).toFixed(1) + ',' + (p2[1] - (p3[1] - p1[1]) / 6).toFixed(1) +
           ' ' + p2[0].toFixed(1) + ',' + p2[1].toFixed(1);
    }
    document.querySelectorAll('.wline').forEach(function (el) { el.setAttribute('d', d); });
    document.getElementById('wfill').setAttribute('d', d + ' L835,230 L0,230 Z');
  })();

  // 월별 기온·월 이름 줄 (계절과 무관 — 한 번만 그림)
  var t = '', d = '';
  for (var i = 0; i < 12; i++) {
    t += '<div class="t" style="--i:' + i + '">' + use(D.monthlyIcon[i]) + '<b>' + Math.round(D.monthlyTemp[i]) + '°</b></div>';
    d += '<span style="--i:' + i + '" data-m="' + (i + 1) + '">' + (i + 1) + '월</span>';
  }
  $('temps').innerHTML = t; $('days').innerHTML = d;

  function bandsFor(months) {
    var s = months.slice().sort(function (a, b) { return a - b; }), groups = [], g = [s[0]];
    for (var k = 1; k < s.length; k++) { if (s[k] === s[k - 1] + 1) g.push(s[k]); else { groups.push(g); g = [s[k]]; } }
    groups.push(g);
    return groups.map(function (g) {
      return '<div class="band" style="left:' + ((g[0] - 1) / 12 * 100) + '%;width:' + (g.length / 12 * 100) + '%"></div>';
    }).join('');
  }

  JejuApp.onSeason(function (key) {
    var s = D.seasons[key];
    $('chip').textContent = s.ko + ' · ' + s.range + ' 관광 날씨';
    $('h1a').textContent = s.h1[0]; $('h1b').textContent = s.h1[1];
    $('blurb').innerHTML = s.blurb;

    $('kLabel').textContent = '제주 · ' + s.ko + ' 평균';
    $('kTrend').textContent = s.vsAvg;
    $('kVis').innerHTML = s.visitors.toFixed(1) + '<i>만 명</i>';
    $('kFor').textContent = s.foreign.toFixed(1) + '%'; $('kForN').textContent = '외국인 월 ' + s.foreignN.toFixed(1) + '만';
    $('kCoast').textContent = fmt(s.coastal) + '만'; $('kIn').textContent = fmt(s.inland) + '만';

    document.querySelectorAll('.card.row').forEach(function (card, i) {
      var name = s.top[i][0], a = D.spots[name];
      card.querySelector('small').textContent = (i + 1) + '위 · ' + a[0];
      card.querySelector('strong').textContent = name;
      card.querySelector('use').setAttribute('href', '#i-' + a[1]);
      card.querySelector('b').textContent = s.top[i][1].toFixed(1) + '%';
    });

    $('bands').innerHTML = bandsFor(s.months);
    $('dots').innerHTML = s.months.map(function (m, k) {
      return '<div class="dot" style="left:' + ((m - .5) / 12 * 100) + '%;top:' + (MY[m - 1] / 230 * 100) + '%;--k:' + k + '"><span>' + MV[m - 1] + '</span></div>';
    }).join('');
    document.querySelectorAll('#days span').forEach(function (el) {
      el.classList.toggle('on', s.months.indexOf(+el.dataset.m) > -1);
    });
  });

  JejuApp.start();
})();
