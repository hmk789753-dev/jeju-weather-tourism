# 제주 계절별 관광현황 대시보드 5개 화면(메인·언제 왐서·누게 오맨·뭐에 쓰젠·어디 감나)을 HTML 파일 하나로 묶기
#
# 왜: 발표·공유할 때 폴더째 넘기지 않고 파일 하나만 더블클릭해서 보게 하려고.
#     더블클릭으로 연 파일은 브라우저가 내 컴퓨터 서버(127.0.0.1:8000) 연결을 막을 수 있음
#     → 만들 때 서버에서 받은 값을 파일 안에 저장해 두고, 서버 연결이 안 되면 그 값을 씀.
#
# 사용 (저장소 폴더에서, 백엔드를 켠 상태로):
#   python -X utf8 frontend/tools/build_all_in_one.py <저장할 파일.html> [--sd <season_sd.js 폴더>] [--api http://127.0.0.1:8000]
#
# 주의
# - 만든 HTML 에는 팀 DB 값이 들어감 → GitHub 에 올리지 말 것 (이 스크립트만 올림)
# - AI 해설(/api/insights/…)은 저장하지 않고, 만들 때 부르지도 않음 (팀 토큰 사용 안 함)
# - --sd: 언제 왐서·어디 감나의 서버 꺼짐용 값·지도 해안선(season_sd.js, season_sd3.js, 로컬 전용). 없으면 섬 윤곽 없이 표시
#
# 구조: 화면마다 원래 HTML 을 그대로 쓰고(CSS·JS·사진을 안에 넣음), 바깥 틀(iframe)이 메뉴를 누를 때 화면을 바꿔 끼움
import argparse, base64, datetime, json, re, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'jeju-dashboard'
PAGES = ['index', 'when', 'who', 'spend', 'where']
SEASONS = ['봄', '여름', '가을', '겨울']

# 화면들이 부르는 API 주소 (2026-12-17 화면을 모두 눌러 보며 모음). 화면에 새 API 가 생기면 여기에 추가
API_URLS = [
    '/api/season/when', '/api/season/where',
    '/api/weather/jeju/monthly?start=2023-01&end=2025-12', '/api/region/marine/monthly?start=2023-01&end=2025-12',
    *[f'/api/season/spots?season={s}&limit=3' for s in SEASONS],
    *[f'/api/season/offpeak?visitor_type={v}' for v in ['전체', '내국인', '외국인']],
    *[f'/api/season/recovery?season=전체&visitor_type={v}' for v in ['전체', '내국인', '외국인']],
    *[f'/api/season/weather-impact?season={s}&visitor_type={v}' for s in ['전체', *SEASONS] for v in ['내국인', '외국인']],
    *[f'/api/season/region-change?season={s}&limit=5' for s in ['전체', *SEASONS]],
    *[f'/api/season/region-change?season={s}&limit=5&compare=기간 처음' for s in ['전체', *SEASONS]],
    *[f'/api/season/attractions?season={s}&visitor_type={v}&limit=5' for s in SEASONS for v in ['전체', '외국인']],
    '/api/season/weather-kind?weather=avg_temp_c',
    '/api/visitors/season/trend', '/api/visitors/season/cruise', '/api/visitors/monthly?start=2016-01&end=2026-12',
    *[f'/api/visitors/season/segments?dim={d}' for d in ['purpose', 'travel_type', 'age']],
    *[f'/api/visitors/season/segments?dim={d}&start=2019-03&end=2020-02' for d in ['purpose', 'travel_type', 'age']],
    '/api/spending/season/trend', '/api/spending/season/decompose', '/api/spending/season/per-visitor', '/api/spending/season/consumer',
    *[f'/api/spending/season?visitor_type={v}' for v in ['내국인', '외국인']],
    *[f'/api/spending/season/trend?industry_large={i}' for i in ['숙박업', '식음료업', '쇼핑업', '여가서비스업', '운송업', '여행업']],
]
# 기간 달력의 빠른 선택(코로나 전 · 전체)도 서버 없이 보이게 저장. 직접 고른 다른 기간은 서버가 켜져 있어야 함
# api.js 의 withPeriod 와 같은 규칙: 기간을 받는 API 에 start·end 를 뒤에 붙이고, offpeak 은 start_year·end_year
PRESETS = [('2018-03', '2020-02'), ('2018-03', '2026-11')]
PERIOD_API = re.compile(r'^/api/(season/(summary|when|where|region|recovery|region-change|spots|weather-impact|attractions)|visitors/season/(trend|segments)|spending/season(/(trend|per-visitor|consumer))?)$')


