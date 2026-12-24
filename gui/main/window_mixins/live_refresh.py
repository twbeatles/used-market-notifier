# pyright: reportAttributeAccessIssue=false
"""Coalesced live-data refresh for the pages that show collected data."""

import logging

from PySide6.QtWidgets import QWidget

logger = logging.getLogger(__name__)


class LiveRefreshMixin(QWidget):
    """Marks live data dirty and flushes it for the visible page."""

    def _refresh_home(self) -> None:
        self.monitor_page.refresh_home(self.db, self.settings_manager.settings)

    def _mark_live_data_dirty(self, reason: str = ""):
        for key in self._live_data_dirty:
            self._live_data_dirty[key] = True
        self._ui_refresh_request_count += 1
        if self._ui_refresh_request_count % 20 == 0:
            logger.debug(
                "UI refresh requests=%s, reason=%s",
                self._ui_refresh_request_count,
                reason or "event",
            )
        if not self._ui_refresh_timer.isActive():
            self._ui_refresh_timer.start(400)

    def _flush_live_data_refresh(self, force: bool = False):
        current = self.stackedWidget.currentWidget()
        targets = (
            (
                "listings",
                self.listings_page,
                lambda: self.listings_widget.refresh_listings(force=True),
            ),
            (
                "stats",
                self.stats_page,
                lambda: self.stats_widget.refresh_stats(force=True),
            ),
            ("home", self.monitor_page, self._refresh_home),
            ("favorites", self.favorites_page, self.favorites_widget.refresh_list),
        )
        for key, page, refresh in targets:
            if not self._live_data_dirty.get(key) or not (force or current is page):
                continue
            try:
                refresh()
                self._live_data_dirty[key] = False
            except Exception:
                logger.exception("화면 갱신 실패: %s", key)

    def _refresh_page_on_enter(self) -> None:
        """다른 화면에서 바꾼 내용(즐겨찾기, 메모, 키워드)을 들어올 때 반영한다."""
        current = self.stackedWidget.currentWidget()
        if current is self.monitor_page:
            self._live_data_dirty["home"] = True
        elif current is self.favorites_page:
            self._live_data_dirty["favorites"] = True
        elif current is self.listings_page:
            self._live_data_dirty["listings"] = True
        elif current is self.keyword_page:
            self.keyword_widget.refresh_market_info()
        elif current is self.history_page:
            self.history_widget.refresh_list()

    def _on_tab_changed(self, index: int):
        self._flush_live_data_refresh(force=False)

    def refresh_current_tab(self):
        """Refresh data in current page"""
        current = self.stackedWidget.currentWidget()
        if current is self.monitor_page:
            self._refresh_home()
            return
        content = getattr(current, "content", current)
        for name, kwargs in (
            ("refresh_listings", {"force": True}),
            ("refresh_stats", {"force": True}),
            ("refresh_list", {}),
            ("refresh", {}),
        ):
            refresh = getattr(content, name, None)
            if callable(refresh):
                refresh(**kwargs)
                return


__all__ = ["LiveRefreshMixin"]
