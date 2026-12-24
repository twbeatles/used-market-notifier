"""Favorites management widget"""

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt

# gui/favorites_widget.py
from PySide6.QtWidgets import QHBoxLayout, QTableWidget, QVBoxLayout
from qfluentwidgets import CaptionLabel, PushButton, SubtitleLabel
from qfluentwidgets import FluentIcon as FIF

from gui.components.tables import create_table
from gui.design_tokens import DEFAULT_SPACING, PAGE_MARGIN
from gui.loading_spinner import EmptyStateWidget

if TYPE_CHECKING:
    from gui.widgets.favorites.widget import FavoritesWidget

    _HostBase_FavoritesUiMixin = FavoritesWidget
else:
    _HostBase_FavoritesUiMixin = object

COL_PLATFORM, COL_TITLE, COL_PRICE, COL_TARGET, COL_NOTES, COL_ADDED = range(6)
# 이보다 좁으면 플랫폼·메모·추가한 때를 숨겨 제목 폭을 지킨다.
NARROW_WIDTH = 760


class FavoritesUiMixin(_HostBase_FavoritesUiMixin):
    """Ui behavior."""

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(PAGE_MARGIN, PAGE_MARGIN, PAGE_MARGIN, PAGE_MARGIN)
        layout.setSpacing(DEFAULT_SPACING)

        header_layout = QHBoxLayout()
        header_layout.setSpacing(DEFAULT_SPACING)
        header_layout.addWidget(SubtitleLabel("즐겨찾기", self))
        self.count_label = CaptionLabel("0건", self)
        header_layout.addWidget(self.count_label)
        header_layout.addStretch()

        self.open_btn = PushButton("매물 페이지 열기", self)
        self.open_btn.clicked.connect(lambda: self.open_link(self.table.currentRow()))
        self.edit_btn = PushButton("목표가·메모 수정", self)
        self.edit_btn.clicked.connect(
            lambda: self.edit_favorite(self.table.currentRow())
        )
        self.delete_btn = PushButton("삭제", self)
        self.delete_btn.clicked.connect(
            lambda: self.delete_favorite(self.table.currentRow())
        )
        for button in (self.open_btn, self.edit_btn, self.delete_btn):
            header_layout.addWidget(button)
        layout.addLayout(header_layout)

        self.table = create_table(
            ["플랫폼", "제목", "가격", "목표가", "메모", "추가한 때"],
            stretch=COL_TITLE,
            widths={
                COL_PLATFORM: 84,
                COL_PRICE: 116,
                COL_TARGET: 170,
                COL_NOTES: 160,
                COL_ADDED: 100,
            },
            right_aligned=(COL_PRICE, COL_TARGET),
            parent=self,
        )
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setSortingEnabled(True)
        self.table.horizontalHeader().setSortIndicator(
            COL_ADDED, Qt.SortOrder.DescendingOrder
        )
        self.table.itemSelectionChanged.connect(self._sync_actions)
        layout.addWidget(self.table, 1)

        self.empty_state = EmptyStateWidget(
            icon=FIF.HEART,
            title="즐겨찾기가 비어 있습니다",
            message="매물 화면에서 매물을 고르고 '즐겨찾기 추가'를 누르세요.\n"
            "목표가를 정해 두면 그 가격 이하로 내려왔을 때 표시해 드립니다.",
            parent=self,
        )
        self.empty_state.hide()
        layout.addWidget(self.empty_state, 1)

        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.show_context_menu)
        self.table.cellDoubleClicked.connect(self.on_double_click)

        self.refresh_list()

    def _sync_actions(self) -> None:
        has_row = bool(self.table.selectedItems())
        for button in (self.open_btn, self.edit_btn, self.delete_btn):
            button.setEnabled(has_row)

    def resizeEvent(self, a0):
        super().resizeEvent(a0)
        narrow = self.width() < NARROW_WIDTH
        for column in (COL_PLATFORM, COL_NOTES, COL_ADDED):
            self.table.setColumnHidden(column, narrow)
