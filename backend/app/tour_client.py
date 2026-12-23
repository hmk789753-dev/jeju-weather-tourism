"""한국관광공사 관광지 집중률 방문자 추이 예측 API (공공데이터포털, 2026-12-23 홍미경). 기관 브리핑 '몰릴 곳'.

API: 한국관광공사_관광지 집중률 방문자 추이 예측 정보 — https://apis.data.go.kr/B551011/TatsCnctrRateService/tatsCnctrRatedList
키 : 루트 .env 의 DATA_GO_KR_KEY (공공데이터포털 일반 인증키, 2026-12-23 활용신청).
주는 것: 오늘부터 30일 동안 관광지마다 날짜별 집중률 (그 관광지가 가장 붐비는 때 = 100 인 상대값, 방문객 수 아님).
제주시(50110) 약 240곳 · 서귀포시(50130) 약 200곳 × 30일 → 한 번에 3,000줄씩 몇 쪽.

kma_client 와 같은 방식: 6시간 메모리 캐시, 실패는 10분 기억, 한 번 호출 3초까지 → 느리거나 실패하면 None (브리핑은 그대로 나옴).
"""
import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor

import httpx

log = logging.getLogger(__name__)

URL = "https://apis.data.go.kr/B551011/TatsCnctrRateService/tatsCnctrRatedList"
CITIES = {"50110": "제주시", "50130": "서귀포시"}
ROWS = 3000
MAX_PAGES = 5
CACHE_SEC = 6 * 3600
FAIL_SEC = 10 * 60
TIMEOUT = 3
_cache: dict[str, tuple[float, list[dict] | None]] = {}


def _city(key: str, code: str) -> list[dict]:
    out = []
    for page in range(1, MAX_PAGES + 1):
        params = {"serviceKey": key, "MobileOS": "ETC", "MobileApp": "jeju-dashboard", "_type": "json",
                  "numOfRows": ROWS, "pageNo": page, "areaCd": "50", "signguCd": code}
        r = httpx.get(URL, params=params, timeout=TIMEOUT)
        r.raise_for_status()
        body = r.json()["response"]
        if body["header"]["resultCode"] != "0000":
            raise RuntimeError(body["header"]["resultMsg"])
        items = body["body"]["items"]
        rows = (items or {}).get("item", []) if isinstance(items, dict) else []
        out += [{"name": x["tAtsNm"], "city": CITIES[code], "date": f"{x['baseYmd'][:4]}-{x['baseYmd'][4:6]}-{x['baseYmd'][6:]}",
                 "rate": float(x["cnctrRate"])} for x in rows]
        if len(rows) < ROWS or page * ROWS >= int(body["body"].get("totalCount") or 0):
            return out
    return out


def concentration() -> list[dict] | None:
    """제주 관광지 날짜별 집중률 [{name, city, date 'YYYY-MM-DD', rate}]. 키가 없거나 실패하면 None."""
    key = os.getenv("DATA_GO_KR_KEY", "").strip()
    if not key:
        return None
    hit = _cache.get("jeju")
    if hit and time.time() - hit[0] < (CACHE_SEC if hit[1] is not None else FAIL_SEC):
        return hit[1]
    try:
        with ThreadPoolExecutor(len(CITIES)) as ex:
            rows = [r for part in ex.map(lambda c: _city(key, c), CITIES) for r in part]
    except Exception as e:   # 주소에 키가 있으므로 오류 종류만 남김
        log.warning("관광지 집중률 API 호출 실패: %s", type(e).__name__)
        rows = None
    _cache["jeju"] = (time.time(), rows or None)
    return rows or None
