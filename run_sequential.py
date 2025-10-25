"""
배치를 순차적으로 실행하는 스크립트
각 배치가 완료되면 자동으로 다음 배치 시작
"""

import subprocess
import time
import os
import sys
import pandas as pd
from datetime import datetime

def log(message):
    """로그 출력"""
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    print(f"[{timestamp}] {message}")

    # 로그 파일에도 저장
    with open("final_collection/sequential_run.log", "a") as f:
        f.write(f"[{timestamp}] {message}\n")

def check_batch_complete(batch_num):
    """배치 완료 여부 확인"""
    complete_file = f"final_collection/batch_{batch_num}_complete.csv"
    return os.path.exists(complete_file)

def get_batch_status(batch_num):
    """배치 진행 상황 확인"""
    complete_file = f"final_collection/batch_{batch_num}_complete.csv"
    checkpoint_file = f"final_collection/batch_{batch_num}_checkpoint.csv"
    list_file = f"final_collection/batch_{batch_num}_list.csv"

    if os.path.exists(complete_file):
        df = pd.read_csv(complete_file)
        return "완료", len(df)
    elif os.path.exists(checkpoint_file):
        df_checkpoint = pd.read_csv(checkpoint_file)
        detail_count = df_checkpoint['표준산업분류'].notna().sum()
        if os.path.exists(list_file):
            df_list = pd.read_csv(list_file)
            return "진행중", f"{detail_count}/{len(df_list)}"
        return "진행중", detail_count
    elif os.path.exists(list_file):
        df = pd.read_csv(list_file)
        return "목록완료", len(df)
    else:
        return "대기", 0

def run_batch(batch_num):
    """배치 실행"""
    log(f"{'='*70}")
    log(f"Batch {batch_num} 시작")
    log(f"{'='*70}")

    # 배치 실행
    process = subprocess.Popen(
        ["python", "ofris_batch_collector.py", str(batch_num)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1
    )

    log(f"Batch {batch_num} 프로세스 시작 (PID: {process.pid})")

    # 프로세스 출력을 실시간으로 로그에 기록
    while True:
        line = process.stdout.readline()
        if not line and process.poll() is not None:
            break
        if line:
            print(line.rstrip())
            with open("final_collection/sequential_run.log", "a") as f:
                f.write(line)

    # 프로세스 종료 대기
    return_code = process.wait()

    if return_code == 0:
        log(f"✅ Batch {batch_num} 정상 완료")

        # 결과 확인
        complete_file = f"final_collection/batch_{batch_num}_complete.csv"
        if os.path.exists(complete_file):
            df = pd.read_csv(complete_file)
            log(f"   수집 건수: {len(df)}건")
            log(f"   파일: {complete_file}")

        return True
    else:
        log(f"❌ Batch {batch_num} 실패 (exit code: {return_code})")
        return False

def main():
    """메인 실행"""
    log("\n" + "="*70)
    log("KIMST OFRIS 순차 수집 시작")
    log("="*70)
    log("총 4개 배치를 순차적으로 실행합니다.")
    log("예상 소요 시간: 각 배치당 약 30-40분")
    log("="*70 + "\n")

    start_time = time.time()

    # Batch 1이 이미 실행 중인지 확인
    status, info = get_batch_status(1)
    if status == "완료":
        log("Batch 1은 이미 완료되었습니다.")
        start_batch = 2
    elif status == "진행중":
        log(f"Batch 1이 이미 진행 중입니다 ({info}). 완료될 때까지 대기합니다...")
        start_batch = 1

        # Batch 1 완료 대기
        while not check_batch_complete(1):
            time.sleep(30)
            status, info = get_batch_status(1)
            log(f"Batch 1 진행 상황: {info}")

        log("✅ Batch 1 완료 확인")
        start_batch = 2
    else:
        start_batch = 1

    # 배치 순차 실행
    for batch_num in range(start_batch, 5):
        # 이미 완료된 배치는 스킵
        if check_batch_complete(batch_num):
            log(f"Batch {batch_num}은 이미 완료되었습니다. 스킵합니다.")
            continue

        success = run_batch(batch_num)

        if not success:
            log(f"\n❌ Batch {batch_num} 실패로 인해 중단합니다.")
            log("문제를 해결한 후 다시 실행하면 실패한 배치부터 이어서 진행됩니다.")
            sys.exit(1)

        # 다음 배치 전 잠깐 대기
        if batch_num < 4:
            log(f"\n다음 배치(Batch {batch_num + 1}) 시작 전 5초 대기...\n")
            time.sleep(5)

    # 완료
    elapsed_time = time.time() - start_time
    hours = int(elapsed_time // 3600)
    minutes = int((elapsed_time % 3600) // 60)

    log("\n" + "="*70)
    log("🎉 전체 수집 완료!")
    log("="*70)
    log(f"소요 시간: {hours}시간 {minutes}분")

    # 최종 통계
    total_items = 0
    for batch_num in range(1, 5):
        complete_file = f"final_collection/batch_{batch_num}_complete.csv"
        if os.path.exists(complete_file):
            df = pd.read_csv(complete_file)
            total_items += len(df)
            log(f"Batch {batch_num}: {len(df)}건")

    log(f"\n총 수집 건수: {total_items}건")
    log("="*70)

    log("\n최종 파일들:")
    for batch_num in range(1, 5):
        complete_file = f"final_collection/batch_{batch_num}_complete.csv"
        if os.path.exists(complete_file):
            log(f"  - {complete_file}")

    log("\n모든 배치를 병합하려면:")
    log("  python merge_batches.py")
    log("")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        log("\n\n사용자에 의해 중단되었습니다.")
        log("다시 실행하면 완료되지 않은 배치부터 이어서 진행됩니다.")
        sys.exit(0)
    except Exception as e:
        log(f"\n오류 발생: {e}")
        import traceback
        log(traceback.format_exc())
        sys.exit(1)