def with_period(u, a, b):
    path, _, q = u.partition('?')
    if path == '/api/season/offpeak':
        return u + ('&' if q else '?') + f'start_year={a[:4]}&end_year={min(2026, int(b[:4]))}'
    if PERIOD_API.match(path) and 'start=' not in q:
        return u + ('&' if q else '?') + f'start={a}&end={b}'
    if path in ('/api/weather/jeju/monthly', '/api/region/marine/monthly'):   # 메인이 기간으로 직접 부름
        return f'{path}?start={a}&end={b}'
    return None


# 어디 감나 지역 정보(/api/season/region)는 지도 핀 지역 + 지역 변화에 나오는 지역 × 계절 4개
MAP_REGIONS = ['구좌읍', '남원읍', '한림읍', '성산읍', '조천읍', '한경면', '대정읍', '표선면', '안덕면', '애월읍',
               '이호동', '예래동', '연동', '송산동', '봉개동', '천지동', '건입동', '대륜동', '삼양동', '노형동']


def fetch_snapshot(api):
    def get(u):
        p, _, q = u.partition('?')
        full = api + urllib.parse.quote(p) + ('?' + urllib.parse.urlencode(urllib.parse.parse_qsl(q)) if q else '')
        with urllib.request.urlopen(full, timeout=60) as r:
            return json.load(r)
    snap, regions = {}, set(MAP_REGIONS)
    urls = list(API_URLS) + [v for a, b in PRESETS for u in API_URLS if (v := with_period(u, a, b))]
    for u in dict.fromkeys(urls):
        assert 'insight' not in u
        try:
            snap[u] = get(u)
        except Exception as e:   # 예: 아직 적재 전인 표(503) → 저장하지 않음 (화면은 '불러오지 못함')
            print('저장 못 함:', u, e)
            continue
        if 'region-change' in u:
            regions |= set(re.findall(r'"region(?:_name)?": "([^"]+)"', json.dumps(snap[u], ensure_ascii=False)))
    for r in sorted(regions):
        for s in SEASONS:
            u = f'/api/season/region?region_name={r}&season={s}'
            snap[u] = get(u)
    return snap


def b64(p, mime):
    return f'data:{mime};base64,' + base64.b64encode(p.read_bytes()).decode()


def js(t):  # 스크립트 안의 </script 가 태그를 닫지 않게
    return t.replace('</script', '<\\/script')


# 화면 안에 넣는 작은 스크립트: 시작 계절 받기 + 메뉴를 누르면 바깥 틀에 알림
BRIDGE = """<script>
window.__SEASON = '__SEASON__' || null;
window.__QUERY = '__QUERY__';   // 기간 달력의 from·to (원래는 주소창 ?from=&to=)
document.addEventListener('click', function (e) {
  var a = e.target.closest && e.target.closest('a[href^="#p:"]');
  if (!a) return;
  e.preventDefault();
  var h = a.getAttribute('href').slice(3).split('?');
  var st = document.getElementById('stage');
  var s = new URLSearchParams(h[1] || '').get('season') || (st && st.dataset.season);
  parent.postMessage({ go: h[0], season: s || window.__SEASON, q: h[1] || '' }, '*');
});
</script>"""


def css(rel):
    t = (ROOT / rel).read_text(encoding='utf-8')
    return re.sub(r'url\("\.\./img/jeju-([a-z]+)\.jpg"\)', r'url("__IMG_\1__")', t)


