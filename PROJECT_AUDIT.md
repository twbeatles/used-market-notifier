# Project Audit — 기능 구현 및 런타임 안정성

> 감사일: 2026-12-25 · 대상 커밋: `59039a4` (main, v1.4.1) · 범위: 기능 구현·런타임 안정성
> 제품 코드는 수정하지 않았습니다. 재현·프로브는 모두 임시 디렉터리의 격리 DB/설정으로 수행했고, 저장소의 `listings.db`·`settings.json`·`backup/`은 건드리지 않았습니다.
> 이전 감사(2026-09-28, `3f4857a` 시점 기록)의 조치 완료 항목은 이번 감사에서 회귀 여부만 확인했으며 재지적하지 않습니다. 본 문서는 그 기록을 대체하는 2026-12-25 신규 감사입니다.

---

## 1. Executive Summary

**전체 상태:** 엔진·스토리지·알림·백업·업데이터의 핵심 계층은 책임 분리가 잘 유지되고 있고, 2026-09 조치 사항(복원 backup API, 알림 기준선, host 해석, 가격 미상 처리, 중지 블로킹, 마이그레이션 배치, 수식 인젝션 방어, CWD 고정, DPAPI)은 현재 코드에서 그대로 살아 있음을 확인했습니다. `pyright`는 0 errors, 0 warnings입니다. 단위·통합 테스트는 네트워크 없이 실행했고, GUI를 import하지 않는 테스트는 모두 통과했습니다.

**전체 위험도: Medium** — 데이터 손상·광범위 장애로 이어지는 경로는 이번 감사에서 확인되지 않았습니다. 확인된 문제들은 설정 유실(재저장으로 복구 가능), 알림 과다·누락(좁은 조건), 중복 실행 가드 우회(좁은 조건) 수준입니다.

**가장 중요한 문제 (실제 존재하는 범위)**

| # | 문제 | 심각도 | 신뢰도 |
|---|------|--------|--------|
| ISSUE-001 | 설정 저장 실패를 무시하고 성공 토스트를 표시 | Medium | Confirmed (코드 경로 + `save()` False 반환 프로브) |
| ISSUE-002 | 실패한 키워드 검색도 `custom_interval` 시계를 소모해 다음 재시도가 지연됨 | Medium | Confirmed (코드 경로) |
| ISSUE-003 | 단일 인스턴스 가드(`QLockFile`)가 잠금 오류 시 fail-open으로 중복 실행 허용 | Medium | Confirmed (코드 경로) |
| ISSUE-004 | 판매완료 매물의 가격 변동 알림은 억제되지 않음 (신규 등록 억제와 비대칭) | Low | Likely (코드 근거 강함, 라이브 재현 제약) |
| ISSUE-005 | 퍼지 중복 검사가 가격 문자열 완전일치에 의존해 서식만 다른 동일 매물을 놓침 | Low | Confirmed (격리 DB 프로브) |
| ISSUE-006 | 버스트 상한으로 억제된 알림이 전송 텔레메트리에 기록되지 않음 | Low | Confirmed (코드 경로) |
| ISSUE-007 | CLI 종료 경로가 `asyncio.run()`을 두 번 호출 (루프 바인딩 위험) | Low | Likely (코드 근거, 브라우저 부작용으로 라이브 재현 생략) |

**데이터 손상 가능성:** 이번 감사 범위에서 **재현되는 손상 경로는 없습니다.** 이전 감사의 Critical(복원 WAL 손상)은 현재 코드에서 해소된 상태로 확인됩니다 (`backup/mixins/restorer.py`의 `_sqlite_copy`, `_verify_sqlite_file`, `pre_restore` 스냅샷). `add_listing`의 미상 가격 유지 동작도 격리 DB 프로브로 재확인했습니다.

**가장 먼저 수정할 문제 3개:** ① ISSUE-001 (설정 저장 실패 무시), ② ISSUE-002 (실패 사이클의 interval 소모), ③ ISSUE-003 (가드 fail-open). 이유는 9장 참조.

---

## 2. Project Understanding

**목적:** 당근마켓·번개장터·중고나라를 키워드별로 주기 스크래핑하고, 새 매물·가격 변동을 SQLite에 기록한 뒤 Telegram/Discord/Slack과 트레이로 알리는 Windows 중심 PySide6(Fluent) 데스크톱 앱입니다. CLI 모드도 지원합니다.

**주요 entrypoint**

| Entry | 경로 |
|-------|------|
| GUI | `main.py:main` → `ensure_app_root_cwd()` → `gui/app.py:main` → `gui/main/window.py:MainWindow` |
| CLI | `main.py --cli` → `run_cli` → `asyncio.run(engine.start())` → 종료 시 `asyncio.run(engine.close())` |
| 업데이트 확인/적용 | `main.py --check-update` / `--apply-update` → `updater/service.py:UpdateService`, `updater/apply.py:handle_apply_update` |
| 스모크 | `main.py --smoke` → `updater/smoke.py:run_smoke_check` (import-only) |

**핵심 모듈**

