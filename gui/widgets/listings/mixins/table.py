# gui/listings_widget.py
"""All listings browser widget - Shows all scraped items"""

import logging
from typing import TYPE_CHECKING

from PySide6.QtCore import QItemSelectionModel, Qt, QTimer
from PySide6.QtGui import QIcon
from qfluentwidgets import FluentIcon as FIF

from gui.components.tables import text_item
from gui.fluent_theme import positive_color
from gui.market_format import (
    SIMILAR_PERCENT,
    format_db_time,
    market_diff_label,
    market_diff_percent,
    market_sentences,
    platform_label,
    relative_time,
    status_label,
)
from gui.thumbnails import LIST_EDGE, thumbnail_loader, thumbnail_url

from .ui import (
    COL_FOUND,
    COL_IMAGE,
    COL_KEYWORD,
    COL_LOCATION,
    COL_MARKET,
    COL_PLATFORM,
    COL_PRICE,
    COL_TITLE,
)

if TYPE_CHECKING:
    from gui.widgets.listings.browser import ListingsWidget

    _HostBase_ListingsTableMixin = ListingsWidget
else:
    _HostBase_ListingsTableMixin = object

logger = logging.getLogger(__name__)

ROLE_LISTING = Qt.ItemDataRole.UserRole
ROLE_ID = Qt.ItemDataRole.UserRole + 1


def _small_icon(icon: FIF) -> QIcon:
    """표의 아이콘 크기는 썸네일에 맞춰 크므로 표시용 아이콘은 16px로 고정한다."""
    return QIcon(icon.icon().pixmap(16, 16))


