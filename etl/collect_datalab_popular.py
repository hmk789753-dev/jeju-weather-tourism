# -*- coding: utf-8 -*-
"""한국관광 데이터랩 '지역별 관광 현황 › 인기관광지' 제주 월별 수집 (2018-01 ~ 2026-11).

페이지: https://datalab.visitkorea.or.kr/datalab/portal/loc/getAreaDataForm.do (인기관광지 탭, tabDiv=6)
화면 안내에는 "2020년 1월부터"라고 되어 있지만, 2018-01로 조회해도 자료가 나옵니다 (2026-12-17 확인).

받는 차트 (qid)
- 인기관광지 순위 Top 100 (모바일 내비게이션 목적지 검색 수). 기간을 넓히면 합산 순위가 되므로 **한 달씩** 받음
    LN_03_01_038 전체 / LN_03_01_036 현지인 / LN_03_01_037 외지인
- 주요 유료관광지점 입장객 수 (문화체육관광부 집계, 행에 BASE_YM이 있어 **1년씩** 받아도 월별로 나옴)
    LN_03_012_001_001 전체 / _002 내국인 / _003 외국인

차단 안 당하게 (visitkorea_daily.py 와 같은 방식)
- 요청 사이 5~10초 무작위 대기, 60건마다 10분 휴식, 한 번 실행에 최대 1000건
- 응답이 평소보다 느리거나 오류가 나면 대기를 늘림 (최대 6배), 계속 느리면 20분 휴식
- 403·429·HTML 응답이면 바로 멈춤. 받은 달은 raw/ 에 저장돼 있어 다시 실행하면 이어서 받음

실행 (레포 루트에서)
    python etl/collect_datalab_popular.py --test   # 첫 요청 1건씩만 받아 응답 확인
    python etl/collect_datalab_popular.py          # 전체 (약 340건, 1.5~2시간)
결과: data/raw/datalab_popular/raw/*.json (요청 1건 = 파일 1개), data/raw/datalab_popular/<qid>.csv
DB 적재는 etl/load_datalab_popular.py
"""
import argparse
import csv
import json
import os
import random
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

# ===================== 설정 =====================
START_YM, END_YM = (2018, 1), (2026, 11)
SGG_CD, SGG_NM = "50", "제주특별자치도"

RANK_QIDS = {            # 한 달씩
    "LN_03_01_038": "인기관광지_전체",
    "LN_03_01_036": "인기관광지_현지인",
    "LN_03_01_037": "인기관광지_외지인",
}
ADMISSION_QIDS = {       # 1년씩 (행마다 BASE_YM)
    "LN_03_012_001_001": "유료관광지점_입장객_전체",
    "LN_03_012_001_002": "유료관광지점_입장객_내국인",
    "LN_03_012_001_003": "유료관광지점_입장객_외국인",
}

SLEEP_SEC, SLEEP_JITTER = 5.0, 5.0       # 실제 대기 5~10초
BATCH_SIZE, BATCH_REST_SEC = 60, 600     # 60건마다 10분 휴식
MAX_PER_RUN = 1000

SLOW_RATIO, SLOW_MIN_EXTRA = 2.0, 0.5    # 평소의 2배 이상 + 0.5초 이상 늦으면 '느림'
SLOW_MULT, ERROR_MULT, RECOVER_MULT = 1.5, 2.0, 0.9
MAX_FACTOR, MAX_STREAK, LONG_REST_SEC = 6.0, 5, 1200
# ===============================================

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "raw" / "datalab_popular"
RAW_DIR = OUT_DIR / "raw"

BASE = "https://datalab.visitkorea.or.kr"
API = BASE + "/visualize/getTempleteData.do"
REFERER = BASE + "/datalab/portal/loc/getAreaDataForm.do"


class BlockedError(Exception):
    pass


