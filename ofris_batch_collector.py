"""
KIMST 해양수산 기술거래 플랫폼 크롤러 (배치 수집 버전)
데이터 손실 방지를 위한 개선된 버전
"""

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from bs4 import BeautifulSoup
import pandas as pd
import time
import re
import logging
import sys
import os

# 로깅 설정
def setup_logging(batch_num):
    log_dir = "final_collection"
    os.makedirs(log_dir, exist_ok=True)

    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(f'{log_dir}/batch_{batch_num}.log'),
            logging.StreamHandler()
        ]
    )
    return logging.getLogger(__name__)


class OfrisBatchCrawler:
    """배치 단위로 안전하게 수집하는 크롤러"""

    def __init__(self, batch_num, headless=True):
        self.batch_num = batch_num
        self.logger = setup_logging(batch_num)

        chrome_options = Options()
        if headless:
            chrome_options.add_argument('--headless')
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--window-size=1920,1080')

        self.driver = webdriver.Chrome(options=chrome_options)
        self.base_url = "https://ofris.kimst.re.kr"
        self.logger.info(f"Batch {batch_num}: Chrome WebDriver 초기화 완료")

    def collect_list_data(self, start_page, end_page, row_limit=10):
        """
        1단계: 목록 데이터 수집
        """
        self.logger.info(f"=== Batch {self.batch_num}: 목록 수집 시작 (페이지 {start_page}~{end_page}) ===")

        all_items = []

        # 첫 페이지 로드
        url = f"{self.base_url}/tech-trade/tech/techTotalSearch.do?techCd=sales&pageIndex={start_page}&detailSearchYn=N&searchOderby=TECH_SN&rowLimit={row_limit}"
        self.driver.get(url)

        # 페이지 로딩 대기
        wait = WebDriverWait(self.driver, 15)
        wait.until(EC.presence_of_element_located((By.CLASS_NAME, "result")))
        time.sleep(2)

        for page in range(start_page, end_page + 1):
            self.logger.info(f"페이지 {page}/{end_page} 처리 중...")

            # 첫 페이지가 아니면 JavaScript 함수로 이동
            if page > start_page:
                self.driver.execute_script(f"fn_egov_search({page});")
                time.sleep(3)

            # HTML 파싱
            soup = BeautifulSoup(self.driver.page_source, "html.parser")
            result_divs = soup.find_all("div", class_="result")

            page_items = []
            for result_div in result_divs:
                try:
                    item = {}

                    # 번호
                    result_num = result_div.find("div", class_="result_num")
                    item['번호'] = result_num.text.strip() if result_num else ''

                    # 기술명, tech_id
                    info_area = result_div.find("div", class_="info_area")
                    if info_area:
                        title_tag = info_area.find("h4", class_="tit")
                        if title_tag:
                            a_tag = title_tag.find("a")
                            if a_tag:
                                item['기술명'] = a_tag.get_text(strip=True)
                                onclick = a_tag.get('onclick', '')
                                match = re.search(r"fn_egov_select\('(\d+)'", onclick)
                                item['tech_id'] = match.group(1) if match else ''

                        # 요약
                        info_p = info_area.find("p", class_="info")
                        item['요약'] = info_p.text.strip() if info_p else ''

                        # 연구기관, 거래상태
                        dl_tag = info_area.find("dl")
                        if dl_tag:
                            dts = dl_tag.find_all("dt")
                            dds = dl_tag.find_all("dd")
                            for dt, dd in zip(dts, dds):
                                if "연구기관" in dt.text:
                                    item['연구기관'] = dd.text.strip()
                                elif "거래" in dt.text and "상태" in dt.text:
                                    item['거래상태'] = dd.text.strip()

                    if item.get('tech_id'):
                        page_items.append(item)

                except Exception as e:
                    self.logger.error(f"아이템 파싱 오류: {e}")
                    continue

            self.logger.info(f"  -> {len(page_items)}건 수집")
            all_items.extend(page_items)

        self.logger.info(f"Batch {self.batch_num} 목록 수집 완료: 총 {len(all_items)}건")
        return all_items

    def collect_detail_data(self, tech_id):
        """2단계: 상세 정보 수집"""
        url = f"{self.base_url}/tech-trade/tech/techSalesView.do?techSn={tech_id}&techCd=sales"

        try:
            self.driver.get(url)
            time.sleep(1.0)

            soup = BeautifulSoup(self.driver.page_source, "html.parser")
            detail = {}

            # 1. 기본 정보
            tech_info_div = soup.find("div", class_="tech_info")
            if tech_info_div:
                for dl in tech_info_div.find_all("dl"):
                    dt = dl.find("dt")
                    dd = dl.find("dd")
                    if dt and dd:
                        key = dt.text.strip().replace('ㆍ', '').strip()
                        if "키워드" in key:
                            detail['기술 키워드'] = dd.get_text(separator=', ').strip()
                        else:
                            detail[key] = dd.get_text(strip=True, separator=' ')

            # 2. 테이블 정보
            tech_table = soup.find("table", class_="tech_table")
            if tech_table:
                for row in tech_table.find_all("tr"):
                    th = row.find("th")
                    td = row.find("td")
                    if th and td:
                        detail[th.text.strip()] = td.get_text(strip=True, separator=' | ')

            # 3. 기술상세정보
            detail_view = soup.find("div", class_="detail_view")
            if detail_view:
                for section in detail_view.find_all("div", recursive=False):
                    h3 = section.find("h3", class_="sub_tit")
                    if h3:
                        title = h3.text.strip()
                        p_tag = section.find("p")
                        if p_tag and "이미지" not in title:
                            detail[title] = p_tag.get_text(strip=True, separator='\n')

                        # 이미지 URL
                        if "이미지" in title:
                            img_urls = [self.base_url + img['src'] if not img['src'].startswith('http') else img['src']
                                      for img in section.find_all("img") if img.get('src')]
                            if img_urls:
                                detail['대표 이미지 URL'] = ' | '.join(img_urls)

            # 4. 특허정보
            tab_con = soup.find("div", class_="tab_con")
            if tab_con:
                tab_divs = tab_con.find_all("div", recursive=False)
                if len(tab_divs) >= 2:
                    patent_div = tab_divs[1]
                    if patent_div.find("td", string=re.compile("특허정보가 존재하지 않습니다")):
                        detail['특허정보'] = '특허정보 없음'
                    else:
                        patent_table = patent_div.find("table")
                        if patent_table and patent_table.find("tbody"):
                            rows = [' | '.join(td.get_text(strip=True) for td in row.find_all("td"))
                                   for row in patent_table.find("tbody").find_all("tr")]
                            detail['특허정보'] = '\n'.join(rows) if rows else '특허정보 없음'

            return detail

        except Exception as e:
            self.logger.error(f"tech_id {tech_id} 상세 정보 수집 실패: {e}")
            return {}

    def crawl_batch(self, start_page, end_page):
        """배치 수집 실행"""
        try:
            # 1단계: 목록 수집
            list_items = self.collect_list_data(start_page, end_page)

            if not list_items:
                self.logger.error("목록 데이터가 없습니다!")
                return pd.DataFrame()

            # ★ 중요: 목록 데이터 즉시 저장 (데이터 손실 방지)
            df_list = pd.DataFrame(list_items)
            list_filename = f"final_collection/batch_{self.batch_num}_list.csv"
            df_list.to_csv(list_filename, index=False, encoding='utf-8-sig')
            self.logger.info(f"✓ 목록 데이터 저장 완료: {list_filename}")

            # 2단계: 상세 정보 수집
            self.logger.info(f"\n=== Batch {self.batch_num}: 상세 정보 수집 시작 ({len(list_items)}건) ===")

            for idx, item in enumerate(list_items, 1):
                tech_id = item.get('tech_id')
                if tech_id:
                    self.logger.info(f"[{idx}/{len(list_items)}] tech_id {tech_id} 수집 중...")
                    detail = self.collect_detail_data(tech_id)
                    item.update(detail)
                    time.sleep(1.0)

                    # 50건마다 중간 저장
                    if idx % 50 == 0:
                        df_temp = pd.DataFrame(list_items[:idx])
                        checkpoint_file = f"final_collection/batch_{self.batch_num}_checkpoint.csv"
                        df_temp.to_csv(checkpoint_file, index=False, encoding='utf-8-sig')
                        self.logger.info(f"  ✓ 중간 저장 ({idx}/{len(list_items)}건)")

            # DataFrame 변환 및 최종 저장
            df = pd.DataFrame(list_items)
            final_file = f"final_collection/batch_{self.batch_num}_complete.csv"
            df.to_csv(final_file, index=False, encoding='utf-8-sig')

            self.logger.info(f"\n{'='*60}")
            self.logger.info(f"Batch {self.batch_num} 수집 완료!")
            self.logger.info(f"총 {len(df)}건, 고유 tech_id: {df['tech_id'].nunique()}개")
            self.logger.info(f"저장 파일: {final_file}")
            self.logger.info(f"{'='*60}")

            return df

        finally:
            self.driver.quit()
            self.logger.info("WebDriver 종료")


def main():
    """메인 실행"""
    if len(sys.argv) < 2:
        print("사용법: python ofris_batch_collector.py <batch_number>")
        print("  Batch 1: pages 1-63")
        print("  Batch 2: pages 64-126")
        print("  Batch 3: pages 127-189")
        print("  Batch 4: pages 190-250")
        sys.exit(1)

    batch_num = int(sys.argv[1])

    # 배치별 페이지 범위
    batch_ranges = {
        1: (1, 63),
        2: (64, 126),
        3: (127, 189),
        4: (190, 250)
    }

    if batch_num not in batch_ranges:
        print(f"잘못된 배치 번호: {batch_num}")
        sys.exit(1)

    start_page, end_page = batch_ranges[batch_num]

    print(f"\n{'='*60}")
    print(f"Batch {batch_num} 수집 시작")
    print(f"페이지 범위: {start_page}~{end_page}")
    print(f"예상 건수: ~{(end_page - start_page + 1) * 10}건")
    print(f"{'='*60}\n")

    crawler = OfrisBatchCrawler(batch_num, headless=True)
    df = crawler.crawl_batch(start_page, end_page)

    print(f"\nBatch {batch_num} 완료: {len(df)}건 수집")


if __name__ == "__main__":
    main()