class ListingsTableMixin(_HostBase_ListingsTableMixin):
    """Table behavior."""

    def refresh_listings(self, force: bool = False):
        db = self._active_db()
        if not db:
            return
        try:
            self._sync_keyword_choices()
            filters = self.query_filters()
            self.total_count = db.count_market_listings(**filters)
            # 정리 등으로 매물이 줄어 현재 페이지가 사라졌으면 마지막 페이지로 간다.
            self.current_page = min(self.current_page, self._page_count() - 1)
            listings = db.search_market_listings(
                **filters,
                sort=self.current_sort,
                limit=self.page_size,
                offset=self.current_page * self.page_size,
            )
            references = [
                db.get_market_reference(
                    row.get("title") or "", row.get("keyword") or ""
                )
                for row in listings
            ]
        except Exception:
            logger.exception("매물 목록 조회 실패")
            self.count_label.setText(
                "매물을 불러오지 못했습니다. F5로 다시 시도하세요."
            )
            return

        signature = (listings, references)
        if force or signature != self._last_table_signature:
            self._fill_table(listings, references)
            self._last_table_signature = signature
        self._pending_refresh = False
        self._update_page_state()
        self._sync_detail()

    def _page_count(self) -> int:
        return max(1, (self.total_count + self.page_size - 1) // self.page_size)

    def _update_page_state(self) -> None:
        pages = self._page_count()
        self.page_label.setText(f"{self.current_page + 1} / {pages}")
        self.count_label.setText(f"{self.total_count:,}건")
        self.prev_btn.setEnabled(self.current_page > 0)
        self.next_btn.setEnabled(self.current_page < pages - 1)
        filtered = self.has_active_filters()
        self.reset_btn.setVisible(filtered)
        empty = self.total_count == 0
        if self.splitter.isHidden() != empty:
            self.splitter.setVisible(not empty)
            QTimer.singleShot(0, self, self._fit_splitter)
        self.empty_state.setVisible(empty and not filtered)
        self.no_match_state.setVisible(empty and filtered)

    def _fill_table(self, listings: list[dict], references: list[dict | None]) -> None:
        """행을 다시 채운다. 자동 새로고침 때문에 선택이 풀리지 않게 ID로 복원한다."""
        selected = set(self._selected_ids())
        self.table.blockSignals(True)
        try:
            self.table.clearSelection()
            self.table.setRowCount(len(listings))
            for row, listing in enumerate(listings):
                self._fill_row(row, listing, references[row])
            model = self.table.selectionModel()
            flags = (
                QItemSelectionModel.SelectionFlag.Select
                | QItemSelectionModel.SelectionFlag.Rows
            )
            for row, listing in enumerate(listings):
                if listing["id"] in selected:
                    model.select(self.table.model().index(row, 0), flags)
        finally:
            self.table.blockSignals(False)
        self.table.updateSelectedRows()
        self._load_visible_thumbnails()
        self._thumbnail_timer.start()

    def _load_visible_thumbnails(self) -> None:
        """보이는 행의 썸네일만 받는다."""
        if not self.table.isVisible():
            return
        first = max(0, self.table.rowAt(0))
        last = self.table.rowAt(self.table.viewport().height() - 1)
        last = self.table.rowCount() - 1 if last < 0 else last
        for row in range(first, last + 1):
            image_item = self.table.item(row, COL_IMAGE)
            data_item = self.table.item(row, COL_PLATFORM)
            if (
                image_item is None
                or data_item is None
                or not image_item.icon().isNull()
            ):
                continue
            listing = data_item.data(ROLE_LISTING) or {}
            url = thumbnail_url(listing.get("thumbnail"), LIST_EDGE)
            pixmap = thumbnail_loader().get(url) if url else None
            if pixmap is not None:
                image_item.setIcon(QIcon(pixmap))

    def _fill_row(self, row: int, listing: dict, reference: dict | None) -> None:
        self.table.setItem(row, COL_IMAGE, text_item(""))
        platform = text_item(platform_label(listing.get("platform")))
        platform.setData(ROLE_LISTING, listing)
        platform.setData(ROLE_ID, listing["id"])
        self.table.setItem(row, COL_PLATFORM, platform)

        title = str(listing.get("title") or "제목 없음")
        status = listing.get("sale_status")
        prefix = f"[{status_label(status)}] " if status in {"reserved", "sold"} else ""
        title_item = text_item(prefix + title, tooltip=prefix + title)
        if listing.get("is_favorite"):
            title_item.setIcon(_small_icon(FIF.HEART))
        self.table.setItem(row, COL_TITLE, title_item)

        price_item = text_item(listing.get("price") or "-", right=True)
        if listing.get("price_dropped"):
            price_item.setIcon(_small_icon(FIF.DOWN))
            price_item.setToolTip(
                f"{relative_time(listing.get('price_changed_at'))} "
                f"{listing.get('previous_price')}에서 내렸습니다"
            )
        self.table.setItem(row, COL_PRICE, price_item)

        price = listing.get("price_numeric")
        percent = market_diff_percent(price, reference)
        market_item = text_item(market_diff_label(percent), right=True)
        market_item.setToolTip(
            "\n".join(
                market_sentences(price, listing.get("keyword") or "", reference)
            ).strip()
        )
        if percent is not None and percent < -SIMILAR_PERCENT:
            market_item.setForeground(positive_color())
        self.table.setItem(row, COL_MARKET, market_item)

        self.table.setItem(row, COL_LOCATION, text_item(listing.get("location") or "-"))
        self.table.setItem(row, COL_KEYWORD, text_item(listing.get("keyword") or "-"))
        found = listing.get("created_at")
        self.table.setItem(
            row,
            COL_FOUND,
            text_item(relative_time(found), tooltip=format_db_time(found)),
        )

    def _on_thumbnail_ready(self, _url: str) -> None:
        if self.isVisible() and not self._thumbnail_timer.isActive():
            self._thumbnail_timer.start()

    def _selected_rows(self) -> list[int]:
        model = self.table.selectionModel()
        return sorted(index.row() for index in model.selectedRows()) if model else []

    def _selected_ids(self) -> list[int]:
        items = (self.table.item(row, COL_PLATFORM) for row in self._selected_rows())
        return [item.data(ROLE_ID) for item in items if item is not None]

    def _on_selection_changed(self) -> None:
        self._focused_id = None
        self._sync_detail()

    def _sync_detail(self) -> None:
        """상세 패널을 마지막 선택(또는 다른 페이지에서 지정한 매물)에 맞춘다."""
        ids = self._selected_ids()
        self.compare_btn.setEnabled(2 <= len(ids) <= 5)
        current = self.table.item(self.table.currentRow(), COL_PLATFORM)
        current_id = current.data(ROLE_ID) if current is not None else None
        if ids:
            target = current_id if current_id in ids else ids[0]
        else:
            target = self._focused_id
        db = self._active_db()
        listing = db.get_listing_by_id(target) if db and target else None
        if db is None or listing is None:
            self.detail.clear()
            self._sync_detail_visibility()
            return
        note = db.get_listing_note(target) or {}
        self.detail.show_listing(
            listing,
            summary=db.get_market_reference(
                listing.get("title") or "", listing.get("keyword") or ""
            ),
            history=db.get_listing_price_history(target),
            note=str(note.get("note") or ""),
            tags=db.get_auto_tags(target),
            is_favorite=db.is_favorite(target),
        )
        self._sync_detail_visibility()

    def show_listing(self, listing_id: int) -> None:
        """다른 페이지에서 고른 매물을 연다. 현재 목록에 없으면 상세만 보여 준다."""
        self.reset_filters()
        for row in range(self.table.rowCount()):
            item = self.table.item(row, COL_PLATFORM)
            if item is not None and item.data(ROLE_ID) == listing_id:
                self.table.setCurrentCell(row, COL_TITLE)
                self.table.selectRow(row)
                self.table.scrollToItem(item)
                return
        self.table.clearSelection()
        self._focused_id = listing_id
        self._sync_detail()

    def prev_page(self):
        if self.current_page > 0:
            self.current_page -= 1
            self._go_to_page()

    def next_page(self):
        if self.current_page < self._page_count() - 1:
            self.current_page += 1
            self._go_to_page()

    def _go_to_page(self) -> None:
        self.table.clearSelection()
        self.refresh_listings(force=True)
        self.table.scrollToTop()
