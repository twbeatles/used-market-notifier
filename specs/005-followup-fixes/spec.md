# Spec: 2차 감사 후속 조치 (005-followup-fixes)

**Input**: 추가 감사 스윕 (2026-12-25, 대상 `59039a4` + specs/004 작업분)
**Prior art**: `PROJECT_AUDIT.md`, `specs/004-audit-followup/`

## Goal

1차 감사에서 덜 본 영역(업데이터 헬퍼, 저장소 증가, 알림 채널, 썸네일, 내보내기)에서 확인된 결함 2건을 수정하고 회귀 테스트를 남긴다. 결함이 아닌 영역은 수정하지 않고 결과만 기록한다.

## Scope (IN)

1. ISSUE-008: 업데이트 헬퍼의 부모 종료 대기(15초)가 부모 정상 종료 예산(60초)보다 짧아 조기 실패함 (`updater/apply.py`). 대기를 70초로 확대.
2. ISSUE-009: `search_stats`가 사이클마다 쌓이고 정리되지 않아 무한 증가함 (`storage/maintenance.py`). 정리 시 90일 경과분 삭제.

## Non-goals (OUT)

- 스크래퍼 파싱 셀렉터·`scrapers/stealth.py` 수정 금지 (AGENTS.md)
- 기존 DB 테이블 구조 변경 금지 (행 삭제만, 스키마 변경 없음)
- 썸네일 allowlist, LIKE 이스케이프, 내보내기 필터, Discord/Slack 재시도는 결함 없음으로 확인 → 수정 없음
- `notification_log` 계열 장기 보존은 follow-up으로 기록만 함

## Acceptance criteria

- [ ] 각 ISSUE에 failing-first 회귀 테스트가 `tests/`에 존재하고 수정 후 통과
- [ ] `.venv` 전체 스위트 OK + `pyright .` 0 errors + `ruff check .` clean
- [ ] 버전 bump → 커밋 → main 푸시 → 태그 푸시 → CI 릴리즈 확인 → 로컬 빌드 검증