- `engine/` — `MonitorEngine` (mixin 조립: `runtime`, `search_flow`, `scrapers`, `metadata`, `notification_sections/*`)
- `storage/` — `DatabaseManager` (단일 `sqlite3` 연결 + `threading.Lock`, WAL 모드). `add_listing`은 check-then-act를 락 안에서 수행
- `app_settings/` — `SettingsManager` (원자 저장 `write_json_atomic`, 손상 시 격리+백업 복구, Windows DPAPI 비밀값)
- `scrapers/` — Playwright/Selenium 이중 엔진, `scrapers/parsers/*` 순수 파서 (수정 금지 영역)
- `notifiers/` — aiohttp 기반 Telegram/Discord/Slack (채널별 재시도, 429 `retry_after` 준수)
- `backup/` — ZIP 백업(생성은 SQLite backup API), 매니페스트·basename allowlist 복원
- `updater/` — Ed25519 서명 매니페스트, SHA-256·크기 검증, `--smoke` 실패 시 롤백
- `gui/` — `MSFluentWindow` 셸, `gui/pages/*`, `gui/widgets/*`, `gui/settings_panels/mixins/*`

**데이터 저장**

- `listings.db` (SQLite, WAL, `synchronous=NORMAL`): `listings`, `price_history`, `favorites`, `listing_notes`, `listing_auto_tags`, `sale_status_history`, `notification_log`, `notification_delivery_log`, `search_stats`, `search_baselines`, `listing_last_seen`, `seller_filters`, `meta` 등
- `settings.json` (토큰·웹훅 포함, Windows에서는 `dpapi:v1:` 암호화), `notifier.log` (5MB×3 회전), `backup/backup_*.zip`
- 위 경로는 `app_paths.ensure_app_root_cwd()`로 앱 폴더 기준 상대 경로로 고정됩니다 (실행 위치 무관)

**외부 의존성:** 네이버 검색(중고나라), 당근/번개장터 웹·API, Telegram Bot API, Discord/Slack 웹훅, GitHub Releases(업데이트), Playwright Chromium / Chrome+Selenium.

**핵심 실행 흐름**

```
[GUI] 모니터링 시작 버튼
  → MonitoringMixin.start_monitoring() (새 MonitorEngine + MonitorThread 생성, DB는 MainWindow.db 공유)
  → MonitorThread.run() (Proactor 루프, gui/main/threads.py:new_engine_event_loop)
  → MonitorEngine.start() → initialize_scrapers() / initialize_notifiers() / 알림 워커 시작
  → loop: run_cycle()
        → for keyword: search_keyword()
              → 플랫폼별 scrape (병렬 gather + 플랫폼 backoff + 폴백 예산)
              → 기준선(search_baselines) 확인 → 필터(가격/지역/제외어) → 차단 판매자 제외
              → add_listing() (신규/가격변동 판정) → 자동 태깅
              → send_notifications() (비동기 큐 → 채널별 전송·재시도)
              → touch_listings_seen() + record_search_stats() + 기준선 수립
```

---

## 3. Audit Coverage & Limitations

**확인한 모듈:** `main.py`, `app_paths.py`, `engine/runtime.py`, `engine/search_flow.py`, `engine/metadata.py`(호출부), `engine/notification_sections/*` 전부, `engine/scrapers.py`(호출부), `storage/schema.py`, `storage/listings.py`, `storage/baselines.py`, `storage/maintenance.py`, `storage/stats_sections/record.py`, `backup/mixins/restorer.py`·`creator.py`, `app_settings/manager.py`·`mixins/*`(일부), `models/search_keyword.py`, `price_utils.py`, `export_manager.py`, `gui/link_utils.py`, `gui/main/threads.py`, `gui/main/window_mixins/monitoring.py`, `gui/pages/settings_page.py`, `gui/widgets/keyword/dialog.py`, `gui/single_instance.py`, `notifiers/*`, `updater/installer.py`·`manifest.py`·`service.py`·`smoke.py`.

**분석 도구:** CodeGraph MCP (`codegraph_explore`)로 엔트리포인트·핵심 모듈·caller/callee·공유 상태·데이터 변경 지점을 우선 조회했고, 반환된 verbatim 소스를 실제 파일과 교차 확인했습니다. CodeGraph에 없거나 잘린 부분(예: `notification_suppressed` 플래그 세팅 위치, `run_cycle` 후반부)은 `read_file`로 직접 읽어 보완했습니다.

**수행한 테스트**

- `python -m unittest discover -s tests -q` (network-free, `QT_QPA_PLATFORM=offscreen`): `Ran 261 tests` / `FAILED (errors=18, skipped=9)`. 18개 오류는 전부 `ModuleNotFoundError: No module named 'qframelesswindow'`로 시작하는 GUI import 체인 실패이며, 제품 결함이 아니라 **이 감사 환경의 의존성 누락**입니다 (아래 미확인 영역 참조). 실패 목록에는 `test_fluent_foundation`, `test_ui_ux_overhaul`, `test_facade_imports`, `test_keyword_validation`, `test_link_open_policy`, `test_package_split_refactor`의 GUI 연계 케이스가 포함됩니다.
- GUI를 import하지 않는 패턴 단위 실행은 통과를 확인했습니다. 예: `test_backup_manager.py` → `OK` (3 tests), `test_notification_*.py` → `OK` (13 tests).
- `pyright` (1.1.414, 전체): `0 errors, 0 warnings, 0 informations`를 관측했습니다.
- 격리 프로브(임시 디렉터리 DB, 저장소 미접촉): ① 미상 가격(`가격문의`)이 기존 가격·`price_numeric`을 유지함, ② 가격 서식만 다른 동일 제목이 `is_fuzzy_duplicate`를 통과함(False), ③ `SettingsManager.save()`가 디렉터리 소실 시 `False`를 반환함을 확인했습니다.

