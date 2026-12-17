"""해수욕장 정보 / VISIT JEJU 여행장소 / 입도 관광객 원본 CSV를 분석하기 좋은 형태로 정리한다.
팀 DB 업로드는 upload_db.py 에서 한다. 실행: python region/clean_data.py (어느 폴더에서 실행해도 저장소의 data/ 를 씀)

입력
  - data/raw/jeju_beaches_raw.csv : 제주특별자치도 해수욕장정보 (2016~2025, 12개 해변)
  - data/raw/jeju_places_raw.csv  : 제주관광공사 VISIT JEJU 여행장소 (사용자 여행일정에 입력된 장소)
  - data/raw/jeju_visitors_monthly_raw.csv : 제주 월간 입도 관광객 (2016-01~2026-10)
  - data/jeju_visitors_daily.csv  : 제주 일별 입도 관광객 (2016-01-01~2026-10-31)
  - data/raw/datalab_marine/*.zip : 한국관광 데이터랩 '연안' 화면 다운로드 (1년 단위 zip)
  - data/raw/jeju_popular_spots_monthly_raw.csv : 제주 인기관광지 월별 검색 순위 (2018-01~2026-10, 연령대별 30위)

출력 (data/)
  - jeju_beaches_info.csv    : 해변별 시설 정보 (해변당 1행)
  - jeju_beaches_yearly.csv  : 해변별 연도별 이용객 수
  - jeju_places_clean.csv    : 정리된 여행장소 (입력 1건당 1행)
  - jeju_places_summary.csv  : 장소별 집계 (장소당 1행, 언급횟수 순)
  - jeju_visitors_monthly.csv : 월별 입도 관광객 + 파생 지표
  - jeju_visitors_daily_clean.csv : 일별 입도 관광객 (빈 날 보간)
  - jeju_marine_visitors_monthly.csv       : 연안/비연안 월별 외지인 방문자
  - jeju_marine_visitors_region_yearly.csv : 읍면동별 1년(12월~11월) 방문자
  - jeju_region_coastal_type.csv           : 43개 읍면동 연안 도시/연안 어촌/비연안 구분
  - jeju_popular_spots_monthly.csv         : 월별·연령대별 인기관광지 30위 (표준명·분류·시군구 통일, 읍면동)
"""
import os

import pandas as pd

from geo_region import assign_region, load_regions
from spot_region import SPOT_REGION

# 저장소 최상위 폴더 기준 경로 (어느 폴더에서 실행해도 같은 data/ 를 씀)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
OUT = os.path.join(ROOT, "data")

# 팀 공통 지역 키: 제주 43개 행정 읍면동 (팀 날씨 테이블 region_weather_station 과 같은 목록)
REGIONS = {
    "제주시": ["한림읍", "애월읍", "구좌읍", "조천읍", "한경면", "추자면", "우도면",
            "일도1동", "일도2동", "이도1동", "이도2동", "삼도1동", "삼도2동", "용담1동", "용담2동",
            "건입동", "화북동", "삼양동", "봉개동", "아라동", "오라동", "연동", "노형동",
            "외도동", "이호동", "도두동"],
    "서귀포시": ["대정읍", "남원읍", "성산읍", "안덕면", "표선면",
             "송산동", "정방동", "중앙동", "천지동", "효돈동", "영천동", "동홍동", "서홍동",
             "대륜동", "대천동", "중문동", "예래동"],
}
REGION_NAMES = {n for names in REGIONS.values() for n in names}

# 해수욕장 → 행정 읍면동 (여행장소 좌표를 행정동 경계에 대 보고 확인함)
# 중문색달해변은 법정동 색달동 → 행정동 예래동 관할 (중문동 아님)
BEACH_REGION = {
    "이호테우": "이호동", "삼양": "삼양동", "협재": "한림읍", "금능": "한림읍", "곽지": "애월읍",
    "김녕": "구좌읍", "함덕": "조천읍", "월정": "구좌읍", "중문색달": "예래동",
    "신양섭지": "성산읍", "화순금모래": "안덕면", "표선": "표선면",
}

# 좌표가 행정동 경계 밖(바다)일 때 가장 가까운 읍면동을 붙이는 최대 거리.
# 해안 장소는 경계선이 단순화돼 살짝 밖에 찍히고, 추자도는 대표 좌표가 섬 사이 바다(약 1.4km)에 있다.
REGION_MAX_DIST_M = 1500


