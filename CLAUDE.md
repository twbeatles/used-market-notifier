# 🤖 Claude AI 지침서 - 중고거래 알리미 (Used Market Notifier)

> **이 문서는 Claude AI가 프로젝트 코드베이스를 이해하고 효과적으로 협업하기 위한 포괄적인 가이드입니다.**

---

## 📋 프로젝트 요약

**중고거래 알리미**는 한국의 주요 중고거래 플랫폼(당근마켓, 번개장터, 중고나라)을 실시간으로 모니터링하여, 사용자가 등록한 키워드에 맞는 새 상품이 올라오면 알림을 보내는 PySide6 기반 데스크톱 애플리케이션입니다.

### 핵심 기능 요약
| 카테고리 | 기능 |
|----------|------|
| 🔍 **검색** | 다중 플랫폼 키워드 검색, 가격/지역/제외 키워드 필터, 당근 검색 지역 지정 |
| 📢 **알림** | Telegram, Discord, Slack 웹훅, 스케줄 설정 |
| 📊 **데이터** | 즐겨찾기, 가격 추적, 통계, CSV/Excel 내보내기 |
| 🏷️ **자동화** | 자동 태깅, 자동 백업, 데이터 정리 |
| 💬 **편의** | 메시지 템플릿, 매물 비교, 판매자 차단 |
| 🎨 **UI** | Catppuccin Mocha 테마, 글래스모피즘, 다크/라이트 모드 |

---

## 🏗️ 상세 아키텍처

### 모듈 의존 관계도

```mermaid
graph TD
    A[main.py] --> B[MainWindow]
    A --> C[MonitorEngine]
    B --> D[SettingsManager]
    B --> E[KeywordManagerWidget]
    B --> F[ListingsWidget]
    B --> G[FavoritesWidget]
    B --> H[StatsWidget]
    C --> D
    C --> I[DatabaseManager]
    C --> J[Scrapers]
    C --> K[Notifiers]
    J --> L[SeleniumScraper]
    J --> Q[PlaywrightScraper]
    J --> M[stealth.py]
    I --> N[AutoTagger]
    H --> O[ExportManager]
    B --> P[BackupManager]
```

### 핵심 클래스 상세

#### 1. MonitorEngine (`monitor_engine.py` facade, canonical: `engine/`)

```python
class MonitorEngine:
    """핵심 모니터링 엔진

    책임:
    - 키워드별 주기적 스크래핑
    - 중복 체크 및 새 매물 감지
    - 가격 변동 추적
    - 알림 발송 조율

    콜백 시그니처:
    - on_status_update: Callable[[str], None]
    - on_new_item: Callable[[Item], None]
    - on_price_change: Callable[[Item, str, str], None]
    - on_error: Callable[[str], None]
    """
```

**핵심 메서드:**
| 메서드 | 설명 |
|--------|------|
| `initialize_scrapers()` | 플랫폼별 primary/fallback 스크래퍼 초기화 (모드 기반) |
| `initialize_notifiers()` | 설정 기반 알림 채널 초기화 |
| `search_keyword(config)` | 단일 키워드 검색 실행 |
| `run_cycle()` | 전체 모니터링 사이클 실행 |
| `start()` / `stop()` | 비동기 모니터링 루프 제어 |
| `send_notifications(item)` | 모든 활성 채널로 알림 전송 |

#### 2. DatabaseManager (`db.py` facade, canonical: `storage/`)

```python
class DatabaseManager:
    """SQLite 데이터베이스 관리자 (Thread Safe)

    테이블 구조:
    - listings: 매물 정보 (platform, article_id, title, price, ...)
    - price_history: 가격 변동 이력
    - favorites: 즐겨찾기 (notes, target_price)
    - notification_logs: 알림 기록
    - seller_filters: 차단 판매자
    - tags: 자동 태깅 결과
    - search_stats: 검색 통계
    """
```

**주요 메서드:**
| 메서드 | 반환값 | 설명 |
|--------|--------|------|
| `add_listing(item)` | `(is_new, price_change, id)` | 매물 추가/업데이트 |
| `is_duplicate(platform, id)` | `bool` | 중복 체크 |
| `is_fuzzy_duplicate(item)` | `bool` | 제목 유사도 중복 체크 |
| `get_listings_paginated()` | `list[dict]` | 필터/페이지네이션 조회 |
| `add_favorite(id, notes, target)` | - | 즐겨찾기 추가 |
| `get_price_changes(days)` | `list` | 가격 변동 이력 |
| `get_daily_stats(days)` | `list` | 일별 통계 |

#### 3. AutoTagger (`auto_tagger.py`)

```python
class AutoTagger:
    """제목 분석 기반 자동 태깅 시스템

    기본 규칙:
    - A급: A급, 에이급, 상태좋음, 최상, S급
    - 풀박스: 풀박스, 미개봉, 새제품
    - 급처: 급처, 급매, 빨리, 오늘만
    - 네고가능: 네고가능, 네고, 협의가능
    - 택포: 택포, 택배포함, 무배
    - 직거래: 직거래, 직거래만
    - 정품: 정품, 구매영수증, 보증서
    """
```

**메서드:**
```python
analyze(title: str) -> List[str]           # 매칭 태그 이름 반환
analyze_detailed(title) -> List[TagResult] # 상세 태그 정보
format_tags_html(tags) -> str              # HTML 뱃지 렌더링
add_rule(name, keywords, color, icon)      # 규칙 추가
```

#### 4. MessageTemplateManager (`message_templates.py`)

```python
class MessageTemplateManager:
    """판매자 메시지 템플릿 시스템

    변수:
    - {title}: 상품 제목
    - {price}: 판매 가격
    - {seller}: 판매자 이름
    - {location}: 지역
    - {target_price}: 목표 가격
    - {platform}: 플랫폼 이름
    """
```

**기본 템플릿:**
| 이름 | 플랫폼 | 용도 |
|------|--------|------|
| 기본 문의 | 전체 | 판매 여부 확인 |
| 가격 문의 | 전체 | 네고 요청 |
| 직거래 문의 | 전체 | 직거래 가능 여부 |
| 상태 문의 | 전체 | 상세 상태 문의 |
| 당근 안부인사 | 당근마켓 | 이웃 친화적 문의 |
| 번개장터 빠른문의 | 번개장터 | 빠른 구매 의사 |

---

> 참고: 현재 앱은 `scraper_mode` 설정에 따라 Playwright/Selenium 이중 엔진을 사용합니다.
> 기본값은 `playwright_primary`이며, Playwright 런타임이 없으면 Selenium으로 자동 강등됩니다.
> 당근 검색 지역은 설정 또는 키워드에 적은 동네를 지역 API로 확인한 뒤 검색 주소(`in=동네-코드`)로 적용합니다. 같은 지명은 서울 동을 우선합니다. 키워드 지역은 매물 지역명 필터로도 쓰이며, 지역 확인에 실패하면 접속 지역으로 검색합니다.
> 가격문의, N/A 등 가격 미상 매물은 누락 방지를 위해 가격 필터를 통과합니다.

## 📁 디렉토리별 상세 역할

### 2026-06 패키지 분할 기준

기존 public import 경로는 호환 facade로 유지됩니다. 실제 구현을 찾을 때는 아래 canonical 패키지를 우선 확인하세요.