**미확인 영역 (사실로 단정하지 않음)**

- 실제 사이트 스크래핑 (`scripts/live_smoke.py`), 메신저 실발송, onefile 빌드·서명 업데이트 실교체는 실행하지 않았습니다. 스크래퍼 셀렉터·스텔스 영역은 저장소 규칙상 감사 대상에서 제외하고 파싱 정확도는 판단하지 않습니다.
- GUI 18개 오류 케이스(키워드 검증 UI, 링크 정책 UI, Fluent 셸 흐름)는 이 환경에서 실행하지 못했으므로 코드 정독 + 기존 테스트 본문으로만 판단하고, 해당 영역의 최종 평가는 `test_keyword_validation`, `test_link_open_policy` 실행 가능한 환경(.venv)으로 이관합니다.
- Playwright/Chromium를 띄우는 장시간·네트워크 경로는 실행하지 않았습니다. 폴백 라이프사이클·백오프는 기존 회귀 테스트 본문으로만 확인했습니다.

## 4. Findings

### [ISSUE-001] 설정 저장 실패를 무시하고 성공 토스트를 표시

- 위치: `gui/pages/settings_page.py:164-172` (`_on_save_clicked`), `gui/settings_panels/mixins/persistence.py:244` (`settings.save()` 반환 미확인) / 함수·클래스: `SettingsPage._on_save_clicked`, `SettingsManager.save` (`app_settings/manager.py:66-74`)
- 심각도 및 우선순위: **Medium · P1 (즉시 수정 그룹)**
- 신뢰도: **Confirmed**
- 문제 및 발생 조건: `SettingsManager.save()`는 `bool`을 반환하고(실패 시 `False` + 로그), 프로브에서 디렉터리 소실 시 `False` 반환을 확인했습니다. 그러나 두 저장 경로는 반환값을 검사하지 않고 무조건 성공 InfoBar("저장 완료")를 띄운 뒤 `_apply_settings_after_save()`(테마 적용·모니터링 재시작)까지 진행합니다. 디스크 가득 참·권한 거부·경로 소실 같은 쓰기 실패 순간에 발생합니다.
- 실제 영향: 토큰·웹훅·키워드 수정이 **저장된 것처럼 보이지만 유실**됩니다. 사용자는 성공 메시지를 믿고 앱을 닫을 수 있어, 다음 실행에서 이전 설정으로 동작합니다 (DB 손상은 없음).
- 코드·테스트 근거: `self.settings.save()` 호출 뒤 검사 없음 (`settings_page.py:166`, `persistence.py:244`); `save()` 자체는 `try/except → return False` (`manager.py:66-74`); 격리 프로브 `save-to-missing-dir: False` 관측. 기존 `tests/test_settings_secrets.py:114`는 `save()`가 `False`를 반환하는 케이스를 테스트하지만, GUI가 그 값을 무시하는지는 커버하지 않습니다.
- 반증 검토 및 보호 장치: 저장이 실패해도 메모리의 `settings` 객체는 바뀌어 있어 당장은 동작이 유지되므로, 재시작 전까지는 장애가 드러나지 않습니다. 이는 보호 장치가 아니라 오히려 발견을 늦추는 방향입니다. 원자 저장(`write_json_atomic`) 자체는 부분 쓰기를 막아 주므로 손상된 절반 파일이 남지는 않습니다.
- 호출 관계 및 영향 범위: `SettingsPage`(Fluent Pivot 설정 화면) → `SettingsManager.save` → `settings.json`. 알림 채널 비밀값·키워드·스케줄 전부 같은 경로를 공유합니다.
- 권장 수정 방향: 두 저장 경로에서 `save()` 반환값을 검사하고, `False`이면 실패 InfoBar + 재시도 유지를 표시하고 `_apply_settings_after_save()`를 호출하지 않습니다. `persist_settings_form` 내부 저장과 외부 `save()` 호출이 중복된 경우 하나로 합칩니다.
- 회귀 테스트: 격리 임시 경로(쓰기 불가 디렉터리 또는 삭제된 부모)에 `SettingsManager`를 두고 `save()` → `False`를 주입한 뒤, `_on_save_clicked`相当 로직이 실패 토스트를 띄우고 후속 적용을 건너뜀을 단언합니다.

### [ISSUE-002] 실패한 키워드 검색도 `custom_interval` 시계를 소모