# ---------------------------------------------------------------- 해수욕장
# 2026년 해수욕장 이용객 (제주도 2026-09-07 발표, 운영 6/24~9/6 75일).
# 보도에 해변별 수치가 나온 5곳만, "70만여명" 같은 반올림 값. 나머지 7곳은 공개되지 않음.
#   전체 160만6천여명, 제주시권(8곳) 142만여명
#   https://www.jejusori.net/news/articleView.html?idxno=506266
#   https://jejupod.com/2026/09/07/jeju-beach-2/
BEACH_VISITORS_2026 = {"함덕": 700_000, "협재": 203_000, "금능": 130_000, "중문색달": 84_000, "표선": 54_000}
BEACH_2026_SOURCE = "언론 보도 (제주도 2026-09-07 발표, 반올림 값)"


def clean_beaches():
    df = pd.read_csv(f"{RAW}/jeju_beaches_raw.csv", encoding="utf-8-sig")
    df = df.rename(columns={
        "기준일(년)": "연도",
        "백사장면적(㎡)": "백사장면적_m2",
        "백사장길이(m)": "백사장길이_m",
        "화장실(동)": "화장실_동",
        "주차장(대)": "주차장_대",
        "이용객수(명)": "이용객수",
    })
    # 데이터기준일자는 모든 행이 같은 값(2026-04-23)이라 제외
    df = df.drop(columns="데이터기준일자")

    # 1) 시설 정보: 10년간 값이 바뀌지 않으므로 해변당 1행으로 분리
    fac_cols = ["백사장면적_m2", "백사장길이_m", "화장실_동", "샤워장", "식수대", "주차장_대"]
    assert (df.groupby("해변명")[fac_cols].nunique() == 1).all().all(), "연도별로 시설 값이 다름"
    assert set(df["해변명"]) == set(BEACH_REGION), "읍면동 매핑이 없는 해변이 있음"
    df["읍면동"] = df["해변명"].map(BEACH_REGION)
    info = df.groupby(["행정시", "읍면동", "해변명"], as_index=False)[fac_cols].first()

    # 2) 연도별 이용객: 월정 2016~2020은 0명으로 기록됨 → 실제 0이 아니라 미집계로 보고 결측 처리
    yearly = df[["연도", "행정시", "읍면동", "해변명", "이용객수"]].copy()
    yearly["이용객수"] = yearly["이용객수"].mask(yearly["이용객수"] == 0)
    yearly["출처"] = "제주특별자치도 해수욕장정보"
    yearly["근사치여부"] = False

    # 3) 2026년: 공공데이터에 아직 없어서 언론 보도 수치를 붙인다 (반올림 값, 12곳 중 5곳만 공개)
    y26 = info[["행정시", "읍면동", "해변명"]].assign(연도=2026)
    y26["이용객수"] = y26["해변명"].map(BEACH_VISITORS_2026)
    y26["근사치여부"] = y26["이용객수"].notna()
    y26["출처"] = BEACH_2026_SOURCE
    y26.loc[~y26["근사치여부"], "출처"] = "미공개 (2026 보도에 해변별 수치 없음)"
    yearly = pd.concat([yearly, y26[yearly.columns]], ignore_index=True)

    yearly["결측여부"] = yearly["이용객수"].isna()
    yearly["이용객수"] = yearly["이용객수"].astype("Int64")
    yearly = yearly.sort_values(["해변명", "연도"])

    info.to_csv(f"{OUT}/jeju_beaches_info.csv", index=False, encoding="utf-8-sig")
    yearly.to_csv(f"{OUT}/jeju_beaches_yearly.csv", index=False, encoding="utf-8-sig")
    print(f"[해수욕장] 해변 {len(info)}곳, 연도별 {len(yearly)}행 (결측 처리 {yearly['결측여부'].sum()}행)")


