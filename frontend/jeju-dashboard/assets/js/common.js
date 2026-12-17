/* ─────────────────────────────────────────────────────────────
   공통 동작 (모든 페이지)
   · 기본 계절 = 오늘 날짜의 계절 (3–5 봄 / 6–8 여름 / 9–11 가을 / 12–2 겨울)
   · 주소에 ?season=summer 가 있으면 그 계절로 시작
   · 상단 메뉴로 이동할 때 지금 고른 계절(과 기간 달력의 기간, period.js)을 주소에 실어 보냄
   · 각 페이지는 JejuApp.onSeason(function(key, animate){...}) 로 화면을 그림
   ───────────────────────────────────────────────────────────── */
window.JejuApp = (function () {
  var stage = document.getElementById('stage');
  var listeners = [];
  var current = null;

  function todaySeason() {
    var m = new Date().getMonth() + 1;
    return m >= 3 && m <= 5 ? 'spring' : m >= 6 && m <= 8 ? 'summer' : m >= 9 && m <= 11 ? 'autumn' : 'winter';
  }

  function syncLinks(key) {
    document.querySelectorAll('[data-keep-season]').forEach(function (a) {
      var base = a.getAttribute('href').split('?')[0];
      a.setAttribute('href', base + '?season=' + key + (window.JejuPeriod ? JejuPeriod.query() : ''));
    });
  }

  function set(key, animate) {
    if (!JEJU.seasons[key] || key === current) return;
    current = key;
    stage.dataset.season = key;
    document.querySelectorAll('.bg').forEach(function (b) { b.classList.toggle('on', b.dataset.s === key); });
    document.querySelectorAll('.seg button').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.season === key); });
    syncLinks(key);
    listeners.forEach(function (fn) { fn(key, animate); });
    if (animate) { stage.classList.remove('intro', 'swap'); void stage.offsetWidth; stage.classList.add('swap'); }
  }

  document.querySelectorAll('.seg button').forEach(function (b) {
    b.addEventListener('click', function () { set(b.dataset.season, true); });
  });

  // 현재 페이지 메뉴 표시
  var page = document.body.dataset.page;
  document.querySelectorAll('.nav a').forEach(function (a) {
    if (a.dataset.page === page) a.setAttribute('aria-current', 'page');
  });

  var q = new URLSearchParams(location.search).get('season');
  var start = JEJU.seasons[q] ? q : todaySeason();

  return {
    onSeason: function (fn) { listeners.push(fn); },
    start: function () { set(start, false); },
    get season() { return current; },
    todaySeason: todaySeason
  };
})();
