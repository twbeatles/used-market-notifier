"""Mixin module: ui."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import (
    CaptionLabel,
    PushButton,
    ScrollArea,
    SimpleCardWidget,
    SubtitleLabel,
)

from gui.components.tables import create_table
from gui.fluent_theme import make_scroll_area_seamless, platform_accent_color

from ....charts import DailyChart, PlatformChart

NARROW_WIDTH = 760

if TYPE_CHECKING:
    from gui.widgets.stats.dashboard import StatsWidget

    _HostBase_StatsUiMixin = StatsWidget
else:
    _HostBase_StatsUiMixin = object


class _SummaryCard(SimpleCardWidget):
    """Fluent summary card: identity dot + title + value (QSS-free)."""

    def __init__(self, title: str, value: str, unit: str, accent: str, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(4)

        head = QHBoxLayout()
        head.setSpacing(8)
        dot = QPixmap(12, 12)
        dot.fill(QColor(accent))
        dot_label = QLabel()
        dot_label.setPixmap(dot)
        dot_label.setFixedSize(12, 12)
        head.addWidget(dot_label)
        head.addWidget(CaptionLabel(title, self), 1)
        layout.addLayout(head)

        value_row = QHBoxLayout()
        value_row.setSpacing(4)
        self.value_label = SubtitleLabel(value, self)
        value_row.addWidget(self.value_label)
        value_row.addWidget(CaptionLabel(unit, self), 1)
        layout.addLayout(value_row)

    def set_value(self, value: str) -> None:
        self.value_label.setText(value)


class StatsUiMixin(_HostBase_StatsUiMixin):
    """Ui behavior."""

    def setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        scroll = ScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        content_widget = QWidget()
        layout = QVBoxLayout(content_widget)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(8)

        header_layout = QHBoxLayout()
        header_layout.addWidget(SubtitleLabel("통계", self))
        header_layout.addStretch()

        export_btn = PushButton("내보내기", self)
        export_btn.clicked.connect(self.show_export_menu)
        header_layout.addWidget(export_btn)

        refresh_btn = PushButton("새로고침", self)
        refresh_btn.clicked.connect(lambda: self.refresh_stats(force=True))
        header_layout.addWidget(refresh_btn)
        layout.addLayout(header_layout)

        cards_layout = QHBoxLayout()
        cards_layout.setSpacing(16)
        self.total_card = _SummaryCard("전체 매물", "0", "건", "#0078D4")
        self.danggeun_card = _SummaryCard(
            "당근마켓", "0", "건", platform_accent_color("danggeun")
        )
        self.bunjang_card = _SummaryCard(
            "번개장터", "0", "건", platform_accent_color("bunjang")
        )
        self.joonggonara_card = _SummaryCard(
            "중고나라", "0", "건", platform_accent_color("joonggonara")
        )
        cards_layout.addWidget(self.total_card)
        cards_layout.addWidget(self.danggeun_card)
        cards_layout.addWidget(self.bunjang_card)
        cards_layout.addWidget(self.joonggonara_card)
        layout.addLayout(cards_layout)

        charts_tabs = QTabWidget()
        charts_tabs.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        self.daily_chart = DailyChart()
        charts_tabs.addTab(self._padded(self.daily_chart), "최근 7일 새 매물")
        self.platform_chart = PlatformChart()
        charts_tabs.addTab(self._padded(self.platform_chart), "플랫폼별 매물")
        layout.addWidget(charts_tabs)

        tables_tabs = QTabWidget()
        tables_tabs.setMinimumHeight(300)
        tables_tabs.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )

        # 사용자가 가장 자주 찾는 시세를 첫 탭에 둔다.
        self.analysis_table = create_table(
            ["키워드", "가격 정보", "하위 25%", "중간 가격", "상위 25%"],
            stretch=0,
            widths={1: 90, 2: 120, 3: 120, 4: 120},
            right_aligned=(1, 2, 3, 4),
        )
        tables_tabs.addTab(self._padded(self.analysis_table), "키워드 시세")

        self.price_table = create_table(
            ["제목", "이전 가격", "현재 가격", "변동"],
            stretch=0,
            widths={1: 120, 2: 120, 3: 100},
            right_aligned=(1, 2),
        )
        self.price_table.cellDoubleClicked.connect(self.on_table_double_click)
        tables_tabs.addTab(self._padded(self.price_table), "가격 변동")

        self.status_history_table = create_table(
            ["플랫폼", "제목", "이전 상태", "현재 상태", "변경"],
            stretch=1,
            widths={0: 84, 2: 100, 3: 100, 4: 100},
        )
        self.status_history_table.cellDoubleClicked.connect(self.on_table_double_click)
        tables_tabs.addTab(self._padded(self.status_history_table), "판매 상태 변경")

        self.recent_table = create_table(
            ["플랫폼", "제목", "가격", "키워드", "발견"],
            stretch=1,
            widths={0: 84, 2: 116, 3: 140, 4: 92},
            right_aligned=(2,),
        )
        self.recent_table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.recent_table.customContextMenuRequested.connect(self.show_context_menu)
        self.recent_table.cellDoubleClicked.connect(self.on_table_double_click)
        tables_tabs.addTab(self._padded(self.recent_table), "최근 발견")

        layout.addWidget(tables_tabs, 1)

        scroll.setWidget(content_widget)
        make_scroll_area_seamless(scroll)
        main_layout.addWidget(scroll)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # 좁은 창에서는 키워드 이름과 중간 가격을 먼저 보여준다.
        narrow = self.width() < NARROW_WIDTH
        self.analysis_table.setColumnHidden(1, narrow)
        for column in (2, 3, 4):
            self.analysis_table.setColumnWidth(column, 104 if narrow else 120)

    @staticmethod
    def _padded(content: QWidget) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.addWidget(content)
        return page
