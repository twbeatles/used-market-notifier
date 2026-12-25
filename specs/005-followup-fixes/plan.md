# Plan: 2차 감사 후속 조치 (005-followup-fixes)

## Order

1. ISSUE-008 → ISSUE-009 (독립, 순서 무관)
2. 문서 (README 수치, CLAUDE dated note)
3. 전체 게이트 → 버전 bump (1.4.2) → 커밋 2건 → main 푸시 → 태그 푸시 → CI 확인 → 로컬 빌드 검증

## Approach per item

| 항목 | 방법 | 주의 |
|------|------|------|
| ISSUE-008 | `updater/apply.py` 부모 대기 150회(15초) → 70초 상수화. 부모의 `stop_monitoring(wait=True, timeout_ms=60000)` 예산을 커버 | 헬퍼는 숨은 exe 복사본이라 장시간 대기에 부작용 없음. sleep 주기는 0.1초 유지 |
| ISSUE-009 | `cleanup_old_listings`에서 `checked_at < -90일`인 `search_stats` 삭제. 기준선(`search_baselines`)·최근 통계는 유지 | 구조 변경 없음. 90일은 `custom_interval`(분 단위) 상한을 넉넉히 초과. 휴면 키워드는 다음 실행 시 즉시 재검색(안전 방향) |
| Docs | README 테스트 수, CLAUDE.md dated note 추가 (SPECKIT 블록 앞) | rev 이력(004, PROJECT_AUDIT)은 보존, 덮어쓰지 않음 |

## Test strategy

- ISSUE-008: `is_process_running` 스텁(300회 True 후 False) + `apply_staged_update`/`Popen` 목 → rc 0 단언. `time.sleep` 목으로 고속화.
- ISSUE-009: 91일/최근 `search_stats` 행 → 정리 후 오래된 것만 삭제 단언.

## Gates

- `.venv` unittest 전체 OK, `pyright .` 0 errors, `ruff check .` clean 후 커밋
- 푸시 후 CI (release workflow) 확인, 로컬 `pyinstaller` 빌드 1회 검증
