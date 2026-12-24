# Tasks: UI/UX 전면 개선

## Phase 1: 기반 (US1)
- [x] T001 `get_favorites()`에 `listing_id` 추가 (U01) in storage/favorites.py
- [x] T002 [P] 표기 모듈: 현지 시각, 상대 시간, 플랫폼·상태 이름, 시세 문구 (U08, U15) in gui/market_format.py
- [x] T003 탐색 조회: 단어별 검색, 필터, 정렬, 가격 하락, 시세 요약, 가격 이력 (U06) in storage/stats_sections/market.py
- [x] T004 테마: 모드 유지, 팔레트 동기화, 한글 글꼴 (U03, U04, U19) in gui/fluent_theme.py
- [x] T005 공용 표 생성 함수와 숫자 정렬 셀 (U04, U12) in gui/components/tables.py
- [x] T006 매물·통계 초기 로딩 (U02) in gui/widgets/listings/mixins/core.py, gui/widgets/stats/mixins/core.py

## Phase 2: 매물 탐색 (US2, US3)
- [x] T007 필터·정렬·반응형 배치·빈 상태 (U06, U09, U17) in gui/widgets/listings/mixins/{ui,filters,table}.py
- [x] T008 상세 패널 (U05) in gui/widgets/listings/detail.py
- [x] T009 단축키 중복 제거, 짧은 알림 (U10, U14) in gui/widgets/listings/mixins/{shortcuts,actions}.py
- [x] T010 내보내기를 화면 필터와 일치 in storage/maintenance.py, gui/export/

## Phase 3: 홈과 이동 (US4)
- [x] T011 홈 재구성 (U07) in gui/pages/monitor_page.py
- [x] T012 내비게이션 순서, 페이지 간 이동, 갱신 대상 확대 (U11) in gui/main/window_mixins/

## Phase 4: 관리 화면 (US5)
- [x] T013 즐겨찾기 정렬·목표가 표시 (U12) in gui/widgets/favorites/mixins/
- [x] T014 키워드 카드별 동작 (U13) in gui/widgets/keyword/
- [x] T015 통계 용어·시세 탭·자체 차트 (U15, U16) in gui/widgets/stats/, gui/charts.py
- [x] T016 알림 내역 용어·빈 상태, 설정 용어·저장 위치 (U15, U17, U18)

## Phase 5: 검증
- [x] T017 회귀 테스트 in tests/test_ui_ux_overhaul.py
- [x] T018 다크·라이트·좁은 창·빈 상태 렌더링 확인
- [x] T019 전체 테스트, ruff, pyright
- [x] T020 CLAUDE.md, README.md, F1 도움말 갱신

## Phase 6: 후속 개선
- [x] T021 제목에서 모델·용량을 읽어 같은 모델끼리 시세 비교 in storage/market_model.py, storage/stats_sections/market.py
- [x] T022 목록과 상세 패널에 매물 사진 표시 (기존 thumbnail 값 사용, 수집 코드와 DB 구조 변경 없음) in gui/thumbnails.py
- [x] T023 최소 창에서 필터를 한 줄로 줄여 목록 높이 확보 in gui/widgets/listings/mixins/ui.py

## 검증 결과 (2026-12-24)
- 단위 테스트 244개 통과 (신규 26개), `ruff check .` 통과, `pyright .` 오류 0.
- 렌더링은 offscreen Qt로 1100x800(다크, 라이트), 1400x900(매물), 640x560, 빈 상태를 확인했다. 실제 사이트에서 한 번 수집한 394건(아이폰 15, 맥북 에어)으로 사진과 모델별 시세를 확인했다. 실제 Windows 창에서는 확인하지 않았다.
- 매물 2만 건 임시 DB 조회 시간(5회 중앙값): 검색 0.6ms, 건수 2.7ms, 가격순 12.1ms, 가격 하락 7.8ms, 모델별 시세 요약(캐시 없음) 60.2ms.
