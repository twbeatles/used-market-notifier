"""Favorites management widget"""

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt

from gui.components.tables import text_item
from gui.fluent_theme import positive_color
from gui.market_format import (
    format_db_time,
    platform_label,
    relative_time,
    status_label,
)

from .ui import COL_TITLE

if TYPE_CHECKING:
    from gui.widgets.favorites.widget import FavoritesWidget

    _HostBase_FavoritesCoreMixin = FavoritesWidget
else:
    _HostBase_FavoritesCoreMixin = object


class FavoritesCoreMixin(_HostBase_FavoritesCoreMixin):
    """Core behavior."""

    def __init__(self, engine, parent=None):
        super().__init__(parent)
        self.engine = engine
        self.db = engine.db
        self.setup_ui()

    def set_engine(self, engine):
        """Set or update the monitor engine (and DB reference)."""
        self.engine = engine
        self.db = engine.db if engine else None
        self.refresh_list()

    def refresh_list(self):
        favorites = self.db.get_favorites() if self.db is not None else []
        selected = self._row_data(self.table.currentRow())
        selected_id = selected["listing_id"] if selected else None

        # 정렬을 켠 채 셀을 넣으면 행이 움직여 내용이 섞인다.
        self.table.setSortingEnabled(False)
        self.table.clearSelection()
        self.table.setRowCount(len(favorites))
        for row, item in enumerate(favorites):
            self._fill_row(row, item)
        self.table.setSortingEnabled(True)

        for row in range(self.table.rowCount()):
            data = self._row_data(row)
            if data and data["listing_id"] == selected_id:
                self.table.selectRow(row)
                break

        self.count_label.setText(f"{len(favorites):,}건")
        self.table.setVisible(bool(favorites))
        self.empty_state.setVisible(not favorites)
        self._sync_actions()

    def _row_data(self, row: int) -> dict | None:
        item = self.table.item(row, COL_TITLE) if row >= 0 else None
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else None

    def _fill_row(self, row: int, item: dict) -> None:
        price = item.get("price_numeric") or 0
        target = item.get("target_price") or 0
        reached = bool(target and price and price <= target)
        status = item.get("sale_status")
        prefix = f"[{status_label(status)}] " if status in {"reserved", "sold"} else ""
        title = prefix + str(item.get("title") or "제목 없음")
        title_item = text_item(title, tooltip=title)
        title_item.setData(Qt.ItemDataRole.UserRole, item)
        target_text = f"{target:,}원" if target else "-"
        target_item = text_item(
            f"{target_text} 도달" if reached else target_text,
            sort_key=target,
            right=True,
        )
        if reached:
            target_item.setForeground(positive_color())
        added = item.get("fav_added_at")
        notes = str(item.get("notes") or "")
        cells = (
            text_item(platform_label(item.get("platform"))),
            title_item,
            text_item(item.get("price") or "-", sort_key=price, right=True),
            target_item,
            text_item(notes, tooltip=notes),
            text_item(
                relative_time(added),
                sort_key=str(added or ""),
                tooltip=format_db_time(added),
            ),
        )
        for column, cell in enumerate(cells):
            self.table.setItem(row, column, cell)
