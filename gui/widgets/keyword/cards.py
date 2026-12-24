"""Keyword card widgets (Fluent CardWidget, no custom QSS)."""

from qfluentwidgets import (
    Action,
    CardWidget,
    RoundMenu,
    StrongBodyLabel,
    SwitchButton,
    TransparentToolButton,
)

from gui.market_format import PLATFORM_LABELS, format_won

from .common import *


class KeywordCard(CardWidget):
    """키워드 1개의 조건과 동작. 모든 동작은 이 카드의 키워드에 적용된다."""

    clicked = Signal(int)
    double_clicked = Signal(int)
    toggled = Signal(int, bool)
    view_requested = Signal(int)
    edit_requested = Signal(int)
    move_requested = Signal(int, int)  # index, -1 | +1
    delete_requested = Signal(int)

    def __init__(self, index: int, keyword: SearchKeyword, parent=None):
        super().__init__(parent)
        self.index = index
        self.keyword = keyword
        self.selected = False
        self.setup_ui()
        super().clicked.connect(lambda: self.clicked.emit(self.index))

    def setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setSpacing(8)
        layout.setContentsMargins(16, 12, 12, 12)

        texts = QVBoxLayout()
        texts.setSpacing(4)
        self.name_label = StrongBodyLabel(self.keyword.keyword, self)
        self.details_label = CaptionLabel(self._details_text(), self)
        self.market_label = CaptionLabel("", self)
        for label in (self.name_label, self.details_label, self.market_label):
            label.setWordWrap(True)
            texts.addWidget(label)
        layout.addLayout(texts, 1)

        name = self.keyword.keyword
        self.view_btn = PushButton("매물 보기", self)
        self.view_btn.setAccessibleName(f"{name} 매물 보기")
        self.view_btn.clicked.connect(lambda: self.view_requested.emit(self.index))
        layout.addWidget(self.view_btn)

        self.edit_btn = TransparentToolButton(FIF.EDIT, self)
        self.edit_btn.setToolTip("수정")
        self.edit_btn.setAccessibleName(f"{name} 수정")
        self.edit_btn.clicked.connect(lambda: self.edit_requested.emit(self.index))
        layout.addWidget(self.edit_btn)

        self.more_btn = TransparentToolButton(FIF.MORE, self)
        self.more_btn.setToolTip("순서 변경, 삭제")
        self.more_btn.setAccessibleName(f"{name} 더보기")
        self.more_btn.clicked.connect(self._show_more_menu)
        layout.addWidget(self.more_btn)

        self.switch = SwitchButton(self)
        self.switch.setOnText("켜짐")
        self.switch.setOffText("꺼짐")
        self.switch.setAccessibleName(f"{name} 모니터링")
        self.switch.setChecked(self.keyword.enabled)
        self.switch.checkedChanged.connect(
            lambda checked: self.toggled.emit(self.index, checked)
        )
        layout.addWidget(self.switch)

    def _show_more_menu(self) -> None:
        menu = RoundMenu(parent=self)
        for icon, text, handler in (
            (FIF.UP, "위로 이동", lambda: self.move_requested.emit(self.index, -1)),
            (FIF.DOWN, "아래로 이동", lambda: self.move_requested.emit(self.index, 1)),
            (FIF.DELETE, "삭제", lambda: self.delete_requested.emit(self.index)),
        ):
            action = Action(icon, text, menu)
            action.triggered.connect(handler)
            menu.addAction(action)
        menu.exec(self.more_btn.mapToGlobal(self.more_btn.rect().bottomLeft()))

    def _details_text(self) -> str:
        keyword = self.keyword
        parts = [", ".join(PLATFORM_LABELS.get(p, p) for p in keyword.platforms)]
        if keyword.min_price and keyword.max_price:
            parts.append(f"{keyword.min_price:,}~{keyword.max_price:,}원")
        elif keyword.min_price:
            parts.append(f"{keyword.min_price:,}원 이상")
        elif keyword.max_price:
            parts.append(f"{keyword.max_price:,}원 이하")
        if keyword.location:
            parts.append(str(keyword.location))
        if keyword.exclude_keywords:
            parts.append(f"제외어 {len(keyword.exclude_keywords)}개")
        if not keyword.notify_enabled:
            parts.append("알림 끔")
        return " / ".join(parts)

    def set_market_info(self, total: int, summary: dict | None) -> None:
        if not total:
            text = "아직 수집한 매물이 없습니다"
        elif summary:
            text = f"수집 {total:,}건, 중간 가격 {format_won(summary['median'])}"
        else:
            text = f"수집 {total:,}건"
        self.market_label.setText(text)
        self.view_btn.setEnabled(total > 0)

    def set_selected(self, selected: bool):
        self.selected = selected

    def mouseDoubleClickEvent(self, a0):
        self.double_clicked.emit(self.index)
        super().mouseDoubleClickEvent(a0)
