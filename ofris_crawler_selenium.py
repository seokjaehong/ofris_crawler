from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from bs4 import BeautifulSoup
import pandas as pd
import time
import re
import logging

# 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class OfrisSeleniumCrawler:
    """KIMST 해양수산 기술거래 플랫폼 Selenium 크롤러"""

    def __init__(self, headless=True, delay=1.5):
        """
        Args:
            headless (bool): 헤드리스 모드 사용 여부
            delay (float): 요청 간 딜레이 (초)
        """
        self.base_url = "https://ofris.kimst.re.kr"
        self.delay = delay

        # Chrome 옵션 설정
        chrome_options = Options()
        if headless:
            chrome_options.add_argument('--headless')
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-gpu')
        chrome_options.add_argument('--window-size=1920,1080')
        chrome_options.add_argument('--user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')

        # WebDriver 초기화
        try:
            self.driver = webdriver.Chrome(options=chrome_options)
            logger.info("Chrome WebDriver 초기화 완료")
        except Exception as e:
            logger.error(f"WebDriver 초기화 실패: {e}")
            raise

    def get_tech_list(self, row_limit=10, page_index=1, tech_cd='sales'):
        """
        기술 목록 페이지 조회 (Selenium 사용)

        Args:
            row_limit (int): 페이지당 표시할 기술 건수
            page_index (int): 페이지 번호 (1부터 시작)
            tech_cd (str): 기술 코드 ('sales' 또는 'share')

        Returns:
            list: 기술 정보 딕셔너리 리스트
        """
        url = f"{self.base_url}/tech-trade/tech/techTotalSearch.do?techCd={tech_cd}&pageIndex={page_index}&detailSearchYn=N&searchOderby=TECH_SN&rowLimit={row_limit}"

        try:
            logger.info(f"페이지 {page_index} 조회 중... (rowLimit={row_limit})")

            # 캐시 방지를 위해 쿠키 삭제 (첫 페이지 이후)
            if page_index > 1:
                self.driver.delete_all_cookies()

            # 페이지 로드
            self.driver.get(url)

            # 페이지 로딩 대기 (결과가 나타날 때까지)
            wait = WebDriverWait(self.driver, 15)
            wait.until(EC.presence_of_element_located((By.CLASS_NAME, "result")))

            # JavaScript 실행 완료 대기
            wait.until(lambda driver: driver.execute_script('return document.readyState') == 'complete')

            # 페이지 스크롤 (모든 컨텐츠 로드 트리거)
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(0.5)
            self.driver.execute_script("window.scrollTo(0, 0);")

            # 추가 대기 (Ajax 요청 완료)
            time.sleep(2)

            # 페이지 소스 가져오기
            page_source = self.driver.page_source
            soup = BeautifulSoup(page_source, "html.parser")

            techs = []
            result_divs = soup.find_all("div", class_="result")

            if not result_divs:
                logger.warning(f"페이지 {page_index}에 결과가 없습니다.")
                return []

            for result_div in result_divs:
                try:
                    tech_info = {}

                    # 기술 번호
                    result_num = result_div.find("div", class_="result_num")
                    tech_info['번호'] = result_num.text.strip() if result_num else ''

                    info_area = result_div.find("div", class_="info_area")
                    if not info_area:
                        continue

                    # 기술명 및 Tech ID 추출
                    title_tag = info_area.find("h4", class_="tit")
                    if title_tag:
                        a_tag = title_tag.find("a")
                        if a_tag:
                            tech_info['기술명'] = a_tag.get_text(strip=True)
                            onclick = a_tag.get('onclick', '')
                            tech_id_match = re.search(r"fn_egov_select\('(\d+)'", onclick)
                            if tech_id_match:
                                tech_info['tech_id'] = tech_id_match.group(1)
                            else:
                                tech_info['tech_id'] = ''

                    # 요약 정보
                    info_p = info_area.find("p", class_="info")
                    tech_info['요약'] = info_p.text.strip() if info_p else ''

                    # dl 태그에서 추가 정보 추출
                    dl_tag = info_area.find("dl")
                    if dl_tag:
                        dts = dl_tag.find_all("dt")
                        dds = dl_tag.find_all("dd")

                        for dt, dd in zip(dts, dds):
                            dt_text = dt.text.strip()
                            dd_text = dd.text.strip()

                            if "연구기관" in dt_text:
                                tech_info['연구기관'] = dd_text
                            elif "거래" in dt_text and "상태" in dt_text:
                                tech_info['거래상태'] = dd_text

                    tech_info['tech_cd'] = tech_cd
                    techs.append(tech_info)

                except Exception as e:
                    logger.error(f"목록 아이템 파싱 오류: {e}")
                    continue

            logger.info(f"페이지 {page_index}에서 {len(techs)}건 수집 (고유 tech_id: {len(set(t.get('tech_id', '') for t in techs))}개)")
            return techs

        except Exception as e:
            logger.error(f"목록 조회 실패 (페이지 {page_index}): {e}")
            return []

    def get_tech_detail(self, tech_id, tech_cd='sales'):
        """
        기술 상세 정보 조회

        Args:
            tech_id (str): 기술 ID
            tech_cd (str): 기술 코드

        Returns:
            dict: 상세 정보 딕셔너리
        """
        url = f"{self.base_url}/tech-trade/tech/techSalesView.do"

        try:
            logger.info(f"기술 ID {tech_id} 상세 정보 조회 중...")

            # POST 방식으로 페이지 이동이 필요한 경우, URL을 직접 구성하거나
            # 또는 JavaScript를 실행하여 폼 제출
            # 여기서는 간단하게 GET 방식으로 시도
            detail_url = f"{url}?techSn={tech_id}&techCd={tech_cd}"
            self.driver.get(detail_url)

            # 페이지 로딩 대기
            time.sleep(1.5)

            page_source = self.driver.page_source
            soup = BeautifulSoup(page_source, "html.parser")
            detail_info = {}

            # 1. 기본 정보 영역 파싱 (tech_info 내 dl/dt/dd 구조)
            tech_info_div = soup.find("div", class_="tech_info")
            if tech_info_div:
                dl_tags = tech_info_div.find_all("dl")
                for dl in dl_tags:
                    dt = dl.find("dt")
                    dd = dl.find("dd")

                    if dt and dd:
                        key = dt.text.strip().replace('ㆍ', '').strip()
                        value = dd.get_text(strip=True, separator=' ')

                        if "키워드" in key:
                            keywords = dd.get_text(separator=', ').strip()
                            detail_info['기술 키워드'] = keywords
                        else:
                            detail_info[key] = value

            # 2. 테이블 정보 파싱 (tech_table 클래스)
            tech_table = soup.find("table", class_="tech_table")
            if tech_table:
                rows = tech_table.find_all("tr")
                for row in rows:
                    th = row.find("th")
                    td = row.find("td")

                    if th and td:
                        key = th.text.strip()
                        value = td.get_text(strip=True, separator=' | ')
                        detail_info[key] = value

            # 3. 기술상세정보 탭 파싱 (detail_view 클래스)
            detail_view = soup.find("div", class_="detail_view")
            if detail_view:
                sections = detail_view.find_all("div", recursive=False)

                for section in sections:
                    h3 = section.find("h3", class_="sub_tit")
                    if h3:
                        section_title = h3.text.strip()

                        p_tag = section.find("p")
                        if p_tag and section_title not in ["대표 이미지"]:
                            content = p_tag.get_text(strip=True, separator='\n')
                            detail_info[section_title] = content

                        # 대표 이미지 URL 수집
                        if "이미지" in section_title:
                            img_tags = section.find_all("img")
                            img_urls = []
                            for img in img_tags:
                                img_src = img.get('src', '')
                                if img_src:
                                    if not img_src.startswith('http'):
                                        img_src = self.base_url + img_src
                                    img_urls.append(img_src)
                            if img_urls:
                                detail_info['대표 이미지 URL'] = ' | '.join(img_urls)

            # 4. 특허정보 탭 파싱
            tab_con = soup.find("div", class_="tab_con")
            if tab_con:
                tab_divs = tab_con.find_all("div", recursive=False)
                if len(tab_divs) >= 2:
                    patent_div = tab_divs[1]

                    no_patent = patent_div.find("td", string=re.compile("특허정보가 존재하지 않습니다"))
                    if no_patent:
                        detail_info['특허정보'] = '특허정보 없음'
                    else:
                        patent_table = patent_div.find("table")
                        if patent_table:
                            patent_data = []
                            tbody = patent_table.find("tbody")
                            if tbody:
                                rows = tbody.find_all("tr")
                                for row in rows:
                                    tds = row.find_all("td")
                                    row_data = [td.get_text(strip=True) for td in tds]
                                    if row_data:
                                        patent_data.append(' | '.join(row_data))

                            if patent_data:
                                detail_info['특허정보'] = '\n'.join(patent_data)
                            else:
                                detail_info['특허정보'] = '특허정보 없음'

            return detail_info

        except Exception as e:
            logger.error(f"상세 정보 조회 실패 (Tech ID: {tech_id}): {e}")
            return {}

    def crawl(self, row_limit=10, max_page=1, tech_cd='sales', include_detail=False):
        """
        전체 크롤링 실행 (JavaScript 페이지네이션 사용)

        Args:
            row_limit (int): 페이지당 기술 건수
            max_page (int): 수집할 최대 페이지 수
            tech_cd (str): 기술 코드 ('sales' 또는 'share')
            include_detail (bool): 상세 정보 포함 여부

        Returns:
            pd.DataFrame: 수집된 데이터
        """
        all_data = []

        logger.info(f"크롤링 시작: {row_limit}건/페이지, 총 {max_page}페이지 (JavaScript pagination)")

        try:
            # 첫 페이지 로드
            first_url = f"{self.base_url}/tech-trade/tech/techTotalSearch.do?techCd={tech_cd}&pageIndex=1&detailSearchYn=N&searchOderby=TECH_SN&rowLimit={row_limit}"
            logger.info("첫 페이지 초기화 중...")
            self.driver.get(first_url)

            wait = WebDriverWait(self.driver, 15)
            wait.until(EC.presence_of_element_located((By.CLASS_NAME, "result")))
            time.sleep(2)

            for page in range(1, max_page + 1):
                logger.info(f"페이지 {page} 처리 중...")

                # 첫 페이지가 아니면 JavaScript 함수로 페이지 이동
                if page > 1:
                    logger.info(f"JavaScript로 페이지 {page} 이동...")
                    self.driver.execute_script(f"fn_egov_search({page});")
                    time.sleep(3)  # JavaScript 실행 및 페이지 로딩 대기

                # 현재 페이지 데이터 수집
                page_source = self.driver.page_source
                soup = BeautifulSoup(page_source, "html.parser")

                tech_list = []
                result_divs = soup.find_all("div", class_="result")

                if not result_divs:
                    logger.warning(f"페이지 {page}에 결과가 없습니다.")
                    break

                for result_div in result_divs:
                    try:
                        tech_info = {}

                        # 기술 번호
                        result_num = result_div.find("div", class_="result_num")
                        tech_info['번호'] = result_num.text.strip() if result_num else ''

                        info_area = result_div.find("div", class_="info_area")
                        if not info_area:
                            continue

                        # 기술명 및 Tech ID 추출
                        title_tag = info_area.find("h4", class_="tit")
                        if title_tag:
                            a_tag = title_tag.find("a")
                            if a_tag:
                                tech_info['기술명'] = a_tag.get_text(strip=True)
                                onclick = a_tag.get('onclick', '')
                                tech_id_match = re.search(r"fn_egov_select\('(\d+)'", onclick)
                                if tech_id_match:
                                    tech_info['tech_id'] = tech_id_match.group(1)
                                else:
                                    tech_info['tech_id'] = ''

                        # 요약 정보
                        info_p = info_area.find("p", class_="info")
                        tech_info['요약'] = info_p.text.strip() if info_p else ''

                        # dl 태그에서 추가 정보 추출
                        dl_tag = info_area.find("dl")
                        if dl_tag:
                            dts = dl_tag.find_all("dt")
                            dds = dl_tag.find_all("dd")

                            for dt, dd in zip(dts, dds):
                                dt_text = dt.text.strip()
                                dd_text = dd.text.strip()

                                if "연구기관" in dt_text:
                                    tech_info['연구기관'] = dd_text
                                elif "거래" in dt_text and "상태" in dt_text:
                                    tech_info['거래상태'] = dd_text

                        tech_info['tech_cd'] = tech_cd
                        tech_list.append(tech_info)

                    except Exception as e:
                        logger.error(f"목록 아이템 파싱 오류: {e}")
                        continue

                logger.info(f"페이지 {page}에서 {len(tech_list)}건 수집 (고유 tech_id: {len(set(t.get('tech_id', '') for t in tech_list))}개)")

                # 상세 정보 수집 (옵션)
                if include_detail:
                    for tech in tech_list:
                        if tech.get('tech_id'):
                            detail = self.get_tech_detail(tech['tech_id'], tech_cd)
                            tech.update(detail)

                            # 요청 간 딜레이
                            time.sleep(self.delay)

                all_data.extend(tech_list)

            logger.info(f"크롤링 완료: 총 {len(all_data)}건 수집")

            # 고유 tech_id 개수 확인
            if all_data:
                unique_tech_ids = len(set(item.get('tech_id', '') for item in all_data if item.get('tech_id')))
                logger.info(f"고유 tech_id 수: {unique_tech_ids}개")

            # DataFrame 변환
            df = pd.DataFrame(all_data)
            return df

        finally:
            # WebDriver 종료
            self.driver.quit()
            logger.info("WebDriver 종료")

    def save_to_csv(self, df, filename="kimst_ofris_tech_selenium.csv"):
        """
        데이터를 CSV로 저장

        Args:
            df (pd.DataFrame): 저장할 데이터프레임
            filename (str): 파일명
        """
        try:
            df.to_csv(filename, index=False, encoding='utf-8-sig')
            logger.info(f"CSV 저장 완료: {filename}")
        except Exception as e:
            logger.error(f"CSV 저장 실패: {e}")


def main():
    """메인 실행 함수"""

    # 크롤러 초기화 (headless=True: 브라우저 창 안보임)
    crawler = OfrisSeleniumCrawler(headless=True, delay=1.5)

    # 크롤링 실행 - 100건 수집 (rowLimit=10, 10페이지)
    df = crawler.crawl(
        row_limit=10,        # 페이지당 10건
        max_page=10,         # 10 페이지 = 100건
        tech_cd='sales',
        include_detail=True  # 상세 정보 포함
    )

    # 결과 출력
    print("\n=== 수집된 데이터 ===")
    print(f"총 {len(df)}건 수집")
    if len(df) > 0:
        print(f"고유 tech_id 수: {df['tech_id'].nunique()}개")
        print(f"\n수집된 컬럼: {list(df.columns)}")

        # tech_id별로 몇 건씩 수집되었는지 확인
        print("\ntech_id별 수집 건수:")
        print(df['tech_id'].value_counts())

    # CSV 저장
    if len(df) > 0:
        crawler.save_to_csv(df, "kimst_ofris_tech_selenium.csv")


if __name__ == "__main__":
    main()