# ---------------------------------------------------------------- 여행장소
# 특정 장소가 아닌 일정 메모성 이름 (공백 제거 후 비교)
GENERIC_NAMES = {
    "숙소", "숙박", "호텔", "집", "우리집", "에어비앤비", "펜션",
    "점심", "저녁", "아침", "식사", "점심식사", "저녁식사", "아침식사", "카페",
    "도착", "출발", "제주도착", "우편발송",
    "렌트", "렌트카", "렌터카", "렌트카반납", "렌터카반납",
    "제주", "제주도",
    "2명",  # 인원수 메모. 주소는 '대한민국', 좌표는 표선·성산 앞바다
    "부천시", "김해공항", "육지로~",  # 제주 밖 지명·이동 메모인데 좌표만 제주 앞바다에 찍힘
}
# 제주국제공항으로 통일할 이름
AIRPORT_ALIASES = {"공항", "제주공항", "제주국제공항", "공항도착", "제주공항도착"}

# 제주 본섬 + 우도·마라도·가파도·추자도를 포함하는 범위
LAT_RANGE = (33.0, 34.0)
LON_RANGE = (126.0, 127.1)


def add_region_by_coords(df):
    """위도·경도로 행정시·읍면동·행정동코드를 정한다 (주소는 사용자 입력이라 쓰지 않음)."""
    r = assign_region(df["위도"], df["경도"], max_dist_m=REGION_MAX_DIST_M)
    assert set(r["읍면동"].dropna()) <= REGION_NAMES, "팀 읍면동 목록에 없는 이름"
    r.index = df.index
    return df.drop(columns=[c for c in r.columns if c in df.columns]).join(r)


def in_jeju(lat, lon):
    return lat.between(*LAT_RANGE) & lon.between(*LON_RANGE)


def clean_places():
    df = pd.read_csv(f"{RAW}/jeju_places_raw.csv", encoding="utf-8-sig")
    n0 = len(df)
    log = {}

    # 1) 이름 앞뒤 공백 제거, 이름 없음·숫자/기호만 있는 행 제거
    df["장소명"] = df["장소명"].astype("string").str.strip()
    bad_name = df["장소명"].isna() | ~df["장소명"].str.contains(r"[가-힣A-Za-z]", regex=True, na=False)
    log["이름 없음/의미없는 이름"] = int(bad_name.sum())
    df = df[~bad_name]

    # 2) 위도·경도가 뒤바뀐 행 바로잡기
    swapped = in_jeju(df["경도"], df["위도"])
    log["위경도 뒤바뀜(수정)"] = int(swapped.sum())
    df.loc[swapped, ["위도", "경도"]] = df.loc[swapped, ["경도", "위도"]].to_numpy()

    # 3) 제주 범위 밖 좌표 제거 (김포·대구공항, 자택 등)
    outside = ~in_jeju(df["위도"], df["경도"])
    log["제주 밖 좌표(제거)"] = int(outside.sum())
    df = df[~outside]

    # 4) 일정 메모성 이름 제거, 공항 이름 통일
    key = df["장소명"].str.replace(r"\s+", "", regex=True)
    generic = key.isin(GENERIC_NAMES)
    log["메모성 이름(제거)"] = int(generic.sum())
    df, key = df[~generic].copy(), key[~generic]
    airport = key.isin(AIRPORT_ALIASES)
    log["공항 이름 통일"] = int(airport.sum())
    df.loc[airport, "장소명"] = "제주국제공항"

    # 5) 완전히 같은 행 제거
    dup = df.duplicated()
    log["중복 행(제거)"] = int(dup.sum())
    df = df[~dup]

    # 6) 파생 열: 수정일시 → datetime, 좌표로 행정시·읍면동 판정
    #    주소는 좌표와 어긋나는 경우가 많아(예: 성산일출봉인데 '공항로 2') 지역 판정에 쓰지 않는다.
    df["수정일시"] = pd.to_datetime(df["수정일시"])
    df["지번주소"] = df["지번주소"].replace("대한민국", pd.NA)  # 주소 대신 국가명만 들어간 값
    df = add_region_by_coords(df)
    df = df[["장소명", "행정시", "읍면동", "행정동코드", "읍면동_판정", "경계거리_m",
             "위도", "경도", "도로명주소", "지번주소", "수정일시"]]
    df = df.sort_values("수정일시").reset_index(drop=True)

    # 7) 장소별 집계: 띄어쓰기만 다른 이름은 같은 장소로 묶음
    #    주소는 사용자 입력이라 좌표와 어긋나는 경우가 있어(예: 성산일출봉인데 '공항로 2'),
    #    중앙값 좌표에 가장 가까운 입력 건의 주소를 대표주소로 쓴다.
    df["_key"] = df["장소명"].str.replace(r"\s+", "", regex=True)
    rows = []
    for _, g in df.groupby("_key"):
        lat, lon = g["위도"].median(), g["경도"].median()
        g = g.assign(_d=(g["위도"] - lat).abs() + (g["경도"] - lon).abs()).sort_values("_d")
        g_addr = g[g["지번주소"].notna() | g["도로명주소"].notna()]
        rep = g_addr.iloc[0] if len(g_addr) else g.iloc[0]
        rows.append({
            "장소명": g["장소명"].mode().iat[0],
            "언급횟수": len(g),
            "위도": lat,
            "경도": lon,
            "대표주소_지번": rep["지번주소"],
            "대표주소_도로명": rep["도로명주소"],
            "최초입력": g["수정일시"].min(),
            "최근입력": g["수정일시"].max(),
        })
    summary = (
        pd.DataFrame(rows)
        .sort_values(["언급횟수", "장소명"], ascending=[False, True])
        .reset_index(drop=True)
    )
    # 장소의 지역은 대표 좌표(입력 좌표들의 중앙값)로 판정
    summary = add_region_by_coords(summary)
    summary = summary[["장소명", "언급횟수", "행정시", "읍면동", "행정동코드", "읍면동_판정", "경계거리_m",
                       "위도", "경도", "대표주소_지번", "대표주소_도로명", "최초입력", "최근입력"]]
    df = df.drop(columns="_key")

    df.to_csv(f"{OUT}/jeju_places_clean.csv", index=False, encoding="utf-8-sig")
    summary.to_csv(f"{OUT}/jeju_places_summary.csv", index=False, encoding="utf-8-sig")
    print(f"[여행장소] 원본 {n0}행 → 정리 {len(df)}행, 고유 장소 {len(summary)}곳")
    for k, v in log.items():
        print(f"  - {k}: {v}")
    print(f"  - 장소별 읍면동 판정: {summary['읍면동_판정'].value_counts(dropna=False).to_dict()}")


