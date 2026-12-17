import os
import requests
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))  # 저장소 최상위 .env
api_key = os.getenv("JEJU_API_KEY")  # 키를 변수로 가져옴

# 키가 없으면 요청을 보내지 않고 멈춤
if not api_key:
    raise SystemExit(".env 파일에서 JEJU_API_KEY를 찾지 못했습니다. .env를 저장했는지 확인하세요.")

# 아래 주소는 쓰려는 데이터의 API 상세 페이지에 있는 '호출 URL'로 바꿔야 함
data_id = "데이터ID"  # 예: API 상세 페이지 호출 URL의 /proxy/ 뒤에 있는 값
url = f"https://open.jejudatahub.net/api/proxy/{data_id}/{api_key}"
params = {"startDate": "202401", "endDate": "202412"}  # 데이터마다 다름

res = requests.get(url, params=params)

# 실패하면 JSON으로 바꾸기 전에 상태 코드와 응답 내용을 보여줌
if res.status_code != 200:
    raise SystemExit(f"요청 실패: {res.status_code} {res.text[:200]}")

print(res.json())
