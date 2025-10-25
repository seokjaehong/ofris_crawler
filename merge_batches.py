"""
배치별 수집 데이터를 병합하여 최종 CSV 생성
"""

import pandas as pd
import os
from datetime import datetime

def merge_batches():
    """모든 배치 데이터 병합"""

    print("\n" + "="*70)
    print("KIMST OFRIS 데이터 병합 시작")
    print("="*70)

    collection_dir = "final_collection"
    all_data = []

    # 각 배치 데이터 로드
    for batch_num in range(1, 5):
        complete_file = f"{collection_dir}/batch_{batch_num}_complete.csv"

        if not os.path.exists(complete_file):
            print(f"⚠️  {complete_file} 파일이 없습니다. 스킵합니다.")
            continue

        print(f"\n📦 Batch {batch_num} 로드 중...")
        df = pd.read_csv(complete_file, encoding='utf-8-sig')

        print(f"   - 건수: {len(df)}건")
        print(f"   - 고유 tech_id: {df['tech_id'].nunique()}개")

        # 상세 정보 수집 여부 확인
        if '표준산업분류' in df.columns:
            detail_count = df['표준산업분류'].notna().sum()
            print(f"   - 상세 정보: {detail_count}건 ({detail_count/len(df)*100:.1f}%)")

        all_data.append(df)

    # 병합
    print("\n" + "="*70)
    print("데이터 병합 중...")
    print("="*70)

    merged_df = pd.concat(all_data, ignore_index=True)

    print(f"\n총 병합 건수: {len(merged_df)}건")
    print(f"고유 tech_id: {merged_df['tech_id'].nunique()}개")

    # 중복 확인
    duplicates = merged_df['tech_id'].duplicated().sum()
    if duplicates > 0:
        print(f"\n⚠️  중복 발견: {duplicates}건")
        print("중복 제거 중...")
        merged_df = merged_df.drop_duplicates(subset=['tech_id'], keep='first')
        print(f"중복 제거 후: {len(merged_df)}건")
    else:
        print("\n✅ 중복 없음!")

    # 컬럼 정보
    print(f"\n컬럼 수: {len(merged_df.columns)}개")
    print("\n컬럼 목록:")
    for i, col in enumerate(merged_df.columns, 1):
        non_null = merged_df[col].notna().sum()
        print(f"  {i:2d}. {col:30s} - {non_null:4d}건 ({non_null/len(merged_df)*100:5.1f}%)")

    # 저장
    print("\n" + "="*70)
    print("최종 파일 저장 중...")
    print("="*70)

    # 타임스탬프 추가
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

    # 1. 전체 데이터 저장
    final_file = f"{collection_dir}/kimst_ofris_final_all.csv"
    merged_df.to_csv(final_file, index=False, encoding='utf-8-sig')
    print(f"\n✅ 전체 데이터 저장: {final_file}")
    print(f"   - 크기: {os.path.getsize(final_file) / 1024 / 1024:.2f} MB")

    # 2. 타임스탬프 버전 저장
    timestamped_file = f"{collection_dir}/kimst_ofris_{timestamp}.csv"
    merged_df.to_csv(timestamped_file, index=False, encoding='utf-8-sig')
    print(f"\n✅ 타임스탬프 버전: {timestamped_file}")

    # 3. 루트 디렉토리에도 복사
    root_file = "kimst_ofris_final_complete.csv"
    merged_df.to_csv(root_file, index=False, encoding='utf-8-sig')
    print(f"\n✅ 루트 디렉토리 저장: {root_file}")

    # 통계 정보
    print("\n" + "="*70)
    print("📊 최종 통계")
    print("="*70)
    print(f"총 수집 건수: {len(merged_df)}건")
    print(f"고유 tech_id: {merged_df['tech_id'].nunique()}개")
    print(f"수집 기간: Batch 1~4")
    print(f"페이지 범위: 1~250")

    # 거래상태별 통계
    if '거래상태' in merged_df.columns:
        print("\n거래상태별 분포:")
        status_counts = merged_df['거래상태'].value_counts()
        for status, count in status_counts.items():
            print(f"  - {status}: {count}건")

    # 연구기관별 통계 (상위 10개)
    if '연구기관' in merged_df.columns:
        print("\n연구기관별 분포 (상위 10개):")
        org_counts = merged_df['연구기관'].value_counts().head(10)
        for org, count in org_counts.items():
            print(f"  - {org}: {count}건")

    print("\n" + "="*70)
    print("🎉 병합 완료!")
    print("="*70)
    print()

    return merged_df


if __name__ == "__main__":
    df = merge_batches()
