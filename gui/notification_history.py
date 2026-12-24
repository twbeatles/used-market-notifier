"""Notification history widget."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget
from qfluentwidgets import (
    CaptionLabel,
    ComboBox,
    PushButton,
    SimpleCardWidget,
    StrongBodyLabel,
    SubtitleLabel,
)
from qfluentwidgets import FluentIcon as FIF

from gui.components.tables import create_table, text_item
from gui.design_tokens import DEFAULT_SPACING
from gui.loading_spinner import EmptyStateWidget
from gui.market_format import format_db_time, platform_label, relative_time

from .link_utils import open_external_url

CHANNEL_LABELS = {"telegram": "텔레그램", "discord": "디스코드", "slack": "슬랙"}
NARROW_WIDTH = 760


def _health_text(row: Mapping[str, Any]) -> str:
    """최근 7일 전송 상태를 사용자 말로 요약한다."""
    success = int(row.get("success_count") or 0)
    failed = int(row.get("failed_count") or 0)
    if not success and not failed:
        return "최근 7일 동안 보낸 알림이 없습니다"
    lines = [f"최근 7일: 성공 {success:,}건, 실패 {failed:,}건"]
    if row.get("last_success_at"):
        lines.append(f"마지막 성공: {relative_time(row['last_success_at'])}")
    if row.get("last_failure_message"):
        lines.append(f"마지막 실패 이유: {row['last_failure_message']}")
    if row.get("last_rate_limited_at"):
        lines.append(f"전송 한도 초과: {relative_time(row['last_rate_limited_at'])}")
    return "\n".join(lines)


class NotificationHistoryWidget(QWidget):
    """Widget to display notification history and channel health."""

    CHANNEL_NAMES = ("telegram", "discord", "slack")

    def __init__(self, engine, parent=None):
        super().__init__(parent)
        self.engine = engine
        self.db = engine.db
        self.health_labels: dict[str, CaptionLabel] = {}
        self.setup_ui()

    def set_engine(self, engine):
        """Set or update the monitor engine (and DB reference)."""
        self.engine = engine
        self.db = engine.db if engine else None
        self.refresh_list()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(8)

        header_layout = QHBoxLayout()
        header_layout.addWidget(SubtitleLabel("알림 내역", self))
        header_layout.addStretch()

        self.type_filter = ComboBox(self)
        self.type_filter.addItem("모든 채널", userData="all")
        self.type_filter.addItem("텔레그램", userData="telegram")
        self.type_filter.addItem("디스코드", userData="discord")
        self.type_filter.addItem("슬랙", userData="slack")
        self.type_filter.currentTextChanged.connect(self.refresh_list)
        header_layout.addWidget(self.type_filter)

        refresh_btn = PushButton("새로고침", self)
        refresh_btn.clicked.connect(self.refresh_list)
        header_layout.addWidget(refresh_btn)
        layout.addLayout(header_layout)

        # 채널별로 "지금 잘 가고 있나"만 먼저 보이게 한다.
        health_row = QHBoxLayout()
        health_row.setSpacing(DEFAULT_SPACING)
        for channel in self.CHANNEL_NAMES:
            card = SimpleCardWidget(self)
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(16, 12, 16, 12)
            card_layout.setSpacing(4)
            card_layout.addWidget(StrongBodyLabel(CHANNEL_LABELS[channel], card))
            label = CaptionLabel("", card)
            label.setWordWrap(True)
            self.health_labels[channel] = label
            card_layout.addWidget(label)
            card_layout.addStretch()
            health_row.addWidget(card, 1)
        layout.addLayout(health_row)

        self.table = create_table(
            ["보낸 때", "플랫폼", "채널", "제목", "내용"],
            stretch=3,
            widths={0: 92, 1: 84, 2: 84, 4: 260},
            parent=self,
        )
        self.table.cellDoubleClicked.connect(self.on_double_click)
        layout.addWidget(self.table, 1)

        self.empty_state = EmptyStateWidget(
            icon=FIF.HISTORY,
            title="보낸 알림이 없습니다",
            message="설정에서 알림 받기를 켜고 텔레그램, 디스코드, 슬랙 중 하나를 연결하면 "
            "새 매물과 가격 변동을 알려 드립니다.",
            parent=self,
        )
        self.empty_state.hide()
        layout.addWidget(self.empty_state, 1)

        self.refresh_list()

    def resizeEvent(self, a0):
        super().resizeEvent(a0)
        narrow = self.width() < NARROW_WIDTH
        for column in (1, 4):
            self.table.setColumnHidden(column, narrow)

    def refresh_summary(self):
        if not self.db:
            return
        summary = self.db.get_notification_delivery_summary(days=7)
        for channel in self.CHANNEL_NAMES:
            self.health_labels[channel].setText(_health_text(summary.get(channel, {})))

    def refresh_list(self):
        if not self.db:
            return

        self.refresh_summary()
        logs = self.db.get_notification_logs(limit=100)
        filter_type = self.type_filter.currentData()
        if filter_type != "all":
            logs = [row for row in logs if row["notification_type"] == filter_type]

        self.table.clearSelection()
        self.table.setRowCount(len(logs))
        for row_index, item in enumerate(logs):
            sent_at = item.get("sent_at")
            title = item.get("title") or ""
            preview = item.get("message_preview") or ""
            channel = item["notification_type"]
            title_item = text_item(title, tooltip=title)
            title_item.setData(Qt.ItemDataRole.UserRole, item.get("url"))
            cells = (
                text_item(relative_time(sent_at), tooltip=format_db_time(sent_at)),
                text_item(platform_label(item.get("platform"))),
                text_item(CHANNEL_LABELS.get(channel, channel)),
                title_item,
                text_item(" ".join(preview.split()), tooltip=preview),
            )
            for column, cell in enumerate(cells):
                self.table.setItem(row_index, column, cell)
        self.table.setVisible(bool(logs))
        self.empty_state.setVisible(not logs)

    def on_double_click(self, row, col):
        _ = col
        title_item = self.table.item(row, 3)
        if not title_item:
            return

        url = title_item.data(Qt.ItemDataRole.UserRole)
        if not url:
            return

        open_external_url(self, self.engine, url, title_item.text())
