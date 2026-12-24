# Tasks: 중고거래 사이트 현황 반영

- [x] T001 세 사이트의 페이지, 응답 데이터, robots.txt, 정책 보도 조사 in research.md
- [x] T002 당근 포함 데이터 파서와 매물 생성 (R03) in scrapers/parsers/danggeun_search.py
- [x] T003 당근 지역 주소 적용과 폴백 (R07) in scrapers/playwright_danggeun.py, scrapers/danggeun.py
- [x] T004 당근 지역 필터의 동 이름 비교 (R02) in models/search_keyword.py
- [x] T005 중고나라 최신순 주소 (R01) in scrapers/parsers/urls.py
- [x] T006 중고나라 요약문, 배지, 사진, 제목 검사, 판매자 정리 (R04, R05, R06) in scrapers/parsers/joonggonara.py
- [x] T007 번개장터 광고 링크 판별과 상품 주소 정리 (R08) in scrapers/parsers/bunjang.py
- [x] T008 추적 파라미터 제외 (R08) in storage/listings.py
- [x] T009 거래 완료 글 알림 제외 (R09) in engine/search_flow.py
- [x] T010 스모크 항목별 건수 (R10) in scripts/live_smoke.py
- [x] T011 회귀 테스트 in tests/test_marketplace_refresh_2026_12.py, tests/test_notification_baseline.py
- [x] T012 README.md, CLAUDE.md, 키워드 지역 도움말 갱신
- [x] T013 기존 중고나라 판매자 차단 유지 (R05) in engine/metadata.py
- [x] T014 Python 3.15에서 모니터링 시작이 실패할 수 있던 문제 해소 in engine/, tests/ (`concurrent.futures` 속성 대신 `ThreadPoolExecutor`를 직접 import)
- [x] T015 버전 1.4.0 in version.py

## 검증 결과 (2026-12-24)

- 테스트 261개 통과(Python 3.15.3), `ruff check .` 통과, `pyright .` 오류 0.
- 실제 사이트: `live_smoke.py --keyword "아이폰 15"`가 세 사이트 모두 `ok`. Selenium 스크래퍼도 세 사이트에서 수집을 확인했다(당근 273, 번개장터 41, 중고나라 28건).
- 확인하지 않은 것: 지역 선택 창 폴백의 실제 동작, 실제 알림 발송.
