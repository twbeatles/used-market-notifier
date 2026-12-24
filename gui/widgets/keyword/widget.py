"""Keyword manager widget."""

from gui.fluent_theme import make_scroll_area_seamless

from .cards import KeywordCard
from .common import *
from .dialog import KeywordEditDialog


class KeywordManagerWidget(QWidget):
    """Modern card-based keyword manager"""

    keywords_changed = Signal()
    view_listings_requested = Signal(str)

    def __init__(self, settings_manager, parent=None, db=None):
        super().__init__(parent)
        self.settings = settings_manager
        self.db = db
        self.selected_index = -1
        self.cards = []
        self.setup_ui()
        self.refresh_list()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(8)

        # Header
        header_layout = QHBoxLayout()

        header_layout.addWidget(SubtitleLabel("검색 키워드", self))
        self.count_badge = CaptionLabel("0개", self)
        header_layout.addWidget(self.count_badge)

        header_layout.addStretch()

        add_btn = PrimaryPushButton("새 키워드", self)
        add_btn.setMinimumWidth(120)
        add_btn.setToolTip("새로운 검색 키워드를 추가합니다")
        add_btn.clicked.connect(self.add_keyword)
        header_layout.addWidget(add_btn)

        layout.addLayout(header_layout)
        hint = CaptionLabel(
            "켜져 있는 키워드만 검색합니다. 바꾼 내용은 바로 저장됩니다.", self
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)

        # Scroll area for cards
        scroll = ScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self.cards_container = QWidget()
        self.cards_layout = QVBoxLayout(self.cards_container)
        self.cards_layout.setSpacing(8)
        self.cards_layout.setContentsMargins(0, 0, 8, 0)
        self.cards_layout.addStretch()

        scroll.setWidget(self.cards_container)
        make_scroll_area_seamless(scroll)
        layout.addWidget(scroll, 1)

    def refresh_list(self):
        # Clear existing cards - proper cleanup to prevent memory leaks
        for card in self.cards:
            try:
                card.clicked.disconnect()
                card.double_clicked.disconnect()
            except Exception:
                pass  # Already disconnected
            card.hide()
            card.setParent(None)
            card.deleteLater()
        self.cards.clear()

        # Remove stretch and other widgets
        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            if item is None:
                continue
            widget = item.widget()
            if widget:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()

        # Create new cards
        keywords = self.settings.settings.keywords
        for i, kw in enumerate(keywords):
            card = KeywordCard(i, kw)
            card.clicked.connect(self.on_card_clicked)
            card.double_clicked.connect(self.on_card_double_clicked)
            card.toggled.connect(self.set_keyword_enabled)
            card.view_requested.connect(self._view_listings)
            card.edit_requested.connect(self.on_card_double_clicked)
            card.move_requested.connect(
                lambda index, step: self.move_keyword(index, index + step)
            )
            card.delete_requested.connect(self._delete_at)
            self.cards.append(card)
            self.cards_layout.addWidget(card)

        # Add empty state if no keywords
        if not keywords:
            self.cards_layout.addWidget(
                EmptyStateWidget(
                    icon=FIF.TAG,
                    title="키워드가 없습니다",
                    message="찾는 물건 이름을 추가하면 세 곳의 중고마켓을 함께 검색합니다.",
                    action_text="첫 키워드 추가",
                    action_callback=self.add_keyword,
                    parent=self.cards_container,
                )
            )

        self.cards_layout.addStretch()

        # Update count badge
        self.count_badge.setText(f"{len(keywords)}개")

        self.selected_index = -1
        self.refresh_market_info()

    def refresh_market_info(self) -> None:
        """카드에 수집 건수와 중간 가격을 채운다 (카드를 다시 만들지 않는다)."""
        if self.db is None:
            return
        counts = self.db.get_listings_by_keyword()
        summaries = self.db.get_market_price_summary()
        for card in self.cards:
            name = card.keyword.keyword
            card.set_market_info(counts.get(name, 0), summaries.get(name))

    def _view_listings(self, index: int) -> None:
        self.view_listings_requested.emit(
            self.settings.settings.keywords[index].keyword
        )

    def set_keyword_enabled(self, index: int, enabled: bool) -> None:
        """스위치 상태를 저장한다. 카드를 다시 만들지 않아 포커스가 유지된다."""
        keyword = self.settings.settings.keywords[index]
        keyword.enabled = enabled
        self.settings.update_keyword(index, keyword)
        self.keywords_changed.emit()

    def _delete_at(self, index: int) -> None:
        self.selected_index = index
        self.delete_keyword()

    def on_card_clicked(self, index: int):
        # Deselect previous
        if 0 <= self.selected_index < len(self.cards):
            self.cards[self.selected_index].set_selected(False)

        # Select new
        self.selected_index = index
        if 0 <= index < len(self.cards):
            self.cards[index].set_selected(True)

    def on_card_double_clicked(self, index: int):
        self.selected_index = index
        self.edit_keyword()

    def move_keyword_up(self):
        """Move selected keyword up"""
        if self.selected_index <= 0:
            return
        self.move_keyword(self.selected_index, self.selected_index - 1)

    def move_keyword_down(self):
        """Move selected keyword down"""
        if self.selected_index < 0 or self.selected_index >= len(self.cards) - 1:
            return
        self.move_keyword(self.selected_index, self.selected_index + 1)

    def move_keyword(self, old_idx, new_idx):
        """Swap keywords and refresh"""
        keywords = self.settings.settings.keywords
        if not (0 <= old_idx < len(keywords) and 0 <= new_idx < len(keywords)):
            return

        # Swap
        keywords[old_idx], keywords[new_idx] = keywords[new_idx], keywords[old_idx]
        self.settings.save()
        self.refresh_list()

        # Reselect the moved item
        self.on_card_clicked(new_idx)

    def add_keyword(self):
        dialog = KeywordEditDialog(settings_manager=self.settings, parent=self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            keyword = dialog.get_keyword()
            if keyword.keyword:
                self.settings.add_keyword(keyword)
                self.refresh_list()
                self.keywords_changed.emit()

    def edit_keyword(self):
        if self.selected_index < 0:
            InfoBar.warning(
                "키워드 선택",
                "수정할 키워드를 먼저 선택하세요.",
                parent=self.window(),
                position=InfoBarPosition.TOP,
            )
            return

        keyword = self.settings.settings.keywords[self.selected_index]
        dialog = KeywordEditDialog(keyword, settings_manager=self.settings, parent=self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            new_keyword = dialog.get_keyword()
            if new_keyword.keyword:
                self.settings.update_keyword(self.selected_index, new_keyword)
                self.refresh_list()
                self.keywords_changed.emit()

    def toggle_keyword(self):
        if self.selected_index < 0:
            InfoBar.warning(
                "키워드 선택",
                "토글할 키워드를 먼저 선택하세요.",
                parent=self.window(),
                position=InfoBarPosition.TOP,
            )
            return

        keyword = self.settings.settings.keywords[self.selected_index]
        self.cards[self.selected_index].switch.setChecked(not keyword.enabled)

    def delete_keyword(self):
        if self.selected_index < 0:
            InfoBar.warning(
                "키워드 선택",
                "삭제할 키워드를 먼저 선택하세요.",
                parent=self.window(),
                position=InfoBarPosition.TOP,
            )
            return

        keyword = self.settings.settings.keywords[self.selected_index]

        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("삭제 확인")
        msg_box.setText(
            f"'{keyword.keyword}' 키워드를 삭제할까요?\n이미 수집한 매물은 남습니다."
        )
        msg_box.setIcon(QMessageBox.Icon.Question)
        yes_btn = msg_box.addButton("삭제", QMessageBox.ButtonRole.YesRole)
        msg_box.addButton("취소", QMessageBox.ButtonRole.NoRole)
        msg_box.exec()

        if msg_box.clickedButton() == yes_btn:
            self.settings.remove_keyword(self.selected_index)
            self.refresh_list()
            self.keywords_changed.emit()