def patch_js(rel, t, page, day):
    if rel.endswith('api.js'):   # 서버 연결이 안 되면 바깥 틀의 __SNAP(저장값)을 씀. AI 해설은 제외
        a = """        .catch(function (err) {
          delete cache[u];"""
        assert a in t
        t = t.replace(a, """        .catch(function (err) {
          var S = null; try { S = parent.__SNAP; } catch (e) {}
          var k = decodeURIComponent(u.slice(BASE.length).replace(/\\+/g, ' '));
          if (S && path.indexOf('insight') < 0 && Object.prototype.hasOwnProperty.call(S, k)) { window.__SNAPUSED = true; return S[k]; }
          // 서버가 꺼져 있고(응답 자체가 없음, err.status 없음), 고른 기간이 이 파일에 저장되지 않았으면 알려 줌
          if (S && !err.status && /[?&]start=/.test(k) && !document.getElementById('snap-miss')) {
            var bn = document.createElement('div'); bn.id = 'snap-miss';
            bn.style.cssText = 'position:fixed;left:50%;bottom:calc(14*var(--u));transform:translateX(-50%);z-index:50;padding:calc(10*var(--u)) calc(18*var(--u));border-radius:calc(14*var(--u));background:rgba(10,34,51,.82);backdrop-filter:blur(10px);color:#fff;font-size:calc(13*var(--u));line-height:1.5;text-align:center;max-width:92vw';
            bn.innerHTML = '서버(백엔드)가 꺼져 있어 이 기간 값은 이 파일에 없어요.<br>저장된 기간: <b>최근 3년 · 코로나 전 · 전체</b> — 다른 기간은 백엔드를 켜면 바로 계산돼요.';
            (document.body || document.documentElement).appendChild(bn);
          }
          delete cache[u];""")
        a = "    base: BASE,"
        assert a in t
        t = t.replace(a, "    get base() { return window.__SNAPUSED ? '서버 대신 이 파일에 저장된 " + day + " 값' : BASE; },")
    if rel.endswith('common.js'):   # 계절: 주소창 대신 바깥 틀이 넘겨준 값
        a = "var q = new URLSearchParams(location.search).get('season');"
        assert a in t
        t = t.replace(a, "var q = window.__SEASON || new URLSearchParams(location.search).get('season');")
    if rel.endswith('period.js'):   # 기간 달력: 주소창 대신 바깥 틀이 넘겨준 값을 읽고, 적용하면 바깥 틀에 다시 그려 달라고 함
        for a, b in [("var q = new URLSearchParams(location.search);", "var q = new URLSearchParams(window.__QUERY || '');"),
                     ("var p = new URLSearchParams(location.search);", "var p = new URLSearchParams(window.__QUERY || '');"),
                     ("location.href = location.pathname + (s ? '?' + s : '');", f"parent.postMessage({{ go: '{page}', season: season, q: s }}, '*');")]:
            assert a in t, a
            t = t.replace(a, b)
    if rel.endswith(f'pages/{page}.js') and page in ('when', 'where'):   # 따로 불러오던 파일은 앞에 미리 넣음
        t, n = re.subn(r"const dir = document\.currentScript[\s\S]*?\}\)\(0\);", 'start();', t, count=1)
        assert n == 1
    return t


def build(page, logo, sd, day):
    h = (ROOT / f'{page}.html').read_text(encoding='utf-8')
    h = re.sub(r'<link rel="stylesheet" href="(assets/css/[^"]+)">', lambda m: f'<style>\n{css(m.group(1))}\n</style>', h)
    h = h.replace('href="assets/img/logo.svg"', f'href="{logo}"').replace('src="assets/img/logo.svg"', f'src="{logo}"')
    for p in PAGES:
        h = h.replace(f'href="{p}.html"', f'href="#p:{p}"')

    def inline(m):
        rel = m.group(1)
        t = patch_js(rel, (ROOT / rel).read_text(encoding='utf-8'), page, day)
        pre = ''
        if rel.endswith(f'pages/{page}.js') and page in ('when', 'where'):
            for f in ['season_sd.js', 'season_sd3.js']:
                if sd and (sd / f).exists():
                    pre += f'<script>\n{js((sd / f).read_text(encoding="utf-8"))}\n</script>\n'
            if page == 'where':   # 제주 해안선 (GitHub 에 있는 공개 경계 파일)
                coast = 'assets/js/pages/jeju_coast.js'
                pre += f'<script>\n{js((ROOT / coast).read_text(encoding="utf-8"))}\n</script>\n'
            kit = 'assets/js/pages/season_kit.js'
            pre += f'<script>\n{js(patch_js(kit, (ROOT / kit).read_text(encoding="utf-8"), page, day))}\n</script>\n'
        return pre + f'<script>\n{js(t)}\n</script>'
    h = re.sub(r'<script src="(assets/js/[^"]+)"></script>', inline, h)
    h = h.replace('<head>', '<head>\n' + BRIDGE, 1)
    left = re.findall(r'(?:src|href)="assets/[^"]+"|url\("\.\./img', h)
    assert not left, (page, left[:5])
    return h


