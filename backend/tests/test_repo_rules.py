"""저장소에 다시 들어오면 안 되는 코드 확인 (2026-12-22 강사 피드백: XSS · 내부 주소). DB·AI 서버 없이 돕니다."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def found(pattern: str, files) -> list[str]:
    """주석이 아닌 줄에서 pattern 이 나오는 곳"""
    return [f"{p.relative_to(ROOT)}:{i}" for p in files for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
            if re.search(pattern, line) and not line.strip().startswith(("*", "·", "//", "#"))]


def test_screen_uses_safe_dom_only():
    # 화면 조각은 dom.js 의 JejuDom.set / frag 로만
    files = [p for d in ("*.js", "*.html", "*.py") for p in (ROOT / "frontend").rglob(d)]
    assert len(files) > 15
    assert found(r"\.(innerHTML|outerHTML)\b|insertAdjacentHTML|document\.write|\bon(click|error|load)=[\"']", files) == []


def test_no_source_label_on_screen():
    # 2026-12-23 강사 피드백: 출처·내부 정보 문구는 화면에 쓰지 않음
    assert found(r"실제 데이터 · 팀 DB", (ROOT / "frontend").rglob("*.js")) == []


def test_no_request_url_in_backend():
    assert found(r"request\.url", (ROOT / "backend" / "app").rglob("*.py")) == []


def test_screen_knows_db_down_message():
    # api.js 는 이 문구가 온 503 만 'DB 꺼짐'으로 봄 → 서버 문구를 바꾸면 화면도 같이 바꿔야 함
    from app.logging_setup import DB_UNAVAILABLE
    js = (ROOT / "frontend/jeju-dashboard/assets/js/api.js").read_text(encoding="utf-8")
    assert f"var DB_OFF = '{DB_UNAVAILABLE}';" in js


def test_no_private_address_in_repo():
    # 강의실 내부망 주소는 .env 에만 (127.0.0.1 은 내 PC 라 괜찮음)
    files = [p for d in ("backend", "frontend", "docs", "weather", "db", "etl") for e in ("*.py", "*.js", "*.html", "*.md", ".env.example") for p in (ROOT / d).rglob(e)
             if ".venv" not in p.parts]   # 내 PC에 설치한 라이브러리는 저장소에 올라가지 않으므로 뺌
    files += [ROOT / "README.md", ROOT / ".env.example"]
    # 시험에 가짜 주소가 필요하면 문서용 주소 203.0.113.x 를 씀
    assert found(r"(?<![\d.])(172\.(1[6-9]|2\d|3[01])|192\.168|10\.\d{1,3}\.\d{1,3})\.\d", files) == []
