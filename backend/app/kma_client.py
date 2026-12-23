"""기상청 ASOS 일자료 API (공공데이터포털, 2026-12-22 홍미경).

API: 기상청_지상(종관, ASOS) 일자료 조회서비스 — https://apis.data.go.kr/1360000/AsosDalyInfoService/getWthrDataList
키 : 루트 .env 의 DATA_GO_KR_KEY (공공데이터포털 일반 인증키). 키가 없거나 호출이 실패하면 None — 예측은 그대로 나옴.
DB(weather_station_monthly)와 2025-01 · 2026-08 · 2026-10 × 관측소 4곳을 비교해 평균기온·강수량·강수일·순간풍속·폭염일이 모두 같음을 확인.

예측하는 달이 이미 시작됐으면(예: 오늘 12-22 → 11월 전부 · 12월 1~21일) 그 달 실제 날씨를 받아 옵니다.
같은 달은 6시간 동안 다시 부르지 않습니다(메모리 캐시). 실패도 10분 동안 기억해 상자를 열 때마다 다시 기다리지 않습니다.
한 번 호출은 3초까지만 기다립니다 — 화면(api.js)은 8초면 포기하므로, 기상청이 느려도 예측은 먼저 나오게 (12-23 리뷰 반영).
"""
import calendar
import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import httpx

log = logging.getLogger(__name__)

URL = "https://apis.data.go.kr/1360000/AsosDalyInfoService/getWthrDataList"
STATIONS = (184, 185, 188, 189)   # 제주 · 고산 · 성산 · 서귀포 (DB 와 같은 4곳)
CACHE_SEC = 6 * 3600
FAIL_SEC = 10 * 60   # 실패(None)를 기억하는 시간
TIMEOUT = httpx.Timeout(2, connect=1)   # 연결 1초 + 읽기 2초 → 최악이어도 약 3초 (숫자 3 하나면 연결 · 읽기에 각각 3초라 더 길어짐, 2026-12-23 강사 피드백)
_cache: dict[tuple, tuple[float, dict | None]] = {}


def _num(v) -> float | None:
    try:
        return float(v) if v not in ("", None) else None
    except ValueError:
        return None


def _days(key: str, stn: int, a: date, b: date) -> list[dict]:
    params = {"serviceKey": key, "pageNo": 1, "numOfRows": 40, "dataType": "JSON", "dataCd": "ASOS", "dateCd": "DAY",
              "startDt": a.strftime("%Y%m%d"), "endDt": b.strftime("%Y%m%d"), "stnIds": stn}
    r = httpx.get(URL, params=params, timeout=TIMEOUT)
    r.raise_for_status()
    body = r.json()["response"]
    if body["header"]["resultCode"] != "00":
        raise RuntimeError(body["header"]["resultMsg"])
    items = body["body"]["items"]
    return items["item"] if items else []


def month_weather(ym: str, today: date | None = None) -> dict | None:
    """한 달의 관측 날씨 (관측소 4곳 → 월 하나, DB 와 같은 방식으로 묶음).

    평균기온·강수량·강수일·폭염일 = 4곳 평균, 최대 순간풍속 = 4곳 중 최대.
    아직 시작 안 한 달이거나 키가 없거나 실패하면 None.
    """
    today = today or date.today()
    y, m = int(ym[:4]), int(ym[5:])
    first, last = date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1])
    end = min(last, today - timedelta(days=1))   # API 는 어제까지
    if end < first:
        return None
    key = os.getenv("DATA_GO_KR_KEY", "").strip()
    if not key:
        return None
    ck = (ym, end)
    hit = _cache.get(ck)
    if hit and time.time() - hit[0] < (CACHE_SEC if hit[1] is not None else FAIL_SEC):
        return hit[1]
    try:
        with ThreadPoolExecutor(len(STATIONS)) as ex:
            per = list(ex.map(lambda s: _days(key, s, first, end), STATIONS))
    except Exception as e:   # 네트워크·키 문제 → 관측 없이 예측만 (오류 종류만 남김: 주소에 키가 있음)
        log.warning("기상청 ASOS 호출 실패 (%s): %s", ym, type(e).__name__)
        _cache[ck] = (time.time(), None)
        return None
    if any(not d for d in per):
        _cache[ck] = (time.time(), None)
        return None
    st = []
    for d in per:
        ta = [v for v in (_num(x.get("avgTa")) for x in d) if v is not None]
        rn = [_num(x.get("sumRn")) or 0 for x in d]
        st.append({"temp": sum(ta) / len(ta) if ta else None, "rain": sum(rn), "rain_days": sum(1 for v in rn if v >= 0.1),
                   "gust": max((_num(x.get("maxInsWs")) or 0) for x in d),
                   "heat": sum(1 for x in d if (_num(x.get("maxTa")) or 0) >= 33)})
    temps = [s["temp"] for s in st if s["temp"] is not None]
    out = {"days": min(len(d) for d in per), "days_in_month": last.day, "complete": end == last,
           "until": end.isoformat(),
           "temp_c": round(sum(temps) / len(temps), 1) if temps else None,
           "rain_mm": round(sum(s["rain"] for s in st) / len(st), 1),
           "rain_days": round(sum(s["rain_days"] for s in st) / len(st), 1),
           "max_gust_ms": round(max(s["gust"] for s in st), 1),
           "heatwave_days": round(sum(s["heat"] for s in st) / len(st), 1)}
    _cache[ck] = (time.time(), out)
    return out