| 기존 경로 | 현재 canonical 구현 |
|----------|---------------------|
| `monitor_engine.py` | `engine/monitor.py`, `engine/search_flow.py`, `engine/runtime.py`, `engine/notification_runtime.py`, `engine/metadata.py`, `engine/scrapers.py` |
| `db.py` | `storage/database.py`, `storage/schema.py`, `storage/listings.py`, `storage/stats.py`, `storage/favorites.py`, `storage/notifications.py`, `storage/filters.py`, `storage/maintenance.py` |
| `settings_manager.py` | `app_settings/manager.py`, `app_settings/mixins/*` (serialization + deserialization split) |
| `scrapers/marketplace_parsers.py` | `scrapers/parsers/html_snapshot.py`, `normalization.py`, `metadata.py`, `quality.py`, `urls.py`, `bunjang.py`, `joonggonara.py` |
| `gui/settings_dialog.py` | `gui/settings_panels/dialog.py`, `workers.py`, `editors.py`, `mixins/*` |
| `gui/keyword_manager.py` | `gui/widgets/keyword/cards.py`, `dialog.py`, `widget.py` |
| `gui/listings_widget.py` | `gui/widgets/listings/browser.py`, `mixins/*` |
| `gui/stats_widget.py` | `gui/widgets/stats/dashboard.py`, `mixins/*` |
| `gui/favorites_widget.py` | `gui/widgets/favorites/widget.py`, `edit_dialog.py`, `mixins/*` |
| `gui/export_dialog.py` | `gui/export/dialog.py`, `mixins/*` |
| `gui/compare_dialog.py` | `gui/compare/dialog.py`, `mixins/*` |
| `gui/main_window.py` | `gui/main/window.py`, `threads.py` |
| `gui/styles.py` | `gui/theme/palette.py`, `dark.py`, `light.py` |
| `gui/components.py` | `gui/components/*` (`__init__.py` re-export) |
| `backup_manager.py` | `backup/manager.py` |
| `playwright_base.py` | `scrapers/playwright/base.py`, `mixins/*`, `retry.py` |

패키지 분할은 기능 변경이 아니라 책임 분리입니다. 기존 `from db import DatabaseManager`, `from monitor_engine import MonitorEngine`, `from settings_manager import SettingsManager`, `from scrapers.marketplace_parsers import ...` import는 계속 지원됩니다.

### `/scrapers` - 플랫폼 스크래퍼

| 파일 | 설명 | 주요 클래스/함수 |
|------|------|------------------|
| `base.py` | 추상 베이스 | `BaseScraper` |
| `playwright_base.py` | Playwright 베이스 | `PlaywrightScraper` |
| `playwright_danggeun.py` | 당근 Playwright 구현 | `PlaywrightDanggeunScraper` |
| `playwright_bunjang.py` | 번개장터 Playwright 구현 | `PlaywrightBunjangScraper` |
| `playwright_joonggonara.py` | 중고나라 Playwright 구현 | `PlaywrightJoonggonaraScraper` |
| `selenium_base.py` | Selenium 베이스 | `SeleniumBaseScraper` |
| `danggeun.py` | 당근마켓 | `DanggeunScraper` |
| `bunjang.py` | 번개장터 | `BunjangScraper` |
| `joonggonara.py` | 중고나라 | `JoonggonaraScraper` |
| `stealth.py` | 봇 탐지 우회 | `apply_full_stealth()` |
| `debug.py` | 스크래핑 디버거 | `ScraperDebugger` |

**스텔스 모듈 상세 (`stealth.py`):**
```python
# 15가지 봇 탐지 우회 기법
1. WebDriver 속성 제거
2. Chrome 객체 시뮬레이션
3. 플러그인 목록 위장
4. 언어 설정 (ko-KR, ko, en-US, en)
5. 플랫폼 위장 (Win32)
6. 하드웨어 동시성 (8 코어)
7. 디바이스 메모리 (8GB)
8. 터치 포인트 (0)
9. Permissions API 오버라이드
10. WebGL 벤더/렌더러 위장
11. Iframe contentWindow 보호
12. 콘솔 디버그 오버라이드
13. Alert/Confirm/Prompt 자동 처리
14. Canvas 핑거프린트 노이즈
15. AudioContext 핑거프린트 노이즈
```

### `/gui` - PySide6 UI 컴포넌트

| 파일 | 설명 | 주요 클래스 |
|------|------|-------------|
| `main_window.py` | 메인 윈도우 | `MainWindow`, `MonitorThread` |
| `styles.py` | 테마 스타일시트 | `DARK_STYLE`, `LIGHT_STYLE`, `CATPPUCCIN` |
| `keyword_manager.py` | 키워드 관리 | `KeywordCard`, `KeywordEditDialog`, `KeywordManagerWidget` |
| `settings_dialog.py` | 설정 다이얼로그 | `SettingsDialog`, `NotificationTestThread` |
| `listings_widget.py` | 매물 브라우저 | `ListingsWidget` |
| `favorites_widget.py` | 즐겨찾기 | `FavoritesWidget`, `FavoritesEditDialog` |
| `stats_widget.py` | 통계 대시보드 | `StatsWidget` |
| `components.py` | 재사용 컴포넌트 | `GlassCard`, `StatCard`, `PlatformBadge`, `SectionHeader`, `EmptyState`, `Toast`, `StatusBadge` |
| `charts.py` | 차트 위젯 | `PlatformChart`, `DailyChart` |
| `compare_dialog.py` | 매물 비교 | `CompareDialog` |
| `export_dialog.py` | 내보내기 | `ExportDialog` |
| `message_dialog.py` | 메시지 작성 | `MessageDialog` |
| `system_tray.py` | 시스템 트레이 | `SystemTrayIcon` |

**재사용 컴포넌트 상세:**
```python
# GlassCard - 글래스모피즘 카드
class GlassCard(QFrame):
    # hover 시 그림자 애니메이션
    # ObjectName: "glassCard"

# StatCard - 통계 카드
class StatCard(QFrame):
    # title, value, icon, color 지원
    # 그라디언트 배경

# PlatformBadge - 플랫폼 뱃지
class PlatformBadge(QLabel):
    # 플랫폼별 색상 + 이모지

# Toast - 토스트 알림
class Toast(QFrame):
    # show(message, duration) 메서드
    # 자동 페이드 아웃
```

### `/notifiers` - 알림 모듈

| 파일 | 채널 | 설정 |
|------|------|------|
| `base.py` | 추상 베이스 | - |
| `telegram_notifier.py` | Telegram | Bot Token + Chat ID |
| `discord_notifier.py` | Discord | Webhook URL |
| `slack_notifier.py` | Slack | Webhook URL |

---

## ⚠️ 수정 제약사항

### 🔴 절대 수정 금지

#### 1. 스크래퍼 파싱 로직
```python
# ❌ 절대 수정 금지
items = page.locator(".product-card")
title = item.locator(".title").text_content()
price = item.locator(".price").text_content()
```
- 플랫폼 HTML 구조에 민감하게 의존
- 잘못된 수정 시 크롤링 전체 실패

#### 2. 스텔스 기법 (`stealth.py`)
```python
# ❌ 절대 수정 금지
STEALTH_SCRIPTS = """
Object.defineProperty(navigator, 'webdriver', {
    get: () => undefined,
    ...
"""
await apply_full_stealth(context)
```
- 봇 탐지 우회를 위한 정교한 기법
- 수정 시 플랫폼 차단 위험

