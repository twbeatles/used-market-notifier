# pyright: reportAttributeAccessIssue=false
"""Fluent navigation construction (MSFluentWindow + addSubInterface)."""

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QWidget
from qfluentwidgets import FluentIcon as FIF
from qfluentwidgets import NavigationItemPosition, qconfig, setThemeColor

from gui.design_tokens import (
    SCREEN_MARGIN,
    WINDOW_DEFAULT_HEIGHT,
    WINDOW_DEFAULT_WIDTH,
    WINDOW_MIN_HEIGHT,
    WINDOW_MIN_WIDTH,
)
from gui.favorites_widget import FavoritesWidget
from gui.fluent_theme import configure_fluent_window, sync_native_palette
from gui.icon import get_app_icon
from gui.keyword_manager import KeywordManagerWidget
from gui.listings_widget import ListingsWidget
from gui.log_widget import LogWidget
from gui.notification_history import NotificationHistoryWidget
from gui.pages import HostPage, MonitorPage, SettingsPage, UpdatePage
from gui.stats_widget import StatsWidget
from version import __version__

# 항목 9개가 이 높이보다 낮은 창에서는 겹치므로 버튼을 줄인다.
NAV_FULL_HEIGHT = 624
NAV_BUTTON_SIZE = (64, 58)
NAV_COMPACT_BUTTON_SIZE = (64, 51)


def preferred_window_size(avail_width: int, avail_height: int) -> tuple[int, int]:
    width = min(
        WINDOW_DEFAULT_WIDTH, max(WINDOW_MIN_WIDTH, avail_width - SCREEN_MARGIN)
    )
    height = min(
        WINDOW_DEFAULT_HEIGHT, max(WINDOW_MIN_HEIGHT, avail_height - SCREEN_MARGIN)
    )
    return width, height


class UiSetupMixin(QWidget):
    """Builds Fluent navigation pages (needs settings/engine attributes)."""

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # 실제 화면에서는 창 생성 도중, 내비게이션이 생기기 전에도 호출된다.
        navigation = getattr(self, "navigationInterface", None)
        if navigation is None:
            return
        compact = self.height() < NAV_FULL_HEIGHT
        # 비어 있는 가운데 스크롤 영역이 버튼 자리를 차지하지 않게 한다.
        navigation.scrollArea.setMinimumHeight(1)
        size = NAV_COMPACT_BUTTON_SIZE if compact else NAV_BUTTON_SIZE
        for button in navigation.items.values():
            if button.height() != size[1]:
                button.setFixedSize(*size)

    def setup_ui(self):
        configure_fluent_window(self)
        setThemeColor("#0078D4")

        self.create_header()

        screen = QGuiApplication.primaryScreen()
        avail = screen.availableGeometry() if screen is not None else None
        width, height = preferred_window_size(
            avail.width() if avail is not None else WINDOW_DEFAULT_WIDTH,
            avail.height() if avail is not None else WINDOW_DEFAULT_HEIGHT,
        )
        self.resize(width, height)
        self.setMinimumSize(
            min(WINDOW_MIN_WIDTH, width),
            min(WINDOW_MIN_HEIGHT, height),
        )

        self.monitor_page = MonitorPage(self)
        self.monitor_page.start_btn.clicked.connect(self.toggle_monitoring)

        self.keyword_widget = KeywordManagerWidget(self.settings_manager, db=self.db)
        self.keyword_page = HostPage(self.keyword_widget, "keywordInterface", self)

        self.listings_widget = ListingsWidget(self.engine)
        self.listings_page = HostPage(self.listings_widget, "listingsInterface", self)

        self.favorites_widget = FavoritesWidget(self.engine)
        self.favorites_page = HostPage(
            self.favorites_widget, "favoritesInterface", self
        )

        self.stats_widget = StatsWidget(self.engine)
        self.stats_page = HostPage(self.stats_widget, "statsInterface", self)

        self.history_widget = NotificationHistoryWidget(self.engine)
        self.history_page = HostPage(self.history_widget, "historyInterface", self)

        self.log_widget = LogWidget()
        self.log_widget.setup_logging()
        self.log_page = HostPage(self.log_widget, "logInterface", self)

        self.settings_page = SettingsPage(self.settings_manager, self)
        self.update_page = UpdatePage(self)

        # 탐색(홈·매물·즐겨찾기)을 앞에, 관리 화면을 뒤에 둔다. Ctrl+1~7도 이 순서다.
        navigation = (
            (self.monitor_page, FIF.HOME, "홈"),
            (self.listings_page, FIF.SHOPPING_CART, "매물"),
            (self.favorites_page, FIF.HEART, "즐겨찾기"),
            (self.keyword_page, FIF.TAG, "키워드"),
            (self.stats_page, FIF.PIE_SINGLE, "통계"),
            (self.history_page, FIF.HISTORY, "알림 내역"),
            (self.log_page, FIF.COMMAND_PROMPT, "로그"),
        )
        for page, icon, title in navigation:
            self.addSubInterface(page, icon, title)
        for page, icon, title in (
            (self.settings_page, FIF.SETTING, "설정"),
            (self.update_page, FIF.UPDATE, "업데이트"),
        ):
            self.addSubInterface(
                page, icon, title, position=NavigationItemPosition.BOTTOM
            )
        self._nav_pages = [page for page, _icon, _title in navigation]

        self.monitor_page.listing_requested.connect(self.show_listing_detail)
        self.monitor_page.listings_requested.connect(self.show_listings_with)
        self.monitor_page.favorites_requested.connect(
            lambda: self.switchTo(self.favorites_page)
        )
        self.monitor_page.add_keyword_requested.connect(self.open_add_keyword)
        self.keyword_widget.view_listings_requested.connect(
            lambda keyword: self.show_listings_with({"keyword": keyword})
        )
        self.keyword_widget.keywords_changed.connect(self._refresh_home)
        self._refresh_home()

        self.stackedWidget.currentChanged.connect(self._on_nav_changed)
        self.update_page.attach_to_window()

        qconfig.themeChanged.connect(self._on_theme_changed)

    def _on_theme_changed(self, *_args) -> None:
        """글자색을 직접 지정한 표는 테마가 바뀌면 다시 그려야 한다."""
        sync_native_palette()
        self._mark_live_data_dirty(reason="theme")

    def show_listing_detail(self, listing_id: int) -> None:
        self.switchTo(self.listings_page)
        self.listings_widget.show_listing(listing_id)

    def show_listings_with(self, filters: dict) -> None:
        self.switchTo(self.listings_page)
        self.listings_widget.apply_filters(**filters)

    def create_header(self):
        """Fluent 타이틀바 정체성 (제목 + 아이콘). 커스텀 헤더 위젯은 두지 않는다."""
        self.setWindowTitle(f"중고거래 알리미 v{__version__}")
        self.setWindowIcon(get_app_icon())

    def _on_nav_changed(self, _index: int):
        self._refresh_page_on_enter()
        self._flush_live_data_refresh(force=False)

    def publish_status(self, text: str) -> None:
        monitor_page = getattr(self, "monitor_page", None)
        set_status = getattr(monitor_page, "set_status", None)
        if callable(set_status):
            set_status(text)


__all__ = ["UiSetupMixin", "preferred_window_size"]