# ---------------------------------------------------------------- 월별 입도 관광객
SEASONS = {12: "겨울", 1: "겨울", 2: "겨울", 3: "봄", 4: "봄", 5: "봄",
           6: "여름", 7: "여름", 8: "여름", 9: "가을", 10: "가을", 11: "가을"}


def clean_monthly_visitors():
    df = pd.read_csv(f"{RAW}/jeju_visitors_monthly_raw.csv", encoding="utf-8-sig")
    df = df.rename(columns={
        "내국인 입도 관광객수": "내국인방문객수",
        "외국인 입도 관광객수": "외국인방문객수",
        "전체 입도 관광객수": "전체방문객수",
    })
    cols = ["내국인방문객수", "외국인방문객수", "전체방문객수"]
    assert (df["내국인방문객수"] + df["외국인방문객수"] == df["전체방문객수"]).all(), "합계 불일치"

    # 1) 기준연월(202610) → 월 첫날 날짜, 연도·월·계절 열 추가, 오래된 달부터 정렬
    df["연월"] = pd.to_datetime(df["기준연월"].astype(str), format="%Y%m")
    df = df.drop(columns="기준연월").sort_values("연월").reset_index(drop=True)
    expected = pd.date_range(df["연월"].min(), df["연월"].max(), freq="MS")
    assert df["연월"].tolist() == list(expected), "빠지거나 중복된 달이 있음"
    df["연도"] = df["연월"].dt.year
    df["월"] = df["연월"].dt.month
    df["계절"] = df["월"].map(SEASONS)

    # 2) 파생 지표
    df["일수"] = df["연월"].dt.days_in_month
    df["일평균방문객수"] = (df["전체방문객수"] / df["일수"]).round(1)  # 2월처럼 짧은 달 보정용
    df["외국인비율"] = (df["외국인방문객수"] / df["전체방문객수"]).round(4)
    df["전년동월대비증감률"] = df["전체방문객수"].pct_change(12).round(4)

    # 3) 일별 데이터(원본)를 월별로 합친 값과 비교. 두 출처는 매달 조금씩 다르다.
    #    일별 원본에 빈 날이 있는 달은 합계를 비교할 수 없으므로 빈칸으로 둔다.
    daily = pd.read_csv(f"{OUT}/jeju_visitors_daily.csv", encoding="utf-8-sig")
    daily["연월"] = pd.to_datetime(daily["기준일자(YYYYMMDD)"].astype(str), format="%Y%m%d").dt.to_period("M").dt.to_timestamp()
    daily_sum = daily.groupby("연월")[["내국인방문객수", "외국인방문객수"]].sum(min_count=1)
    has_gap = daily.groupby("연월")[["내국인방문객수", "외국인방문객수"]].apply(lambda g: g.isna().any().any())
    daily_total = (daily_sum.sum(axis=1)).where(~has_gap)
    df["일별합계"] = df["연월"].map(daily_total).astype("Int64")
    df["일별합계차이율"] = ((df["일별합계"] - df["전체방문객수"]) / df["전체방문객수"]).astype(float).round(4)

    df = df[["연월", "연도", "월", "계절", *cols, "일수", "일평균방문객수",
             "외국인비율", "전년동월대비증감률", "일별합계", "일별합계차이율"]]
    df.to_csv(f"{OUT}/jeju_visitors_monthly.csv", index=False, encoding="utf-8-sig", date_format="%Y-%m")

    diff = df["일별합계차이율"].abs()
    print(f"[월별 관광객] {df['연월'].min():%Y-%m} ~ {df['연월'].max():%Y-%m}, {len(df)}개월")
    print(f"  - 일별 합계와 비교 가능한 달 {diff.notna().sum()}개월, "
          f"차이율 중앙값 {diff.median():.1%}, 최대 {diff.max():.1%}")