#### 3. DB 스키마
```sql
-- ❌ 기존 테이블 구조 변경 금지
CREATE TABLE listings (...)
CREATE TABLE price_history (...)
```
- 기존 사용자 데이터 호환성

### 🟡 주의하여 수정

| 영역 | 주의사항 |
|------|----------|
| `MonitorEngine` 비동기 흐름 | 스레드 안전성, 루프 관리 |
| PyQt 시그널 | 메인 스레드에서만 UI 업데이트 |
| JSON 직렬화 (`_to_dict`, `_from_dict`) | 기존 설정 파일 호환성 |
| 알림 메시지 포맷 | 이모지, 한글 인코딩 |

### 🟢 자유롭게 수정 가능

- UI 스타일링 (색상, 폰트, 간격)
- 새로운 통계/차트
- 설정 다이얼로그 UI
- 로그 메시지
- 문서화
- 자동 태깅 규칙 추가

---

## 🛠️ 개발 규칙

### 코딩 컨벤션

```python
# ✅ 타입 힌트 필수
def add_listing(self, item: Item) -> tuple[bool, dict | None, int]:
    """매물 추가 또는 업데이트

    Args:
        item: 추가할 매물 객체

    Returns:
        (is_new, price_change_info, listing_id)
    """
    pass

# ✅ 로깅 패턴
self.logger = logging.getLogger(self.__class__.__name__)
self.logger.info(f"새 매물 발견: {item.title}")
self.logger.error(f"크롤링 실패: {e}")

# ✅ 한글 주석 (복잡한 로직)
# 퍼지 중복 검사: 최근 3일 내 같은 가격 문자열의 매물 최대 20건과 제목 유사도 비교
# difflib.SequenceMatcher 사용, threshold 0.9
```

### PySide6 패턴

```python
# ✅ 시그널로 UI 업데이트 (PySide6: Signal/Slot)
from PySide6.QtCore import QThread, Signal, Slot

class MonitorThread(QThread):
    status_update = Signal(str)
    new_item = Signal(object)
    price_change = Signal(object, str, str)
    error = Signal(str)

    def run(self):
        # 백그라운드 작업
        self.status_update.emit("검색 중...")
        self.new_item.emit(item)

# ✅ 메인 스레드에서 UI 업데이트
@Slot(str)
def on_status_update(self, status: str):
    self.status_label.setText(status)

# ✅ QThread 수명: 실행 중인 QThread 참조를 버리지 말 것 (프로세스 비정상 종료).
#    중지는 request_stop()(비블로킹) 후 finished 시그널에서 참조를 해제한다.

# ✅ ObjectName 지정 (스타일시트 적용)
button.setObjectName("primary")
card.setObjectName("glassCard")
```

### 비동기 패턴

```python
# ❌ asyncio.set_event_loop_policy / WindowsSelectorEventLoopPolicy 사용 금지
#    - Windows Selector 루프는 subprocess를 지원하지 않아 Playwright가 기동하지 못한다.
#    - 정책 API는 Python 3.14에서 deprecated.
# ✅ CLI: 플랫폼 기본 루프(Windows = Proactor) 그대로 asyncio.run()

# ✅ QThread 내 asyncio 실행 (gui/main/threads.py: new_engine_event_loop)
def run(self):
    self.loop = asyncio.ProactorEventLoop() if sys.platform == "win32" else asyncio.new_event_loop()
    asyncio.set_event_loop(self.loop)
    try:
        self.loop.run_until_complete(self.engine.start())
    except Exception as e:
        self.error.emit(str(e))
    finally:
        self.loop.close()

# ✅ 재시도 데코레이터
@async_retry(max_attempts=3, delay=1.0, backoff=2.0)
async def search(self, keyword: str):
    pass
```

---

## 🎨 UI 스타일 가이드

### Catppuccin Mocha 팔레트

```python
CATPPUCCIN = {
    # 배경
    'base': '#1e1e2e',
    'mantle': '#181825',
    'crust': '#11111b',
    'surface0': '#313244',
    'surface1': '#45475a',
    'surface2': '#585b70',

    # 텍스트
    'text': '#cdd6f4',
    'subtext1': '#bac2de',
    'subtext0': '#a6adc8',
    'overlay2': '#9399b2',
    'overlay1': '#7f849c',
    'overlay0': '#6c7086',

    # 강조색
    'rosewater': '#f5e0dc',
    'flamingo': '#f2cdcd',
    'pink': '#f5c2e7',
    'mauve': '#cba6f7',
    'red': '#f38ba8',
    'maroon': '#eba0ac',
    'peach': '#fab387',
    'yellow': '#f9e2af',
    'green': '#a6e3a1',
    'teal': '#94e2d5',
    'sky': '#89dceb',
    'sapphire': '#74c7ec',
    'blue': '#89b4fa',
    'lavender': '#b4befe',
}
```

### 플랫폼별 색상

```python
PLATFORM_INFO = {
    'danggeun': {'color': '#FF6F00', 'emoji': '🥕', 'name': '당근마켓'},
    'bunjang': {'color': '#F50057', 'emoji': '⚡', 'name': '번개장터'},
    'joonggonara': {'color': '#2E7D32', 'emoji': '🛒', 'name': '중고나라'},
}
```

### 스타일시트 패턴

```css
/* 글래스모피즘 카드 */
QFrame#glassCard {
    background-color: rgba(49, 50, 68, 0.8);
    border: 1px solid rgba(137, 180, 250, 0.2);
    border-radius: 16px;
}

QFrame#glassCard:hover {
    border: 1px solid rgba(137, 180, 250, 0.4);
    background-color: rgba(49, 50, 68, 0.95);
}

/* 그라디언트 버튼 */
QPushButton {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #89b4fa, stop:1 #74c7ec);
    color: #1e1e2e;
    border: none;
    border-radius: 8px;
    font-weight: bold;
}
```

---

## 🧪 테스트 및 디버깅

### 스크래핑 디버그 모드

```python
# 디버그 모드 활성화
scraper = DanggeunScraper(
    headless=False,       # 브라우저 표시
    debug_mode=True,      # 디버그 활성화
    debug_level="verbose" # 상세 로그
)

# 스크린샷 저장
await scraper.take_screenshot("debug_state")

# 스텔스 검증
results = await scraper.verify_stealth()
print(results)  # webdriver: undefined, chrome: true, ...
```

### 데이터베이스 디버그

```bash
sqlite3 listings.db
```

```sql
-- 최근 매물
SELECT id, platform, title, price, created_at
FROM listings ORDER BY created_at DESC LIMIT 10;

-- 가격 변동 내역
SELECT l.title, ph.old_price, ph.new_price, ph.changed_at
FROM price_history ph
JOIN listings l ON ph.listing_id = l.id
ORDER BY ph.changed_at DESC;

-- 플랫폼별 통계
SELECT platform, COUNT(*) as count,
       AVG(CAST(REPLACE(REPLACE(price, ',', ''), '원', '') AS INTEGER)) as avg_price
FROM listings
WHERE price NOT LIKE '%만원%'
GROUP BY platform;

-- 태그 분포
SELECT tag, COUNT(*) FROM tags GROUP BY tag ORDER BY COUNT(*) DESC;
```

