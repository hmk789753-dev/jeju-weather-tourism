/* ─────────────────────────────────────────────────────────────
   메뉴 4개 페이지 공통 — 타일 부품 + 그리기
   · 페이지 내용은 assets/js/pages/페이지.js 에서 JejuSub.page('페이지', { load, tiles }) 로 등록
       load(key)      : (선택) API를 불러 Promise로 돌려줌. 없으면 data.js 값만 사용
       tiles(s, data) : 타일 배열을 돌려줌. data = load 결과, 서버가 꺼져 있으면 null → data.js 예시값으로 그림
   · 타일 = { col: 가로 칸 수(12칸 중), row: 'grid-row 값', cls, html: 함수 }
   · 큰 유리 박스(.panel) 1개 안에 타일을 배치 — 타일은 배경 없이 구분선으로만 나눔
   · 데이터가 없는 타일은 P.empty('제목', '/api/주소') 로 자리만 잡아 둠
   ───────────────────────────────────────────────────────────── */
window.JejuSub = (function () {
  var D = JEJU;

  /* ── 타일 부품 (pages/*.js 에서 JejuSub.parts 로 사용) ── */
  var use = function (n) { return '<svg class="ic"><use href="#i-' + n + '"/></svg>'; };
  var fmt = function (n) { return Math.round(n).toLocaleString('ko-KR'); };
  var f1 = function (n) { return n.toFixed(1); };
  var sgn = function (n) { return (n > 0 ? '+' : '') + f1(n); };   // +4.4 / -9.8

  function head(title, note) { return '<div class="tile-h"><h3>' + title + '</h3>' + (note ? '<small>' + note + '</small>' : '') + '</div>'; }
  function kpi(icon, label, value, unit, sub, todo) {
    return { col: 3, row: '1', cls: 'kpi' + (todo ? ' todo' : ''), html: function () {
      return '<div class="lb">' + use(icon) + label + '</div><div class="v">' + value + (unit ? '<i>' + unit + '</i>' : '') + '</div><div class="s">' + sub + '</div>';
    } };
  }
  function empty(what, api) { return '<div class="empty"><b>' + what + ' · 데이터 연결 예정</b><code>' + api + '</code></div>'; }
  // 가로 막대: rows = [{ n: 이름, v: 값(null이면 빈칸), label: 표시 글자, on: 강조 }]
  function hbars(rows, max, unit) {
    return '<div class="hbars">' + rows.map(function (r, k) {
      var todo = r.v == null;
      return '<div class="hb' + (r.on ? ' on' : '') + (todo ? ' todo' : '') + '"><span class="n">' + r.n + '</span>' +
        '<span class="tr"><i style="width:' + (todo ? 0 : r.v / max * 100) + '%;--k:' + k + '"></i></span>' +
        '<span class="val">' + (todo ? '--' : (r.label || r.v) + (unit || '')) + '</span></div>';
    }).join('') + '</div>';
  }
  // 세로 막대: cols = [{ n: 아래 글자, v: 값, label: 위 글자, on: 강조 }]
  // 가장 작은 값도 막대가 보이도록 바닥값(lo)을 최솟값보다 조금 아래로 잡음
  function vbars(cols) {
    var vs = cols.map(function (c) { return c.v; });
    var hi = Math.max.apply(null, vs), mn = Math.min.apply(null, vs);
    var lo = Math.max(0, mn - (hi - mn) * 1.2), span = hi - lo || 1;
    return '<div class="vbars">' + cols.map(function (c, i) {
      return '<div class="c' + (c.on ? ' on' : '') + '"><b>' + (c.label != null ? c.label : c.v) + '</b>' +
        '<i style="height:' + ((c.v - lo) / span * 78) + '%;--k:' + i + '"></i><span>' + c.n + '</span></div>';
    }).join('') + '</div>';
  }
  function seasonRows(s, pick) {
    return D.seasonOrder.map(function (k) { var x = D.seasons[k]; return { n: x.ko + ' (' + x.range + ')', v: pick(x), label: pick(x).toFixed(1), on: x === s }; });
  }

  /* ── 12칸 × N줄 자리 배치 → 섹션 사이 구분선(sepL: 왼쪽 세로선, sepT: 위쪽 가로선) 결정
     · 기본은 3줄(한 화면). 페이지 정의에 long: true 를 주면 4줄부터는 유리 박스 안에서 스크롤 ── */
  function layout(tiles, s) {
    var used = [];
    return tiles.map(function (t, i) {
      var r = String(t.row).split('/').map(function (x) { return parseInt(x, 10); });
      var r0 = r[0] - 1, r1 = (r[1] || r[0] + 1) - 1, start = 0;
      for (var y0 = r0; y0 < r1; y0++) used[y0] = used[y0] || [];
      for (var c = 0; c <= 12 - t.col; c++) {
        var free = true;
        for (var y = r0; y < r1; y++) for (var x = c; x < c + t.col; x++) if (used[y][x]) free = false;
        if (free) { start = c; break; }
      }
      for (var y2 = r0; y2 < r1; y2++) for (var x2 = start; x2 < start + t.col; x2++) used[y2][x2] = true;
      var sep = (start > 0 ? ' sepL' : '') + (r0 > 0 ? ' sepT' : '');
      return '<section class="tile ' + (t.cls || '') + sep + '" style="grid-column:' + (start + 1) + ' / span ' + t.col + ';grid-row:' + t.row + ';--i:' + i + '">' + t.html(s) + '</section>';
    }).join('');
  }

  /* 지도 핀: 지도 상자 안에서 600×340 지도가 실제로 그려진 영역에 맞춰 배치 */
  function placePins() {
    document.querySelectorAll('.map').forEach(function (m) {
      var W = m.clientWidth, H = m.clientHeight, k = Math.min(W / 600, H / 340), ox = (W - 600 * k) / 2, oy = (H - 340 * k) / 2;
      m.querySelectorAll('.pin').forEach(function (p) {
        p.style.left = (ox + p.dataset.x / 100 * 600 * k) + 'px';
        p.style.top = (oy + p.dataset.y / 100 * 340 * k) + 'px';
      });
    });
  }
  window.addEventListener('resize', placePins);

  /* ── 유리 박스 아래에 내용이 더 있으면: 아래쪽을 살짝 어둡게 + '아래로 더 보기' 버튼 (2026-12-21 홍미경)
     · 박스 안에서 스크롤되는 페이지(누게 오맨 · 뭐에 쓰젠 · 언제 왐서 · 어디 감나) 공통, 맨 아래에 닿으면 사라짐
     · 모바일은 박스가 아니라 화면 전체가 스크롤되므로 나오지 않음 ── */
  function scrollHint() {
    var panel = document.querySelector('.panel');
    if (!panel || panel.querySelector('.scroll-hint')) return;
    var hint = document.createElement('div');
    hint.className = 'scroll-hint';
    hint.innerHTML = '<button type="button">아래로 더 보기 <svg class="ic"><use href="#i-chev"/></svg></button>';
    panel.appendChild(hint);
    hint.querySelector('button').addEventListener('click', function () {
      panel.scrollBy({ top: panel.clientHeight * .75, behavior: 'smooth' });
    });
    var queued = false;
    function update() {
      if (queued) return; queued = true;
      requestAnimationFrame(function () {
        queued = false;
        if (!hint.isConnected) panel.appendChild(hint);   // 페이지가 박스 내용을 통째로 다시 그렸을 때
        panel.classList.toggle('has-more', panel.scrollHeight - panel.scrollTop - panel.clientHeight > 12);
      });
    }
    panel.addEventListener('scroll', update, { passive: true });
    window.addEventListener('resize', update);
    new MutationObserver(update).observe(panel, { childList: true, subtree: true });   // 계절 · 탭이 바뀌어 길이가 달라질 때
    update();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', scrollHint); else scrollHint();

  /* ── 페이지 등록 + 계절이 바뀔 때마다 그리기 ── */
  function page(name, def) {
    var box = document.getElementById('tiles');
    var foot = document.querySelector('.sub-foot');
    var seq = 0; // 계절 버튼을 빠르게 여러 번 눌렀을 때, 마지막으로 누른 계절의 응답만 그림
    if (def.long) { box.classList.add('long'); box.parentElement.classList.add('scroll'); }

    function draw(s, data) {
      try {
        box.innerHTML = layout(def.tiles(s, data), s);
      } catch (err) {
        if (data == null) throw err;
        console.error('[' + name + '] API 응답으로 그리다 오류 → 예시값으로 그림', err);
        box.innerHTML = layout(def.tiles(s, null), s);
        data = null;
      }
      placePins();
      if (def.load && foot) {
        foot.textContent = data
          ? '실제 데이터 · 팀 DB (API ' + JejuAPI.base + ')'
          : '서버에 연결되지 않아 예시값을 보여 줍니다 · backend 서버를 켜고 새로고침하면 실제 데이터로 바뀜';
      }
    }

    JejuApp.onSeason(function (key) {
      var s = D.seasons[key], my = ++seq;
      document.getElementById('pageChip').textContent = s.ko + ' · ' + s.range + ' 기준';
      if (!def.load) { draw(s, null); return; }
      if (!box.innerHTML) {
        box.innerHTML = '<section class="tile" style="grid-column:1 / -1;grid-row:1 / 4">' +
          '<div class="empty"><b>데이터를 불러오는 중…</b><code>' + JejuAPI.base + '</code></div></section>';
      }
      def.load(key).then(function (data) {
        if (my === seq) draw(s, data);
      }, function (err) {
        console.warn('[' + name + '] API 연결 실패 → data.js 예시값으로 그림', err);
        if (my === seq) draw(s, null);
      });
    });
    JejuApp.start();
  }

  return {
    page: page,
    parts: { use: use, fmt: fmt, f1: f1, sgn: sgn, head: head, kpi: kpi, empty: empty, hbars: hbars, vbars: vbars, seasonRows: seasonRows }
  };
})();