# ---------------------------------------------------------------- 일별 입도 관광객
def clean_daily_visitors():
    """explore_daily.py 와 같은 방식: 빈 날은 앞뒤 날짜로 선형 보간, 전체 = 내국인 + 외국인으로 다시 계산"""
    df = pd.read_csv(f"{OUT}/jeju_visitors_daily.csv", encoding="utf-8-sig")
    df["날짜"] = pd.to_datetime(df["기준일자(YYYYMMDD)"].astype(str), format="%Y%m%d")
    df = df.drop(columns="기준일자(YYYYMMDD)").sort_values("날짜").set_index("날짜")
    assert df.index.is_unique, "같은 날짜가 두 번 있음"
    assert len(df) == len(pd.date_range(df.index.min(), df.index.max())), "빠진 날짜가 있음"

    cols = ["내국인방문객수", "외국인방문객수"]
    df["보간여부"] = df[cols].isna().any(axis=1)
    df[cols] = df[cols].interpolate(method="time").round().astype(int)
    df["원본합계오류"] = df["전체방문객수"].notna() & (df["전체방문객수"] != df[cols].sum(axis=1)) & ~df["보간여부"]
    df["전체방문객수"] = df["내국인방문객수"] + df["외국인방문객수"]

    df = df.reset_index()
    df["연월"] = df["날짜"].dt.strftime("%Y-%m")
    df["요일"] = df["날짜"].dt.day_of_week.map(dict(enumerate("월화수목금토일")))
    df = df[["날짜", "연월", "요일", "내국인방문객수", "외국인방문객수", "전체방문객수", "보간여부", "원본합계오류"]]
    df.to_csv(f"{OUT}/jeju_visitors_daily_clean.csv", index=False, encoding="utf-8-sig", date_format="%Y-%m-%d")
    print(f"[일별 관광객] {len(df)}일, 보간 {df['보간여부'].sum()}일, 원본 합계 오류 수정 {df['원본합계오류'].sum()}일")


# ---------------------------------------------------------------- 연안(해양관광) 방문자 — 한국관광 데이터랩
# 데이터랩 '연안' 화면을 1년 단위로 내려받은 zip (zip 하나에 CSV 5개).
# 주의: zip 파일 이름의 기간은 실제 내용과 다를 수 있어서 '방문자 수 추이'의 기준년월로 기간을 정한다.
#  - 방문자 수 추이 [외지인방문자] : 월 × 구분(연안 도시/어촌/전체, 비연안, 제주 전체, 전국 연안)별 읍면동 평균 방문자 수
#  - 방문자 수 히트맵              : 그 1년 동안 읍면동별 방문자 수 합계
#  - 검색순위·내비게이션·거주지 분포는 기간을 바꿔도 같은 파일이 내려온 경우가 있어 기간을 확정할 수 없음 → 쓰지 않음
DATALAB_DIR = f"{RAW}/datalab_marine"


