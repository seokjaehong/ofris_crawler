"""
KIMST 크롤러 복구 스크립트
체크포인트에서 이어서 수집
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

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('ofris_resume.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class OfrisResumeCrawler:
    """체크포인트에서 재개하는 크롤러"""

    def __init__(self, headless=True):
        chrome_options = Options()
        if headless:
            chrome_options.add_argument('--headless')
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--window-size=1920,1080')

        self.driver = webdriver.Chrome(options=chrome_options)
        self.base_url = "https://ofris.kimst.re.kr"
        logger.info("Chrome WebDriver 초기화 완료")

    def collect_detail_data(self, tech_id):
        """상세 정보 수집"""
        url = f"{self.base_url}/tech-trade/tech/techSalesView.do?techSn={tech_id}&techCd=sales"

        try:
            self.driver.get(url)
            time.sleep(1.5)

            soup = BeautifulSoup(self.driver.page_source, "html.parser")
            detail = {}

            # 1. 기본 정보 (dl/dt/dd)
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
            logger.error(f"tech_id {tech_id} 상세 정보 수집 실패: {e}")
            return {}

    def resume_crawl(self, checkpoint_file):
        """체크포인트에서 재개"""
        try:
            # 체크포인트 파일 로드
            logger.info(f"체크포인트 파일 로드: {checkpoint_file}")
            df = pd.read_csv(checkpoint_file, encoding='utf-8-sig')
            logger.info(f"전체 항목 수: {len(df)}")

            # 상세 정보가 없는 항목 찾기 (표준산업분류 컬럼이 비어있으면 상세 정보 없음)
            mask = df['표준산업분류'].isna() | (df['표준산업분류'] == '')
            remaining_items = df[mask]
            logger.info(f"수집 필요 항목: {len(remaining_items)}개")

            if len(remaining_items) == 0:
                logger.info("모든 항목의 상세 정보 수집 완료!")
                return df

            # 남은 항목들의 상세 정보 수집
            logger.info("상세 정보 수집 시작...")
            total = len(remaining_items)

            for idx, (df_idx, row) in enumerate(remaining_items.iterrows(), 1):
                tech_id = row['tech_id']
                logger.info(f"[{idx}/{total}] tech_id {tech_id} 상세 정보 수집 중...")

                detail = self.collect_detail_data(tech_id)

                # DataFrame 업데이트
                for key, value in detail.items():
                    if key in df.columns:
                        df.at[df_idx, key] = value

                time.sleep(1.5)

                # 100건마다 중간 저장
                if idx % 100 == 0:
                    df.to_csv("kimst_ofris_checkpoint.csv", index=False, encoding='utf-8-sig')
                    logger.info(f"  ✓ 중간 저장 완료 ({idx}/{total}건)")

            logger.info(f"\n수집 완료! 총 {len(df)}건")
            return df

        except Exception as e:
            logger.error(f"크롤링 실패: {e}")
            # 현재까지의 데이터라도 저장
            df.to_csv("kimst_ofris_checkpoint.csv", index=False, encoding='utf-8-sig')
            return df

        finally:
            self.driver.quit()
            logger.info("WebDriver 종료")

    def save_to_csv(self, df, filename="kimst_ofris_final.csv"):
        """CSV 저장"""
        df.to_csv(filename, index=False, encoding='utf-8-sig')
        logger.info(f"CSV 저장 완료: {filename}")


def main():
    """메인 실행"""
    crawler = OfrisResumeCrawler(headless=True)

    # 체크포인트에서 재개
    df = crawler.resume_crawl("kimst_ofris_checkpoint.csv")

    # 최종 저장
    print("\n" + "="*60)
    print("수집 완료!")
    print("="*60)
    print(f"총 건수: {len(df)}")
    print(f"고유 tech_id: {df['tech_id'].nunique()}개")

    # 최종 파일 저장
    crawler.save_to_csv(df, "kimst_ofris_final_complete.csv")

    # 중복 체크
    if df['tech_id'].duplicated().any():
        print(f"\n⚠️  중복 발견: {df['tech_id'].duplicated().sum()}건")
        df_unique = df.drop_duplicates(subset=['tech_id'], keep='first')
        crawler.save_to_csv(df_unique, "kimst_ofris_final_unique.csv")
    else:
        print("\n✅ 중복 없음!")


if __name__ == "__main__":
    main()
