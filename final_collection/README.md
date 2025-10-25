# KIMST OFRIS 최종 수집 데이터

## 📁 폴더 구조

이 폴더에는 4개 배치로 나누어 수집된 데이터가 저장됩니다.

```
final_collection/
├── batch_1_list.csv          # Batch 1 목록 데이터
├── batch_1_checkpoint.csv    # Batch 1 중간 저장 (진행 중)
├── batch_1_complete.csv      # Batch 1 완료 데이터
├── batch_1.log               # Batch 1 수집 로그
├── batch_2_list.csv          # Batch 2 목록 데이터
├── batch_2_checkpoint.csv    # Batch 2 중간 저장 (진행 중)
├── batch_2_complete.csv      # Batch 2 완료 데이터
├── batch_2.log               # Batch 2 수집 로그
├── batch_3_*                 # Batch 3 파일들
├── batch_4_*                 # Batch 4 파일들
└── README.md                 # 이 파일
```

## 📦 배치 정보

| Batch | 페이지 범위 | 예상 건수 | 상태 |
|-------|------------|----------|------|
| 1     | 1-63       | ~630건   | ⏳ 대기 |
| 2     | 64-126     | ~630건   | ⏳ 대기 |
| 3     | 127-189    | ~630건   | ⏳ 대기 |
| 4     | 190-250    | ~610건   | ⏳ 대기 |

**총 예상 건수**: ~2,500건

## 📊 진행 상황 확인

```bash
# 진행 상황 확인
python check_status.py

# 특정 배치 로그 확인
tail -f final_collection/batch_1.log
```

## 🚀 수집 실행 방법

```bash
# Batch 1 실행
nohup python ofris_batch_collector.py 1 > /dev/null 2>&1 &

# Batch 2 실행
nohup python ofris_batch_collector.py 2 > /dev/null 2>&1 &

# Batch 3 실행
nohup python ofris_batch_collector.py 3 > /dev/null 2>&1 &

# Batch 4 실행
nohup python ofris_batch_collector.py 4 > /dev/null 2>&1 &
```

## 📝 파일 설명

- **`batch_X_list.csv`**: 목록 데이터만 수집된 파일 (기본 정보)
- **`batch_X_checkpoint.csv`**: 상세 정보 수집 중 중간 저장 파일
- **`batch_X_complete.csv`**: 모든 수집 완료된 최종 파일 ✅
- **`batch_X.log`**: 수집 과정 로그

## ⚠️ 중요사항

1. **데이터 손실 방지**: 목록 수집 완료 시 즉시 `list.csv` 파일로 저장
2. **중간 저장**: 상세 정보 수집 중 50건마다 자동 저장
3. **안전한 재시작**: 크래시 시 checkpoint 파일에서 재개 가능

## 🔄 최종 병합

모든 배치 완료 후 병합:

```bash
python merge_batches.py
```

병합된 최종 파일: `kimst_ofris_all_complete.csv`