- 위치: `engine/search_flow.py:554-570` / 함수: `MonitorEngine.run_cycle` (호출: `engine/runtime.py:99`)
- 심각도 및 우선순위: **Medium · P1**
- 신뢰도: **Confirmed** (구체적 실행 경로; 라이브 장애 재현은 네트워크 경로라 생략)
- 문제 및 발생 조건: `run_cycle`은 `search_keyword()` 호출을 `try/except`로 감싸 로그만 남기고, 성공·실패와 무관하게 `self._keyword_last_run[interval_key] = time.monotonic()`을 기록합니다. `custom_interval`이 설정된 키워드에서 한 사이클이 예외(일시 차단·타임아웃·파서 예외)로 끝나면, 다음 사이클에서 `elapsed < custom_interval`로 건너뜁니다.
- 실제 영향: 일시적 실패의 복구가 `custom_interval`만큼 늦어집니다. 기본 키워드(간격 미설정)는 매 사이클 재시도되므로 영향이 없고, 개별 주기를 건 사용자에게만 해당됩니다.
- 코드·테스트 근거: 570행이 `except` 블록 밖에 있음. 기존 `tests/test_keyword_interval.py`는 성공 경로의 경과 계산만 커버하고, 예외 후 시계 갱신 여부는 커버하지 않습니다.
- 반증 검토 및 보호 장치: 플랫폼 backoff·폴백 예산·사이클 단위 재시도는 살아 있어, 영구 차단은 아닙니다. 다만 이 보호 장치들은 `custom_interval` 스킵 앞단에서 무력화됩니다 (스킵되면 스크랩 자체를 시도하지 않음).
- 호출 관계 및 영향 범위: `run_cycle` → `search_keyword` → `_minutes_since_keyword_run` → `search_stats.checked_at`(DB 폴백). 엔진 1개당 메모리 시계와 DB 기록이 함께 영향받습니다.
- 권장 수정 방향: `search_keyword`가 플랫폼 중 하나라도 `search_ok`였을 때만 `_keyword_last_run`을 갱신하거나, 실패 시 갱신을 건너뜁니다. 부분 성공(일부 플랫폼만 성공)은 성공으로 취급하는 것이 기존 기준선 정책(`search_ok` 단위 수립)과 일관됩니다.
- 회귀 테스트: 스크래퍼를 항상 예외를 던지는 스텁으로 교체한 엔진에서 `run_cycle` 1회 → `_keyword_last_run` 미갱신(또는 다음 사이클에 재시도됨)을 단언합니다.

### [ISSUE-003] 단일 인스턴스 가드(`QLockFile`)가 잠금 오류 시 fail-open

- 위치: `gui/single_instance.py:23-41` / 클래스: `SingleInstanceGuard.acquire` (호출: `gui/app.py`)
- 심각도 및 우선순위: **Medium · P1**
- 신뢰도: **Confirmed** (코드 경로; 읽기 전용 폴더 재현은 이 감사에서 실행하지 않음)
- 문제 및 발생 조건: `tryLock` 실패 원인이 `LockFailedError`(다른 살아있는 인스턴스)가 아니면 경고를 남기고 `True`를 반환해 그대로 실행합니다. 잠금 파일을 쓸 수 없는 상태(읽기 전용 폴더·권한 문제·잠금 파일 손상 시의 기타 에러)에서 발생합니다. 의도된 우회(`USED_NOTIFIER_ALLOW_MULTI=1`)와는 별개 경로입니다.
- 실제 영향: 가드가 존재하는 이유인 **중복 실행 → 알림 중복·DB 동시 쓰기**가 바로 그 상황에서 허용됩니다. 발생 조건이 좁아 우선순위는 P1 중 가장 낮습니다.
- 코드·테스트 근거: 30-41행의 분기. 기존 `tests/test_single_instance.py`는 정상 잠금·stale 처리 위주이며, 기타 에러 시 fail-open 정책 자체는 의도된 동작으로 기록되어 있습니다. 본 감사는 그 의도를 뒤집지 않고, 위험 조건에서 사용자에게 알리지 않는 점을 지적합니다.
- 반증 검토 및 보호 장치: DB가 WAL+락으로 열려 있어 쓰기 자체가 깨지지는 않으며, 백업 복원 경로는 모니터링 중지를 요구합니다. 그러나 알림 중복 방지는 가드에만 의존하므로 완화되지 않습니다.
- 호출 관계 및 영향 범위: `gui/app.py` 시작 경로 → `SingleInstanceGuard` → 앱 전체 (모니터링·DB·알림).
- 권장 수정 방향: fail-open을 유지하더라도 시작 시 경고 InfoBar + 로그를 남기고, 모니터링 자동 시작(`auto_check_update`/자동 모니터링)이 켜진 경우 자동 시작을 보류합니다. 또는 읽기 전용 폴더 감지 시 데이터 폴더 변경 안내로 연결합니다.
- 회귀 테스트: 잠금 경로를 쓰기 불가 임시 디렉터리로 지정한 가드에서 `acquire()` 결과와 경고 로그 발생을 단언합니다 (실제 중복 프로세스는 띄우지 않음).

### [ISSUE-004] 판매완료 매물의 가격 변동 알림은 억제되지 않음

