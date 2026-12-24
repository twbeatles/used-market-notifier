# gui/listings_widget.py
"""All listings browser widget - Shows all scraped items"""

from typing import TYPE_CHECKING, Any

from constants import SEARCH_DEBOUNCE_MS

if TYPE_CHECKING:
    from gui.widgets.listings.browser import ListingsWidget

    _HostBase_ListingsFiltersMixin = ListingsWidget
else:
    _HostBase_ListingsFiltersMixin = object


def _select_data(combo, value: str) -> None:
    index = combo.findData(value)
    combo.setCurrentIndex(index if index >= 0 else 0)


class ListingsFiltersMixin(_HostBase_ListingsFiltersMixin):
    """Filters behavior."""

    def on_search_changed(self, text):
        self.search_text = text.strip()
        self.current_page = 0
        self.search_timer.start(SEARCH_DEBOUNCE_MS)

    def _do_search(self):
        """Actually perform the search after debounce"""
        self.refresh_listings(force=True)

    def _on_filter_changed(self, *_args) -> None:
        self.current_platform = self.platform_combo.currentData() or "all"
        self.current_status = self.status_combo.currentData() or "all"
        self.current_keyword = self.keyword_combo.currentData() or "all"
        self.current_sort = self.sort_combo.currentData() or "newest"
        self.price_drop_only = self.drop_check.isChecked()
        self.current_page = 0
        self.refresh_listings(force=True)

    def query_filters(self) -> dict[str, Any]:
        """화면의 조건을 조회 인자로 바꾼다. 목록·건수·내보내기가 함께 쓴다."""

        def selected(value: str) -> str | None:
            return None if value == "all" else value

        return {
            "platform": selected(self.current_platform),
            "status": selected(self.current_status),
            "keyword": selected(self.current_keyword),
            "search": self.search_text or None,
            "price_drop_only": self.price_drop_only,
        }

    def has_active_filters(self) -> bool:
        return any(self.query_filters().values())

    def apply_filters(
        self,
        *,
        platform: str = "all",
        status: str = "all",
        keyword: str = "all",
        search: str = "",
        price_drop_only: bool = False,
        sort: str = "newest",
    ) -> None:
        """조건 전체를 한 번에 바꾸고 한 번만 조회한다 (다른 페이지에서 이동할 때도 사용)."""
        controls = (
            self.search_input,
            self.platform_combo,
            self.status_combo,
            self.keyword_combo,
            self.sort_combo,
            self.drop_check,
        )
        self._sync_keyword_choices(ensure=keyword)
        for control in controls:
            control.blockSignals(True)
        try:
            self.search_input.setText(search)
            _select_data(self.platform_combo, platform)
            _select_data(self.status_combo, status)
            _select_data(self.keyword_combo, keyword)
            _select_data(self.sort_combo, sort)
            self.drop_check.setChecked(price_drop_only)
        finally:
            for control in controls:
                control.blockSignals(False)
        self.search_timer.stop()
        self.search_text = search.strip()
        self._focused_id = None
        self._on_filter_changed()

    def reset_filters(self) -> None:
        self.apply_filters()

    def _sync_keyword_choices(self, ensure: str = "all") -> None:
        """수집된 키워드로 선택 목록을 맞춘다. 현재 선택은 유지한다."""
        db = self._active_db()
        keywords = [k for k in db.get_listings_by_keyword() if k] if db else []
        for needed in (self.current_keyword, ensure):
            if needed != "all" and needed not in keywords:
                keywords.append(needed)
        if keywords == self._keyword_choices:
            return
        self._keyword_choices = keywords
        self.keyword_combo.blockSignals(True)
        try:
            self.keyword_combo.clear()
            self.keyword_combo.addItem("모든 키워드", userData="all")
            for keyword in keywords:
                self.keyword_combo.addItem(keyword, userData=keyword)
            _select_data(self.keyword_combo, self.current_keyword)
        finally:
            self.keyword_combo.blockSignals(False)
