import requests
from bs4 import BeautifulSoup
import pandas as pd
import time
import re
import logging
from urllib.parse import urljoin

# 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class OfrisCrawler:
    """KIMST 해양수산 기술거래 플랫폼 크롤러"""

    def __init__(self, delay=1.5):
        """
        Args:
            delay (float): 요청 간 딜레이 (초)
        """
        self.base_url = "https://ofris.kimst.re.kr"
        self.list_url = f"{self.base_url}/tech-trade/tech/techTotalSearch.do"
        self.detail_url = f"{self.base_url}/tech-trade/tech/techSalesView.do"
        self.delay = delay

        # 세션 생성 (쿠키 유지)
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7',
        })

    def get_tech_list(self, row_limit=10, page_index=1, tech_cd='sales'):
        """
        기술 목록 페이지 조회

        Args:
            row_limit (int): 페이지당 표시할 기술 건수
            page_index (int): 페이지 번호 (1부터 시작)
            tech_cd (str): 기술 코드 ('sales' 또는 'share')

        Returns:
            list: 기술 정보 딕셔너리 리스트
        """
        params = {
            "techCd": tech_cd,
            "pageIndex": page_index,
            "rowLimit": row_limit,
        }

        try:
            logger.info(f"페이지 {page_index} 조회 중... (페이지당 {row_limit}건)")
            resp = self.session.get(self.list_url, params=params, verify=False, timeout=30)
            resp.raise_for_status()

            soup = BeautifulSoup(resp.content, "html.parser")
            techs = []

            # 목록 아이템 파싱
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
                            # 제목 텍스트
                            tech_info['기술명'] = a_tag.get_text(strip=True)

                            # onclick에서 Tech ID 추출: onclick="fn_egov_select('7586','sales'); return false;"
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

            logger.info(f"페이지 {page_index}에서 {len(techs)}건 수집")
            return techs

        except requests.exceptions.RequestException as e:
            logger.error(f"목록 조회 실패 (페이지 {page_index}): {e}")
            return []

    def get_tech_detail(self, tech_id, tech_cd='sales'):
        """
        기술 상세 정보 조회 (모든 탭의 정보 포함)

        Args:
            tech_id (str): 기술 ID
            tech_cd (str): 기술 코드

        Returns:
            dict: 상세 정보 딕셔너리
        """
        try:
            logger.info(f"기술 ID {tech_id} 상세 정보 조회 중...")

            # POST 요청으로 상세 페이지 접근
            data = {
                'techSn': tech_id,
                'techCd': tech_cd,
            }

            resp = self.session.post(self.detail_url, data=data, verify=False, timeout=30)
            resp.raise_for_status()

            soup = BeautifulSoup(resp.content, "html.parser")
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

                        # 키워드는 # 기호 포함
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
                # 모든 섹션 찾기
                sections = detail_view.find_all("div", recursive=False)

                for section in sections:
                    h3 = section.find("h3", class_="sub_tit")
                    if h3:
                        section_title = h3.text.strip()

                        # 요약, 기술의 우수성 등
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
                                    full_url = urljoin(self.base_url, img_src)
                                    img_urls.append(full_url)
                            if img_urls:
                                detail_info['대표 이미지 URL'] = ' | '.join(img_urls)

            # 4. 특허정보 탭 파싱
            # 특허정보는 두 번째 탭의 div에 있음
            tab_con = soup.find("div", class_="tab_con")
            if tab_con:
                # tab_con 내의 두 번째 div (특허정보 탭)
                tab_divs = tab_con.find_all("div", recursive=False)
                if len(tab_divs) >= 2:
                    patent_div = tab_divs[1]

                    # 특허정보가 없는 경우 체크
                    no_patent = patent_div.find("td", string=re.compile("특허정보가 존재하지 않습니다"))
                    if no_patent:
                        detail_info['특허정보'] = '특허정보 없음'
                    else:
                        # 특허정보 테이블 파싱
                        patent_table = patent_div.find("table")
                        if patent_table:
                            patent_data = []
                            headers = []

                            # 헤더 추출
                            thead = patent_table.find("thead")
                            if thead:
                                ths = thead.find_all("th")
                                headers = [th.text.strip() for th in ths]

                            # 데이터 추출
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

        except requests.exceptions.RequestException as e:
            logger.error(f"상세 정보 조회 실패 (Tech ID: {tech_id}): {e}")
            return {}
        except Exception as e:
            logger.error(f"상세 정보 파싱 오류 (Tech ID: {tech_id}): {e}")
            return {}

    def crawl(self, row_limit=10, max_page=1, tech_cd='sales', include_detail=False):
        """
        전체 크롤링 실행

        Args:
            row_limit (int): 페이지당 기술 건수
            max_page (int): 수집할 최대 페이지 수
            tech_cd (str): 기술 코드 ('sales' 또는 'share')
            include_detail (bool): 상세 정보 포함 여부

        Returns:
            pd.DataFrame: 수집된 데이터
        """
        all_data = []

        logger.info(f"크롤링 시작: {row_limit}건/페이지, 총 {max_page}페이지")

        for page in range(1, max_page + 1):
            # 목록 조회
            tech_list = self.get_tech_list(row_limit, page, tech_cd)

            if not tech_list:
                logger.warning(f"페이지 {page}에 데이터가 없어 종료합니다.")
                break

            # 상세 정보 수집 (옵션)
            if include_detail:
                for tech in tech_list:
                    if tech.get('tech_id'):
                        detail = self.get_tech_detail(tech['tech_id'], tech_cd)
                        tech.update(detail)

                        # 요청 간 딜레이
                        time.sleep(self.delay)

            all_data.extend(tech_list)

            # 페이지 간 딜레이
            if page < max_page:
                time.sleep(self.delay)

        logger.info(f"크롤링 완료: 총 {len(all_data)}건 수집")

        # DataFrame 변환
        df = pd.DataFrame(all_data)
        return df

    def save_to_csv(self, df, filename="kimst_ofris_tech.csv"):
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

    # 크롤러 초기화 (요청 간 1.5초 딜레이)
    crawler = OfrisCrawler(delay=1.5)

    # 크롤링 실행
    # row_limit: 페이지당 건수 (5, 10, 20, 50, 100)
    # max_page: 수집할 페이지 수
    # include_detail: 상세 정보 포함 여부 (True시 시간 오래 걸림)
    df = crawler.crawl(
        row_limit=10,        # 페이지당 10건 (사이트가 5건으로 제한할 수 있음)
        max_page=20,         # 20 페이지 = 100건 목표 (페이지당 5건이면 20페이지 필요)
        tech_cd='sales',
        include_detail=True  # 상세 정보 포함 (산업분류, 키워드, 연구자, 특허정보 등)
    )

    # 결과 출력
    print("\n=== 수집된 데이터 ===")
    print(f"총 {len(df)}건 수집")
    print(f"\n수집된 컬럼: {list(df.columns)}")

    # 첫 번째 데이터 샘플 출력 (상세)
    if len(df) > 0:
        print("\n=== 첫 번째 기술 상세 정보 ===")
        for col in df.columns:
            value = df.iloc[0][col]
            if pd.notna(value) and value != '':
                # 긴 텍스트는 100자로 제한해서 출력
                if isinstance(value, str) and len(value) > 100:
                    print(f"{col}: {value[:100]}...")
                else:
                    print(f"{col}: {value}")

    # CSV 저장
    crawler.save_to_csv(df, "kimst_ofris_tech_detailed.csv")


if __name__ == "__main__":
    # SSL 경고 무시
    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

    main()
