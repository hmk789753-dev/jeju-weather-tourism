/* ─────────────────────────────────────────────────────────────
   팀 백엔드(FastAPI) 부르기 — 모든 페이지 공통
   · 서버 주소: 기본 http://127.0.0.1:8000
     다른 주소를 쓰려면 페이지 주소 뒤에 ?api=http://주소:포트 를 붙임 — 단, 아래 ALLOW 목록에 있는 주소만
     (2026-12-22 강사 피드백 4-6: 링크 하나로 다른 서버의 값을 화면에 넣지 못하게. 팀원 PC로 시연하면 그 주소를 ALLOW에 추가)
   · 사용법:  JejuAPI.get('/api/season/when', { season: JejuAPI.ko('spring') }).then(function (data) { ... })
   · 같은 주소는 한 번만 부르고 결과를 기억함(계절 버튼을 다시 눌러도 바로 그려짐)
   · 서버가 꺼져 있거나 8초 안에 답이 없으면 실패(catch) → 페이지는 JejuAPI.why(err) 문구만 보여 줌
     (2026-12-22 강사 피드백 2-1·2-2: 주소·파일 이름을 보이지 않고, 예시값을 실제 값처럼 그리지 않음)
   ───────────────────────────────────────────────────────────── */
window.JejuAPI = (function () {
  var ALLOW = ['http://127.0.0.1:8000', 'http://localhost:8000',
               'http://127.0.0.1:9'];   // :9 = 일부러 꺼진 주소 (서버가 꺼졌을 때 안내 화면 확인용)
  var asked = (new URLSearchParams(location.search).get('api') || '').replace(/\/$/, '');
  var BASE = ALLOW.indexOf(asked) >= 0 ? asked : ALLOW[0];
  var TIMEOUT_MS = 8000;
  var cache = {};

  /* 상단 기간 달력(period.js)에서 기간을 골랐으면, 기간을 받는 API에 자동으로 붙임
     · 이미 start·end 를 직접 준 호출(예: 2019 비교용)은 그대로 둠
     · 아래 목록에 없는 API(크루즈·물가 분해·AI 해설 등)는 기간과 상관없이 기본값
     · /api/spending/season/consumer(BC카드)는 자료가 2020년부터라 기간을 붙이지 않음 (2018~19를 고르면 비어 버림) */
  var PERIOD_API = /^\/api\/(season\/(summary|when|where|region|region-change|spots|center-spots|weather-impact|weather-kind|card-region|insight(\/(when|where))?)|visitors\/season\/(trend|segments)|spending\/season(\/(trend|per-visitor|consumer))?)$/;   // 2026-12-17 최글라라: attractions·consumer 추가 (빠져 있어 늘 최근 3년으로 나오던 문제) · 2026-12-21: center-spots·weather-kind 추가, 없어진 recovery·attractions 뺌
  function withPeriod(path, params) {
    var r = window.JejuPeriod && JejuPeriod.range;
    if (!r) return params;
    var p = {};
    Object.keys(params || {}).forEach(function (k) { p[k] = params[k]; });
    if (PERIOD_API.test(path) && p.start == null && p.end == null) { p.start = r.start; p.end = r.end; }
    if (path === '/api/season/offpeak' && p.start_year == null) { p.start_year = +r.start.slice(0, 4); p.end_year = Math.min(2026, +r.end.slice(0, 4)); }
    return p;
  }

  function url(path, params) {
    params = withPeriod(path, params);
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

  // 화면에 보여 줄 실패 이유: 백엔드가 준 짧은 문구 → 없으면(연결 안 됨) 서버 안내
  var OFF = '현재 서버가 켜져 있지 않습니다. 잠시 후 다시 이용해 주세요.';
  function why(err) {
    if (err && typeof err.detail === 'string' && err.detail) return err.detail;
    return !err || !err.status || err.status === 503 ? OFF : '자료를 불러오지 못했습니다. 잠시 후 다시 이용해 주세요.';
  }

  return {
    base: BASE,
    get: get,
    OFF: OFF,
    why: why,
    // 대시보드 계절 키 → API 계절 이름 (spring → 봄)
    ko: function (key) { return JEJU.seasons[key].ko; }
  };
})();