- 위치: `engine/search_flow.py:401-471` / 함수: `search_keyword` (가격 변동 분기 432-471행, 신규 분기 406-430행과 비교)
- 심각도 및 우선순위: **Low · P2 (안정성 개선 그룹)**
- 신뢰도: **Likely** (코드 근거가 강함; 목록 API가 상태를 늦게 반영하는 실제 타이밍 재현은 제약)
- 문제 및 발생 조건: 신규 매물 분기는 `item.sale_status != "sold"`일 때만 알림을 보냅니다(410행). 그러나 가격 변동 분기는 상태 검사가 없고 `is_first_run`·`notify_enabled`·버스트 상한만 봅니다. 기존 매물이 `sold`로 바뀌는 사이클에 가격 문자열까지 함께 바뀌면(상태·가격 동시 갱신, 보강 패스의 가격 텍스트 변경) 가격 변동 알림이 발송됩니다.
- 실제 영향: 이미 거래가 끝난 매물에 대한 불필요한 가격 알림 1건. 데이터 오염은 없습니다 (`price_history` 기록 자체는 정당).
- 코드·테스트 근거: 두 분기의 조건 비대칭. 기존 `tests/test_listing_price_status_rules.py`는 저장 규칙(미상 가격·상태 유지)을 커버하지만, sold + 가격 동시 변경 시 알림 억제는 커버하지 않습니다.
- 반증 검토 및 보호 장치: 상태 전이는 `sale_status_history`에 정상 기록되고, GUI 가격 변동 슬롯이 첫 사이클을 제외하므로 첫 사이클 폭주는 아닙니다.
- 호출 관계 및 영향 범위: `search_keyword` → `send_notifications(is_price_change=True)` → 알림 큐·워커 → 채널 전송 + `notification_delivery_log`.
- 권장 수정 방향: 가격 변동 분기의 알림 조건에 `new_status != "sold"`(또는 `item.sale_status != "sold"`)를 추가합니다. 상태 전이 알림(즐겨찾기 대상)은 별도 경로이므로 유지됩니다.
- 회귀 테스트: `sold` 상태의 기존 매물에 가격을 바꿔 `search_keyword`相当 경로를 실행 → `add_listing`은 `price_change`를 반환하지만 알림 큐에 들어가지 않음을 단언합니다.

### [ISSUE-005] 퍼지 중복 검사가 가격 문자열 완전일치에 의존

- 위치: `storage/listings.py:335-364` / 함수: `is_fuzzy_duplicate` (호출: `engine/search_flow.py:392`)
- 심각도 및 우선순위: **Low · P2**
- 신뢰도: **Confirmed** (격리 DB 프로브)
- 문제 및 발생 조건: 후보 조회가 `WHERE platform = ? AND price = ?`로 **표시 문자열**을 직접 비교합니다. `500,000원`과 `500000원`(수치 동일)처럼 서식만 다른 경우 후보 자체가 조회되지 않아 제목 유사도 비교까지 도달하지 않습니다. 프로브에서 동일 제목·동일 수치·다른 서식은 `False`, 동일 서식의 유사 제목도 임계값(0.9) 미만이면 `False`임을 관측했습니다.
- 실제 영향: 동일 매물이 서식 차이로 중복 알림될 수 있습니다 (건당 1건 수준의 스팸). `(platform, article_id)` 1차 키와 URL 2차 키는 정상 동작하므로, 영향은 서로 다른 `article_id`로 수집된 동일 상품에만 한정됩니다.
- 코드·테스트 근거: 343-351행 쿼리 + 격리 프로브 (`fuzzy-diff-format: False`, `kept` 행의 `price_numeric=500000` 유지 확인). 기존 테스트는 퍼지 임계값 경로를 커버하지만 서식 차이 케이스는 없습니다.
- 반증 검토 및 보호 장치: 가격 서식이 플랫폼별로 대체로 일정하고, 1차 키가 대부분의 중복을 막아 주므로 실제 발생 빈도는 낮습니다. `price_numeric` 컬럼이 이미 있어 비교 수단도 준비되어 있습니다.
- 호출 관계 및 영향 범위: `search_keyword` → `get_existing_article_ids`(1차) → `is_fuzzy_duplicate`(2차) → 알림 여부.
- 권장 수정 방향: 후보 조회를 `price_numeric = ?` 기준으로 바꾸거나(표시 문자열과 무관), 문자열 비교를 유지하더라도 수치 동등 후보를 합집합으로 조회합니다. 성능은 현재 `LIMIT 20` 구조를 유지합니다.
- 회귀 테스트: 동일 수치·다른 서식(`500,000원`/`500000원`/`35만원` 상당 케이스)의 유사 제목 쌍에 대해 `is_fuzzy_duplicate`가 `True`임을 단언합니다.

### [ISSUE-006] 버스트 상한으로 억제된 알림이 전송 텔레메트리에 기록되지 않음

- 위치: `engine/search_flow.py:412-430`(신규), `457-471`(가격 변동) / 관련: `engine/notification_sections/policy.py:21-37` (`_log_notification_skip`)
- 심각도 및 우선순위: **Low · P2**
- 신뢰도: **Confirmed** (코드 경로)
- 문제 및 발생 조건: 사이클당 키워드·플랫폼당 15건을 넘는 신규/가격 변동은 `notification_suppressed=True`로 표시되고 `send_notifications`를 호출하지 않습니다. `send_notifications`(큐 경로)는 정책 거부 시 `_log_notification_skip`으로 `notification_delivery_log`에 `skipped_*`를 남기지만, 버스트 억제 경로는 그 호출을 거치지 않습니다. 요약 시스템 메시지는 발송됩니다.
- 실제 영향: 7일 채널 헬스·알림 내역에서 억제분이 보이지 않아, 대시보드가 실제보다 건강해 보입니다. 알림 자체의 누락은 아닙니다 (요약 메시지로 안내됨).
- 코드·테스트 근거: 412-415행·428-430행에 skip 로깅 없음. 기존 `tests/test_notification_baseline.py`·`test_notification_queue_flow.py`는 큐 경로의 skip 기록을 커버하지만 버스트 경로의 기록 부재는 커버하지 않습니다.
- 반증 검토 및 보호 장치: 트레이 알림도 `notification_suppressed`를 존중해 일관되게 억제되므로 사용자 경험은 일관됩니다.
- 호출 관계 및 영향 범위: `search_keyword` → (억제 시 DB 기록 없음) → `notification_delivery_log`·`notification_log` 집계 → 통계·헬스 화면.
- 권장 수정 방향: 버스트 억제 시 `_log_notification_skip(job相当, "skipped_burst_limit", ...)`을 호출하거나, 요약 메시지에 억제 건수를 포함하는 집계 행을 남깁니다.
- 회귀 테스트: 16건 이상의 신규 매물을 한 사이클에 처리 → 15건 큐 + 1건 이상 억제 + 억제 건에 대한 `skipped_burst_limit` 기록 존재를 단언합니다.

