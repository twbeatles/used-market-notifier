# Tasks: 감사 후속 조치 (Audit Follow-up 2026-12)

**Input**: `specs/004-audit-followup/spec.md`, `plan.md`, `PROJECT_AUDIT.md`
**Prerequisites**: `.venv` 전체 스위트 녹색 확인 (264 tests OK, 2026-12-25 기준)

**Tests**: 결함마다 failing-first 회귀 테스트를 `tests/`에 추가. 네트워크 없이 실행.

## Format: `[ID] [P?] [Story] Description`

## Phase 1: P1 즉시 수정

- [x] T001 [US1] 설정 저장 실패 회귀 테스트 (save False 주입 → 실패 피드백 + 후속 미적용) in tests/
- [x] T002 [US1] `save()` 반환 검사 + 실패 InfoBar + `_apply_settings_after_save()` 미호출 in gui/pages/settings_page.py, gui/settings_panels/mixins/persistence.py
- [x] T003 [US2] 실패 사이클 interval 미소모 회귀 테스트 (예외 스텁 스크래퍼 → 재시도 가능) in tests/
- [x] T004 [US2] `search_ok` 플랫폼 존재 시에만 `_keyword_last_run` 갱신 in engine/search_flow.py
- [x] T005 [US3] 잠금 오류 시 fail-open 경고 회귀 테스트 (쓰기 불가 경로, 프로세스 미기동) in tests/
- [x] T006 [US3] fail-open 경고 로그/안내 + 자동 시작 보류 in gui/single_instance.py (+ 호출부)

## Phase 2: P2 안정성 개선

- [x] T007 [US4] sold + 가격 동시 변경 시 알림 미발송 회귀 테스트 in tests/
- [x] T008 [US4] 가격 분기에 sold 제외 in engine/search_flow.py
- [x] T009 [US4] 버스트 억제 skip 텔레메트리 회귀 테스트 in tests/
- [x] T010 [US4] 억제 시 `_log_notification_skip("skipped_burst_limit")` in engine/search_flow.py
- [x] T011 [US5] 서식 다른 동일 수치 가격 퍼지 검출 회귀 테스트 in tests/
- [x] T012 [US5] 후보 조회 `price_numeric` 기준 변경 in storage/listings.py
- [x] T013 [US6] 구 단위 지역 입력 경고 (저장은 유지) in gui/widgets/keyword/dialog.py (+ 테스트)

## Phase 3: 문서 + P3

- [x] T014 [P] DOC-1/2/4 수정 (README 수치·.venv 전제, GEMINI 예제 교체)
- [x] T015 [US7] CLI start/close 단일 루프 회귀 테스트 (스크래퍼 스텁) in tests/
- [x] T016 [US7] `run_cli` 단일 `asyncio.run` 구조 in main.py

## Phase 4: HYP 검증 (수정 아님, 판단 기록)

- [x] T017 HYP-1 → 수정 불필요. 부분 실패 재시도는 `test_keyword_interval`의 예외/전플랫폼-실패 케이스로 커버. 매물당 커밋 + `(platform, article_id)` dedupe + 플랫폼 단위 기준선/통계로 사이클이 자기 치유됨. 단, 중단된 플랫폼의 기준선 미수립으로 다음 정상 사이클에 1회 중복 알림 가능 (bounded, 수용).
- [x] T018 HYP-2 → 수정 불필요 (by design). 격리 프로브: 3일 경과 + decoy 20건 조건에서 `is_fuzzy_duplicate` False, 최근 동일 조건 True. 전수 스캔을 피하기 위한 상한이므로 유지. 영향은 article_id가 바뀐 재등록의 1회 중복 알림에 한정.
- [x] T019 HYP-3 → 수정 불필요. `_enrichment_cache`는 사이클마다 리셋, `_platform_backoff_until`·`_empty_result_counter` 키는 플랫폼 3개 고정(만료 시 pop). `_keyword_last_run`·`search_baselines`의 삭제된 키워드 잔여키는 미미한 증가라 둠.
- [x] T020 확인된 HYP 없음 → no-op. 단, T004 확장(`_last_search_any_ok` 게이팅)은 HYP-1 재시도 보장과 직결되어 Phase 1에 포함했음.

## Phase 5: 최종 게이트

- [x] T021 `.venv` 전체 스위트 OK (281 tests) + `pyright .` 0 errors, 0 warnings + `ruff check .` clean
