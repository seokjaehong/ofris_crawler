from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from bs4 import BeautifulSoup
import time
import re

# Chrome 옵션
chrome_options = Options()
chrome_options.add_argument('--headless')
chrome_options.add_argument('--no-sandbox')
chrome_options.add_argument('--disable-dev-shm-usage')

driver = webdriver.Chrome(options=chrome_options)

try:
    # 첫 페이지 로드
    url = "https://ofris.kimst.re.kr/tech-trade/tech/techTotalSearch.do?techCd=sales&pageIndex=1&detailSearchYn=N&searchOderby=TECH_SN&rowLimit=10"
    print("첫 페이지 로드...")
    driver.get(url)

    # 로딩 대기
    wait = WebDriverWait(driver, 15)
    wait.until(EC.presence_of_element_located((By.CLASS_NAME, "result")))
    time.sleep(2)

    # 첫 페이지 tech_id 확인
    soup = BeautifulSoup(driver.page_source, "html.parser")
    tech_ids = []
    for a in soup.find_all('a', onclick=re.compile('fn_egov_select')):
        match = re.search(r"fn_egov_select\('(\d+)'", a.get('onclick', ''))
        if match:
            tech_ids.append(match.group(1))

    print(f"Page 1 tech_ids: {tech_ids}")

    # JavaScript로 2페이지로 이동
    print("\nJavaScript로 2페이지 이동 시도...")
    driver.execute_script("fn_egov_search(2);")
    time.sleep(3)

    # 2페이지 tech_id 확인
    soup = BeautifulSoup(driver.page_source, "html.parser")
    tech_ids = []
    for a in soup.find_all('a', onclick=re.compile('fn_egov_select')):
        match = re.search(r"fn_egov_select\('(\d+)'", a.get('onclick', ''))
        if match:
            tech_ids.append(match.group(1))

    print(f"Page 2 tech_ids: {tech_ids}")

    # URL 변경 방식으로 3페이지 이동
    print("\nURL 변경으로 3페이지 이동 시도...")
    url3 = "https://ofris.kimst.re.kr/tech-trade/tech/techTotalSearch.do?techCd=sales&pageIndex=3&detailSearchYn=N&searchOderby=TECH_SN&rowLimit=10"
    driver.get(url3)
    wait.until(EC.presence_of_element_located((By.CLASS_NAME, "result")))
    time.sleep(2)

    # 3페이지 tech_id 확인
    soup = BeautifulSoup(driver.page_source, "html.parser")
    tech_ids = []
    for a in soup.find_all('a', onclick=re.compile('fn_egov_select')):
        match = re.search(r"fn_egov_select\('(\d+)'", a.get('onclick', ''))
        if match:
            tech_ids.append(match.group(1))

    print(f"Page 3 tech_ids: {tech_ids}")

finally:
    driver.quit()