### [ISSUE-007] CLI 종료 경로가 `asyncio.run()`을 두 번 호출

- 위치: `main.py:78-86` (`run_cli`) / 관련: `engine/runtime.py:281-295` (`close`), `engine/runtime.py:172-196` (`_drain_notification_queue`)
- 심각도 및 우선순위: **Low · P3 (구조 개선 그룹)**
- 신뢰도: **Likely** (코드 근거; Chromium 기동 부작용 때문에 라이브 재현은 생략)
- 문제 및 발생 조건: `run_cli`는 `asyncio.run(engine.start())`가 반환·예외된 뒤 `finally`에서 무조건 `asyncio.run(engine.close())`를 호출합니다. `engine.start()`가 알림 워커·큐를 만든 뒤 끝난 경우, 닫힌 루프에 묶인 큐를 새 루프에서 `queue.join()`으로 비우려 시도합니다. Python 3.10+의 `asyncio.Queue`는 생성 시점이 아니라 첫 사용 시 루프에 바인딩되므로 항상 실패하지는 않지만, `CancelledError`·종료 타이밍과 결합하면 `got Future attached to a different loop` 계열 오류가 날 수 있습니다.
- 실제 영향: CLI 종료 시 경고 로그 또는 비정상 종료 코드. GUI 경로는 `MonitorThread`가 같은 루프에서 `close()`를 실행하므로 해당하지 않습니다.
- 코드·테스트 근거: `run_cli`의 무조건 `finally` + `close()`의 멱등 처리. 기존 테스트에 CLI 종료 경로 커버가 없습니다 (`tests/test_updater_cli.py`는 업데이터 CLI만 커버).
- 반증 검토 및 보호 장치: `close()`는 `_close_called` 가드로 중복 호출에 안전하고, `_drain_notification_queue`는 타임아웃 후 워커를 취소하므로 무한 대기는 아닙니다.
- 호출 관계 및 영향 범위: `main.py --cli` → `MonitorEngine.start/close` → 알림 큐·스크래퍼·executor 정리.
- 권장 수정 방향: 같은 루프 안에서 정리하도록 `async def _run_cli_async()`로 start/close를 감싸 `asyncio.run()`을 1회만 호출하거나, 종료 전용 경량 정리(워커 취소 우선)를 분리합니다.
- 회귀 테스트: 스크래퍼를 스텁으로 교체한 엔진으로 `run_cli`相当 흐름(시작→즉시 종료)을 실행 → 예외 없이 종료 코드 0임을 단언합니다.

---

## 5. Potential Functional Gaps

**확인된 공백 (동작 확인 또는 코드로 확정)**

- **GAP-1 — 설정 저장 실패 피드백 부재.** ISSUE-001과 동일 원인으로, 실패를 사용자가 알 수 있는 수단이 없습니다 (성공 토스트 + 로그만). 설정이 곧 제품의 입력 전부(키워드·가격·토큰·스케줄)이므로 입력 신뢰성 공백으로 분류합니다.
- **GAP-2 — 구(區) 단위 키워드 지역 필터의 조용한 전멸.** 당근 매물에는 동 이름만 있어 `강남구` 같은 구 단위 필터는 아무것도 통과시키지 못합니다 (`models/search_keyword.py:58-62`, 의도된 strict 동작). 문서는 키워드에 동을 쓰라고 안내하지만, 키워드 입력 UI(`gui/widgets/keyword/dialog.py`)는 구 단위 입력에 경고를 주지 않습니다. 결과는 "검색 결과 0건"으로만 보입니다.

**가능성 높은 공백 (코드 근거 강함, 실행 미확인)**

- **GAP-3 — 실패 사이클의 interval 소모.** ISSUE-002와 동일. `custom_interval` 사용자에게만 해당되지만, 설정 UI가 권장하는 기능이므로 공백으로 병기합니다.
- **GAP-4 — 판매완료 가격 알림 억제 비대칭.** ISSUE-004와 동일. "팔린 물건은 알리지 않는다"는 제품 약속이 신규 등록에는 지켜지고 가격 변동에는 지켜지지 않습니다.

**검증 필요 가설 (추가 확인 후 판단, 결함으로 단정하지 않음)**

