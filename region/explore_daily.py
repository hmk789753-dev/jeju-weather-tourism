import os

import pandas as pd

# CSV 파일 읽기
df = pd.read_csv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "jeju_visitors_daily.csv"), encoding="utf-8-sig")

# 1) 날짜 열을 날짜 형식으로 바꾸고, 오래된 날부터 정렬
df["날짜"] = pd.to_datetime(df["기준일자(YYYYMMDD)"].astype(str), format="%Y%m%d")
df = df.drop(columns="기준일자(YYYYMMDD)").sort_values("날짜").set_index("날짜")

# 2) 빈칸이었던 행 표시 (나중에 원본 값과 구분하기 위해)
cols = ["내국인방문객수", "외국인방문객수"]
df["보간여부"] = df[cols].isna().any(axis=1)

# 3) 빈칸을 앞뒤 날짜 값의 중간값으로 채우기 (선형 보간)
df[cols] = df[cols].interpolate(method="time").round().astype(int)

# 4) 전체 방문객수는 내국인 + 외국인으로 다시 계산 (원본 합계 오류도 함께 수정)
df["전체방문객수"] = df["내국인방문객수"] + df["외국인방문객수"]

print(df.head())   # 앞의 5줄 확인
print(df.info())   # 열 이름과 데이터 타입 확인
print("보간으로 채운 날:", df["보간여부"].sum(), "일")
