/* 페이지 제목 옆 AI 검색창 (메뉴 4개 페이지 공통 틀) — 2026-12-21 홍미경
   · 큰 유리 박스(.panel) 맨 위 줄에 자료 기간 안내 + 검색창을 두고, 질문하면 아래에 AI 답을 보여 줌
   · 질문을 받을 API는 페이지마다 아래 ASK 에 등록 (API 호출은 JejuAPI.get 으로만)
     - 누게 오맨 · 뭐에 쓰젠: 이미 있는 /api/insights/season (tab=who / what) 연결
     - 언제 왐서 · 어디 감나: 아직 질문 API 없음 → '준비 중' 안내
       API가 생기면 그 페이지 파일(when.js · where.js)에서
       JejuSearch.use({ path: '/api/...', params: function (q, season) { return {...}; } }) 로 등록하면 바로 연결됨
   · 응답 모양: { result: { summary, risks[], actions[] }, is_mock, facts[] } (기존 AI 해설 API와 같음)
   · 드롭다운 모드 (2026-12-21 김경철, 홍미경 허락): 페이지가 JejuSearch.use({ dropdown(season) → html, ask(q, season) }) 로 등록하면
     검색창을 누를 때 그 html(예: AI 인사이트 — 예시 질문·인사이트 생성·핵심/근거 데이터/제안)을 큰 유리 박스 폭의 드롭다운으로 보여 주고,
     질문은 ask() 로 넘김 (답은 그 페이지가 드롭다운 안에서 그림). 누게 오맨 · 뭐에 쓰젠이 이 방식
   · AI 서버로는 백엔드가 집계값만 보냄. 브라우저는 질문 글자만 보냄 (토큰은 백엔드 .env 에만) */
