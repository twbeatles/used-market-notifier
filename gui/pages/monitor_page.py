"""홈: 모니터링 상태, 최근 매물, 최근 가격이 내린 매물."""

from __future__ import annotations

import logging
from collections.abc import Sequence

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget
from qfluentwidgets import (
    BodyLabel,
    CaptionLabel,
    IndeterminateProgressRing,
    PrimaryPushButton,
    PushButton,
    ScrollArea,
    SearchLineEdit,
    SimpleCardWidget,
    StrongBodyLabel,
    SubtitleLabel,
    TableWidget,
    TransparentPushButton,
)
from qfluentwidgets import FluentIcon as FIF

from gui.components.tables import HEADER_HEIGHT, create_table, text_item
from gui.design_tokens import (
    DEFAULT_SPACING,
    PAGE_MARGIN,
    PROGRESS_RING_SIZE,
    SECTION_SPACING,
    TABLE_ROW_MIN_HEIGHT,
)
from gui.fluent_theme import make_scroll_area_seamless, positive_color
from gui.loading_spinner import EmptyStateWidget
from gui.market_format import (
    SIMILAR_PERCENT,
    format_db_time,
    market_diff_label,
    market_diff_percent,
    platform_label,
    relative_time,
)

logger = logging.getLogger(__name__)

RECENT_ROWS = 6
DROP_ROWS = 4
NARROW_WIDTH = 760
_ROLE_ID = Qt.ItemDataRole.UserRole


