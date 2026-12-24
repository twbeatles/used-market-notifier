# gui/listings_widget.py
"""All listings browser widget - Shows all scraped items"""

from typing import TYPE_CHECKING

from PySide6.QtWidgets import QMessageBox
from qfluentwidgets import Action, RoundMenu
from qfluentwidgets import FluentIcon as FIF

from gui.feedback import notify
from gui.market_format import platform_label

from ....link_utils import open_external_url
from .table import ROLE_ID

if TYPE_CHECKING:
    from gui.widgets.listings.browser import ListingsWidget

    _HostBase_ListingsActionsMixin = ListingsWidget
else:
    _HostBase_ListingsActionsMixin = object


class ListingsActionsMixin(_HostBase_ListingsActionsMixin):
    """Actions behavior."""

    def on_row_double_click(self, row, col):
        _ = col
        item = self.table.item(row, 0)
        if item is not None:
            self._open_listing(item.data(ROLE_ID))

    def _listing(self, listing_id: int | None) -> dict | None:
        db = self._active_db()
        return db.get_listing_by_id(listing_id) if db and listing_id else None

    def _open_listing(self, listing_id: int | None) -> None:
        listing = self._listing(listing_id)
        if listing and listing.get("url"):
            open_external_url(self, self.engine, listing["url"], listing.get("title"))

    def show_context_menu(self, pos):
        row = self.table.rowAt(pos.y())
        item = self.table.item(row, 0) if row >= 0 else None
        if item is None:
            return
        listing_id = item.data(ROLE_ID)
        listing = self._listing(listing_id)
        db = self._active_db()
        if listing is None or db is None:
            return

        menu = RoundMenu(parent=self)
        entries = (
            ("매물 페이지 열기", FIF.LINK, self._open_listing),
            (
                "즐겨찾기 해제" if db.is_favorite(listing_id) else "즐겨찾기 추가",
                FIF.HEART,
                self._toggle_favorite,
            ),
            ("메모", FIF.EDIT, self._edit_note),
            ("문의 문구 만들기", FIF.CHAT, self._show_message_dialog),
        )
        for text, icon, handler in entries:
            action = Action(icon, text, menu)
            action.triggered.connect(
                lambda _checked=False, run=handler: run(listing_id)
            )
            menu.addAction(action)
        if listing.get("seller"):
            menu.addSeparator()
            block = Action(FIF.REMOVE_FROM, "판매자 차단", menu)
            block.triggered.connect(lambda: self._block_seller(listing_id))
            menu.addAction(block)
        menu.exec(self.table.viewport().mapToGlobal(pos))

    # -- 상세 패널에 보이는 매물에 적용 ------------------------------------------
    def _open_detail(self) -> None:
        self._open_listing(self.detail.listing_id)

    def _toggle_detail_favorite(self) -> None:
        self._toggle_favorite(self.detail.listing_id)

    def _note_detail(self) -> None:
        self._edit_note(self.detail.listing_id)

    def _message_detail(self) -> None:
        self._show_message_dialog(self.detail.listing_id)

    def _block_detail_seller(self) -> None:
        self._block_seller(self.detail.listing_id)

    # -- 동작 -------------------------------------------------------------------
    def _toggle_favorite(self, listing_id: int | None) -> None:
        db = self._active_db()
        if not db or not listing_id:
            return
        details = db.get_favorite_details(listing_id)
        if details is None:
            if db.add_favorite(listing_id):
                notify(
                    self, "즐겨찾기에 추가했습니다", "목표가는 즐겨찾기에서 정합니다."
                )
        else:
            if details.get("notes") or details.get("target_price"):
                answer = QMessageBox.question(
                    self,
                    "즐겨찾기 해제",
                    "이 즐겨찾기의 목표가와 메모도 함께 지워집니다. 해제할까요?",
                )
                if answer != QMessageBox.StandardButton.Yes:
                    return
            db.remove_favorite(listing_id)
            notify(self, "즐겨찾기에서 해제했습니다", level="info")
        self.refresh_listings(force=True)

    def _edit_note(self, listing_id: int | None) -> None:
        from gui.note_dialog import NoteDialog

        db = self._active_db()
        if not db or not listing_id:
            return
        existing = db.get_listing_note(listing_id) or {}
        dialog = NoteDialog(
            existing.get("note") or "",
            existing.get("status_tag") or "interested",
            self,
        )
        if dialog.exec():
            db.add_listing_note(listing_id, dialog.get_note(), dialog.get_status_tag())
            notify(self, "메모를 저장했습니다")
            self._sync_detail()

    def _block_seller(self, listing_id: int | None) -> None:
        db = self._active_db()
        listing = self._listing(listing_id)
        if db is None or listing is None or not listing.get("seller"):
            return
        seller, platform = listing["seller"], listing["platform"]
        answer = QMessageBox.question(
            self,
            "판매자 차단",
            f"{platform_label(platform)} 판매자 '{seller}'을(를) 차단할까요?\n"
            "앞으로 이 판매자의 매물은 알림에서 제외됩니다. "
            "설정 > 차단 판매자에서 해제할 수 있습니다.",
        )
        if answer == QMessageBox.StandardButton.Yes:
            db.add_seller_filter(seller, platform, is_blocked=True)
            notify(self, "판매자를 차단했습니다", seller)

    def _compare_selected(self):
        """Open compare dialog with selected listings"""
        listings = [
            listing
            for listing in (self._listing(item) for item in self._selected_ids())
            if listing
        ]
        if not 2 <= len(listings) <= 5:
            notify(
                self,
                "매물을 2~5개 선택하세요",
                "Ctrl+클릭으로 여러 개를 고를 수 있습니다.",
                level="info",
            )
            return
        from gui.compare_dialog import CompareDialog

        CompareDialog(listings, self).exec()

    def _show_export_dialog(self):
        """Show export dialog with current filters"""
        db = self._active_db()
        if not db:
            QMessageBox.warning(self, "알림", "데이터베이스에 연결되지 않았습니다.")
            return

        from gui.export_dialog import ExportDialog

        current_filters = {**self.query_filters(), "include_sold": True}

        dialog = ExportDialog(db, current_filters, self)
        dialog.exec()

    def _show_message_dialog(self, listing_id: int | None) -> None:
        """Show message dialog for a listing"""
        db = self._active_db()
        listing = self._listing(listing_id)
        if db is None or listing is None:
            return

        from gui.message_dialog import MessageDialog
        from settings_manager import SettingsManager

        # Get target price from favorites if available
        target_price = None
        if db.is_favorite(listing_id):
            fav_details = db.get_favorite_details(listing_id)
            if fav_details:
                target_price_raw = fav_details.get("target_price")
                target_price = (
                    target_price_raw if isinstance(target_price_raw, int) else None
                )

        # Load custom message templates from settings (if available)
        custom_templates = None
        try:
            if self.engine and hasattr(self.engine, "settings"):
                custom_templates = getattr(
                    self.engine.settings.settings, "message_templates", None
                )
            if custom_templates is None:
                custom_templates = SettingsManager().settings.message_templates
        except Exception:
            custom_templates = None

        dialog = MessageDialog(
            listing, target_price, custom_templates=custom_templates, parent=self
        )
        dialog.exec()
