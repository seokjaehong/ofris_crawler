import requests
from bs4 import BeautifulSoup
import urllib3
import re

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# 세션 생성
session = requests.Session()
session.headers.update({
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
    'Content-Type': 'application/x-www-form-urlencoded',
})

base_url = "https://ofris.kimst.re.kr/tech-trade/tech/techTotalSearch.do"

# POST로 폼 데이터 전송
for page_index in [1, 2, 3]:
    data = {
        "techCd": "sales",
        "pageIndex": page_index,
        "rowLimit": 10,
        "detailSearchYn": "N",
        "searchOderby": "TECH_SN",
    }

    print(f"\n=== Page {page_index} (POST) ===")
    resp = session.post(base_url, data=data, verify=False, timeout=30)

    soup = BeautifulSoup(resp.content, "html.parser")

    # tech_id 추출
    result_divs = soup.find_all("div", class_="result")
    tech_ids = []

    for result_div in result_divs:
        info_area = result_div.find("div", class_="info_area")
        if info_area:
            title_tag = info_area.find("h4", class_="tit")
            if title_tag:
                a_tag = title_tag.find("a")
                if a_tag:
                    onclick = a_tag.get('onclick', '')
                    tech_id_match = re.search(r"fn_egov_select\('(\d+)'", onclick)
                    if tech_id_match:
                        tech_ids.append(tech_id_match.group(1))

    print(f"Found tech_ids: {tech_ids}")
    print(f"Count: {len(tech_ids)}")
