# gui/listings_widget.py
"""All listings browser widget - Shows all scraped items"""

import logging
from typing import TYPE_CHECKING

from PySide6.QtCore import QTimer

if TYPE_CHECKING:
    from gui.widgets.listings.browser import ListingsWidget

    _HostBase_ListingsCoreMixin = ListingsWidget
else:
    _HostBase_ListingsCoreMixin = object


logger = logging.getLogger(__name__)


class ListingsCoreMixin(_HostBase_ListingsCoreMixin):
    """Core behavior."""

    def __init__(self, engine=None, parent=None):
        super().__init__(parent)
        self.engine = engine
        self._standalone_db = None  # For accessing DB without engine running
        self.current_page = 0
        self.page_size = 50
        self.total_count = 0
        self.current_platform = "all"
        self.current_status = "all"
        self.current_keyword = "all"
        self.current_sort = "newest"
        self.price_drop_only = False
        self.search_text = ""
        self._keyword_choices: list[str] = []
        self._focused_id: int | None = None
        self._pending_refresh = False
        self._last_table_signature = None

        self.setup_ui()

        # Auto refresh timer
        self.refresh_timer = QTimer()
        self.refresh_timer.timeout.connect(self._on_refresh_timer)
        self.refresh_timer.start(60000)  # Refresh every minute

        # Search debounce timer
        self.search_timer = QTimer(self)
        self.search_timer.setSingleShot(True)
        self.search_timer.timeout.connect(self._do_search)

        # Try to load existing data on startup
        QTimer.singleShot(200, self._load_initial_listings)

        # Setup keyboard shortcuts
        self._setup_shortcuts()

    def _active_db(self):
        if self.engine and hasattr(self.engine, "db"):
            return self.engine.db
        return self._standalone_db

    def _load_initial_listings(self):
        """모니터링을 시작하기 전에도 저장된 매물을 보여 준다."""
        if not self.engine:
            try:
                from db import DatabaseManager
                from settings_manager import SettingsManager

                settings = SettingsManager()
                self._standalone_db = DatabaseManager(settings.settings.db_path)
            except Exception:
                logger.exception("매물 DB를 열지 못했습니다")
                return
        self.refresh_listings(force=True)

    def set_engine(self, engine):
        """Set or update the monitor engine"""
        self.engine = engine
        self._standalone_db = None  # Use engine's DB instead
        self.refresh_listings(force=True)

    def _on_refresh_timer(self):
        if not self.isVisible():
            self._pending_refresh = True
            return
        self.refresh_listings()

    def showEvent(self, a0):
        super().showEvent(a0)
        if self._pending_refresh:
            self.refresh_listings(force=True)

    def closeEvent(self, a0):
        """Clean up resources on close"""
        # Stop refresh timer
        if hasattr(self, "refresh_timer"):
            self.refresh_timer.stop()

        # Close standalone database connection to prevent memory leak
        if self._standalone_db:
            try:
                self._standalone_db.close()
                self._standalone_db = None
            except Exception:
                pass

        super().closeEvent(a0)
