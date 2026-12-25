# Spec: 감사 후속 조치 (Audit Follow-up 2026-12)

**Input**: `PROJECT_AUDIT.md` (2026-12-25 감사, 대상 `59039a4` v1.4.1)
**Prior art**: `specs/001-audit-remediation/` (2026-09 조치, 회귀 확인됨)

## Goal

감사 보고서의 확인된 결함 7건(ISSUE-001~007)과 문서 불일치 4건(DOC-1/2/4, DOC-3은 오독 주의로 유지)을 수정하고, 각 결함에 대한 회귀 테스트를 남긴다. 가설 3건(HYP-1/2/3)은 검증 프로브만 수행하고, 확인된 것만 수정한다.

## Scope (IN)

1. ISSUE-001: 설정 저장 실패 시 실패 피드백 + 후속 적용 중단 (`gui/pages/settings_page.py`, `gui/settings_panels/mixins/persistence.py`)
2. ISSUE-002: 실패한 키워드 검색은 `custom_interval` 시계 미소모 (`engine/search_flow.py:run_cycle`)
3. ISSUE-003: `SingleInstanceGuard` fail-open 시 경고 + 자동 시작 보류 (`gui/single_instance.py`, `gui/app.py` 연계)
4. ISSUE-004: 판매완료 매물 가격 변동 알림 억제 (`engine/search_flow.py` 가격 분기)
5. ISSUE-005: 퍼지 중복 후보를 `price_numeric` 기준으로 조회 (`storage/listings.py:is_fuzzy_duplicate`)
6. ISSUE-006: 버스트 억제분 `skipped_burst_limit` 텔레메트리 기록 (`engine/search_flow.py`)
7. ISSUE-007: CLI start/close 단일 이벤트 루프화 (`main.py:run_cli`)
8. GAP-2: 키워드 다이얼로그 구 단위 지역 입력 경고 (`gui/widgets/keyword/dialog.py`)
9. DOC-1/2/4: 테스트 수 표기 단일화(264), `GEMINI.md` 금지 패턴 예제 교체, 표준 환경(.venv) 전제 명시
10. HYP-1/2/3: 격리 프로브로 검증 후 수정 여부 판단 (미확인 시 수정 없음)

## Non-goals (OUT)

- 스크래퍼 파싱 셀렉터·`scrapers/stealth.py` 수정 금지 (AGENTS.md)
- 기존 DB 테이블 구조 변경 금지 (인덱스 추가도 하지 않고 쿼리만 변경)
- 실제 사이트 스모크·메신저 실발송·onefile 빌드는 수행하지 않음
- HYP 가설의 선제 수정 금지 (검증 후 판단)

## Acceptance criteria

- [ ] 각 ISSUE에 대해 실패-우선(failing-first) 회귀 테스트가 `tests/`에 존재하고, 수정 후 통과
- [ ] `.venv` 전체 스위트 `python -m unittest discover -s tests -q` → OK (264 tests 기준, 증가분 포함)
- [ ] `pyright .` → 0 errors, 0 warnings
- [ ] HYP 3건 각각에 대해 검증 결과(수정함/수정 안 함 + 근거)가 본 spec 또는 tasks에 기록됨