def _read_datalab_zip(path):
    """zip 안의 CSV를 {종류: DataFrame} 으로. 파일 이름이 cp949라 깨지므로 직접 복원한다."""
    import io
    import zipfile

    out = {}
    with zipfile.ZipFile(path) as zf:
        for info in zf.infolist():
            name = info.filename if info.flag_bits & 0x800 else info.filename.encode("cp437").decode("cp949")
            kind = "추이" if "추이" in name else "히트맵" if "히트맵" in name else None
            if kind:
                out[kind] = pd.read_csv(io.BytesIO(zf.read(info)), encoding="utf-8-sig")
    return out


def clean_marine():
    import glob

    trends, heatmaps, log = {}, {}, []
    for path in sorted(glob.glob(f"{DATALAB_DIR}/*.zip")):
        d = _read_datalab_zip(path)
        t, h = d["추이"], d["히트맵"]
        start = str(t["기준년월"].min())
        # 히트맵에는 기간이 없어서, 같은 zip의 월별 추이로 계산한 1년 합계와 맞는지 검산한다
        avg = t.pivot(index="기준년월", columns="구분", values="방문자수(평균)")
        cnt = t.pivot(index="기준년월", columns="구분", values="지자체건수")
        expected = (avg["제주특별자치도 전체"] * cnt["제주특별자치도 전체"]).sum()
        ok = abs(h["방문자수"].sum() / expected - 1) < 0.001
        if start in trends and not trends[start].equals(t):
            raise ValueError(f"같은 기간({start})인데 월별 추이 값이 다른 zip이 있음: {path}")
        trends[start] = t
        if ok:
            heatmaps.setdefault(start, h)
        else:
            log.append(f"{os.path.basename(path)[:14]}: 히트맵 합계가 월별 추이와 안 맞아 제외 (다른 기간 값으로 보임)")

    # 1) 월별: 구분별 읍면동 평균 방문자 수, 합계 = 평균 × 읍면동 수
    m = pd.concat(trends.values(), ignore_index=True)
    m["연월"] = pd.to_datetime(m["기준년월"].astype(str), format="%Y%m").dt.strftime("%Y-%m")
    m["구분"] = m["구분"].str.replace("제주특별자치도 ", "", regex=False).replace({"전체": "제주 전체"})
    m = m.rename(columns={"지자체건수": "읍면동수", "방문자수(평균)": "평균방문자수"})
    m["총방문자수"] = (m["평균방문자수"] * m["읍면동수"]).round().astype("int64")
    order = ["연안 도시", "연안 어촌", "연안 전체", "비연안", "제주 전체", "전국 연안"]
    assert set(m["구분"]) == set(order), f"예상하지 못한 구분: {set(m['구분']) - set(order)}"
    m["구분"] = pd.Categorical(m["구분"], order, ordered=True)
    m = m.sort_values(["연월", "구분"])[["연월", "구분", "읍면동수", "평균방문자수", "총방문자수"]]
    assert not m.duplicated(["연월", "구분"]).any()

    # 2) 읍면동별 1년 합계 (12월~이듬해 11월). 기준연도 = 끝나는 해
    rows = []
    for start, h in sorted(heatmaps.items()):
        h = h.copy()
        parts = h["지역명"].str.split(expand=True)
        h["행정시"], h["읍면동"] = parts[1], parts[2]
        s = pd.Period(f"{start[:4]}-{start[4:]}", "M")
        h["기간시작"], h["기간끝"], h["기준연도"] = str(s), str(s + 11), (s + 11).year
        rows.append(h)
    r = pd.concat(rows, ignore_index=True).rename(columns={"구분": "연안구분"})
    r["방문자수"] = r["방문자수"].round().astype("int64")
    assert set(r["읍면동"]) == REGION_NAMES, "팀 읍면동 목록과 다름"
    assert (r.groupby("읍면동")["연안구분"].nunique() == 1).all(), "해마다 연안구분이 바뀐 읍면동이 있음"
    r = r.sort_values(["기준연도", "읍면동"])[["기간시작", "기간끝", "기준연도", "행정시", "읍면동", "연안구분", "방문자수"]]

    # 3) 읍면동 연안구분표 (날씨·다른 데이터와 연결할 때 연안/비연안으로 묶는 용도)
    types = r.drop_duplicates("읍면동")[["행정시", "읍면동", "연안구분"]].sort_values(["연안구분", "행정시", "읍면동"])

    m.to_csv(f"{OUT}/jeju_marine_visitors_monthly.csv", index=False, encoding="utf-8-sig")
    r.to_csv(f"{OUT}/jeju_marine_visitors_region_yearly.csv", index=False, encoding="utf-8-sig")
    types.to_csv(f"{OUT}/jeju_region_coastal_type.csv", index=False, encoding="utf-8-sig")

    months = sorted(m["연월"].unique())
    full = pd.period_range(months[0], months[-1], freq="M").strftime("%Y-%m")
    gap = [x for x in full if x not in set(months)]
    print(f"[연안 방문자] 월별 {months[0]} ~ {months[-1]}, {len(months)}개월 × 구분 6개 = {len(m)}행"
          + (f" (빠진 달 {gap[0]} ~ {gap[-1]}, {len(gap)}개월)" if gap else ""))
    print(f"  - 읍면동별 1년 합계: {sorted(r['기준연도'].unique())} → {len(r)}행, "
          f"연안구분 {types['연안구분'].value_counts().to_dict()}")
    for x in log:
        print(f"  - {x}")


