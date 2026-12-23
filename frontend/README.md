# frontend — 대시보드 화면

| 폴더 · 파일 | 내용 |
|---|---|
| [`jeju-dashboard/`](jeju-dashboard/README.md) | **지금 쓰는 팀 대시보드.** 메인 + 언제 왐서 · 누게 오맨 · 뭐에 쓰젠 · 어디 감나 (팀 백엔드 API 연결) |
| `tools/make_api_example.py` · `api_example_urls.txt` | 서버가 꺼졌을 때 쓰는 API 응답 저장본(`api_example.js`) 만들기 |
| `tools/build_all_in_one.py` | 대시보드를 HTML 파일 하나로 묶기 |
| `index.html` · `style.css` · `main.js` | 2026-12-17에 처음 만든 메인 와이어프레임 (기록용) |

## 실행

1. 백엔드를 켭니다 ([backend/README.md](../backend/README.md)).
2. VS Code에서 `jeju-dashboard/index.html`을 우클릭 → **Open with Live Server**. 또는 레포 루트에서 아래 명령을 실행하고 http://127.0.0.1:5500 을 엽니다.

```powershell
python -m http.server 5500 --directory frontend/jeju-dashboard
```

## 처음 만든 와이어프레임 (기록용)

- API에 연결하지 않은 화면입니다. 숫자는 2021~2025년 평균을 `main.js`에 직접 적은 값이고, 날씨 칸은 `--`로 남아 있습니다.
- 발표나 시연에는 쓰지 않습니다. 지금 화면은 `jeju-dashboard/`입니다.
