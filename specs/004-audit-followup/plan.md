# Plan: 감사 후속 조치 (004-audit-followup)

## Order (의존 순서)

1. **P1 먼저**: ISSUE-001 → ISSUE-002 → ISSUE-003 (서로 독립, `search_flow.py` 충돌 없음)
2. **P2 다음**: ISSUE-004 → ISSUE-006 (같은 알림 정책 영역이라 함께), ISSUE-005 (독립), GAP-2 (독립)
   - ISSUE-002가 같은 파일(`search_flow.py`)이므로 P1이 끝난 뒤 착수해 충돌 방지
3. **문서**: DOC-1/2/4 (언제든 가능, 마지막에 일괄)
4. **P3**: ISSUE-007 (CLI 경로, 독립)
5. **HYP**: 검증 프로브만, 다른 작업과 병렬 가능. 확인된 것만 tasks에 추가

## Approach per item

| 항목 | 방법 | 주의 |
|------|------|------|
| ISSUE-001 | 두 저장 경로에서 `save()` 반환 검사, 실패 시 실패 InfoBar + 후속 적용 미호출 | `self.parent()` 사용 금지(host 규칙). `persist_settings_form` 내부/외부 중복 저장은 하나로 합치지 않고 반환만 검사 (최소 변경) |
| ISSUE-002 | 플랫폼 중 하나라도 `search_ok`일 때만 `_keyword_last_run` 갱신 | 기준선 정책(`search_ok` 단위)과 일관 유지 |
| ISSUE-003 | fail-open 유지 + 시작 경고 및 자동 시작 보류 | 의도된 `USED_NOTIFIER_ALLOW_MULTI=1` 우회와 분리 |
| ISSUE-004 | 가격 분기 알림 조건에 sold 제외 추가 | 상태 전이 기록은 유지 |
| ISSUE-005 | 후보 조회 `price = ?` → `price_numeric = ?` (인덱스 추가 없음, `LIMIT 20` 유지) | 스키마 변경 금지 준수 |
| ISSUE-006 | 억제 시 `_log_notification_skip(... "skipped_burst_limit" ...)` 호출 | 큐 경로와 동일한 텔레메트리 함수 재사용 |
| ISSUE-007 | `async def _run_cli_async()`로 start/close를 한 루프에 감싸 `asyncio.run` 1회 | GUI 경로(`MonitorThread`)는 손대지 않음 |
| GAP-2 | 구 단위(동 없음) 입력 시 경고 라벨/팝업 추가 (저장 차단은 하지 않음) | 저장은 막지 않고 안내만 (기존 동작 보존) |
| DOC | README 수치 264, GEMINI 예제를 `new_engine_event_loop` 기준으로 교체, .venv 전제 명시 | 제품 코드 아님 |

## Test strategy

- 결함마다 failing-first 회귀 테스트를 `tests/` 기존 파일에 추가 (신규 파일은 필요 시에만)
- GUI 테스트는 `.venv` + `QT_QPA_PLATFORM=offscreen` (표준 환경)
- 네트워크·브라우저 경로는 스텁으로 격리 (실사이트·실발송 금지)
- 최종 1회: 전체 스위트 + `pyright .`

## Gates

- `.\.venv\Scripts\python.exe -m unittest discover -s tests -q` → OK
- `pyright .` → 0 errors, 0 warnings