class Throttle:
    """응답시간·오류를 보고 요청 간 대기 시간을 자동 조절 (visitkorea_daily.py 와 같음)"""

    def __init__(self, log_path):
        self.factor, self.baseline, self.samples, self.streak = 1.0, {}, {}, 0
        new = not log_path.exists()
        self._f = open(log_path, "a", encoding="utf-8-sig", newline="")
        self._w = csv.writer(self._f)
        if new:
            self._w.writerow(["시각", "qid", "구간", "결과", "응답시간(초)", "기준(초)", "배수", "대기(초)"])

    def _bump(self, mult):
        self.factor = min(MAX_FACTOR, self.factor * mult)

    def on_success(self, qid, elapsed):
        s, base = self.samples.setdefault(qid, []), self.baseline.get(qid)
        if base is None:
            s.append(elapsed)
            if len(s) >= 3:
                self.baseline[qid] = sorted(s)[len(s) // 2]
            return "기준측정"
        if elapsed >= base * SLOW_RATIO and elapsed >= base + SLOW_MIN_EXTRA:
            self._bump(SLOW_MULT)
            return "느림"
        self.baseline[qid] = base * 0.9 + elapsed * 0.1
        self.factor = max(1.0, self.factor * RECOVER_MULT)
        return "정상"

    def on_error(self):
        self._bump(ERROR_MULT)

    def wait(self):
        sec = (SLEEP_SEC + random.uniform(0, SLEEP_JITTER)) * self.factor
        self.streak = self.streak + 1 if self.factor >= MAX_FACTOR else 0
        if self.streak >= MAX_STREAK:
            print(f"  ※ 서버가 계속 느립니다. {LONG_REST_SEC // 60}분 휴식", flush=True)
            sec, self.streak, self.factor = LONG_REST_SEC, 0, MAX_FACTOR / 2
        time.sleep(sec)
        return sec

    def log(self, qid, period, status, elapsed, waited):
        base = self.baseline.get(qid)
        self._w.writerow([time.strftime("%Y-%m-%d %H:%M:%S"), qid, period, status,
                          f"{elapsed:.2f}" if elapsed is not None else "", f"{base:.2f}" if base else "",
                          f"{self.factor:.2f}", f"{waited:.1f}" if waited is not None else ""])
        self._f.flush()


def fetch(params, throttle, retries=3):
    body = urllib.parse.urlencode(params).encode("utf-8")
    headers = {
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        "X-Requested-With": "XMLHttpRequest",
        "Referer": REFERER,
        "User-Agent": "Mozilla/5.0",
    }
    for i in range(retries):
        text = ""
        try:
            t0 = time.monotonic()
            req = urllib.request.Request(API, data=body, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=60) as r:
                text = r.read().decode("utf-8")
            return json.loads(text), time.monotonic() - t0
        except urllib.error.HTTPError as e:
            if e.code in (403, 429):
                raise BlockedError(f"HTTP {e.code}: 서버가 요청을 거부했습니다.")
            throttle.on_error()
            ra = e.headers.get("Retry-After") if e.headers else None
            sec = int(ra) if ra and ra.isdigit() else 30 * (2 ** i)
            print(f"  ! HTTP {e.code}({i + 1}/{retries}) → {sec}초 대기", flush=True)
            time.sleep(sec)
        except json.JSONDecodeError:
            raise BlockedError("JSON 이 아닌 응답(차단·파라미터 오류 가능): " + text[:200])
        except Exception as e:  # 타임아웃·네트워크 오류
            throttle.on_error()
            sec = 30 * (2 ** i)
            print(f"  ! 오류({i + 1}/{retries}): {e} → {sec}초 대기", flush=True)
            time.sleep(sec)
    raise BlockedError("재시도 초과")


def months():
    y, m = START_YM
    while (y, m) <= END_YM:
        yield f"{y}{m:02d}"
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def jobs():
    """(qid, 시작 YYYYMM, 끝 YYYYMM) 목록. 순위는 달마다, 입장객은 해마다."""
    out = [(q, ym, ym) for ym in months() for q in RANK_QIDS]
    for y in range(START_YM[0], END_YM[0] + 1):
        a = f"{y}01" if y > START_YM[0] else f"{START_YM[0]}{START_YM[1]:02d}"
        b = f"{y}12" if y < END_YM[0] else f"{END_YM[0]}{END_YM[1]:02d}"
        out += [(q, a, b) for q in ADMISSION_QIDS]
    return out


def params(qid, a, b):
    return {
        "SGG_CD": SGG_CD, "SGG_NM": SGG_NM, "BASE_YM1": a, "BASE_YM2": b, "tabDiv": "6",
        "srchAreaDate": "1", "dispYn": "Y", "touDivCd": "2", "srchTypeText": "",
        "sggIntgYnFlag": "N", "sggIntgYnFlag2": "N", "yearOverGlobal": "N", "qid": qid,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true", help="qid마다 첫 구간 1건만 받아 응답 구조 출력 (저장 안 함)")
    args = ap.parse_args()

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    plan = jobs()
    if args.test:
        plan = list({j[0]: j for j in reversed(plan)}.values())   # qid마다 첫 구간
    todo = [j for j in plan if args.test or not (RAW_DIR / f"{j[0]}_{j[1]}_{j[2]}.json").exists()]
    print(f"전체 {len(plan)}건 중 받을 것 {len(todo)}건", flush=True)

    throttle = Throttle(OUT_DIR / "monitor_log.csv")
    for sent, (qid, a, b) in enumerate(todo):
        if sent >= MAX_PER_RUN:
            print(f"1회 최대 요청 수({MAX_PER_RUN}) 도달. 다시 실행하면 이어서 받습니다.")
            break
        if sent and sent % BATCH_SIZE == 0:
            print(f"  {BATCH_SIZE}건마다 휴식: {BATCH_REST_SEC}초", flush=True)
            time.sleep(BATCH_REST_SEC)
        try:
            data, elapsed = fetch(params(qid, a, b), throttle)
        except BlockedError as e:
            throttle.log(qid, f"{a}~{b}", "차단중단", None, None)
            print(f"\n[중단] {e}\n받은 구간은 저장됐습니다. 몇 시간 뒤 SLEEP_SEC 를 늘려 다시 실행하세요.")
            break
        rows = data.get("list") or []
        if args.test:
            print(f"{qid} {a}~{b}: {len(rows)}행 | 예시 {json.dumps(rows[:2], ensure_ascii=False)[:400]}", flush=True)
        else:
            (RAW_DIR / f"{qid}_{a}_{b}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        status = throttle.on_success(qid, elapsed)
        print(f"[{sent + 1}/{len(todo)}] {qid} {a}~{b}: {len(rows)}행 | 응답 {elapsed:.2f}초 {status} | 배수 {throttle.factor:.1f}",
              flush=True)
        if sent + 1 < len(todo):
            throttle.log(qid, f"{a}~{b}", status, elapsed, throttle.wait())
    if not args.test:
        merge()


def merge():
    """raw JSON → qid별 CSV (엑셀용 utf-8-sig). 순위 표에는 기준월(base_ym) 열을 붙임"""
    by_qid = {}
    for f in sorted(RAW_DIR.glob("*.json")):
        qid, a, b = f.stem.rsplit("_", 2)
        for row in json.loads(f.read_text(encoding="utf-8")).get("list") or []:
            rec = {"qid": qid, "시작월": a, "종료월": b}
            rec.update(row)
            by_qid.setdefault(qid, []).append(rec)
    for qid, rows in by_qid.items():
        cols = list(dict.fromkeys(k for r in rows for k in r))
        out = OUT_DIR / f"{qid}.csv"
        with open(out, "w", encoding="utf-8-sig", newline="") as fp:
            w = csv.DictWriter(fp, fieldnames=cols)
            w.writeheader()
            w.writerows(rows)
        print(f"저장: {out} ({len(rows)}행)")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n중단됨. 다시 실행하면 받은 구간은 건너뜁니다.")
        sys.exit(1)
