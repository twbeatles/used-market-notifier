"""공용 표: 테마를 따르는 Fluent TableWidget과 정렬 키를 가진 셀."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHeaderView, QTableWidget, QTableWidgetItem
from qfluentwidgets import TableWidget, setCustomStyleSheet

from gui.design_tokens import TABLE_ROW_MIN_HEIGHT

ALIGN_LEFT = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
ALIGN_RIGHT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
HEADER_HEIGHT = 36
# 기본 여백(16px)은 좁은 열에서 글자를 잘라낸다. 머리글과 셀의 시작점도 맞춘다.
_CELL_QSS = """
QTableView { border-radius: 8px; }
QTableView::item { padding-left: 10px; padding-right: 10px; }
QHeaderView::section { padding-left: 12px; padding-right: 12px; }
"""


class SortItem(QTableWidgetItem):
    """표시 글자와 별개의 값으로 정렬하는 셀 (가격, 시각)."""

    def __init__(self, text: str, sort_key: Any = None):
        super().__init__(text)
        self.sort_key = text if sort_key is None else sort_key

    def __lt__(self, other: QTableWidgetItem) -> bool:
        if isinstance(other, SortItem):
            try:
                return bool(self.sort_key < other.sort_key)
            except TypeError:
                return str(self.sort_key) < str(other.sort_key)
        return super().__lt__(other)


def text_item(
    text: object, *, sort_key: Any = None, right: bool = False, tooltip: str = ""
) -> SortItem:
    item = SortItem(str(text if text is not None else ""), sort_key)
    item.setTextAlignment(ALIGN_RIGHT if right else ALIGN_LEFT)
    if tooltip:
        item.setToolTip(tooltip)
    return item


def create_table(
    headers: Sequence[str],
    *,
    stretch: int,
    widths: Mapping[int, int] | None = None,
    right_aligned: Sequence[int] = (),
    parent=None,
) -> TableWidget:
    table = TableWidget(parent)
    table.setColumnCount(len(headers))
    for column, title in enumerate(headers):
        header_item = QTableWidgetItem(title)
        header_item.setTextAlignment(
            ALIGN_RIGHT if column in right_aligned else ALIGN_LEFT
        )
        table.setHorizontalHeaderItem(column, header_item)
    table.setBorderVisible(True)
    # setBorderRadius()는 사용자 스타일을 통째로 바꾸므로 모서리도 여기서 함께 준다.
    setCustomStyleSheet(table, _CELL_QSS, _CELL_QSS)
    table.setAlternatingRowColors(True)
    table.setWordWrap(False)
    table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    header = table.horizontalHeader()
    header.setFixedHeight(HEADER_HEIGHT)
    header.setHighlightSections(False)
    header.setSectionResizeMode(stretch, QHeaderView.ResizeMode.Stretch)
    for column, width in (widths or {}).items():
        table.setColumnWidth(column, width)
    rows = table.verticalHeader()
    rows.setVisible(False)
    rows.setDefaultSectionSize(TABLE_ROW_MIN_HEIGHT)
    return table


__all__ = ["HEADER_HEIGHT", "SortItem", "create_table", "text_item"]