### 로그 파일
- 위치: `notifier.log`
- 회전: 5MB, 최대 3개 백업
- 인코딩: UTF-8
- 포맷: `%(asctime)s - %(name)s - %(levelname)s - %(message)s`

---

## 📦 상수 참조 (`constants.py`)

```python
# === 타이밍 ===
SCRAPE_DELAY_SECONDS = 2           # 스크래핑 간 딜레이
DRIVER_WAIT_TIMEOUT = 10           # 요소 대기 타임아웃
DRIVER_PAGE_LOAD_TIMEOUT = 30      # 페이지 로드 타임아웃
KEYWORD_PAUSE_MS = 2000            # 키워드 간 휴식
AUTO_REFRESH_INTERVAL_MS = 60000   # 자동 새로고침 주기
SEARCH_DEBOUNCE_MS = 300           # 검색 디바운스

# === 재시도 ===
MAX_RETRY_ATTEMPTS = 3
RETRY_DELAY_SECONDS = 1.0
RETRY_BACKOFF_MULTIPLIER = 2.0

# === 페이지네이션/캐시 ===
DEFAULT_PAGE_SIZE = 50
DB_CACHE_TTL_SECONDS = 30

# === 백업/정리 ===
DEFAULT_BACKUP_DIR = "backup"
DEFAULT_BACKUP_INTERVAL_DAYS = 7
DEFAULT_BACKUP_KEEP_COUNT = 5
DEFAULT_CLEANUP_DAYS = 30

# === 태그 색상 ===
TAG_COLORS = {
    'green': '#a6e3a1',
    'blue': '#89b4fa',
    'red': '#f38ba8',
    'yellow': '#f9e2af',
    'teal': '#94e2d5',
    'purple': '#cba6f7',
    'peach': '#fab387',
    'sapphire': '#74c7ec',
}

# === 플랫폼 ===
PLATFORMS = ['danggeun', 'bunjang', 'joonggonara']
PLATFORM_NAMES = {'danggeun': '당근마켓', 'bunjang': '번개장터', 'joonggonara': '중고나라'}
PLATFORM_ICONS = {'danggeun': '🥕', 'bunjang': '⚡', 'joonggonara': '🛒'}

# === 판매 상태 ===
SALE_STATUS = {'for_sale': '판매중', 'reserved': '예약중', 'sold': '판매완료', 'unknown': '알수없음'}
```

---

## 🔧 일반적인 작업 패턴

### 새 GUI 위젯 추가

1. `gui/` 폴더에 위젯 파일 생성
2. `gui/__init__.py`에 import 추가
3. `gui/styles.py`에 스타일 추가
4. `main_window.py`에서 위젯 사용

### 새 설정 항목 추가

1. `models.py`의 `AppSettings`에 필드 추가
2. `app_settings/serialization.py`의 직렬화/역직렬화 업데이트
3. `app_settings/recovery.py`의 복구/정규화 경로 확인
4. `gui/settings_panels/dialog.py` 또는 관련 worker/editor에 UI 추가

### 새 알림 채널 추가

1. `notifiers/`에 새 파일 생성
2. `BaseNotifier` 상속
3. `send_message()`, `send_item()`, `send_price_change()` 구현
4. `notifiers/__init__.py`에 export 추가
5. `engine/notification_runtime.py`의 `initialize_notifiers()` 업데이트
6. `models.py`에 `NotificationType` 추가
7. 설정 UI 추가

### 새 자동 태깅 규칙 추가

```python
# 1. models.py에 규칙 추가 또는
# 2. auto_tagger.py의 DEFAULT_RULES에 추가

{
    "tag_name": "새 태그",
    "keywords": ["키워드1", "키워드2"],
    "color": "#89b4fa",  # Catppuccin 색상 사용
    "icon": "🏷️"
}
```

---

## 📝 자주 묻는 질문

### Q: 스크래핑이 안 될 때?
A:
1. 네트워크 연결 확인
2. Headless 모드 비활성화 (`설정 > 일반 > 브라우저 표시`)
3. `scrapers/debug.py` 활용하여 스크린샷 저장
4. 플랫폼 HTML 구조 변경 여부 확인 (개발자 도구)
5. 스텔스 검증: `await scraper.verify_stealth()`

### Q: 알림이 안 올 때?
A:
1. `설정 > 일반 > 알림 활성화` 확인
2. 각 채널의 토큰/웹훅 URL 확인
3. "테스트" 버튼으로 연결 확인
4. 스케줄 설정 확인 (요일/시간)
5. 키워드별 `notify_enabled` 확인

### Q: UI가 느릴 때?
A:
1. DB 인덱스 확인 (`storage/schema.py`의 schema/migration 경로)
2. 페이지네이션 사용 확인 (`DEFAULT_PAGE_SIZE`)
3. 캐시 TTL 조정 (`DB_CACHE_TTL_SECONDS`)
4. 대용량 테이블 정리 (`설정 > 백업/정리`)

### Q: 메모리 누수?
A:
1. `MonitorThread.stop()` 후 `wait()` 호출 확인
2. Selenium 드라이버 정리 (`driver.quit()`)
3. DB 연결 정리 (컨텍스트 매니저 사용)

---

## 🚨 응급 대응

### 크롤링 완전 차단 시
1. IP 변경 (VPN 사용)
2. 스텔스 모듈 업데이트 (플랫폼 변경 대응)
3. User-Agent 풀 갱신 (`stealth.py`의 `USER_AGENTS`)
4. 딜레이 증가 (`constants.py`의 `SCRAPE_DELAY_SECONDS`)

### DB 손상 시
1. `backup/` 폴더에서 최근 백업 확인
2. `BackupManager.restore_backup(file)` 실행
3. `.pre_restore` 파일로 롤백 가능

---

**이 지침을 따라 프로젝트의 안정성을 유지하면서 효과적인 지원을 제공해주세요.** 🙏

## 2026-02 Consistency Update (Dual Engine + Packaging)

This section is the latest baseline and overrides older text in this document if any conflict exists.

- Scraping uses dual-engine orchestration by `scraper_mode`:
  - `playwright_primary` (default)
  - `selenium_primary`
  - `selenium_only`
- Fallback trigger policy is fixed:
  - primary exception, or
  - primary zero-result with `fallback_on_empty_results=true`, and
  - per-platform fallback budget `< max_fallback_per_cycle`.
- Merge/dedupe policy is fixed:
  - key1 `(platform, article_id)`, key2 `url/link`.
- Danggeun location filtering is strict when a keyword location filter is set.
- Danggeun search uses the keyword location, or `AppSettings.danggeun_region` when the keyword location is empty. The name is resolved through the public region API and applied in the search region picker. Duplicate names prefer a Seoul dong. A full `시 구 동` string selects that exact region.
- Joonggonara completion-title filtering uses substring matching.

## 2026-03 Consistency Update (Danggeun/Bunjang Parser)

- Danggeun parser updates:
  - `article_id` now supports numeric, slug token, and deterministic hash fallback.
  - JSON-LD-first parsing with top `120` items cap per query.
  - DOM fallback selector narrowed to:
    - `a[data-gtm='search_article'][href^='/kr/buy-sell/']`
  - seller enrichment now scans multiple candidate nodes and can recover names from profile `aria-label` values when visible text is empty.