- **HYP-1 — 사이클 단위 트랜잭션 부재.** `add_listing`은 매물당 커밋이고 사이클·플랫폼 단위 트랜잭션이 없습니다. 중간 충돌·강제 종료 시 일부 플랫폼만 저장되고 기준선·통계가 어긋날 수 있다는 가설입니다. SQLite 문장 단위 원자성과 WAL 덕분에 손상은 아니며, 다음 사이클에 자기 치유되는지는 미확인입니다. 프로브나 고장 주입 없이 단정하지 않습니다.
- **HYP-2 — `is_fuzzy_duplicate`의 3일·20건 윈도우 밖 중복.** 3일보다 오래된 동일 상품 재등록, 동일 가격대 20건 초과 시의 검출漏れ 가설입니다. 1차 키가 있으면 해당 없고, 1차 키가 바뀌는 경우(재등록·URL 변경)에만 해당합니다. 빈도·실효성은 미측정입니다.
- **HYP-3 — 장시간 실행 시 enrichment TTL 캐시·백오프의 메모리 상한.** `search_flow`의 사이클 캐시·백오프 상태가 사이클 경계에서 초기화되는지, 장기 실행에서 무한 증가하는 구조가 있는지는 이번 감사에서 전수 추적하지 않았습니다.

---

## 6. Documentation Mismatches

| # | 문서 | 내용 | 실제 | 심각도 |
|---|------|------|------|--------|
| DOC-1 | `README.md` 뱃지·테스트 섹션 | "218 Passed", "218개 테스트 케이스" | 현재 스위트는 **261 tests** (본 감사 실행). 같은 파일의 지원 현황 섹션은 "261개"로 정확 | Low (문서) |
| DOC-2 | `GEMINI.md` 341-361행 | QThread 패턴 예제가 `asyncio.set_event_loop_policy(WindowsSelector/Proactor...)` 사용을 안내 | `AGENTS.md`·`CLAUDE.md` 2026-09 섹션에서 **사용 금지**로 명시하고 `tests/test_event_loop_policy.py`로 강제. 실제 코드(`gui/main/threads.py`)도 정책을 쓰지 않고 Proactor 루프를 직접 생성 | Low (회귀 유도 위험). 코드가 올바르고 문서 예제가 오래됨 |
| DOC-3 | `CLAUDE.md` 2026-09 섹션 검증 기록 | "`Ran 218 tests` / `OK`"를 최신처럼 인용 | 이후 2026-12 섹션에서 244→261로 갱신됨. 2026-09 섹션 자체는 역사 기록이므로 수정 불필요하나, "최신 기준"으로 오독 가능 | Low (오독 주의) |
| DOC-4 | `README.md` 빠른 시작 2단계 | `pip install -r requirements.txt`만 안내 | `requirements.txt`는 GUI 의존성을 포함하지만, 본 감사 환경에서는 `qframelesswindow` 부재로 GUI 테스트 18건이 import 실패. 프로젝트 표준 환경(.venv + 고정 핀)에서는 통과한다는 전제가 문서에 없음 | Low (환경 전제 명시 필요) |
| DOC-5 | `README.md` vs `CLAUDE.md` 설정 경로 설명 | README "설정·DB·로그·백업은 항상 프로그램 폴더" | 코드(`app_paths`)·CLAUDE 2026-09와 일치. 불일치 없음으로 확인 (이전 감사의 CWD 이슈는 해소됨) | — (정상, 기록용) |

---

## 7. Recommended Fix Plan

**즉시 수정 (P1, 예상 난이도: 각 0.5~1일)**

1. ISSUE-001 — 두 저장 경로에 `save()` 반환 검사 + 실패 피드백. 의존성 없음. 먼저 수정 (다른 설정 관련 검증의 전제).
2. ISSUE-002 — 실패 시 `_keyword_last_run` 미갱신. 의존성 없음. ISSUE-001과 독립적으로 병렬 가능.
3. ISSUE-003 — fail-open 시 경고 + 자동 시작 보류. 의존성 없음. GUI 문자열 추가가 필요해 i18n 없이 한국어 기존 패턴을 따름.

**안정성 개선 (P2, 예상 난이도: 각 0.5~2일)**

4. ISSUE-004 — 가격 변동 분기에 sold 억제 추가 (ISSUE-002 수정과 같은 파일이므로 순서상 그 다음).
5. ISSUE-005 — 퍼지 후보를 `price_numeric` 기준으로 변경 (DB 인덱스 추가 검토, `storage/schema.py`는 기존 테이블 변경 없이 인덱스만 추가).
6. ISSUE-006 — 버스트 억제 skip 텔레메트리 기록 (ISSUE-004와 같은 알림 정책 영역이므로 함께 수정).
7. GAP-2 — 키워드 다이얼로그에 구 단위 지역 입력 경고 추가 (ISSUE-001의 저장 피드백과 함께 UX로 묶음).

**구조 개선 (P3, 예상 난이도: 2~5일)**

8. ISSUE-007 — CLI start/close 단일 루프화 (CLI 사용자 적고 영향 낮음).
9. DOC-2 — `GEMINI.md`의 금지 패턴 예제를 현행 코드(`new_engine_event_loop`) 기준으로 교체.
10. DOC-1·DOC-4 — 테스트 수 표기 단일화(261) + 표준 환경(.venv) 전제 명시.
11. HYP-1 — 사이클 단위 원자성이 필요하다는 결론이 나오면, 플랫폼 단위 커밋 배치 + 기준선 수립 순서 재설계 (먼저 고장 주입으로 가설 검증).

의존 순서: P1 세 건은 서로 독립적이라 병렬 가능합니다. P2는 `search_flow.py`를 건드리는 ISSUE-002가 먼저 들어가야 충돌이 없습니다.

---

## 8. Test Recommendations

**단위 (추가 필요)**

