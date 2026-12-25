# Tasks: 2차 감사 후속 조치 (005-followup-fixes)

**Input**: `specs/005-followup-fixes/spec.md`, `plan.md`
**Prerequisites**: specs/004 완료 상태 (281 tests OK)

## Format: `[ID] [P?] [Story] Description`

## Phase 1: 수정

- [ ] T001 [US1] 부모 종료 30초 케이스 회귀 테스트 in tests/test_update_apply_wait.py (신규)
- [ ] T002 [US1] 헬퍼 부모 대기 70초 상수화 in updater/apply.py
- [ ] T003 [US2] 91일/최근 search_stats 정리 회귀 테스트 in tests/test_cleanup_last_seen.py
- [ ] T004 [US2] 90일 경과 search_stats 삭제 in storage/maintenance.py

## Phase 2: 문서·릴리스

- [x] T005 README 테스트 수 갱신, CLAUDE.md dated note 추가
- [x] T006 전체 게이트 (unittest + pyright + ruff) — 아래 T008 전 재확인
- [x] T007 버전 1.4.2 bump + 커밋 2건 + main 푸시 + 태그 푸시
- [x] T008 CI 릴리즈 확인 + 로컬 pyinstaller 빌드 검증 (Release 성공, v1.4.2 Latest, manifest 8e9d20f)