- Bunjang parser updates:
  - unknown location text (`지역정보 없음` variants) is normalized to `None`.
  - badge lines (`배송비포함`, `검수가능`) are removed in card-text fallback parsing.
  - detail enrichment is API-first, but continues to DOM fallback when partial API responses still leave seller/location empty.
- `.gitignore` runtime artifacts include `debug_output/` from Playwright debugger.

### Runtime / Packaging

- Playwright runtime install command:
  - `python -m playwright install chromium`
- Standard test command:
  - `python -m unittest discover -s tests -q`
- Onefile build command:
  - `pyinstaller used_market_notifier.spec`
- Type-check command:
  - `pyright .`
- `used_market_notifier.spec` now collects Playwright Python modules.
- PyInstaller onefile build excludes `matplotlib` (unused since 2026-12; charts are painted with Qt).
- Chromium runtime binaries are not embedded in onefile output.
- On runtime unavailability, monitor engine logs warning and degrades to Selenium path.

## 2026-04 Audit Remediation Update

- Joonggonara parsing / enrichment:
  - Naver search uses the cafe article tab (`where=article&ssc=tab.cafe.all`) and accepts only strict Joonggonara cafe article URLs (`cafe.naver.com` / `m.cafe.naver.com`, `/joonggonara/{numeric_id}`).
  - SmartStore, shopping, and ad URLs are rejected by host/path even when query strings contain `site:cafe.naver.com/joonggonara`.
  - noise anchors such as generic cafe links, bare URLs, time/video labels, placeholder text, and numeric-only anchors are filtered before item creation.
  - enrichment opens the article, waits for `iframe#cafe_main`, and parses seller/location/price/title from frame content before considering an outer-page fallback.
  - detail parsing now skips category/UI meta lines, supports `35만원`-style price text, and extracts station/dong-level transaction locations when present.
- Bunjang detail enrichment / status:
  - detail enrichment is API-first and reads seller, location, price, and sale status from the Bunjang product-detail API when available.
  - seller fallback selectors were updated to the current `/shop/.../products` pattern.
  - explicit scraper sale status is normalized to `for_sale`, `reserved`, `sold`, or `unknown`, and DB updates prefer it over title-based inference.
  - when the detail API omits `seller` or `location`, DOM fallback still attempts to fill missing fields from valid seller candidates and `직거래지역` / `거래지역` text.
- Search observability:
  - Danggeun and Bunjang now log candidate counts and drop reasons per search.
  - Playwright automatically writes anomaly diagnostics to `debug_output/` when candidate DOM/data exists but parsed results still collapse to zero.
  - malformed batches are classified as `parser_malformed`, can trigger fallback, and write debug artifacts when DOM candidates existed.
- Metadata enrichment flow:
  - enrichment uses a shared cap of `10` items per platform per keyword per cycle.
  - pass 1 runs only where seller/location is needed for filtering or blocked-seller checks.
  - pass 2 uses the remaining budget for kept items that still need seller/location for persistence and notifications.
  - `conditional_metadata_enrichment_enabled` defaults to `true`, allowing targeted prefilter enrichment even when global metadata enrichment is off.
- Packaging / regression coverage:
  - `used_market_notifier.spec` now collects the `aiohttp` dependency tree used by Bunjang detail enrichment.
  - regression fixtures cover Danggeun JSON-LD/card markup, Bunjang card markup plus detail API JSON, and Joonggonara search/iframe markup.

## 2026-04 Stabilization Follow-up

- Playwright lifecycle:
  - Playwright scrapers keep async browser/context resources across searches via `start/search/enrich/close`.
  - `MonitorEngine` awaits async scrapers directly and keeps Selenium/sync compatibility through the executor path.
  - health checks reflect retained browser/context state and recent runtime/parser failure kinds.
- Settings resilience:
  - valid JSON settings are normalized field-by-field; only parse/decode/file errors trigger quarantine.
  - corrected fields are recorded in `load_recovery_state.normalized_fields`.
- Data integrity:
  - `listings.normalized_url` is backfilled and indexed.
  - listing writes use `(platform, article_id)` first, then `(platform, normalized_url)` for duplicate prevention.
  - `meta.schema_version` tracks schema baseline and startup integrity checks verify required columns.
- Notification telemetry:
  - disabled/scheduled-out/no-channel notification decisions are recorded in `notification_delivery_log` as `system` / `skipped_*`.
  - shutdown does not requeue failed notification retries.
- GUI / packaging / repo hygiene:
  - Settings UI exposes scraper mode, empty-result fallback, and fallback budget.
  - backup restore stops monitoring and exits after restore to avoid stale DB handles
    (2026-09: restore now uses the SQLite online backup API — see "2026-09 Audit Remediation").
  - `.gitignore` includes `*.pre_restore` restore snapshots.
  - `used_market_notifier.spec` documents async lifecycle and standard-library additions.

## 2026-05 Live Site Stabilization Update

- Bunjang search parsing:
  - current `a[href*='/products/']` product cards are primary, while legacy `a[data-pid]` cards remain supported.
  - price-first card text is parsed as price/title/time instead of storing the price as the title.
  - `AD`, price-only, count-only, and time tokens are filtered before title/location persistence.
  - Playwright and Selenium Bunjang scrapers share the same pure parser helper and can merge detail API `product.name`, `product.price`, `product.saleStatus`, and `shop.name`.
- Joonggonara search filtering:
  - Naver search URL generation is pinned to the cafe article tab.
  - result acceptance is strict host/path validation with `urlsplit()`, so shopping/smartstore/ad redirects are rejected before item creation.
  - iframe/detail body fallback remains available for metadata enrichment.
- Quality gate / operations:
  - malformed primary results record `parser_malformed`, can use fallback, and write HTML/screenshot/summary artifacts under `debug_output/`.
  - MonitorEngine keeps platform backoff for 403/429/CAPTCHA-like responses and a per-cycle TTL enrichment cache by article ID.
  - `scripts/live_smoke.py --keyword 아이폰` is the opt-in live-site check; default unit tests stay network-free.
- Settings:
  - `conditional_metadata_enrichment_enabled` is exposed through `AppSettings`, settings normalization/load-save, `settings.example.json`, and the settings UI.
  - Danggeun location normalization trims trailing separators/time tokens such as `행당동·`.

## 2026-06 Package Split + Audit Remediation Update

- Large modules were split into SOLID-oriented packages while keeping legacy import facades stable.
- Canonical implementation paths are now `engine/`, `storage/`, `app_settings/`, `backup/`, `scrapers/parsers/`, `scrapers/playwright/`, `gui/main/`, `gui/theme/`, `gui/components/`, `gui/export/`, `gui/compare/`, `gui/settings_panels/`, and `gui/widgets/*`.
- Runtime backup ZIP archives use `backup/backup_*.zip`; only archives are gitignored, not the `backup/` Python package.
- `used_market_notifier.spec` explicitly collects the new local split packages for PyInstaller onefile builds.
- `.codegraph/` is a workspace-local analysis index and must stay ignored.
- Implemented audit remediations:
  - notification shutdown handles `asyncio.CancelledError` and still reaches scraper/executor cleanup.
  - backup restore validates ZIP entries against manifest/basename allowlists and blocks path traversal.
  - startup system notifications use the same enabled/schedule policy as new-item and price-change notifications.
  - all external GUI link openings use the shared `gui.link_utils.open_external_url()` policy.
  - keyword editor rejects positive `min_price > max_price` ranges.
  - live smoke supports `--summary-file PATH`.

