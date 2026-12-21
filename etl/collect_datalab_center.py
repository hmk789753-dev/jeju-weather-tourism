# -*- coding: utf-8 -*-
"""한국관광 데이터랩 '지역별 관광 현황 › 중심-연관관광지' 제주 월별 중심 관광지 수집 (2020-01 ~ 2026-10).

페이지: https://datalab.visitkorea.or.kr/datalab/portal/loc/getTourLocalDataForm.do
  화면이 표를 받을 때 쓰는 조회 요청(/visualize/getTempleteData.do, qid=LN_03_01_043)을 그대로 씀 (로그인 다운로드 아님).
  지역 = 제주특별자치도 전체(SGG_CD=50) 하나만. 한 달 = 요청 1건 = 중심 관광지 상위 100곳.
  중심 관광지 = 내비게이션 목적지 자료에서 다른 관광지와 가장 많이 이어지는 곳 (DGRE_CNTRL = 연결 중심성).

차단 방지: collect_datalab_popular.py 와 같은 방식 (요청 간 5~10초 + 응답이 느려지면 자동으로 더 쉼,
          60건마다 10분 휴식, 403·429 면 즉시 멈춤). 받은 달은 파일로 남겨 다시 실행하면 이어서 받음.

실행 (저장소 맨 위에서):
    python etl/collect_datalab_center.py --test   # 첫 달 1건만 받아 응답 확인 (저장 안 함)
    python etl/collect_datalab_center.py          # 전체 82건 (약 15~25분)
결과: data/raw/datalab_center/raw/LN_03_01_043_YYYYMM.json (원본), data/raw/datalab_center/center_spot_monthly.csv (합본)
"""
import argparse
import csv
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import collect_datalab_popular as base  # Throttle · fetch · BlockedError 재사용

START_YM, END_YM = (2020, 1), (2026, 10)
SGG_CD = "50"                 # 제주특별자치도 전체
QID = "LN_03_01_043"          # 중심관광지

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "raw" / "datalab_center"
RAW_DIR = OUT_DIR / "raw"
base.REFERER = base.BASE + "/datalab/portal/loc/getTourLocalDataForm.do"

COLS = ["BASE_YM", "RK", "CNTRL_TAR_NM", "CNTRL_SGG_CD", "CNTRL_SGG_NM", "CNTRL_CATE_NM_LARGE", "CNTRL_CATE_NM_MIDL",
        "DGRE_CNTRL", "CNTRL_POI_X_COORD", "CNTRL_POI_Y_COORD", "CNTRL_POI_ID"]


def months():
    y, m = START_YM
    while (y, m) <= END_YM:
        yield f"{y}{m:02d}"
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def params(ym):
    return {"SGG_CD": SGG_CD, "BASE_YM1": ym, "BASE_YM2": ym, "srchAreaDate": "1", "fileWriteYn": "N",
            "qid": QID, "dnname": "중심관광지"}


def merge():
    """받은 달 파일을 CSV 하나로 합침."""
    rows = []
    for f in sorted(RAW_DIR.glob(f"{QID}_*.json")):
        rows += json.loads(f.read_text(encoding="utf-8")).get("list", [])
    with open(OUT_DIR / "center_spot_monthly.csv", "w", encoding="utf-8-sig", newline="") as fp:
        w = csv.DictWriter(fp, fieldnames=COLS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    yms = sorted({r["BASE_YM"] for r in rows})
    print(f"합본: {len(rows)}행, {len(yms)}개월 ({yms[0] if yms else '-'} ~ {yms[-1] if yms else '-'})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true", help="첫 달 1건만 받아 응답 확인 (저장 안 함)")
    args = ap.parse_args()

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    plan = list(months())
    todo = plan[:1] if args.test else [ym for ym in plan if not (RAW_DIR / f"{QID}_{ym}.json").exists()]
    print(f"전체 {len(plan)}건 중 받을 것 {len(todo)}건", flush=True)

    throttle = base.Throttle(OUT_DIR / "monitor_log.csv")
    for sent, ym in enumerate(todo):
        if sent and sent % base.BATCH_SIZE == 0:
            print(f"  {base.BATCH_SIZE}건마다 휴식: {base.BATCH_REST_SEC}초", flush=True)
            time.sleep(base.BATCH_REST_SEC)
        try:
            data, elapsed = base.fetch(params(ym), throttle)
        except base.BlockedError as e:
            print(f"!! 멈춤 ({ym}): {e}\n   잠시 뒤 다시 실행하면 받은 달은 건너뛰고 이어서 받습니다.", flush=True)
            throttle.log(QID, ym, "차단/중단", None, None)
            sys.exit(1)
        n = len(data.get("list", []))
        status = throttle.on_success(QID, elapsed)
        if args.test:
            print(json.dumps(data.get("list", [])[:2], ensure_ascii=False, indent=1))
            print(f"{ym}: {n}행, {elapsed:.2f}초")
            return
        if n == 0:
            print(f"  {ym}: 0행 (데이터랩에 이 달 자료 없음) — 저장 안 함", flush=True)
        else:
            (RAW_DIR / f"{QID}_{ym}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        waited = throttle.wait() if sent < len(todo) - 1 else 0
        throttle.log(QID, ym, status, elapsed, waited)
        print(f"  [{sent + 1}/{len(todo)}] {ym}: {n}행 {elapsed:.2f}초 ({status}) → {waited:.0f}초 쉼", flush=True)
    merge()


if __name__ == "__main__":
    main()