- 설정 저장 실패 UI 분기: 저장 `False` 주입 시 실패 InfoBar + 후속 적용 미호출 (ISSUE-001).
- 실패 사이클의 interval 미소모: 예외 스텁 스크래퍼로 `run_cycle` 후 재시도 가능 (ISSUE-002).
- sold + 가격 동시 변경 시 알림 미발송, 상태 전이는 기록됨 (ISSUE-004).
- 서식 다른 동일 수치 가격의 퍼지 중복 검출 (ISSUE-005).
- 버스트 억제분의 `skipped_burst_limit` 기록 (ISSUE-006).
- CLI start/close 단일 실행 무예외 종료, 스크래퍼 스텁 사용 (ISSUE-007).

**통합**

- 키워드 추가 mid-session 시 기존 매물 무알림 + 신규 매물 정상 알림 (기준선 회귀, `search_baselines`).
- 복원 전체 경로: 모니터링 중 복원 요청 → 대기형 중지 → backup API 복원 → 종료 (GUI 없이 서비스 레벨에서).
- 스케줄·비활성 채널에서의 skip 텔레메트리 + 버스트 억제 기록의 합산 일관성.

**E2E·수동 (네트워크·실기기 필요, 이번 감사 미수행)**

- `scripts/live_smoke.py --keyword 아이폰 --platform all` + `--summary-file`로 3사 필드 카운트 확인.
- Telegram/Discord/Slack 실발송 + 429·5xx 주입 시 채널별 재시도·격리 확인.
- 서명 업데이트의 스테이징→교체→`--smoke` 실패 롤백 (스테이징 경로에서).

**동시성**

- 두 스레드에서 같은 매물 `add_listing` 동시 호출 시 1행 유지 (UNIQUE + 락 회귀).
- 모니터링 실행 중 복원·정리·업데이트 요청 시 `stop_monitoring(wait=True)` 거부 경로 (이미 `test_settings_host`·`test_monitor_stop`에 일부 존재, CLI 경로 추가).
- 알림 워커 종료 중 재시도 재큐 금지 회귀 (`test_notification_queue_flow` 존재, 버스트 케이스 추가).

**플랫폼별**

- Windows exe 동등성: `--smoke` + `--cli` 단기 실행 + 창 열기 (CLAUDE 2026-12 지침). 본 감사는 소스 실행만 확인.
- 한글·이모지 경로: 백업 ZIP 한글 파일명, CSV(UTF-8 BOM)·Excel 한글 제목 라운드트립 (수식 인젝션 케이스 포함, `test_export_sanitize` 확장).
- 읽기 전용 데이터 폴더에서의 시작 동작 (ISSUE-003의 경고 경로).

---

## 9. Final Assessment

| 차원 | 평가 | 근거 |
|------|------|------|
| 기능 정확성 | **양호** | 수집→필터→저장→알림 파이프라인이 기준선·상태 유지·미상 가격 처리까지 일관됨. 격리 프로브 3건(미상 가격 유지·서식 차이·저장 반환값)이 코드 주장과 일치. 잔여 이슈는 좁은 조건의 과다·누락 알림 수준 |
| 런타임 안정성 | **양호 (조건부)** | 중지·재시작 직렬화, 채널별 재시도, 백오프·폴백 예산, 워커 drain이 갖춰짐. 단 CLI 종료 이중 루프(ISSUE-007)와 실패 사이클 interval 소모(ISSUE-002)는 수정 권장 |
| 데이터 무결성 | **견고** | 복원 backup API + 무결성 검사 + pre_restore 스냅샷, 원자 설정 저장, 마이그레이션 배치 커서 분리, per-item 커밋. 재현되는 손상 경로 없음 |
| 오류 복구 | **양호** | 설정 손상 시 격리+백업 복구, 스케줄·채널 정책의 skip 텔레메트리, 업데이트 스모크 실패 롤백. 설정 저장 실패 피드백(ISSUE-001)만 구멍 |
| 호환성 | **양호 (환경 전제 필요)** | Windows Proactor 직접 생성, CWD 고정, DPAPI, QLockFile이 코드상 올바름. 다만 본 감사 시스템 인터프리터에서는 `qframelesswindow` 부재로 GUI 테스트 18건 실행 불가 — 표준 .venv 전제를 문서화해야 함 |
| 테스트 신뢰도 | **조건부 신뢰** | 비-GUI 240여 건 + `pyright` 0 errors는 신뢰. GUI 18건은 미실행이므로 키워드 검증 UI·링크 정책 UI·Fluent 셸 흐름의 회귀 여부는 본 감사에서 보증하지 않음 |

**가장 먼저 수정할 문제 3개 (우선순위 순)**

1. **ISSUE-001 설정 저장 실패 무시 (Medium·P1)** — 사용자가 실패를 알 수 없는 유일한 경로이고, 수정이 국소적이며 다른 설정 검사의 전제가 되기 때문입니다.
2. **ISSUE-002 실패 사이클의 interval 소모 (Medium·P1)** — 일시 장애의 복구를 늦추는 실제 동작이며, 기존 테스트가 성공 경로만 커버해 회귀 방지가 없기 때문입니다.
3. **ISSUE-003 단일 인스턴스 가드 fail-open (Medium·P1)** — 발생 조건은 좁지만, 뚫릴 경우 가드가 막으려던 중복 알림·동시 쓰기가 그대로 발생하기 때문입니다.
