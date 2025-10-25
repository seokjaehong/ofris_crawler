"""
수집 진행 상황 확인 스크립트
"""

import os
import pandas as pd
from datetime import datetime

def check_status():
    """수집 진행 상황 확인"""

    print("\n" + "="*70)
    print("KIMST OFRIS 데이터 수집 진행 상황")
    print("="*70)
    print(f"확인 시각: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

    collection_dir = "final_collection"

    if not os.path.exists(collection_dir):
        print("❌ final_collection 폴더가 없습니다.")
        return

    batches = {
        1: "페이지 1-63 (예상 ~630건)",
        2: "페이지 64-126 (예상 ~630건)",
        3: "페이지 127-189 (예상 ~630건)",
        4: "페이지 190-250 (예상 ~610건)"
    }

    total_collected = 0

    for batch_num, desc in batches.items():
        print(f"\n📦 Batch {batch_num}: {desc}")
        print("-" * 70)

        # 파일 확인
        list_file = f"{collection_dir}/batch_{batch_num}_list.csv"
        checkpoint_file = f"{collection_dir}/batch_{batch_num}_checkpoint.csv"
        complete_file = f"{collection_dir}/batch_{batch_num}_complete.csv"
        log_file = f"{collection_dir}/batch_{batch_num}.log"

        # 완료 파일 확인
        if os.path.exists(complete_file):
            df = pd.read_csv(complete_file)
            total_collected += len(df)
            # 상세 정보 수집 비율 확인
            detail_collected = df['표준산업분류'].notna().sum()
            print(f"  ✅ 완료: {len(df)}건 수집")
            print(f"     - 목록 수집: {len(df)}건")
            print(f"     - 상세 수집: {detail_collected}건 ({detail_collected/len(df)*100:.1f}%)")
            print(f"     📁 파일: {complete_file}")

        # 진행 중 (체크포인트 파일 확인)
        elif os.path.exists(checkpoint_file):
            df = pd.read_csv(checkpoint_file)
            list_df = pd.read_csv(list_file) if os.path.exists(list_file) else df
            detail_collected = df['표준산업분류'].notna().sum()

            print(f"  🔄 진행 중: {detail_collected}/{len(list_df)}건 처리")
            print(f"     - 목록 수집: {len(list_df)}건 ✅")
            print(f"     - 상세 수집: {detail_collected}건 ({detail_collected/len(list_df)*100:.1f}%)")
            print(f"     📁 체크포인트: {checkpoint_file}")

            # 로그에서 마지막 작업 확인
            if os.path.exists(log_file):
                with open(log_file, 'r') as f:
                    lines = f.readlines()
                    if lines:
                        last_line = lines[-1].strip()
                        print(f"     📝 마지막 작업: {last_line[-100:]}")

        # 목록만 수집된 경우
        elif os.path.exists(list_file):
            df = pd.read_csv(list_file)
            print(f"  📋 목록 수집 완료: {len(df)}건")
            print(f"     - 상세 수집 대기 중...")
            print(f"     📁 파일: {list_file}")

        # 아직 시작 안함
        else:
            print(f"  ⏳ 대기 중 (아직 시작 안함)")

    print("\n" + "="*70)
    print(f"📊 전체 진행 상황")
    print("="*70)
    print(f"총 수집 완료: {total_collected}건")
    print(f"목표: ~2,500건")
    if total_collected > 0:
        print(f"진행률: {total_collected/2500*100:.1f}%")
    print("="*70)
    print()

    # 실행 중인 프로세스 확인
    print("🔍 실행 중인 크롤러 프로세스:")
    os.system("ps aux | grep 'ofris_batch_collector.py' | grep -v grep || echo '  없음'")
    print()


if __name__ == "__main__":
    check_status()