class MonitorPage(QWidget):
    """앱을 열었을 때 '새로 올라온 것'과 '싸진 것'에 바로 답하는 페이지."""

    listing_requested = Signal(int)
    listings_requested = Signal(dict)  # ListingsWidget.apply_filters 인자
    favorites_requested = Signal()
    add_keyword_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("monitorInterface")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        area = ScrollArea(self)
        area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(PAGE_MARGIN, PAGE_MARGIN, PAGE_MARGIN, PAGE_MARGIN)
        layout.setSpacing(DEFAULT_SPACING)

        layout.addWidget(SubtitleLabel("홈", self))
        layout.addWidget(self._build_status_card())

        self.search_input = SearchLineEdit(self)
        self.search_input.setPlaceholderText("수집한 매물에서 찾기 (예: 맥북 M2)")
        self.search_input.setAccessibleName("수집한 매물에서 찾기")
        self.search_input.returnPressed.connect(self._submit_search)
        self.search_input.searchSignal.connect(lambda _text: self._submit_search())
        layout.addWidget(self.search_input)

        self.target_btn = PushButton(FIF.HEART, "", self)
        self.target_btn.clicked.connect(self.favorites_requested)
        self.target_btn.hide()
        layout.addWidget(self.target_btn, alignment=Qt.AlignmentFlag.AlignLeft)

        self.recent_table = self._build_table(
            ["플랫폼", "제목", "가격", "시세 대비", "발견"]
        )
        self.recent_section = self._build_section(
            "최근 매물", self.recent_table, {"sort": "newest"}
        )
        layout.addWidget(self.recent_section)

        self.drop_table = self._build_table(
            ["플랫폼", "제목", "가격", "이전 가격", "변동"]
        )
        self.drop_section = self._build_section(
            "최근 가격이 내린 매물",
            self.drop_table,
            {"price_drop_only": True, "sort": "price_drop"},
        )
        layout.addWidget(self.drop_section)

        self.onboarding = EmptyStateWidget(
            icon=FIF.SEARCH,
            title="찾는 물건을 키워드로 등록하세요",
            message="당근마켓, 번개장터, 중고나라를 함께 검색해 새 매물과 가격 변동을 모아 드립니다.",
            action_text="첫 키워드 추가",
            action_callback=self.add_keyword_requested.emit,
            parent=self,
        )
        layout.addWidget(self.onboarding, 4)
        self.waiting = EmptyStateWidget(
            icon=FIF.SHOPPING_CART,
            title="아직 수집한 매물이 없습니다",
            message="모니터링을 시작하면 첫 검색 결과가 여기에 나타납니다.",
            parent=self,
        )
        layout.addWidget(self.waiting, 4)
        layout.addStretch()

        area.setWidget(body)
        make_scroll_area_seamless(area)
        outer.addWidget(area)
        self._show_sections(has_keywords=False, recent=0, dropped=0)

    def _build_status_card(self) -> QWidget:
        card = SimpleCardWidget(self)
        row = QHBoxLayout(card)
        row.setContentsMargins(16, 12, 16, 12)
        row.setSpacing(12)

        self.progress_ring = IndeterminateProgressRing(self, start=False)
        self.progress_ring.setFixedSize(PROGRESS_RING_SIZE, PROGRESS_RING_SIZE)
        self.progress_ring.setStrokeWidth(3)
        self.progress_ring.hide()
        row.addWidget(self.progress_ring)

        texts = QVBoxLayout()
        texts.setSpacing(2)
        self.status_label = BodyLabel("대기 중", self)
        self.status_label.setWordWrap(True)
        texts.addWidget(self.status_label)
        self.summary_label = CaptionLabel("", self)
        self.summary_label.setWordWrap(True)
        texts.addWidget(self.summary_label)
        self.last_search_label = CaptionLabel("마지막 검색: -", self)
        texts.addWidget(self.last_search_label)
        row.addLayout(texts, 1)

        self.start_btn = PrimaryPushButton("모니터링 시작", self)
        self.start_btn.setToolTip("모니터링 시작/중지 (Ctrl+S)")
        row.addWidget(self.start_btn)
        return card

    def _build_table(self, headers: Sequence[str]) -> TableWidget:
        table = create_table(
            headers,
            stretch=1,
            widths={0: 84, 2: 116, 3: 96, 4: 100},
            right_aligned=(2, 3),
            parent=self,
        )
        table.setSelectionMode(TableWidget.SelectionMode.SingleSelection)
        table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        table.setCursor(Qt.CursorShape.PointingHandCursor)
        table.setToolTip("누르면 시세 비교와 가격 이력을 봅니다")
        table.cellClicked.connect(lambda row, _column: self._open_row(table, row))
        table.cellActivated.connect(lambda row, _column: self._open_row(table, row))
        return table

    def _build_section(self, title: str, table: TableWidget, filters: dict) -> QWidget:
        section = QWidget(self)
        layout = QVBoxLayout(section)
        layout.setContentsMargins(0, SECTION_SPACING, 0, 0)
        layout.setSpacing(DEFAULT_SPACING)
        head = QHBoxLayout()
        head.addWidget(StrongBodyLabel(title, section))
        head.addStretch()
        more = TransparentPushButton("모두 보기", section)
        more.setAccessibleName(f"{title} 모두 보기")
        more.clicked.connect(lambda: self.listings_requested.emit(dict(filters)))
        head.addWidget(more)
        layout.addLayout(head)
        layout.addWidget(table)
        return section

    def _open_row(self, table: TableWidget, row: int) -> None:
        item = table.item(row, 0)
        if item is not None:
            self.listing_requested.emit(int(item.data(_ROLE_ID)))

    def _submit_search(self) -> None:
        text = self.search_input.text().strip()
        if text:
            self.listings_requested.emit({"search": text})

    def resizeEvent(self, event):
        super().resizeEvent(event)
        for table in (self.recent_table, self.drop_table):
            table.setColumnHidden(0, self.width() < NARROW_WIDTH)

    # -- 데이터 -----------------------------------------------------------------
    def refresh_home(self, db, settings) -> None:
        """저장된 매물과 설정으로 화면을 채운다."""
        keywords = settings.keywords
        enabled = sum(1 for keyword in keywords if keyword.enabled)
        interval = max(1, round(settings.check_interval_seconds / 60))
        alerts = "켜짐" if settings.notifications_enabled else "꺼짐"
        self.summary_label.setText(
            f"사용 중인 키워드 {enabled}개, {interval}분마다 검색, 메신저 알림 {alerts}"
        )
        try:
            recent = db.search_market_listings(limit=RECENT_ROWS)
            dropped = db.search_market_listings(
                price_drop_only=True, sort="price_drop", limit=DROP_ROWS
            )
            reached = db.count_target_reached_favorites()
        except Exception:
            logger.exception("홈 데이터 조회 실패")
            return

        self._begin_fill(self.recent_table, recent)
        for row, listing in enumerate(recent):
            percent = market_diff_percent(
                listing.get("price_numeric"),
                db.get_market_reference(
                    listing.get("title") or "", listing.get("keyword") or ""
                ),
            )
            market = text_item(market_diff_label(percent), right=True)
            if percent is not None and percent < -SIMILAR_PERCENT:
                market.setForeground(positive_color())
            self.recent_table.setItem(row, 3, market)
            self._set_time(self.recent_table, row, listing.get("created_at"))

        self._begin_fill(self.drop_table, dropped)
        for row, listing in enumerate(dropped):
            self.drop_table.setItem(
                row, 3, text_item(listing.get("previous_price") or "-", right=True)
            )
            self._set_time(self.drop_table, row, listing.get("price_changed_at"))

        self.target_btn.setText(f"목표가에 도달한 즐겨찾기 {reached}건 보기")
        self.target_btn.setVisible(reached > 0)
        self._show_sections(bool(keywords), len(recent), len(dropped))

    @staticmethod
    def _begin_fill(table: TableWidget, listings: list[dict]) -> None:
        table.clearSelection()
        table.setRowCount(len(listings))
        for row, listing in enumerate(listings):
            platform = text_item(platform_label(listing.get("platform")))
            platform.setData(_ROLE_ID, listing["id"])
            table.setItem(row, 0, platform)
            title = str(listing.get("title") or "제목 없음")
            table.setItem(row, 1, text_item(title, tooltip=title))
            table.setItem(row, 2, text_item(listing.get("price") or "-", right=True))
        table.setFixedHeight(
            HEADER_HEIGHT + TABLE_ROW_MIN_HEIGHT * max(1, len(listings)) + 4
        )

    @staticmethod
    def _set_time(table: TableWidget, row: int, value: object) -> None:
        table.setItem(
            row, 4, text_item(relative_time(value), tooltip=format_db_time(value))
        )

    def _show_sections(self, has_keywords: bool, recent: int, dropped: int) -> None:
        self.search_input.setVisible(recent > 0)
        self.recent_section.setVisible(recent > 0)
        self.drop_section.setVisible(dropped > 0)
        self.onboarding.setVisible(not has_keywords and recent == 0)
        self.waiting.setVisible(has_keywords and recent == 0)

    # -- 모니터링 상태 -----------------------------------------------------------
    def set_running(self, is_running: bool) -> None:
        self.start_btn.setText("모니터링 중지" if is_running else "모니터링 시작")
        self.progress_ring.setVisible(is_running)
        if is_running:
            self.progress_ring.start()
        else:
            self.progress_ring.stop()

    def set_status(self, text: str) -> None:
        self.status_label.setText(text)

    def set_last_search(self, text: str) -> None:
        self.last_search_label.setText(text)


__all__ = ["MonitorPage"]
