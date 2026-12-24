"""Favorites management widget"""

from typing import TYPE_CHECKING

# gui/favorites_widget.py
from PySide6.QtWidgets import QDialog, QMenu, QMessageBox

from ....link_utils import open_external_url
from ..edit_dialog import FavoritesEditDialog
from .ui import COL_NOTES, COL_TARGET

if TYPE_CHECKING:
    from gui.widgets.favorites.widget import FavoritesWidget

    _HostBase_FavoritesActionsMixin = FavoritesWidget
else:
    _HostBase_FavoritesActionsMixin = object


class FavoritesActionsMixin(_HostBase_FavoritesActionsMixin):
    """Actions behavior."""

    def open_link(self, row):
        data = self._row_data(row)
        if data:
            open_external_url(self, self.engine, data.get("url"), data.get("title"))

    def on_double_click(self, row, col):
        if col in (COL_TARGET, COL_NOTES):
            self.edit_favorite(row)
        else:
            self.open_link(row)

    def show_context_menu(self, pos):
        row = self.table.rowAt(pos.y())
        if row < 0:
            return

        menu = QMenu(self)
        open_action = menu.addAction("매물 페이지 열기")
        edit_action = menu.addAction("목표가·메모 수정")
        delete_action = menu.addAction("삭제")

        viewport = self.table.viewport()
        if viewport is None:
            return
        action = menu.exec(viewport.mapToGlobal(pos))

        if action == open_action:
            self.open_link(row)
        elif action == edit_action:
            self.edit_favorite(row)
        elif action == delete_action:
            self.delete_favorite(row)

    def edit_favorite(self, row):
        data = self._row_data(row)
        if not data or self.db is None:
            return
        dialog = FavoritesEditDialog(
            str(data.get("notes") or ""), data.get("target_price"), self
        )
        if dialog.exec() == QDialog.DialogCode.Accepted:
            values = dialog.get_data()
            self.db.update_favorite(
                int(data["listing_id"]), values["notes"], values["target_price"]
            )
            self.refresh_list()

    def delete_favorite(self, row):
        data = self._row_data(row)
        if not data or self.db is None:
            return
        confirm = QMessageBox.question(
            self,
            "즐겨찾기 삭제",
            f"'{data.get('title')}'을(를) 즐겨찾기에서 삭제할까요?\n"
            "목표가와 메모도 함께 지워집니다.",
        )
        if confirm == QMessageBox.StandardButton.Yes:
            self.db.remove_favorite(int(data["listing_id"]))
            self.refresh_list()
