"""인기관광지 이름 → 카카오 로컬 키워드 검색 → 좌표 → 행정 읍면동. 직접 만든 대응표(spot_region.py)와 비교한다.
실행: python region/geocode_spots.py   (먼저 clean_data.py 로 jeju_popular_spots_monthly.csv 를 만들어 둘 것)
필요: 저장소 최상위 .env 의 KAKAO_REST_API_KEY (카카오 디벨로퍼스 REST API 키)

출력
  - data/jeju_popular_spots.csv : 관광지 1곳당 1행 (분류·읍면동·순위 요약 + 카카오 좌표). 팀 DB popular_spot 테이블
  - data/jeju_popular_spots_geocode.csv : 대응표와 카카오 결과 비교 (관광지당 1행)
      · 카카오_장소명 / 카카오_주소 / 위도·경도 : 검색 결과 5개 중 고른 것 (같은 시군구·같은 이름 우선)
      · 읍면동_좌표 : 좌표를 행정동 경계에 대 본 결과
      · 대응표_읍면동 : spot_region.py 값,  일치 : 두 값이 같은지
카카오에는 관광지 이름만 보낸다.
"""
import os
import re
import time

import pandas as pd
import requests
from dotenv import load_dotenv

from geo_region import assign_region
from spot_region import SPOT_REGION

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = "https://dapi.kakao.com/v2/local/search/keyword.json"
JEJU_RECT = "126.10,33.10,127.00,33.60"  # 제주 본섬·우도·마라도 (추자도 제외, 이 목록엔 추자도 없음)


def norm(s):
    return re.sub(r"\s+|[()&·]", "", s)


def search(session, query):
    r = session.get(URL, params={"query": query, "rect": JEJU_RECT, "size": 5}, timeout=10)
    r.raise_for_status()
    return r.json()["documents"]


def pick(docs, name, city):
    """같은 시군구 → 이름이 같거나 포함 → 검색 순위 순으로 고른다."""
    def score(i, d):
        pn = norm(d["place_name"])
        return ((city in d["address_name"]) * 4
                + (pn == norm(name)) * 2
                + (norm(name) in pn or pn in norm(name)) * 1,
                -i)
    i, d = max(enumerate(docs), key=lambda t: score(*t))
    return d


def queries(name):
    """원래 이름 → '제주'·지점 표기 뗀 이름 순으로 시도"""
    q = [name]
    short = re.sub(r"제주(점)?$|^제주|제주중문점$|성읍점$|연동$", "", name).strip()
    if short and short != name:
        q.append(short)
    return q


def main():
    load_dotenv(os.path.join(ROOT, ".env"))
    key = os.getenv("KAKAO_REST_API_KEY")
    if not key:
        raise SystemExit(".env 에 KAKAO_REST_API_KEY 가 없습니다")
    s = requests.Session()
    s.headers["Authorization"] = f"KakaoAK {key}"

    spots = pd.read_csv(f"{ROOT}/data/jeju_popular_spots_monthly.csv", encoding="utf-8-sig")
    spots = spots.groupby("관광지명").agg(시군구=("시군구", "first"), 검색건수=("검색건수", "sum")).reset_index()

    rows = []
    for r in spots.itertuples():
        found = None
        for q in queries(r.관광지명):
            docs = search(s, q)
            time.sleep(0.1)
            if docs:
                found = (q, pick(docs, r.관광지명, r.시군구))
                break
        row = {"관광지명": r.관광지명, "시군구": r.시군구, "검색건수": r.검색건수}
        if found:
            q, d = found
            row.update(검색어=q, 카카오_장소명=d["place_name"], 카카오_주소=d["address_name"],
                       카카오_도로명=d["road_address_name"], 카카오_분류=d["category_name"],
                       위도=float(d["y"]), 경도=float(d["x"]))
        rows.append(row)

    df = pd.DataFrame(rows)
    has = df["위도"].notna()
    reg = assign_region(df.loc[has, "위도"], df.loc[has, "경도"], max_dist_m=1500)
    df.loc[has, "읍면동_좌표"] = reg["읍면동"].values
    df["대응표_읍면동"] = df["관광지명"].map(SPOT_REGION)
    df["일치"] = df["읍면동_좌표"] == df["대응표_읍면동"]
    df["이름일치"] = [isinstance(k, str) and (norm(a) in norm(k) or norm(k) in norm(a))
                    for a, k in zip(df["관광지명"], df["카카오_장소명"])]
    df = df.sort_values(["일치", "검색건수"], ascending=[True, False])
    df.to_csv(f"{ROOT}/data/jeju_popular_spots_geocode.csv", index=False, encoding="utf-8-sig")

    # 관광지 1곳당 1행 (팀 DB popular_spot 테이블, 지도용). 읍면동은 대응표 값, 좌표는 카카오 값
    m = pd.read_csv(f"{ROOT}/data/jeju_popular_spots_monthly.csv", encoding="utf-8-sig", dtype={"행정동코드": "Int64"})
    total = m[m["연령대"] == "전체"]
    info = m.groupby("관광지명").agg(분류=("분류", "first"), 시군구=("시군구", "first"),
                                   읍면동=("읍면동", "first"), 행정동코드=("행정동코드", "first"))
    info["행정동코드"] = info["행정동코드"].astype("Int64")  # 빈칸 때문에 실수(5011025900.0)가 되지 않게
    info["순위권_개월수"] = total.groupby("관광지명")["연월"].nunique().reindex(info.index).fillna(0).astype(int)
    info["최고순위"] = total.groupby("관광지명")["순위"].min().reindex(info.index).astype("Int64")
    info["전체_검색건수합계"] = total.groupby("관광지명")["검색건수"].sum().reindex(info.index).fillna(0).astype(int)
    info["처음_순위권"] = m.groupby("관광지명")["연월"].min()
    info["마지막_순위권"] = m.groupby("관광지명")["연월"].max()
    geo = df.set_index("관광지명")[["위도", "경도", "카카오_장소명", "카카오_주소", "카카오_도로명", "카카오_분류", "읍면동_좌표"]]
    spot = info.join(geo).reset_index().sort_values("전체_검색건수합계", ascending=False)
    spot.to_csv(f"{ROOT}/data/jeju_popular_spots.csv", index=False, encoding="utf-8-sig")
    print(f"jeju_popular_spots.csv: {len(spot)}곳, 좌표 있음 {spot['위도'].notna().sum()}곳")

    print(f"관광지 {len(df)}곳: 카카오 결과 있음 {has.sum()}, 대응표와 일치 {df['일치'].sum()}, "
          f"다름 {(has & ~df['일치']).sum()}, 결과 없음 {(~has).sum()}")


if __name__ == "__main__":
    main()