# ---------------------------------------------------------------- 인기관광지 월별 검색 순위
# 같은 곳이 다른 이름으로 올라온 경우 → 표준명. 원래 이름은 '관광지명_원본'에 남긴다.
# 행을 합치지는 않는다 (코난비치·코난해변은 2025-08에 같은 달·연령대에 둘 다 있어 합치면 순위가 바뀜).
SPOT_ALIAS = {
    "제주공룡랜드휴업(2024년03월재개장예정)": "제주공룡랜드",  # 이름 칸에 안내 문구가 붙어 있음
    "엘리시안CC": "엘리시안제주CC",                         # 2026-03부터 이름이 바뀜, 같은 달에 겹치지 않음
    "코난해변": "코난비치",                                 # 구좌읍 김녕 코난해변
}
POPULAR_AGES = ["전체", "20대", "30대", "40대", "50대", "60대이상"]


def clean_popular_spots():
    df = pd.read_csv(f"{RAW}/jeju_popular_spots_monthly_raw.csv", encoding="utf-8-sig")
    log = []

    # 1) 형태 확인: 달마다 연령대 6개 × 30행, 빠진 달 없음, 같은 달·연령대에 같은 관광지 중복 없음
    assert set(df["연령대"]) == set(POPULAR_AGES), f"연령대 값이 다름: {set(df['연령대'])}"
    assert (df.groupby(["기준연월", "연령대"]).size() == 30).all(), "30행이 아닌 달·연령대가 있음"
    months = pd.period_range(df["기준연월"].min(), df["기준연월"].max(), freq="M").strftime("%Y-%m")
    assert sorted(df["기준연월"].unique()) == list(months), "빠지거나 이상한 달이 있음"
    assert not df.duplicated(["기준연월", "연령대", "관광지명"]).any(), "같은 달·연령대에 중복 관광지"
    assert (df["검색건수"] <= df["전체검색건수"]).all() and (df["검색건수"] > 0).all()
    # 순위는 동점이면 같은 순위(1,2,2,4…). 검색건수 내림차순과 맞는지만 확인
    df = df.sort_values(["기준연월", "연령대", "순위", "관광지명"]).reset_index(drop=True)
    assert (df.groupby(["기준연월", "연령대"])["검색건수"].diff().fillna(0) <= 0).all(), "순위와 검색건수 순서가 다름"
    ties = df.duplicated(["기준연월", "연령대", "순위"], keep=False).sum()
    log.append(f"동순위 {ties}행 (원본 그대로 둠)")

    # 2) 관광지 이름 표준화
    df["관광지명_원본"] = df["관광지명"]
    df["관광지명"] = df["관광지명"].replace(SPOT_ALIAS)
    overlap = df[df.duplicated(["기준연월", "연령대", "관광지명"], keep=False)]
    if len(overlap):
        log.append("표준명이 같은 달·연령대에 2번 나옴 (행 유지): "
                   + ", ".join(f"{r.기준연월} {r.연령대} {r.관광지명}" for r in overlap.drop_duplicates(["기준연월", "연령대"]).itertuples()))
    for a, b in SPOT_ALIAS.items():
        log.append(f"이름 통일: {a} → {b} ({(df['관광지명_원본'] == a).sum()}행)")

    # 3) 관광지마다 분류·시군구가 하나가 되도록 가장 많이 나온 값으로 통일
    #    (비밀의숲: 레저/스포츠·여행/레저기타 혼재, 사려니숲길: 제주시·서귀포시 혼재)
    for col in ["분류", "시군구"]:
        mode = df.groupby("관광지명")[col].agg(lambda s: s.value_counts().index[0])
        changed = df[col] != df["관광지명"].map(mode)
        for name, n in df[changed].groupby("관광지명").size().items():
            log.append(f"{col} 통일: {name} {n}행 → {mode[name]}")
        df[col] = df["관광지명"].map(mode)
    code = df.groupby("시군구")["시군구코드"].agg(lambda s: s.value_counts().index[0])
    df["시군구코드"] = df["시군구"].map(code)

    # 3-1) 읍면동: 직접 만든 대응표(spot_region.py). 표에 없는 관광지가 새로 생기면 멈춘다.
    missing = sorted(set(df["관광지명"]) - set(SPOT_REGION))
    assert not missing, f"spot_region.py 에 없는 관광지: {missing}"
    city_of = {n: c for c, names in REGIONS.items() for n in names}
    code_of = {n: cd for _, n, cd, _ in load_regions()}
    for name, city in df.groupby("관광지명")["시군구"].first().items():
        r = SPOT_REGION[name]
        assert r is None or city_of.get(r) == city, f"{name}: 시군구 {city} 인데 읍면동 {r}"
    df["읍면동"] = df["관광지명"].map(SPOT_REGION)
    df["행정동코드"] = df["읍면동"].map(code_of).astype("Int64")
    no_region = df[df["읍면동"].isna()]
    log.append(f"읍면동 빈칸: {no_region['관광지명'].nunique()}곳 {len(no_region)}행 "
               f"(검색건수 {no_region['검색건수'].sum() / df['검색건수'].sum():.2%}) "
               f"{sorted(no_region['관광지명'].unique())}")

    # 4) 검색비율: 원본은 소수 첫째 자리 반올림이라 2행이 계산값과 0.1 차이 → 다시 계산 (소수 넷째 자리)
    df["검색비율"] = (df["검색건수"] / df["전체검색건수"]).round(4)

    # 5) 연월 열과 계절, 연령대 순서
    df["연월"] = df["기준연월"]
    df["연도"] = df["연월"].str[:4].astype(int)
    df["월"] = df["연월"].str[5:].astype(int)
    df["계절"] = df["월"].map(SEASONS)
    df["연령대"] = pd.Categorical(df["연령대"], categories=POPULAR_AGES, ordered=True)
    df = df.sort_values(["연월", "연령대", "순위", "관광지명"]).reset_index(drop=True)

    df = df[["연월", "연도", "월", "계절", "연령대", "순위", "관광지명", "관광지명_원본",
             "분류", "시군구코드", "시군구", "읍면동", "행정동코드", "검색건수", "전체검색건수", "검색비율"]]
    df.to_csv(f"{OUT}/jeju_popular_spots_monthly.csv", index=False, encoding="utf-8-sig")

    print(f"[인기관광지] {months[0]} ~ {months[-1]}, {len(months)}개월 × 연령대 6개 × 30위 = {len(df)}행, "
          f"관광지 {df['관광지명'].nunique()}곳")
    for x in log:
        print(f"  - {x}")


if __name__ == "__main__":
    clean_beaches()
    clean_places()
    clean_monthly_visitors()
    clean_daily_visitors()
    clean_marine()
    clean_popular_spots()
