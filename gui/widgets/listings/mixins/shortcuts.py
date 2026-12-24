# gui/listings_widget.py
"""All listings browser widget - Shows all scraped items"""

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut

if TYPE_CHECKING:
    from gui.widgets.listings.browser import ListingsWidget

    _HostBase_ListingsShortcutsMixin = ListingsWidget
else:
    _HostBase_ListingsShortcutsMixin = object


class ListingsShortcutsMixin(_HostBase_ListingsShortcutsMixin):
    """Shortcuts behavior."""

    def _setup_shortcuts(self):
        """목록에 포커스가 있을 때만 동작하는 단축키.

        Ctrl+F는 메인 창이 등록한다. 여기서 또 등록하면 Qt가 모호한 단축키로
        보고 둘 다 실행하지 않는다.
        """
        for keys, handler in (
            (Qt.Key.Key_Return, self._open_detail),
            (Qt.Key.Key_Enter, self._open_detail),
            (Qt.Key.Key_F, self._toggle_detail_favorite),
        ):
            shortcut = QShortcut(QKeySequence(keys), self.table)
            shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            shortcut.activated.connect(handler)

    def _focus_search(self):
        self.search_input.setFocus()
        self.search_input.selectAll()
