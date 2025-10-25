 KIMST 해양수산 기술거래 판매기술 목록 자동 수집용 Python 코드 설계안
1. 개요 및 목표
KIMST 해양수산 기술거래 플랫폼에서 판매기술 목록과 상세정보를 대량 자동수집하는 Python 스크립트 설계 가이드입니다.

rowLimit(페이지 당 건수)와 pageIndex(페이지 인덱스)를 유동적으로 파라미터로 설정할 수 있도록 설계합니다.

2. 사이트 구조 분석
목록 페이지 URL: https://ofris.kimst.re.kr/tech-trade/tech/techTotalSearch.do?techCd=sales&pageIndex=1&rowLimit=10
pageIndex: 조회할 페이지(1부터 시작)

rowLimit: 한 페이지에 표시할 기술 건수 (5, 10, 20, 50, 100 등)

각 기술 제목 클릭 시, 별도 상세 페이지에 진입 (/tech-trade/tech/techSalesView.do?techId=... 등)

데이터는 주로 HTML Table 또는 각 <div> 구역내에 구조화되어 있음.

3. 주요 기능 및 흐름 설계
(1) 목록 데이터 수집
requests/BeautifulSoup 또는 Selenium 이용
GET 요청 시, rowLimit, pageIndex 파라미터를 사용하여 여러 페이지 반복 처리

(2) 각 기술별 상세 페이지 접근 및 상세정보 파싱
목록에서 기술별 '상세보기' 링크 추출 → 상세 페이지 GET

기술명, 요약, 연구자, 연구기관, 거래상태, 기술료 조건 등 전체 내용을 반복적으로 파싱

(3) 결과 출력 (CSV 등)
4. 코드 예시 및 파라미터 구현 포인트
python
```import requests
from bs4 import BeautifulSoup
import pandas as pd

def get_tech_list(row_limit, page_index):
    # rowLimit과 pageIndex를 동적으로 url에 삽입
    base_url = "https://ofris.kimst.re.kr/tech-trade/tech/techTotalSearch.do"
    params = {
        "techCd": "sales",
        "pageIndex": page_index,
        "rowLimit": row_limit,
    }
    resp = requests.get(base_url, params=params)
    soup = BeautifulSoup(resp.content, "html.parser")
    # 기술목록 파싱 (기술명, 링크 등)
    techs = []
    for block in soup.find_all("div", class_="tech-item-class명"):  # ← 실제 class명은 개발자도구로 확인 필요
        title = block.find("a").text.strip()
        link = block.find("a")["href"]
        # 기타 정보 파싱
        techs.append({"title": title, "url": link})
    return techs

def get_tech_detail(detail_url):
    resp = requests.get(detail_url)
    soup = BeautifulSoup(resp.content, "html.parser")
    # 상세 요소 파싱 예시
    data = {}
    data["기술명"] = soup.select_one("h3.tech-title-class명").text.strip()
    data["요약"] = soup.select_one("div.tech-summary-class명").text.strip()
    # ... 기타 세부항목 파싱
    return data

def main(row_limit=10, max_page=2):
    rows = []
    for page in range(1, max_page+1):  # pageIndex 반복
        for tech in get_tech_list(row_limit, page):
            detail = get_tech_detail(tech["url"])
            rows.append(detail)
    df = pd.DataFrame(rows)
    df.to_csv("kimst_ofris_tech.csv", index=False)

if __name__ == "__main__":
    # row_limit, max_page 파라미터 조정하여 실행
    main(row_limit=10, max_page=10)
```
# 파라미터 활용 예시
main(row_limit=20, max_page=5) → 20건씩 5페이지 = 최대 100건 자동수집
상세 정보 구조가 Ajax, 동적 로딩일 경우 Selenium 사용, 대규모 수집 시 time.sleep(), 요청지연 등 Anti-Abuse 고려

5. 실전 적용/팁
반드시 웹 개발자도구(Elements/Network)에서 실제 class명, 상세 링크 URL 구조 확인
상세 기술정보가 팝업/동적로딩일 경우 Selenium(headless)으로 구현
결과를 DataFrame/CSV 뿐 아니라 json 등 다양한 방식 출력 가능
headers 값, cookies 필요시 로그인 세션 관리 옵션 추가

6. Claude 요청사항 
아래 사이트에서 판매기술 목록/상세정보를 자동으로 수집하는 Python 코드를 만들어줘.
- 파라미터로 rowLimit(한 페이지 당 기술건수), pageIndex(페이지번호: 1부터 시작)를 지정할 수 있어야 하며,
- 목록에서 각 기술명을 클릭해 들어가서 상세 정보(기술명/연구자/요약/거래상태/기관 등)를 전부 파싱해서 결과를 CSV로 저장하게 해줘.
- 웹 구조(class명, 상세보기 a태그 등)는 개발자도구 참고해서 적절히 파악해 반영해줘.
이 예시 문서를 claude 입력 프롬프트로 활용하면, 코드 자동생성 요청 시 rowLimit, pageIndex 등 원하는 파라미터 설정 및 반복수집이 자연스럽게 구현됩니다.
추가적으로 실제 class명이나 HTML 구조가 다를 경우, 직접 개발자도구로 해당 구조를 실시간 확인해 find_all, select_one 부분만 교체해서 사용하시면 됩니다
최종 수집된 형태는 csv로 저장됩니다 