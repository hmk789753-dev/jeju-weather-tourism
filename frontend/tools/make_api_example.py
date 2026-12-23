"""서버 오류 때 보여 줄 예시값 파일 만들기 (2026-12-22 홍미경, 팀 결정: 오류가 나면 모든 페이지에 예시값).

api_example_urls.txt 의 주소마다 지금 켜져 있는 백엔드 응답을 받아 assets/js/api_example.js 에 저장합니다.
api.js 가 서버에 연결되지 않거나 5xx 오류일 때만 이 파일을 불러 같은 주소의 응답을 대신 씁니다.

실행 (레포 맨 위에서, 백엔드 서버를 켠 뒤):
    python -X utf8 frontend/tools/make_api_example.py
"""
import json
import sys
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

API = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "jeju-dashboard" / "assets" / "js" / "api_example.js"


def key(line):
    """api.js 가 만드는 주소와 같은 모양 (URLSearchParams 와 같은 인코딩, 순서 유지)."""
    path, _, q = line.partition("?")
    return path + ("?" + urllib.parse.urlencode(urllib.parse.parse_qsl(q, keep_blank_values=True)) if q else "")


data, miss = {}, []
for line in (HERE / "api_example_urls.txt").read_text(encoding="utf-8").splitlines():
    if not line.strip() or line.startswith("#"):
        continue
    k = key(line.strip())
    try:
        with urllib.request.urlopen(API + k, timeout=120) as r:
            data[k] = json.load(r)
    except Exception as e:   # 자료가 없는 주소(404 등)는 건너뜀 → 화면은 그 칸만 '자료 없음'
        miss.append(f"{line.strip()} ({e})")

OUT.write_text(
    f"/* 서버 오류 때 보여 줄 예시값 — {date.today()} 팀 API 응답 저장본. 직접 고치지 말고 frontend/tools/make_api_example.py 로 다시 만드세요.\n"
    "   api.js 가 서버에 연결되지 않거나 5xx 오류일 때만 불러 씀 (평소에는 내려받지 않음). */\n"
    "window.JEJU_API_EXAMPLE = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n",
    encoding="utf-8",
)
print(f"저장 {len(data)}개 · 건너뜀 {len(miss)}개 → {OUT.name} ({OUT.stat().st_size // 1024} KB)")
for m in miss:
    print("  건너뜀:", m)