window.JejuSearch = (function () {
  var PAGE = document.body.dataset.page || (location.pathname.split('/').pop() || '').replace('.html', '');
  var SEASON_KO = { spring: '봄', summer: '여름', autumn: '가을', winter: '겨울' };

  // 페이지별 질문 API (null = 아직 없음)
  var ASK = {
    who: { path: '/api/insights/season', params: function (q, season) { return { tab: 'who', season: season, question: q }; } },
    spend: { path: '/api/insights/season', params: function (q, season) { return { tab: 'what', season: season, question: q }; } },
    when: null,
    where: null
  };
  var HINT = {
    when: '예: 비 오는 달에는 관광객이 얼마나 줄어?',
    who: '예: 이 계절 외국인은 어느 나라에서 많이 와?',
    spend: '예: 이 계절 소비가 늘어난 업종은?',
    where: '예: 이 계절 검색이 늘어난 지역은?'
  };

  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };
  var form, input, box, seq = 0;

  function mount() {
    var head = document.querySelector('.page-head'), panel = document.querySelector('.panel');
    if (!head || !panel || !(PAGE in ASK)) return;
    // 큰 유리 박스 맨 위 줄: 왼쪽 자료 기간 안내(.page-meta) + 오른쪽 검색창
    var side = document.createElement('div');
    side.className = 'page-side';
    JejuDom.set(side,
      '<form class="ask" role="search" autocomplete="off">' +
        '<svg class="ic"><use href="#i-search"/></svg>' +
        '<input name="q" maxlength="200" aria-label="AI에게 질문" placeholder="AI에게 물어보기 · ' + esc(HINT[PAGE]) + '">' +
        '<button type="submit" aria-label="질문 보내기"><svg class="ic"><use href="#i-arrow"/></svg></button>' +
      '</form>');
    var meta = head.querySelector('.page-meta');
    panel.insertBefore(side, panel.firstChild);
    if (meta) side.insertBefore(meta, side.firstChild);
    form = side.querySelector('.ask'); input = form.q;
    // 답 상자는 제목 영역 밖(큰 유리 박스와 같은 층)에 둠:
    // 제목 영역은 첫 등장 애니메이션 때문에 안쪽의 유리 흐림(backdrop-filter)이 먹지 않음
    box = document.createElement('div');
    box.className = 'ask-box card'; box.hidden = true;
    box.setAttribute('role', 'region'); box.setAttribute('aria-live', 'polite'); box.setAttribute('aria-label', 'AI 답');
    head.parentNode.insertBefore(box, head.nextSibling);
    window.addEventListener('resize', place);
    panel.addEventListener('scroll', place, { passive: true });   // 박스 안을 스크롤하면 답 상자도 따라감

    form.addEventListener('submit', function (e) { e.preventDefault(); ask(input.value.trim()); });
    // 드롭다운 모드: 검색창을 누르면 바로 펼침
    form.addEventListener('click', function () { if (ASK[PAGE] && ASK[PAGE].dropdown && box.hidden) openDrop(); });
    // 바깥을 누르거나 Esc 를 누르면 닫기 (드롭다운 안 버튼이 다시 그려져 문서에서 빠진 경우는 바깥이 아님)
    document.addEventListener('click', function (e) { if (e.target.isConnected && !side.contains(e.target) && !box.contains(e.target)) close(); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') close(); });
    box.addEventListener('click', function (e) { if (e.target.closest('.ask-x')) close(); });
  }

  function close() { if (box) { box.hidden = true; seq++; } }

  function show(html, wide) {
    JejuDom.set(box, '<button type="button" class="ask-x" aria-label="닫기">×</button>' + html);
    box.classList.toggle('ask-wide', !!wide);
    box.hidden = false;
    place();
  }

  function seasonKo() { return SEASON_KO[window.JejuApp && JejuApp.season] || '겨울'; }
  // 드롭다운 모드: 페이지가 준 html 을 큰 유리 박스 폭으로
  function openDrop() { show(ASK[PAGE].dropdown(seasonKo()), true); }

  // 데스크톱: 검색창 바로 아래 오른쪽 끝에 맞춤 (모바일은 CSS로 제목 아래에 그대로 둠)
  function place() {
    if (box.hidden) return;
    if (matchMedia('(max-width:860px)').matches) { box.style.top = box.style.right = ''; return; }
    var p = box.offsetParent || document.body, pr = p.getBoundingClientRect(), fr = form.getBoundingClientRect();
    box.style.top = (fr.bottom - pr.top + fr.height * .25) + 'px';
    box.style.right = (pr.right - fr.right) + 'px';
    if (box.classList.contains('ask-wide')) {   // 드롭다운: 큰 유리 박스 안쪽 폭에 맞춤
      var pn = document.querySelector('.panel').getBoundingClientRect(), m = fr.height * .35;
      box.style.right = (pr.right - pn.right + m) + 'px'; box.style.width = (pn.width - m * 2) + 'px';
    } else box.style.width = '';
  }

  // AI 답이 길어서 중간에 잘리면(#13) 백엔드가 JSON 글자를 통째로 summary 에 넣어 보냄
  // → 화면에서는 읽을 수 있는 문장만 꺼내 보여 줌 (근본 해결은 백엔드)
  function fixCut(r) {
    var s = r.summary;
    if (typeof s !== 'string' || s.trim().charAt(0) !== '{') return r;
    try { var j = JSON.parse(s); return { summary: j.summary, risks: j.risks, actions: j.actions }; } catch (e) { /* 잘린 JSON */ }
    var str = function (k) { var m = s.match(new RegExp('"' + k + '"\\s*:\\s*"((?:[^"\\\\]|\\\\.)*)"')); return m ? m[1].replace(/\\"/g, '"').replace(/\\n/g, '\n') : null; };
    // "risks": [ ... ] 처럼 목록 안의 끝까지 닫힌 문장만 (다음 목록 이름이 나오기 전까지)
    var list = function (k, next) {
      var a = s.indexOf('"' + k + '"'); if (a < 0) return [];
      var b = next ? s.indexOf('"' + next + '"', a) : -1, part = s.slice(s.indexOf('[', a) + 1, b < 0 ? s.length : b);
      return (part.match(/"((?:[^"\\]|\\.)*)"/g) || []).map(function (x) { return x.slice(1, -1).replace(/\\"/g, '"').replace(/\\n/g, '\n'); });
    };
    return { summary: (str('summary') || s) + '\n(AI 답이 길어 끝부분이 잘렸습니다)', risks: list('risks', 'actions'), actions: list('actions') };
  }

  function ask(q) {
    var dd = ASK[PAGE] && ASK[PAGE].dropdown;
    if (dd) { if (box.hidden) openDrop(); ASK[PAGE].ask(q, seasonKo()); return; }   // 드롭다운 모드: 빈 질문 = 기본 인사이트
    if (!q) { input.focus(); return; }
    var season = seasonKo(), api = ASK[PAGE], my = ++seq;
    var title = '<h4>Q. ' + esc(q) + ' <small>' + season + '</small></h4>';
    if (!api) {
      show(title + '<p class="ask-msg"><b>준비 중</b> 이 페이지의 AI 질문 기능은 연결 예정입니다. 화면 틀만 먼저 넣어 두었어요.</p>');
      return;
    }
    show(title + '<p class="ask-msg"><span class="ask-spin"></span>AI가 ' + season + ' 집계값을 읽는 중… (최대 1분)</p>');
    JejuAPI.get(api.path, api.params(q, season), { timeout: 90000 }).then(function (d) {
      if (my !== seq) return;   // 그 사이 닫았거나 다시 물어봤으면 버림
      var r = fixCut(d.result || {});
      var li = function (a) { return a && a.length ? '<ul>' + a.map(function (x) { return '<li>' + esc(x) + '</li>'; }).join('') + '</ul>' : '<p>--</p>'; };
      show(title.replace('</small>', (d.is_mock ? ' · 예시 응답(MOCK)' : '') + '</small>') +
        '<p class="ask-sum">' + esc(r.summary) + '</p>' +
        (r.risks && r.risks.length ? '<h5>주의할 점</h5>' + li(r.risks) : '') +
        (r.actions && r.actions.length ? '<h5>제안</h5>' + li(r.actions) : '') +
        (d.facts && d.facts.length ? '<details><summary>AI에게 보낸 근거 숫자 ' + d.facts.length + '줄</summary><pre>' + d.facts.map(function (f) { return '· ' + esc(f); }).join('\n') + '</pre></details>' : ''));
    }, function (err) {
      if (my !== seq) return;
      show(title + '<p class="ask-msg"><b>답을 받지 못했습니다.</b> ' + esc(err && err.detail ? err.detail : 'API 서버 또는 AI 서버에 연결하지 못했습니다.') + '</p>');
    });
  }

  mount();
  return {
    // 다른 페이지 파일에서 질문 API 등록: JejuSearch.use({ path, params(q, season) })
    use: function (api) { ASK[PAGE] = api; },
    close: close,
    // 드롭다운이 열려 있으면 다시 그림 (계절을 바꿨을 때 등)
    refresh: function () { if (box && !box.hidden && ASK[PAGE] && ASK[PAGE].dropdown) openDrop(); },
    input: function () { return input; },
    ask: function (q) { if (input) { input.value = q; ask(q); } }
  };
})();