## 2026-03 Consistency Update (Type Safety + Encoding)

- Repository type baseline is pinned via `pyrightconfig.json`:
  - `pythonVersion=3.10`
  - `typeCheckingMode=standard`
- Optional/nullability handling is standardized across GUI/engine interfaces to satisfy Pylance/Pyright.
- UTF-8 hygiene gate:
  - strict UTF-8 decode failures must be `0`
  - `U+FFFD` occurrences must be `0`
  - C1 control chars (`0x80-0x9F`) must be `0`

### Monitoring Log Contract

Per platform, keep one-line log fields:
- `primary_engine`
- `primary_count`
- `fallback_used`
- `fallback_count`
- `fallback_reason`
- `elapsed_ms`

### Windows Console Encoding

Source/docs/log files are UTF-8. If PowerShell renders Korean text or emoji incorrectly, set `$env:PYTHONIOENCODING='utf-8'` or run `chcp 65001` before command-line diagnostics.

## 2026-03 Consistency Update (Data Integrity + Ops Visibility)

Use this section as the latest implementation baseline for March 25, 2026.

- Database / schema baseline:
  - auto tags live in `listing_auto_tags`
  - sale status transitions live in `sale_status_history`
  - per-channel delivery telemetry lives in `notification_delivery_log`
  - `listing_notes` now means actual user note/status data, not auto-tag storage
- Listing write policy:
  - existing listings refresh only with non-empty incoming metadata
  - `keyword` on `listings` stays stable; search tracking still belongs to `search_stats`
  - sale status is re-evaluated on every cycle
- Notification policy:
  - first cycle skips both new-item and price-change notifications
    (2026-09: only for the first engine of the process; new searches use a persistent baseline)
  - retry scope is channel-level only
  - `notification_log` is success-only
  - delivery failures and rate-limit events are read from `notification_delivery_log`
- Metadata enrichment:
  - `metadata_enrichment_enabled` defaults to `False`
  - `conditional_metadata_enrichment_enabled` defaults to `True`
  - enrichment is best-effort and limited to 10 missing-metadata items per platform per keyword per cycle
  - enrichment uses a targeted prefilter pass for location/seller-block decisions, then a postfilter pass for kept items still missing metadata
  - supported paths may enrich seller/location from detail pages; unsupported paths no-op safely
- Import/runtime safety:
  - the package remains importable in Playwright-only environments even if `selenium` is not installed
  - Selenium scraper classes are optional runtime dependencies and are skipped with explicit initialization logs when unavailable
- Cleanup / recovery semantics:
  - `cleanup_exclude_noted` checks `listing_notes` only
  - tag-only rows must not protect cleanup targets
  - broken settings are quarantined as `settings.broken-YYYYMMDD_HHMMSS.json`
  - the newest valid backup settings payload is restored automatically when possible
  - GUI startup shows a recovery notice when defaults or backup recovery were used
- Packaging / repo hygiene:
  - `python main.py --headless` is session-only and must not persist to settings unless explicitly saved by the user
  - `used_market_notifier.spec` excludes `tests` and `legacy`
  - `.gitignore` should include `settings.broken-*.json`, `*.pre_restore`, rotated logs (`*.log.*`), and workspace-local temp directories such as `.tmp/`

### Verification Baseline

- `python -m unittest discover -s tests -q` -> `Ran 91 tests` / `OK` (2026-03 기준, 최신은 아래 2026-09 섹션)
- in restricted/sandboxed shells, point `TEMP/TMP` to workspace-local `.tmp/` before running the suite
- `pyright .` -> run as an optional type-check gate when available

## 2026-09 Fluent Shell Update (PySide6 + KTrain Profile)

- GUI binding is now PySide6-only: `PySide6>=6.6,<7`,
  `PySide6-Fluent-Widgets>=1.6,<2`, `darkdetect>=0.8,<1` (see
  `requirements.txt`). `PyQt6` is no longer a dependency.
- Canonical GUI entry is `gui/app.py` (`python main.py` delegates to it);
  `gui/main/window.py` is an `MSFluentWindow` with `addSubInterface`
  navigation (top: Monitoring/Keywords/Listings/Favorites/Stats/History/Log,
  bottom: Settings/Update).
- New foundation modules: `gui/qt_binding.py` (binding validation),
  `gui/fluent_theme.py` (OS theme sync, Mica off, native-widget correction),
  `gui/icon.py`, `gui/design_tokens.py` (KTrain layout SSOT),
  `gui/pages/` (`monitor_page`, `settings_page` Pivot, `update_page`, `host_page`).
- Legacy `gui/theme/` (Catppuccin QSS) and `gui/styles.py` stay importable for
  backward compatibility but are no longer applied to the shell.
- Window construction requires the PySide6 `qfluentwidgets` binding and raises
  an explicit `ImportError` otherwise (see `gui/qt_binding.py`). Canonical test
  env is the project `.venv`; a system interpreter with both Fluent
  distributions installed is a documented conflict state (resolved 2026-09:
  system interpreter cleaned to PySide6-only, suite passes on both).
- Release flow: bump `version.py`, commit to `main`, push `main` first,
  then tag the updated `main` tip with `vX.Y.Z` (must match `version.py`)
  and push the tag → `.github/workflows/release.yml` validates the tag
  (fail-fast before build), then builds/signs/publishes the exe
  and `updates/latest.json`. Never tag a non-`main` commit; if a bad tag
  was pushed, delete the remote release/tag instead of moving the tag.
- Verification: `python -m unittest discover -s tests -q` (151 tests at the time; 218 after 2026-09 remediation),
  `tests/test_fluent_foundation.py`, offscreen GUI smoke via
  `USED_NOTIFIER_GUI_SMOKE=1 python -m gui.app`.

## 2026-09 Fluent Follow-up Completion (Widgets + Packaging)

- `pyproject.toml` added: `[project.optional-dependencies]` `gui`/`dev`/`build`,
  setuptools flat-layout packaging (tests/legacy excluded), dynamic version
  from `version.py`, `pip install -e ".[gui]"` verified in `.venv`.
- Widget chrome migrated to Fluent components (titles/labels/buttons/inputs)
  across keyword/listings/favorites/stats/compare/export/message/note/log/
  history/charts/settings forms; page-level QSS removed and asserted by
  `FluentChromeContractTest` in `tests/test_fluent_foundation.py`.
- `EmptyStateWidget` accepts `FluentIcon` (renders via `IconWidget`);
  matplotlib figures use a theme-aware palette helper.
- Intentional keeps (documented in test allowlist): compare price-bar
  visualization, log console document style + level semantics, legacy-dialog
  update-status colors, channel/platform identity colors.
- `qfluentwidgets.ComboBox.addItem` quirk: `(text, userData)` must use the
  `userData=` keyword (2nd positional is `icon`).

<!-- SPECKIT-AGENT-GUIDE:START -->

## 2026-09 Audit Remediation (specs/001-audit-remediation)

This section is the latest baseline and overrides older text in this document if any conflict exists.
Source of truth: `PROJECT_AUDIT.md` (2026-09-28) and `specs/001-audit-remediation/`. Released as **v1.2.0**.

