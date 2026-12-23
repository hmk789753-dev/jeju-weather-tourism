/* ─────────────────────────────────────────────────────────────
   팀 백엔드(FastAPI) 부르기 — 모든 페이지 공통
   · 서버 주소: 기본 http://127.0.0.1:8000
     다른 주소를 쓰려면 페이지 주소 뒤에 ?api=http://주소:포트 를 붙임 — 단, 아래 ALLOW 목록에 있는 주소만
     (2026-12-22 강사 피드백 4-6: 링크 하나로 다른 서버의 값을 화면에 넣지 못하게. 팀원 PC로 시연하면 그 주소를 ALLOW에 추가)
   · 사용법:  JejuAPI.get('/api/season/when', { season: JejuAPI.ko('spring') }).then(function (data) { ... })
   · 같은 주소는 한 번만 부르고 결과를 기억함(계절 버튼을 다시 눌러도 바로 그려짐)
   · 서버가 꺼져 있거나 8초 안에 답이 없거나 5xx 오류면 → api_example.js(저장해 둔 API 응답)에서 같은 주소의 값을 대신 돌려줌
     (2026-12-22 팀 결정: 오류가 나면 모든 페이지에 예시값). 이때 <html class="api-demo"> 가 붙어 아래 출처 줄은 숨김 (base.css)
     DB가 꺼졌다는 답(503)을 한 번 받으면 나머지 요청은 기다리지 않고 바로 저장본을 씀 → 3초씩 여러 번 쌓이지 않음 (2026-12-23)
     저장본에 없는 주소면 실패(catch) → 페이지는 data.js 예시값으로 그림. 저장본 다시 만들기: frontend/tools/make_api_example.py
     저장본은 기본 기간(최근 3년) 값뿐 → 달력에서 다른 기간을 골랐으면 기간을 빼고 기본 기간으로 다시 열고,
     기간 버튼 아래에 '저장된 예시값 (기간)'을 표시 (12-23 리뷰: 고른 기간 글자와 숫자가 어긋나지 않게)
   ───────────────────────────────────────────────────────────── */
