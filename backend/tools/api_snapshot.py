"""ORM 전환 전후 API 결과가 같은지 확인하는 도구 (2026-12-21 홍미경). 가이드: docs/10_팀원_작업_가이드.md

서버를 켜지 않아도 됩니다 (앱을 직접 불러서 요청). 팀 DB는 읽기만 합니다.

    # 1) 바꾸기 전: 내 라우터의 GET API 결과 저장
    python tools/api_snapshot.py save api/forecast --out before_forecast.json

    # 2) 코드를 ORM · 층 구조로 바꾼 뒤: 같은 요청을 다시 보내 비교
    python tools/api_snapshot.py compare before_forecast.json

- 첫 인자 = URL 앞부분(prefix). 앞의 / 는 빼고 써도 됩니다 (api/forecast). 그 아래 GET API 중 필수 값이 없는 것을 모두 부릅니다.
- 필수 값이 있거나 특정 값으로 보고 싶은 요청은 --url 로 더합니다 (여러 번 가능):
    --url "api/season/region?region_name=애월읍&season=여름"
- 결과 파일은 snapshots/ 폴더에 두세요 (.gitignore 로 커밋되지 않음).
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/ 를 import 경로에

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


def norm(u: str) -> str:
    """'api/forecast' 처럼 앞의 / 를 빼고 써도 되게 (Git Bash 는 /api/... 를 파일 경로로 바꿔 버림)."""
    return "/" + u.lstrip("/")


def auto_urls(prefix: str) -> list[str]:
    """prefix 아래 GET API 중 경로 변수·필수 값이 없는 것."""
    prefix = norm(prefix)
    spec = app.openapi()["paths"]
    urls = []
    for path, ops in spec.items():
        op = ops.get("get")
        if not op or not path.startswith(prefix) or "{" in path:
            continue
        if any(p.get("required") for p in op.get("parameters", [])):
            print(f"  (건너뜀: 필수 값 있음 → --url 로 직접 넣기) {path}")
            continue
        urls.append(path)
    return sorted(urls)


def call_all(urls: list[str]) -> dict:
    client = TestClient(app)
    out = {}
    for u in urls:
        r = client.get(u)
        out[u] = {"status": r.status_code, "body": r.json() if "json" in r.headers.get("content-type", "") else r.text}
        print(f"  {r.status_code}  {u}")
    return out


def diff(a, b, path="", limit=10, found=None):
    """처음 다른 곳 몇 개만 찾아서 보여 줌."""
    found = [] if found is None else found
    if len(found) >= limit:
        return found
    if type(a) is not type(b) and not (isinstance(a, (int, float)) and isinstance(b, (int, float))):
        found.append(f"{path}: 형태 다름 {type(a).__name__} → {type(b).__name__}")
    elif isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                found.append(f"{path}.{k}: {'새로 생김' if k not in a else '없어짐'}")
            else:
                diff(a[k], b[k], f"{path}.{k}", limit, found)
    elif isinstance(a, list):
        if len(a) != len(b):
            found.append(f"{path}: 행 수 {len(a)} → {len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            diff(x, y, f"{path}[{i}]", limit, found)
    elif a != b:
        found.append(f"{path}: {a!r} → {b!r}")
    return found


def main():
    ap = argparse.ArgumentParser(description="ORM 전환 전후 API 결과 비교")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("save", help="지금 결과 저장 (바꾸기 전)")
    s.add_argument("prefix", help="예: /api/forecast")
    s.add_argument("--url", action="append", default=[], help="직접 넣을 요청 (필수 값 있는 API)")
    s.add_argument("--out", required=True, help="저장할 파일 이름")
    c = sub.add_parser("compare", help="저장한 결과와 지금 결과 비교 (바꾼 뒤)")
    c.add_argument("file")
    a = ap.parse_args()

    if a.cmd == "save":
        urls = auto_urls(a.prefix) + [norm(u) for u in a.url]
        if not urls:
            sys.exit("부를 API가 없습니다. prefix 를 확인하거나 --url 로 넣으세요.")
        data = call_all(urls)
        Path(a.out).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\n저장: {a.out} (API {len(urls)}개)")
        return

    before = json.loads(Path(a.file).read_text(encoding="utf-8"))
    after = call_all(list(before))
    bad = 0
    print()
    for u in before:
        d = ([f"상태 코드 {before[u]['status']} → {after[u]['status']}"] if before[u]["status"] != after[u]["status"]
             else diff(before[u]["body"], after[u]["body"]))
        if d:
            bad += 1
            print(f"✗ {u}")
            for line in d:
                print(f"    {line}")
        else:
            print(f"✓ {u}")
    print(f"\n{len(before) - bad}/{len(before)}개 같음" + ("" if bad else " — 전환 성공 👍"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