- Backup restore (`backup/mixins/restorer.py`):
  - uses the SQLite online backup API into `db_path` (never file-copies over a live WAL DB);
    the backup DB is `integrity_check`-ed first and a failed restore leaves current data untouched.
  - `listings.db.pre_restore` is a consistent backup-API snapshot (includes WAL-only rows).
  - the settings UI stops monitoring with `stop_monitoring(wait=True)` first and refuses to restore otherwise.
- Settings panel host (`gui/settings_panels/host.py`):
  - `SettingsPage` is re-parented by `addSubInterface`; never use `self.parent()` in settings mixins.
    Use `resolve_settings_host()` / `resolve_host_db()` / `stop_host_monitoring()`.
- Notification baseline (`storage/baselines.py`, `engine/search_flow.py`):
  - new table `search_baselines(signature, platform)`; signature = keyword|location|min|max|sorted excludes.
  - results of a (signature, platform) without a baseline are stored silently; the first error-free
    search (0 results included) establishes it. Adding/editing a keyword mid-session no longer floods alerts.
  - only the first engine of the process suppresses its first cycle (`MonitorEngine(suppress_initial_notifications=...)`);
    in-app restarts (settings save) notify from the first cycle.
  - `NOTIFICATION_BURST_LIMIT = 15` per keyword/platform/cycle; the rest is one summary system message.
  - `Item.notification_suppressed` tells the GUI tray whether the engine suppressed an item.
- Listing write rules (`storage/listings.py`):
  - unknown price text (`price_utils.is_unknown_price_text`: `가격문의`, empty, `N/A`, ...) never overwrites a known
    price and is never a price change; unknown → known fills silently; `무료나눔`/`0원` are known prices.
  - without explicit status or title evidence the existing sale status is kept (no `sold` → `for_sale` flip).
  - enrichment that changes the price text resets a stale `price_numeric` (`MetadataEnrichmentMixin._refresh_price_numeric`).
  - `PRICE_PARSE_VERSION = 3`: the numeric price migration uses a separate read cursor (the v2 run stopped after 500 rows).
- Cleanup: new table `listing_last_seen`; cleanup/preview use `COALESCE(last_seen_at, created_at)`.
- Monitor lifecycle:
  - `MonitorThread.request_stop()` is non-blocking; `stop(timeout_ms)` waits. The window keeps stopping threads in
    `_stopping_threads` until `finished`; starts requested meanwhile are deferred (`_pending_start`).
  - `run_cycle` / `search_keyword` stop at keyword/platform boundaries once stop is requested.
  - quit/update/restore/cleanup call `stop_monitoring(wait=True)` before closing or replacing the DB.
- Scrapers: fallback engines are created lazily on first need with a 600s failure cooldown; an unhealthy fallback is
  replaced alone. Enrichment skips the fallback pass when no fallback option exists (no primary re-creation).
- Custom keyword interval: keyed by keyword signature + platforms; DB fallback compares `search_stats.checked_at` as UTC.
- Runtime/environment:
  - `main()` switches the working directory to `app_paths.app_root()` (exe folder / repo root) before anything else.
  - `setup_logging()` falls back to console-only when `notifier.log` cannot be opened.
  - single GUI instance via `gui/single_instance.py` (`QLockFile` in the app root; `USED_NOTIFIER_ALLOW_MULTI=1` bypasses).
  - no `asyncio.set_event_loop_policy` anywhere (`tests/test_event_loop_policy.py` enforces it).
- Settings: saved atomically (`app_settings/json_io.write_json_atomic`); on Windows notifier `token`/`webhook_url` are
  stored as `dpapi:v1:<base64>` (`app_settings/secrets.py`). Plain values still load; undecryptable values are cleared,
  listed in `load_recovery_state["secret_decrypt_failed"]` and shown as a startup notice.
- Export: `export_manager.sanitize_cell()` prefixes `= + - @ \t \r` with `'`; xlsx text cells are forced to string type.
- Verification: `python -m unittest discover -s tests -q` → `Ran 218 tests` / `OK`; `pyright .` → 0 errors.

## 2026-12 UI/UX Overhaul (specs/002-ui-ux-overhaul, v1.3.0)

This section is the latest baseline for GUI behavior and overrides older text if any conflict exists.
Findings, plan and task status: `specs/002-ui-ux-overhaul/`.

- Navigation order (also `Ctrl+1~7`): 홈, 매물, 즐겨찾기, 키워드, 통계, 알림 내역, 로그. `MonitorPage` is the home page.
  Cross-page entry points on `MainWindow`: `show_listing_detail(id)`, `show_listings_with(filters)`.
- Saved data must be visible without monitoring: listings/stats/favorites/home load from the DB at startup.
- Formatting SSOT is `gui/market_format.py` (no Qt): DB timestamps are UTC and shown in local time; market position compares
  with a **median** and is shown only with `MIN_MARKET_SAMPLE` (5) or more priced listings.
- Price reference: always use `db.get_market_reference(title, keyword)`. It compares the same model + storage, then the same model
  (`storage/market_model.py` parses titles). A known model with too few samples is never compared with other models.
- `DatabaseManager.lock` is a plain `Lock`: never call another locking DB method while holding it.
- Thumbnails (`gui/thumbnails.py`) use the existing `listings.thumbnail` URL, only https on allowlisted marketplace image hosts,
  no redirects, memory cache only, visible rows only. Use `urllib`: `PySide6.QtNetwork` is excluded from the exe.
  In tests wait with a real `QEventLoop`; `QTest.qWait` can starve worker threads.
- Browse queries live in `storage/stats_sections/market.py` (every search word must match, unknown prices sort last).
  `get_listings_for_export` must accept the same filters as the listings page. `get_favorites()` returns `listing_id`.
- Tables: use `gui/components/tables.py` (`create_table`, `text_item(sort_key=...)`). `TableWidget.setBorderRadius()`
  replaces the custom style sheet, so padding and radius are set together there.
- Short results use `gui/feedback.notify()` (InfoBar); keep dialogs for confirmation and input errors.
- Theme: an explicit light/dark mode is never overridden by the OS poll; `sync_native_palette()` keeps native widgets readable.
- Charts are painted with `QPainter` (`gui/charts.py`); matplotlib is no longer used or declared.
- Register window-wide shortcuts once in `window_mixins/shortcuts.py`; a duplicate makes Qt drop both.
- `KeywordEditDialog.get_keyword()` uses `dataclasses.replace` so fields without a widget survive an edit.
- Verification: `python -m unittest discover -s tests -q` → 244 tests; `tests/test_ui_ux_overhaul.py` covers the above.

## 2026-12 Marketplace Refresh (specs/003-marketplace-refresh)

This section is the latest baseline for scraping and overrides older text if any conflict exists.
Site survey and evidence: `specs/003-marketplace-refresh/research.md`.

- Danggeun: `scrapers/parsers/danggeun_search.py` reads `buySellArticles` from `window.__remixContext` first (about 280 items with
  dong, status and created time), then JSON-LD, then cards. Both engines share it. `MAX_RESULTS` is 400; do not lower it, because
  the site sorts by relevance and new listings appear past position 120.
- Danggeun region: the search URL carries `in=<dong>-<id>`. Trust embedded data only when `searchRegion.id` matches the requested
  region; otherwise use the region picker and ignore the embedded data, which still describes the previous region.
