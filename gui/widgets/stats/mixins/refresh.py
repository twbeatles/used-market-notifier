"""Mixin module: refresh."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt

from gui.components.tables import text_item
from gui.market_format import (
    format_db_time,
    format_won,
    platform_label,
    relative_time,
    status_label,
)

if TYPE_CHECKING:
    from gui.widgets.stats.dashboard import StatsWidget

    _HostBase_StatsRefreshMixin = StatsWidget
else:
    _HostBase_StatsRefreshMixin = object


logger = logging.getLogger(__name__)


class StatsRefreshMixin(_HostBase_StatsRefreshMixin):
    """Refresh behavior."""

    def _signature_recent(self, recent: list[dict]):
        return tuple(
            (
                item.get("id"),
                item.get("platform"),
                item.get("title"),
                item.get("price"),
                item.get("keyword"),
            )
            for item in recent
        )

    def _signature_changes(self, changes: list[dict]):
        return tuple(
            (
                row.get("platform"),
                row.get("article_id"),
                row.get("title"),
                row.get("old_price"),
                row.get("new_price"),
                row.get("changed_at"),
            )
            for row in changes
        )

    def _signature_analysis(self, analysis: dict[str, dict]):
        return tuple(
            (keyword, *sorted(row.items())) for keyword, row in analysis.items()
        )

    def _signature_status_history(self, history: list[dict]):
        return tuple(
            (
                row.get("platform"),
                row.get("title"),
                row.get("old_status"),
                row.get("new_status"),
                row.get("changed_at"),
            )
            for row in history
        )

    def refresh_stats(self, force: bool = False):
        """Refresh statistics."""
        db = None
        if self.engine and hasattr(self.engine, "db"):
            db = self.engine.db
        elif self._standalone_db:
            db = self._standalone_db
        if not db:
            return

        try:
            snap = db.get_dashboard_snapshot(
                recent_limit=20,
                price_change_limit=20,
                price_change_days=20,
                daily_days=7,
            )
            total = snap["total"]
            by_platform = snap["by_platform"]
            recent = snap["recent"]
            changes = snap["price_changes"]
            analysis = db.get_market_price_breakdown()
            daily_stats = snap["daily_stats"]
            status_history = snap.get("status_history", [])

            self.total_card.set_value(f"{total:,}")
            self.danggeun_card.set_value(f"{by_platform.get('danggeun', 0):,}")
            self.bunjang_card.set_value(f"{by_platform.get('bunjang', 0):,}")
            self.joonggonara_card.set_value(f"{by_platform.get('joonggonara', 0):,}")

            recent_sig = self._signature_recent(recent)
            if force or recent_sig != self._last_recent_signature:
                self.recent_table.setRowCount(len(recent))
                for row_index, item in enumerate(recent):
                    platform_item = text_item(platform_label(item.get("platform")))
                    platform_item.setData(Qt.ItemDataRole.UserRole, item.get("url"))
                    platform_item.setData(Qt.ItemDataRole.UserRole + 1, item.get("id"))
                    platform_item.setData(
                        Qt.ItemDataRole.UserRole + 2, item.get("seller")
                    )
                    platform_item.setData(
                        Qt.ItemDataRole.UserRole + 3, item.get("platform")
                    )
                    title = item.get("title") or ""
                    self._set_row(
                        self.recent_table,
                        row_index,
                        platform_item,
                        text_item(title, tooltip=title),
                        text_item(item.get("price") or "-", right=True),
                        text_item(item.get("keyword") or "-"),
                        self._time_item(item.get("created_at")),
                    )
                self._last_recent_signature = recent_sig

            changes_sig = self._signature_changes(changes)
            if force or changes_sig != self._last_changes_signature:
                self.price_table.setRowCount(len(changes))
                for row_index, change in enumerate(changes):
                    title = change.get("title") or ""
                    title_item = text_item(title, tooltip=title)
                    title_item.setData(Qt.ItemDataRole.UserRole, change.get("url"))
                    self._set_row(
                        self.price_table,
                        row_index,
                        title_item,
                        text_item(change.get("old_price") or "-", right=True),
                        text_item(change.get("new_price") or "-", right=True),
                        self._time_item(change.get("changed_at")),
                    )
                self._last_changes_signature = changes_sig

            analysis_sig = self._signature_analysis(analysis)
            if force or analysis_sig != self._last_analysis_signature:
                self.analysis_table.setRowCount(len(analysis))
                for row_index, (keyword, row) in enumerate(analysis.items()):
                    self._set_row(
                        self.analysis_table,
                        row_index,
                        text_item(keyword, tooltip=keyword),
                        text_item(f"{row['count']:,}건", right=True),
                        text_item(format_won(row["low"]), right=True),
                        text_item(format_won(row["median"]), right=True),
                        text_item(format_won(row["high"]), right=True),
                    )
                self._last_analysis_signature = analysis_sig

            status_sig = self._signature_status_history(status_history)
            if force or status_sig != self._last_status_signature:
                self.status_history_table.setRowCount(len(status_history))
                for row_index, row in enumerate(status_history):
                    platform_item = text_item(platform_label(row.get("platform")))
                    platform_item.setData(Qt.ItemDataRole.UserRole, row.get("url"))
                    title = row.get("title") or ""
                    self._set_row(
                        self.status_history_table,
                        row_index,
                        platform_item,
                        text_item(title, tooltip=title),
                        text_item(status_label(row.get("old_status"))),
                        text_item(status_label(row.get("new_status"))),
                        self._time_item(row.get("changed_at")),
                    )
                self._last_status_signature = status_sig

            platform_sig = tuple(sorted(by_platform.items()))
            daily_sig = tuple(
                (row.get("date"), row.get("items_found"), row.get("new_items"))
                for row in daily_stats
            )
            if force or platform_sig != self._last_platform_signature:
                self.platform_chart.update_chart(by_platform)
                self._last_platform_signature = platform_sig
            if force or daily_sig != self._last_daily_signature:
                self.daily_chart.update_chart(daily_stats)
                self._last_daily_signature = daily_sig
            self._pending_refresh = False
        except Exception:
            logger.exception("통계 조회 실패")

    @staticmethod
    def _time_item(value: object):
        return text_item(relative_time(value), tooltip=format_db_time(value))

    @staticmethod
    def _set_row(table, row: int, *items) -> None:
        for column, item in enumerate(items):
            table.setItem(row, column, item)