def main():
    ap = argparse.ArgumentParser(description='대시보드 5개 화면을 HTML 하나로 묶기')
    ap.add_argument('out', help='저장할 HTML 파일 (GitHub 에 올리지 말 것)')
    ap.add_argument('--sd', help='season_sd.js · season_sd3.js 가 있는 폴더 (로컬 전용)')
    ap.add_argument('--api', default='http://127.0.0.1:8000', help='백엔드 주소')
    a = ap.parse_args()
    day = datetime.date.today().isoformat()
    snap = fetch_snapshot(a.api.rstrip('/'))
    img = {p.stem.replace('jeju-', ''): b64(p, 'image/jpeg') for p in (ROOT / 'assets/img').glob('jeju-*.jpg')}
    logo = b64(ROOT / 'assets/img/logo.svg', 'image/svg+xml')
    sd = Path(a.sd) if a.sd else None
    pages = {p: build(p, logo, sd, day) for p in PAGES}
    data = json.dumps({'img': img, 'pages': pages}, ensure_ascii=False).replace('</', '<\\/')
    snap_js = json.dumps(snap, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    shell = f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>제주 계절별 관광현황 — 전체 (메인 · 언제 왐서 · 누게 오맨 · 뭐에 쓰젠 · 어디 감나)</title>
<link rel="icon" href="{logo}" type="image/svg+xml">
<style>html,body{{margin:0;height:100%;background:#071822;overflow:hidden}}#f{{border:0;width:100%;height:100%;display:block}}</style>
</head>
<body>
<iframe id="f" title="제주 계절별 관광현황"></iframe>
<script>
/* 팀 대시보드 5개 화면을 한 파일에 담은 것 (frontend/tools/build_all_in_one.py 로 {day} 에 만듦).
   숫자는 백엔드({a.api})에서 받고, 연결이 안 되면 만들 때 저장한 값(__SNAP)을 씀. AI 해설은 저장하지 않음 */
var D = {data};
window.__SNAP = {snap_js};
var f = document.getElementById('f');
function go(p, s, q) {{
  if (!D.pages[p]) p = 'index';
  // q = 기간 달력 값(from·to·d1·d2, season 포함일 수 있음). 메뉴를 옮겨도 그대로 넘김
  var u = new URLSearchParams(q || ''); s = s || u.get('season'); u.delete('season');
  var qs = u.toString().replace(/[^A-Za-z0-9=&_.-]/g, '');
  f.srcdoc = D.pages[p].replace('__SEASON__', s || '').replace('__QUERY__', qs).replace(/__IMG_([a-z]+)__/g, function (m, k) {{ return D.img[k]; }});
  history.replaceState(null, '', '#' + p + '?' + (s ? 'season=' + s : '') + (qs ? '&' + qs : ''));
}}
addEventListener('message', function (e) {{ if (e.data && e.data.go) go(e.data.go, e.data.season, e.data.q); }});
f.addEventListener('load', function () {{ try {{ document.title = f.contentDocument.title; }} catch (e) {{}} }});
var h = location.hash.slice(1).split('?');
go(h[0] || 'index', null, h[1] || '');
</script>
</body>
</html>
"""
    Path(a.out).write_text(shell, encoding='utf-8')
    print(Path(a.out).name, round(len(shell.encode()) / 1e6, 2), 'MB · 저장한 API 값', len(snap), '개')


if __name__ == '__main__':
    main()