- Danggeun status: `Reserved` / JSON-LD `OutOfStock` mean reserved, not sold. Unknown values stay `None` so the stored status is kept.
- Danggeun location filter compares dong names: `시 구 동`, `동-코드` and administrative dongs (`역삼1동` for `역삼동`) match.
  A gu-only filter (`강남구`) still matches nothing, because listings carry only the dong name.
- Joonggonara: build URLs with `build_joonggonara_search_url()` (`st=date`). Never use `cafe_where=articlec`; it has had no new posts
  since 2025-09-22. Price, location and seller come from the result snippet when Naver shows them.
- Joonggonara titles without the keyword or a Naver highlight are dropped (date order also returns body-only matches).
- `web.joongna.com` answers automated browsers with 403. Do not work around it.
- Bunjang: store `https://m.bunjang.co.kr/products/<id>` only. `ref_source=sa` is an ad; `ref_source=care` is a normal listing.
- `normalize_url()` drops per-search tracking keys by host. A URL-only change never touches `updated_at`.
- New listings already marked `sold` are stored but not notified.
- `scripts/live_smoke.py` prints `field_counts`; a field dropping to 0 on Danggeun means the page structure changed.
- Seller names from old versions may end with `상품 더보기 〉`; `_item_is_blocked()` cleans both sides so saved blocks keep working.
- Import `ThreadPoolExecutor` directly in app code and tests. On Python 3.15 the `concurrent.futures.ThreadPoolExecutor` attribute can be an
  unresolved lazy import.
- Verification: `python -m unittest discover -s tests -q` → 261 tests. Released as **v1.4.0**.

## 2026-12 Frozen Exe Fixes (after v1.4.0)

- `used_market_notifier.spec` filters unused Qt DLLs, non-Korean Qt translations and macOS/Linux Selenium Manager after `Analysis`
  ("Size trimming"). The build fails when a remaining Qt binary still links to a removed DLL.
- Selenium loads `selenium.webdriver.chrome.webdriver` lazily; it must stay in `hiddenimports`. Do not use
  `collect_submodules("selenium.webdriver")`: it conflicts with the excluded `distutils`.
- Playwright looks for browsers inside the bundle when frozen. `app_paths.use_installed_playwright_browsers()` points it to
  `%LOCALAPPDATA%\ms-playwright` unless `PLAYWRIGHT_BROWSERS_PATH` is already set.
- `UiSetupMixin.resizeEvent` can run before `navigationInterface` exists on a real display; offscreen tests do not show this.
- `--smoke` only imports modules. Before a release also run the exe with `--cli` and open its window.
- PySide6 6.12.0 collapses the text field of `qfluentwidgets.SpinBox` to 1px (values look blank). Use the version pinned in
  `requirements.txt` (6.12.1) for builds and local runs.

## 2026-12 Follow-up Fixes (specs/004-audit-followup, specs/005-followup-fixes)

This section records behavior changes after v1.4.1 and overrides older text if any conflict exists.

- Settings save is checked: `persist_settings_form()` returns `bool`; both save paths
  (`gui/pages/settings_page.py`, `gui/settings_panels/mixins/persistence.py`) show a
  failure InfoBar and skip follow-up apply on failure.
- `custom_interval` is consumed only when a cycle has at least one `search_ok` platform
  (`engine/search_flow.py: _last_search_any_ok`); failed cycles retry via `search_stats`.
- `SingleInstanceGuard.degraded` marks fail-open lock errors; the app warns and the
  window skips auto-start for that session (`gui/app.py`, `gui/main/window.py`,
  `gui/main/window_mixins/maintenance.py:_auto_start_allowed`).
- Sold listings never trigger price-change notifications (stored status decides).
- Burst-suppressed notifications are logged as `skipped_burst_limit` telemetry.
- Fuzzy dedupe matches on `price_numeric`, not the display string.
- Keyword dialog warns on gu/si-level location input (`looks_like_above_dong_level`).
- CLI start/close share one event loop (`main.py: _run_cli_session`).
- Update helper waits 70s for parent exit (covers the 60s graceful-stop budget).
- `cleanup_old_listings` prunes `search_stats` older than 90 days (`SEARCH_STATS_RETENTION_DAYS`).
- Canonical test env is the project `.venv` (`QT_QPA_PLATFORM=offscreen` for GUI tests).

## Spec Kit / Spec-Driven Development (AI 에이전트 필독)

> 이 블록은 GitHub Spec Kit 활성화 및 기능 명세 작업 결과를 AI 에이전트가 바로 쓰도록 정리한 안내입니다.
> 수정 시 마커 주석을 유지하세요. 스크립트/후속 세션이 이 구간을 갱신합니다.

### 이 저장소 상태

- **프로젝트**: `used-market-notifier`
- **Spec Kit 초기화**: `.specify/ 있음`
- **에이전트 스킬**: Grok=True, Claude=True, Codex/Agy(.agents)=True
- **활성 기능**: `specs/003-marketplace-refresh` (이전: `specs/002-ui-ux-overhaul`, `specs/001-audit-remediation`)

### 에이전트가 먼저 읽을 파일

1. `.specify/` 및 `.grok/skills` / `.claude/skills` / `.agents/skills` 의 `speckit-*`
2. 기능 작업 시작 시 `/speckit-specify` 로 `specs/00N-...` 생성

### 권장 워크플로 (스킬 / 슬래시 커맨드)

| 단계 | 커맨드 (Grok/Claude 등) | 산출 |
|------|-------------------------|------|
| 원칙 | `/speckit-constitution` | `.specify/memory/constitution.md` |
| 명세 | `/speckit-specify` | `specs/<id>/spec.md` |
| 계획 | `/speckit-plan` | `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md` |
| 작업 | `/speckit-tasks` | `tasks.md` |
| 구현 | `/speckit-implement` | 코드 (tasks 순서) |
| 갭점검 | `/speckit-converge` | `tasks.md` 에 Phase Convergence **append-only** |

- Codex skills 모드: `$speckit-specify` 형태일 수 있음
- 스킬 파일: `.grok/skills/speckit-*/SKILL.md`, `.claude/skills/speckit-*/SKILL.md`

### 작업 규칙 (에이전트)

1. **새 기능/큰 변경 전** 활성 `spec.md`·`tasks.md` 를 읽고, 없으면 specify→plan→tasks 순으로 만든다.
2. **구현은 tasks.md 체크리스트**를 따른다. 완료 시 `- [ ]` → `- [x]`.
3. **`/speckit-converge` 는 tasks.md 를 rewrite 하지 않는다** — 잔여 갭만 하단 Phase 로 append.
4. brownfield 프로젝트는 상당 기능이 이미 있을 수 있다. 중복 구현 전에 코드·`[x]` 태스크를 확인한다.
5. 웹/데스크톱 패리티 등 **out-of-scope Assumptions** 는 새 feature 로 분리하는 것을 선호한다.
6. 기본 integration 은 **grok** 이며, 동일 레포에 claude / codex / agy 스킬도 multi-install 되어 있을 수 있다.

### 관련 링크

- Spec Kit: https://github.com/github/spec-kit
- 로컬 CLI: `specify` (uv tool, 버전은 `specify version`)

<!-- SPECKIT-AGENT-GUIDE:END -->
