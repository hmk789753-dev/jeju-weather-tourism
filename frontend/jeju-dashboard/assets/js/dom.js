/* ─────────────────────────────────────────────────────────────
   글자로 만든 화면 조각을 안전하게 넣기 — 모든 페이지 공통 (2026-12-22 최글라라, 강사 피드백 3-3 XSS)
   · 화면 코드에서 innerHTML · insertAdjacentHTML 을 쓰지 않고 이 파일의 함수만 씀
       JejuDom.set(요소, 글자)   요소 안을 비우고 새로 그림
       JejuDom.frag(글자)        조각만 만듦 (요소.append(...) 로 덧붙일 때)
       JejuDom.esc(값)           서버에서 받은 이름 같은 값을 글자 그대로 끼워 넣을 때
       JejuDom.plain(응답)       API 응답을 통째로 안전한 글자로 바꿀 때 (load 끝에 한 번)
   · 글자를 화면과 떨어진 빈 문서에서 먼저 읽고(이때는 아무것도 실행되지 않음),
     아래 목록에 있는 태그 · 속성만 남긴 뒤 화면으로 옮김 → script · iframe · onclick= · javascript: 는 버려짐
   · 그래도 서버에서 받은 이름 같은 값은 지금처럼 esc() 를 거쳐 넣기 (글자가 태그로 읽혀 모양이 깨지는 것 방지)
   · 새 태그 · 속성을 쓰면 콘솔에 '[dom] 뺀 …' 경고가 나옴 → 안전한 것이면 목록에 추가
   ───────────────────────────────────────────────────────────── */
window.JejuDom = (function () {
  var set2 = function (s) { var o = Object.create(null); s.split(/\s+/).forEach(function (k) { if (k) o[k] = true; }); return o; };
  var TAG = set2('a article b br button code dd details div dl dt em form h1 h2 h3 h4 h5 i input label li ol option p pre section select small span strong ' +
    'summary table tbody td th thead tr u ul ' +
    'svg circle clippath defs ellipse g line lineargradient mask path pattern polygon polyline radialgradient rect stop symbol text title tspan use');
  var ATTR = set2('class id style title role type name value placeholder maxlength autocomplete disabled selected hidden open tabindex href target rel scope colspan rowspan ' +
    'viewbox preserveaspectratio width height x y x1 x2 y1 y2 cx cy r rx ry dx dy d points transform offset ' +
    'fill fill-opacity fill-rule stroke stroke-width stroke-opacity stroke-dasharray stroke-dashoffset stroke-linecap stroke-linejoin opacity ' +
    'stop-color stop-opacity text-anchor dominant-baseline font-size font-weight letter-spacing pointer-events paint-order vector-effect pathlength ' +
    'clip-path clippathunits mask maskunits gradientunits gradienttransform patternunits patterntransform');
  var warned = {};
  function warn(what) { if (!warned[what]) { warned[what] = true; console.warn('[dom] 뺀 ' + what); } }

  function attrOk(tag, name, value) {
    if (/^(data|aria)-[a-z0-9-]+$/.test(name)) return true;
    if (!ATTR[name]) return false;
    if (name === 'href') {
      var v = value.replace(/[\u0000-\u0020]/g, '');
      if (tag === 'use') return v.charAt(0) === '#';                       // 아이콘은 이 페이지 안의 것만
      return !/^[a-z][a-z0-9+.-]*:/i.test(v) || /^https?:/i.test(v);     // javascript: · data: 막기
    }
    return !/url\((?!\s*["']?#)/i.test(value);                            // 다른 서버의 파일을 부르는 스타일 막기
  }

  function clean(root) {
    [].slice.call(root.querySelectorAll('*')).forEach(function (el) {
      var tag = el.localName.toLowerCase();
      if (!TAG[tag]) { warn('태그 <' + tag + '>'); el.remove(); return; }
      [].slice.call(el.attributes).forEach(function (a) {
        if (!attrOk(tag, a.name.toLowerCase(), a.value)) { warn('속성 ' + tag + '[' + a.name + ']'); el.removeAttribute(a.name); }
      });
    });
    return root;
  }

  // svg = true 면 그림(<svg>) 안에 들어갈 조각으로 읽음
  function frag(html, svg) {
    var doc = new DOMParser().parseFromString('<!DOCTYPE html><body>' + (svg ? '<svg>' + html + '</svg>' : html), 'text/html');
    var from = clean(svg ? doc.body.firstChild : doc.body), out = document.createDocumentFragment();
    while (from.firstChild) out.appendChild(document.adoptNode(from.firstChild));
    return out;
  }
  function set(el, html) { el.replaceChildren(frag(html == null ? '' : String(html), el instanceof SVGElement)); }

  // 서버에서 받은 글자를 화면 조각에 끼워 넣을 때
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }

  // API 응답 전체(배열·객체 안까지)의 글자에서 태그가 될 수 있는 < > " 를 모양이 비슷한 ‹ › ” 로 바꿈 → 페이지마다 값 하나하나 esc 하지 않아도 됨
  var LOOK = { '<': '‹', '>': '›', '"': '”' };
  function plain(v) {
    if (typeof v === 'string') return v.replace(/[<>"]/g, function (c) { return LOOK[c]; });
    if (Array.isArray(v)) return v.map(plain);
    if (!v || typeof v !== 'object') return v;
    var o = {};
    Object.keys(v).forEach(function (k) { o[plain(k)] = plain(v[k]); });
    return o;
  }

  return { set: set, frag: frag, esc: esc, plain: plain };
})();
