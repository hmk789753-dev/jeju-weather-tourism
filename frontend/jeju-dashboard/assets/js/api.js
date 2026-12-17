/* ─────────────────────────────────────────────────────────────
   팀 백엔드(FastAPI) 부르기 — 모든 페이지 공통
   · 서버 주소: 기본 http://127.0.0.1:8000
     다른 주소를 쓰려면 페이지 주소 뒤에 ?api=http://주소:포트 를 붙임
   · 사용법:  JejuAPI.get('/api/season/when', { season: JejuAPI.ko('spring') }).then(function (data) { ... })
   · 같은 주소는 한 번만 부르고 결과를 기억함(계절 버튼을 다시 눌러도 바로 그려짐)
   · 서버가 꺼져 있거나 8초 안에 답이 없으면 실패(catch) → 페이지는 data.js 예시값으로 그림
   ───────────────────────────────────────────────────────────── */
window.JejuAPI = (function () {
  var BASE = (new URLSearchParams(location.search).get('api') || 'http://127.0.0.1:8000').replace(/\/$/, '');
  var TIMEOUT_MS = 8000;
  var cache = {};

  function url(path, params) {
    var q = new URLSearchParams();
    Object.keys(params || {}).forEach(function (k) {
      if (params[k] != null) q.append(k, params[k]);
    });
    var s = q.toString();
    return BASE + path + (s ? '?' + s : '');
  }

  // opt.timeout: 기다릴 시간(ms). AI 해설처럼 오래 걸리는 요청만 늘려서 씀
  function get(path, params, opt) {
    var u = url(path, params);
    if (!cache[u]) {
      var ctrl = new AbortController();
      var timer = setTimeout(function () { ctrl.abort(); }, (opt && opt.timeout) || TIMEOUT_MS);
      cache[u] = fetch(u, { signal: ctrl.signal })
        .then(function (res) {
          if (!res.ok) {
            // 서버가 준 이유(detail)를 오류에 담아 둠 (예: AI 토큰이 비어 있음)
            return res.json().catch(function () { return {}; }).then(function (b) {
              var e = new Error(res.status + ' ' + u); e.status = res.status; e.detail = b && b.detail; throw e;
            });
          }
          return res.json();
        })
        .finally(function () { clearTimeout(timer); })
        .catch(function (err) {
          delete cache[u]; // 실패한 요청은 기억하지 않음 → 다음에 다시 시도
          throw err;
        });
    }
    return cache[u];
  }

  return {
    base: BASE,
    get: get,
    // 대시보드 계절 키 → API 계절 이름 (spring → 봄)
    ko: function (key) { return JEJU.seasons[key].ko; }
  };
})();
