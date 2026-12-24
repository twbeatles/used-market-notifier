# gui/listings_widget.py
"""All listings browser widget - Shows all scraped items"""

from typing import TYPE_CHECKING

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtWidgets import (
    QHBoxLayout,
    QSplitter,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import (
    BodyLabel,
    CaptionLabel,
    CheckBox,
    ComboBox,
    FlowLayout,
    PushButton,
    SearchLineEdit,
    SubtitleLabel,
    TransparentPushButton,
)
from qfluentwidgets import FluentIcon as FIF

from gui.components.tables import create_table
from gui.design_tokens import DEFAULT_SPACING, PAGE_MARGIN, SPLITTER_HANDLE_WIDTH
from gui.loading_spinner import EmptyStateWidget
from gui.market_format import PLATFORM_LABELS, STATUS_LABELS
from gui.thumbnails import thumbnail_loader

from ..detail import ListingDetailPanel

if TYPE_CHECKING:
    from gui.widgets.listings.browser import ListingsWidget

    _HostBase_ListingsUiMixin = ListingsWidget
else:
    _HostBase_ListingsUiMixin = object

COL_IMAGE, COL_PLATFORM, COL_TITLE, COL_PRICE = 0, 1, 2, 3
COL_MARKET, COL_LOCATION, COL_KEYWORD, COL_FOUND = 4, 5, 6, 7
THUMBNAIL_SIZE = 34
DETAIL_WIDTH = 300

SORT_LABELS = {
    "newest": "최근 발견순",
    "price_asc": "낮은 가격순",
    "price_desc": "높은 가격순",
    "price_drop": "최근 가격 변동순",
}

# 이보다 좁으면 상세 패널을 표 아래로 내린다.
STACKED_WIDTH = 820
# 이보다 좁으면 플랫폼 열도 숨긴다 (상세 패널에는 나온다).
NARROW_WIDTH = 640
# 이보다 넓으면 지역·키워드 열도 보여 준다.
WIDE_WIDTH = 1200


class ListingsUiMixin(_HostBase_ListingsUiMixin):
    """Ui behavior."""

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(PAGE_MARGIN, PAGE_MARGIN, PAGE_MARGIN, PAGE_MARGIN)
        layout.setSpacing(DEFAULT_SPACING)

        layout.addLayout(self._build_header())
        layout.addLayout(self._build_search_row())
        layout.addWidget(self._build_filter_row())

        self.table = create_table(
            ["", "플랫폼", "제목", "가격", "시세 대비", "지역", "키워드", "발견"],
            stretch=COL_TITLE,
            widths={
                COL_IMAGE: 56,
                COL_PLATFORM: 84,
                COL_PRICE: 112,
                COL_MARKET: 92,
                COL_LOCATION: 100,
                COL_KEYWORD: 140,
                COL_FOUND: 88,
            },
            right_aligned=(COL_PRICE, COL_MARKET),
            parent=self,
        )
        market_header = self.table.horizontalHeaderItem(COL_MARKET)
        assert market_header is not None  # create_table이 모든 머리글을 만든다
        market_header.setToolTip(
            "수집한 같은 모델(모델을 나눌 수 없으면 같은 키워드) 매물의 중간 가격과 "
            "비교한 값입니다"
        )
        self.table.setIconSize(QSize(THUMBNAIL_SIZE, THUMBNAIL_SIZE))
        self._thumbnail_timer = QTimer(self)
        self._thumbnail_timer.setSingleShot(True)
        self._thumbnail_timer.setInterval(80)
        self._thumbnail_timer.timeout.connect(self._load_visible_thumbnails)
        self.table.verticalScrollBar().valueChanged.connect(
            lambda _value: self._thumbnail_timer.start()
        )
        thumbnail_loader().ready.connect(self._on_thumbnail_ready)
        self.table.setSelectionMode(QTableWidget.SelectionMode.ExtendedSelection)
        self.table.cellDoubleClicked.connect(self.on_row_double_click)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.show_context_menu)

        self.detail = ListingDetailPanel(self)
        self.detail.open_requested.connect(self._open_detail)
        self.detail.favorite_requested.connect(self._toggle_detail_favorite)
        self.detail.note_requested.connect(self._note_detail)
        self.detail.message_requested.connect(self._message_detail)
        self.detail.block_requested.connect(self._block_detail_seller)

        self.splitter = QSplitter(Qt.Orientation.Horizontal, self)
        self.splitter.setHandleWidth(SPLITTER_HANDLE_WIDTH)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.addWidget(self.table)
        self.splitter.addWidget(self.detail)
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 0)
        self._splitter_moved = False
        self.splitter.splitterMoved.connect(self._on_splitter_moved)
        layout.addWidget(self.splitter, 1)

        self.empty_state = EmptyStateWidget(
            icon=FIF.SHOPPING_CART,
            title="아직 수집한 매물이 없습니다",
            message="키워드를 추가하고 모니터링을 시작하면 찾은 매물이 여기에 쌓입니다.",
            parent=self,
        )
        self.empty_state.hide()
        layout.addWidget(self.empty_state, 1)

        self.no_match_state = EmptyStateWidget(
            icon=FIF.SEARCH,
            title="조건에 맞는 매물이 없습니다",
            message="검색어를 줄이거나 필터를 풀어 보세요.",
            action_text="조건 초기화",
            action_callback=self.reset_filters,
            parent=self,
        )
        self.no_match_state.hide()
        layout.addWidget(self.no_match_state, 1)

        layout.addLayout(self._build_pagination())
        self._apply_responsive_layout()

    def _build_header(self) -> QHBoxLayout:
        header = QHBoxLayout()
        header.setSpacing(DEFAULT_SPACING)
        header.addWidget(SubtitleLabel("매물", self))
        self.count_label = CaptionLabel("0건", self)
        header.addWidget(self.count_label)
        header.addStretch()

        self.compare_btn = PushButton("비교", self)
        self.compare_btn.setToolTip("Ctrl+클릭으로 매물을 2~5개 선택하세요")
        self.compare_btn.setEnabled(False)
        self.compare_btn.clicked.connect(self._compare_selected)
        header.addWidget(self.compare_btn)

        export_btn = PushButton("내보내기", self)
        export_btn.setToolTip("현재 조건에 맞는 매물을 CSV나 Excel로 저장")
        export_btn.clicked.connect(self._show_export_dialog)
        header.addWidget(export_btn)
        return header

    def _build_search_row(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(DEFAULT_SPACING)
        self.search_input = SearchLineEdit(self)
        self.search_input.setPlaceholderText("제목 검색 (예: 맥북 M2)")
        self.search_input.setAccessibleName("제목 검색")
        self.search_input.textChanged.connect(self.on_search_changed)
        row.addWidget(self.search_input, 1)

        self.sort_combo = ComboBox(self)
        self.sort_combo.setAccessibleName("정렬")
        for key, label in SORT_LABELS.items():
            self.sort_combo.addItem(label, userData=key)
        self.sort_combo.setMinimumWidth(150)
        self.sort_combo.currentIndexChanged.connect(self._on_filter_changed)
        row.addWidget(self.sort_combo)
        return row

    def _build_filter_row(self) -> QWidget:
        # 좁은 창에서는 겹치지 않고 다음 줄로 넘어간다.
        host = QWidget(self)
        flow = FlowLayout(host, needAni=False)
        flow.setContentsMargins(0, 0, 0, 0)
        flow.setHorizontalSpacing(DEFAULT_SPACING)
        flow.setVerticalSpacing(DEFAULT_SPACING)

        self.platform_combo = ComboBox(host)
        self.platform_combo.setAccessibleName("플랫폼")
        self.platform_combo.addItem("모든 플랫폼", userData="all")
        for key, label in PLATFORM_LABELS.items():
            self.platform_combo.addItem(label, userData=key)
        self.platform_combo.setFixedWidth(130)

        self.status_combo = ComboBox(host)
        self.status_combo.setAccessibleName("판매 상태")
        self.status_combo.addItem("모든 상태", userData="all")
        for key, label in STATUS_LABELS.items():
            self.status_combo.addItem(label, userData=key)
        self.status_combo.setFixedWidth(130)

        self.keyword_combo = ComboBox(host)
        self.keyword_combo.setAccessibleName("키워드")
        self.keyword_combo.addItem("모든 키워드", userData="all")
        self.keyword_combo.setFixedWidth(180)

        drop_host = QWidget(host)
        drop_host.setFixedHeight(33)
        drop_layout = QHBoxLayout(drop_host)
        drop_layout.setContentsMargins(4, 0, 4, 0)
        self.drop_check = CheckBox("가격 내린 매물만", drop_host)
        drop_layout.addWidget(self.drop_check, alignment=Qt.AlignmentFlag.AlignVCenter)
        self.reset_btn = TransparentPushButton("조건 초기화", host)
        self.reset_btn.clicked.connect(self.reset_filters)

        for combo in (self.platform_combo, self.status_combo, self.keyword_combo):
            combo.currentIndexChanged.connect(self._on_filter_changed)
            flow.addWidget(combo)
        self.drop_check.stateChanged.connect(self._on_filter_changed)
        flow.addWidget(drop_host)
        flow.addWidget(self.reset_btn)
        return host

    def _build_pagination(self) -> QHBoxLayout:
        pagination = QHBoxLayout()
        pagination.setSpacing(DEFAULT_SPACING)
        pagination.addStretch()
        self.prev_btn = PushButton("이전", self)
        self.prev_btn.clicked.connect(self.prev_page)
        pagination.addWidget(self.prev_btn)
        self.page_label = BodyLabel("1 / 1", self)
        pagination.addWidget(self.page_label)
        self.next_btn = PushButton("다음", self)
        self.next_btn.clicked.connect(self.next_page)
        pagination.addWidget(self.next_btn)
        return pagination

    def resizeEvent(self, a0):
        super().resizeEvent(a0)
        self._apply_responsive_layout()

    def _apply_responsive_layout(self) -> None:
        stacked = self.width() < STACKED_WIDTH
        orientation = Qt.Orientation.Vertical if stacked else Qt.Orientation.Horizontal
        if self.splitter.orientation() != orientation:
            self.splitter.setOrientation(orientation)
            self._splitter_moved = False
        # 분할 영역의 크기는 이 이벤트가 끝난 뒤에 정해진다.
        QTimer.singleShot(0, self, self._fit_splitter)
        self.detail.set_compact(stacked)
        self._sync_detail_visibility()
        self.detail.setMinimumWidth(0 if stacked else 280)
        self.detail.setMinimumHeight(150 if stacked else 0)
        narrow = self.width() < NARROW_WIDTH
        # 좁은 창에서는 필터를 한 줄에 넣어 목록 높이를 확보한다.
        self.platform_combo.setFixedWidth(116 if narrow else 130)
        self.status_combo.setFixedWidth(104 if narrow else 130)
        self.keyword_combo.setFixedWidth(120 if narrow else 180)
        self.drop_check.setText("가격 하락" if narrow else "가격 내린 매물만")
        self._thumbnail_timer.start()
        self.table.setColumnHidden(COL_PLATFORM, self.width() < NARROW_WIDTH)
        wide = self.width() >= WIDE_WIDTH
        self.table.setColumnHidden(COL_LOCATION, not wide)
        self.table.setColumnHidden(COL_KEYWORD, not wide)

    def _fit_splitter(self) -> None:
        """사용자가 직접 옮기기 전까지는 늘어난 폭을 목록(제목)에 준다."""
        stacked = self.splitter.orientation() == Qt.Orientation.Vertical
        if not stacked and not self._splitter_moved:
            width = self.width() - 2 * PAGE_MARGIN
            self.splitter.setSizes([width - DETAIL_WIDTH, DETAIL_WIDTH])

    def _on_splitter_moved(self, _position: int, _index: int) -> None:
        self._splitter_moved = True

    def _sync_detail_visibility(self) -> None:
        """위아래 배치에서는 고른 매물이 있을 때만 상세 패널에 자리를 내준다."""
        stacked = self.splitter.orientation() == Qt.Orientation.Vertical
        show = not stacked or self.detail.listing_id is not None
        if show and self.detail.isHidden():
            self.detail.show()
            if stacked:
                height = self.splitter.height()
                self.splitter.setSizes([height * 42 // 100, height * 58 // 100])
                self.table.scrollTo(self.table.currentIndex())
        elif not show:
            self.detail.hide()