window.JejuAPI = (function () {
  var ALLOW = ['http://127.0.0.1:8000', 'http://localhost:8000',
               'http://127.0.0.1:9'];   // :9 = 일부러 꺼진 주소 (서버가 꺼졌을 때 예시값 화면 확인용)
  var asked = (new URLSearchParams(location.search).get('api') || '').replace(/\/$/, '');
  var BASE = ALLOW.indexOf(asked) >= 0 ? asked : ALLOW[0];
  var TIMEOUT_MS = 8000;
  var cache = {};
  var AI_PATH = /\/insights?(\/|$)/;   // AI 해설 주소. AI가 안 될 때도 503 이라 'DB 꺼짐'으로 보지 않음
  var DB_OFF = '현재 서버가 켜져 있지 않습니다. 잠시 후 다시 이용해 주세요.';   // 서버가 DB 꺼짐일 때 주는 문구 (backend/app/logging_setup.py DB_UNAVAILABLE 과 같아야 함)
  var DOWN_MS = 30000;                 // DB가 꺼졌다고 보고 바로 저장본을 쓰는 시간. 지나면 다시 물어봄 (DB가 켜지면 실제 값으로 돌아오게)
  var DOWN_KEY = 'jeju-db-down';       // 메뉴를 옮기거나 화면이 다시 열려도 같은 탭이면 이어서 앎 (새로고침하면 바로 다시 물어봄)
  var downUntil = 0, downErr = null;
  try {
    var nav = performance.getEntriesByType('navigation')[0], keep = JSON.parse(sessionStorage.getItem(DOWN_KEY) || 'null');
    if (keep && keep.base === BASE && !(nav && nav.type === 'reload')) { downUntil = keep.until; downErr = new Error('503'); downErr.status = 503; }
  } catch (e) { /* 저장소를 못 쓰면 화면마다 새로 확인 */ }
  var waiting = {};                    // 답을 기다리는 DB 요청 (주소 → AbortController)
  var demo = false;   // 예시값(api_example.js)을 한 번이라도 썼는지
  var DEMO_PERIOD = '2023.03–2026.02';   // 저장본의 기간 = period.js 기본 기간 (make_api_example.py 가 기본 기간으로 저장)
  var PERIOD_KEYS = ['from', 'to', 'd1', 'd2', 'm1', 'm2'];   // period.js 가 주소에 남기는 기간

  /* 예시값 파일은 처음 실패했을 때 한 번만 불러옴 (서버가 정상이면 내려받지 않음) */
  var exampleP = null;
  function example() {
    if (!exampleP) {
      exampleP = new Promise(function (ok) {
        if (window.JEJU_API_EXAMPLE) return ok(window.JEJU_API_EXAMPLE);
        var me = document.querySelector('script[src*="assets/js/api.js"]');
        var s = document.createElement('script');
        s.src = (me ? me.src.replace(/api\.js.*$/, '') : 'assets/js/') + 'api_example.js?v=20261223i';
        s.onload = s.onerror = function () { ok(window.JEJU_API_EXAMPLE || {}); };
        document.head.appendChild(s);
      });
    }
    return exampleP;
  }
  // 기간(start·end·start_year·end_year)을 뺀 주소 — 기간만 다른 저장본이 있는지 찾으려고
  function noPeriod(k) {
    var i = k.indexOf('?');
    if (i < 0) return k;
    var q = new URLSearchParams(k.slice(i + 1));
    ['start', 'end', 'start_year', 'end_year'].forEach(function (p) { q.delete(p); });
    var s = q.toString();
    return k.slice(0, i) + (s ? '?' + s : '');
  }
  // 달력에서 기본이 아닌 기간을 골랐는지 (주소에 from·to 등이 있으면 고른 것)
  function pickedPeriod() {
    var p = new URLSearchParams(location.search);
    return PERIOD_KEYS.some(function (k) { return p.has(k); });
  }
  // 기간을 빼고 기본 기간으로 다시 열기 (계절 · ?api= 등 다른 값은 그대로)
  function resetPeriod() {
    var p = new URLSearchParams(location.search);
    PERIOD_KEYS.forEach(function (k) { p.delete(k); });
    var s = p.toString();
    location.replace(location.pathname + (s ? '?' + s : '') + location.hash);
  }
  // 예시값 표시: 출처 줄 숨김(base.css) + 기간 버튼 아래 '저장된 예시값 (기간)'
  function markDemo() {
    document.documentElement.classList.add('api-demo');
    var host = document.getElementById('period');
    if (!host) {
      if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', markDemo);
      return;
    }
    function addTag() {
      if (host.querySelector('.api-demo-tag')) return;
      var tag = document.createElement('span');
      tag.className = 'api-demo-tag';
      tag.textContent = '저장된 예시값 (' + DEMO_PERIOD + ')';
      host.appendChild(tag);
    }
    if (host.dataset.demoTag) return;
    host.dataset.demoTag = '1';
    addTag();
    // 기간 달력(period.js)이 나중에 그려지면 안쪽을 새로 채우므로, 그때 다시 붙임 (메인은 첫 애니메이션 뒤에 그려짐)
    new MutationObserver(addTag).observe(host, { childList: true });
  }
  function useExample(u, err) {
    // 404 처럼 '자료 없음'을 뜻하는 4xx 는 그대로 실패 (예시값으로 덮지 않음)
    if (err && err.status && err.status < 500) throw err;
    return example().then(function (ex) {
      var k = u.slice(BASE.length), v = ex[k];
      if (v === undefined) {   // 같은 주소가 없으면 기간만 다른 저장본
        var want = noPeriod(k);
        for (var key in ex) { if (noPeriod(key) === want) { v = ex[key]; break; } }
        // 다른 기간을 골랐으면 그 기간 글자와 기본 기간 숫자가 섞이지 않게 기본 기간으로 다시 열기
        // (기본 기간 주소에는 from·to 가 없어서 다시 열어도 또 돌아오지 않음)
        if (v !== undefined && pickedPeriod()) {
          console.warn('[api] 서버 오류 → 저장된 예시값은 기본 기간뿐이라 기본 기간으로 다시 엽니다');
          resetPeriod();
          return new Promise(function () {});   // 다시 열리는 동안 화면을 그리지 않음
        }
      }
      if (v === undefined) throw err;
      demo = true;
      markDemo();
      console.warn('[api] 서버 오류 → 예시값(api_example.js) 사용:', u);
      return v;
    });
  }

  // DB가 꺼짐: 아직 기다리는 DB 요청을 멈추고(→ 저장본), 잠시 동안 새로 묻지 않음
  function dbDown(u, err) {
    downErr = err;
    downUntil = Date.now() + DOWN_MS;
    try { sessionStorage.setItem(DOWN_KEY, JSON.stringify({ base: BASE, until: downUntil })); } catch (e) { /* 없어도 됨 */ }
    delete waiting[u];
    Object.keys(waiting).forEach(function (k) { waiting[k].abort(); });
  }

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
    if (!cache[u] && Date.now() < downUntil) return useExample(u, downErr);
    if (!cache[u]) {
      var ctrl = new AbortController(), isAi = AI_PATH.test(path);
      if (!isAi) waiting[u] = ctrl;
      var timer = setTimeout(function () { ctrl.abort(); }, (opt && opt.timeout) || TIMEOUT_MS);
      cache[u] = fetch(u, { signal: ctrl.signal })
        .then(function (res) {
          if (!res.ok) {
            // 서버가 준 이유(detail)를 오류에 담아 둠 (예: AI 토큰이 비어 있음)
            return res.json().catch(function () { return {}; }).then(function (b) {
              var e = new Error(res.status + ' ' + u); e.status = res.status; e.detail = b && b.detail;
              if (e.status === 503 && !isAi && e.detail === DB_OFF) dbDown(u, e);   // '예측할 자료가 부족함'도 503 이라 문구까지 봄 (2026-12-23 리뷰)
              throw e;
            });
          }
          return res.json();
        })
        .finally(function () { clearTimeout(timer); delete waiting[u]; })
        .catch(function (err) {
          delete cache[u]; // 실패한 요청은 기억하지 않음 → 다음에 다시 시도
          return useExample(u, err);
        });
    }
    return cache[u];
  }

  // 화면에 보여 줄 실패 이유: 백엔드가 준 짧은 문구 → 없으면(연결 안 됨) 서버 안내. 주소·파일 이름은 쓰지 않음
  function why(err) {
    if (err && typeof err.detail === 'string' && err.detail) return err.detail;
    return !err || !err.status || err.status === 503 ? DB_OFF : '자료를 불러오지 못했습니다. 잠시 후 다시 이용해 주세요.';
  }

  return {
    base: BASE,
    why: why,
    get: get,
    isDemo: function () { return demo; },   // 예시값으로 그리는 중인지 (예측 상자의 '예시값' 표시 등)
    // 대시보드 계절 키 → API 계절 이름 (spring → 봄)
    ko: function (key) { return JEJU.seasons[key].ko; }
  };
})();
