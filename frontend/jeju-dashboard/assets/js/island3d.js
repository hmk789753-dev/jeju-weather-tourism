/* 제주 섬 3D 유리 모양 (지도 공통) — 2026-12-21 홍미경
   · 누게 오맨(charts.js 흐름 지도) · 어디 감나(where.js 검색 지도)가 같은 모양으로 섬을 그리도록 공용으로 만듦
   · 해안선은 jeju_coast.js 자료를 부드러운 곡선으로 이어 그림
   · 모양: 바닥 그림자 → 옆면(같은 섬을 아래로 여러 장 겹쳐 두께) → 윗면(위가 밝은 유리 그라데이션 + 흰 테두리) → 윗가장자리 빛
   · 색은 계절 강조색(--accent)을 따라감 */
window.JejuIsland = (function () {
  var uid = 0;
  var f = function (v) { return v.toFixed(2); };

  // 점 목록 [[x, y], ...] → 닫힌 부드러운 곡선 (Catmull-Rom → 베지어)
  function smooth(pts) {
    var q = pts.slice();
    if (q.length > 2 && Math.hypot(q[0][0] - q[q.length - 1][0], q[0][1] - q[q.length - 1][1]) < 0.3) q.pop();
    var n = q.length, P = function (i) { return q[(i + n) % n]; };
    var d = 'M' + f(P(0)[0]) + ',' + f(P(0)[1]);
    for (var i = 0; i < n; i++) {
      var a = P(i - 1), b = P(i), c = P(i + 1), e = P(i + 2);
      d += 'C' + f(b[0] + (c[0] - a[0]) / 6) + ',' + f(b[1] + (c[1] - a[1]) / 6) + ' ' +
        f(c[0] - (e[0] - b[0]) / 6) + ',' + f(c[1] - (e[1] - b[1]) / 6) + ' ' + f(c[0]) + ',' + f(c[1]);
    }
    return d + 'Z';
  }

  // d = 섬 모양 path, o.u = 화면 1px 이 이 좌표에서 몇인지(확대된 그룹 안이면 1/배율), o.depth = 두께(px)
  function svg(d, o) {
    o = o || {};
    var u = o.u || 1, D = o.depth == null ? 12 : o.depth, id = 'jiG' + (++uid), s = '';
    s += '<defs><linearGradient id="' + id + '" x1="0" y1="0" x2="0.35" y2="1">' +
      '<stop offset="0" stop-color="#fff" stop-opacity=".42"/><stop offset=".55" stop-color="#fff" stop-opacity=".18"/>' +
      '<stop offset="1" stop-color="#fff" stop-opacity=".08"/></linearGradient></defs>';
    // 바닥 그림자
    s += '<path d="' + d + '" transform="translate(0,' + f(D * 1.6 * u) + ')" style="fill:rgba(0,0,0,.35);stroke:none;filter:blur(' + (D > 4 ? 10 : 3) + 'px)" pointer-events="none"/>';
    // 옆면(두께): 아래쪽일수록 어둡게
    for (var i = D; i >= 1; i--) {
      var mix = 30 + (D - i) * 2;
      s += '<path d="' + d + '" transform="translate(0,' + f(i * u) + ')" pointer-events="none" style="fill:rgb(40,52,64);' +
        'fill:color-mix(in srgb,var(--accent) ' + mix + '%,rgb(18,28,40));fill-opacity:.92;' +
        (i === D ? 'stroke:rgba(255,255,255,.25);stroke-width:' + f(u) : 'stroke:none') + '"/>';
    }
    // 윗면
    s += '<path d="' + d + '" style="fill:url(#' + id + ');stroke:#fff;stroke-opacity:.95;stroke-width:' + f((o.stroke || 1.6) * u) +
      ';stroke-linejoin:round;filter:drop-shadow(0 0 3px color-mix(in srgb,var(--accent) 70%,transparent))"/>';
    // 윗가장자리 빛
    s += '<path d="' + d + '" transform="translate(0,' + f(-1.2 * u) + ')" pointer-events="none" style="fill:none;stroke:#fff;stroke-opacity:.35;stroke-width:' + f(2.4 * u) + ';filter:blur(1px)"/>';
    return s;
  }

  return { smooth: smooth, svg: svg };
})();
