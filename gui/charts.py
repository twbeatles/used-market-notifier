"""통계 차트. 추가 패키지 없이 QPainter로 그려 배포판에서도 보인다."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, timedelta
from typing import Any

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath
from PySide6.QtWidgets import QToolTip, QWidget
from qfluentwidgets import getFont, isDarkTheme

from gui.market_format import PLATFORM_LABELS

_BAR_RADIUS = 4
_MAX_BAR_WIDTH = 48
_DAYS = 7


def _colors() -> dict[str, QColor]:
    dark = isDarkTheme()
    return {
        "bar": QColor("#4CA3E8" if dark else "#0067B8"),
        "hover": QColor("#7ABDF0" if dark else "#004E8C"),
        "text": QColor("#F2F2F2" if dark else "#1B1B1B"),
        "muted": QColor("#B8B8B8" if dark else "#5C5C5C"),
        "axis": QColor("#555555" if dark else "#C8C8C8"),
    }


class _BarChart(QWidget):
    """단일 계열 막대 차트의 공통 부분 (빈 상태, 마우스 설명)."""

    empty_text = "아직 표시할 데이터가 없습니다"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(180)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self._values: list[tuple[str, int, str]] = []  # 이름, 값, 설명
        self._regions: list[QRectF] = []
        self._hovered = -1

    def _set_values(self, values: list[tuple[str, int, str]]) -> None:
        self._values = values if any(value for _, value, _ in values) else []
        self._hovered = -1
        self.setAccessibleName(
            ", ".join(f"{name} {value:,}건" for name, value, _ in self._values)
            or self.empty_text
        )
        self.update()

    def mouseMoveEvent(self, event):
        position = event.position()
        hovered = next(
            (i for i, area in enumerate(self._regions) if area.contains(position)), -1
        )
        if hovered != self._hovered:
            self._hovered = hovered
            self.update()
            if hovered >= 0:
                QToolTip.showText(
                    event.globalPosition().toPoint(), self._values[hovered][2], self
                )
            else:
                QToolTip.hideText()

    def leaveEvent(self, event):
        self._hovered = -1
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        _ = event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setFont(getFont(12))
        colors = _colors()
        self._regions = []
        if not self._values:
            painter.setPen(colors["muted"])
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.empty_text)
            return
        self._paint_bars(painter, colors)

    def _paint_bars(self, painter: QPainter, colors: dict[str, QColor]) -> None:
        raise NotImplementedError

    def _fill(self, painter: QPainter, bar: QRectF, index: int, colors, clip) -> None:
        """기준선 쪽은 각지게, 값 쪽 끝만 둥글게 그린다."""
        painter.save()
        painter.setClipRect(clip)
        path = QPainterPath()
        path.addRoundedRect(bar, _BAR_RADIUS, _BAR_RADIUS)
        painter.fillPath(path, colors["hover" if index == self._hovered else "bar"])
        painter.restore()


class PlatformChart(_BarChart):
    """플랫폼별 수집 매물 수 (가로 막대)."""

    def update_chart(self, data: Mapping[str, int]) -> None:
        total = sum(data.values()) or 1
        self._set_values(
            [
                (label, count, f"{label}: {count:,}건 ({count / total:.0%})")
                for key, label in PLATFORM_LABELS.items()
                for count in (int(data.get(key) or 0),)
            ]
        )

    def _paint_bars(self, painter: QPainter, colors: dict[str, QColor]) -> None:
        name_width, value_width = 76, 72
        row_height = self.height() / len(self._values)
        track = max(1.0, self.width() - name_width - value_width)
        largest = max(value for _, value, _ in self._values)
        for index, (name, value, _) in enumerate(self._values):
            top = index * row_height
            self._regions.append(QRectF(0, top, self.width(), row_height))
            painter.setPen(colors["text"])
            painter.drawText(
                QRectF(0, top, name_width, row_height),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                name,
            )
            width = track * value / largest
            bar = QRectF(name_width, top + row_height / 2 - 10, width, 20)
            self._fill(painter, bar.adjusted(-_BAR_RADIUS, 0, 0, 0), index, colors, bar)
            painter.setPen(colors["text"])
            painter.drawText(
                QRectF(name_width + width + 8, top, value_width, row_height),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                f"{value:,}건",
            )


class DailyChart(_BarChart):
    """최근 7일 새 매물 수 (세로 막대). 검색하지 않은 날은 0으로 채운다."""

    def update_chart(self, data: Sequence[Mapping[str, Any]]) -> None:
        by_day = {str(row.get("date")): row for row in data}
        if not by_day:
            self._set_values([])
            return
        last = date.fromisoformat(max(by_day))
        values = []
        for offset in range(_DAYS - 1, -1, -1):
            day = last - timedelta(days=offset)
            row = by_day.get(day.isoformat(), {})
            new_items = int(row.get("new_items") or 0)
            found = int(row.get("items_found") or 0)
            values.append(
                (
                    f"{day.month}/{day.day}",
                    new_items,
                    f"{day.month}월 {day.day}일: 새 매물 {new_items:,}건, 검색 결과 {found:,}건",
                )
            )
        self._set_values(values)

    def _paint_bars(self, painter: QPainter, colors: dict[str, QColor]) -> None:
        top_space, bottom_space = 22, 24
        baseline = self.height() - bottom_space
        slot = self.width() / len(self._values)
        width = min(_MAX_BAR_WIDTH, slot * 0.6)
        largest = max(value for _, value, _ in self._values)
        painter.setPen(colors["axis"])
        painter.drawLine(0, baseline, self.width(), baseline)
        for index, (name, value, _) in enumerate(self._values):
            left = index * slot
            self._regions.append(QRectF(left, 0, slot, self.height()))
            height = (baseline - top_space) * value / largest
            bar = QRectF(left + (slot - width) / 2, baseline - height, width, height)
            self._fill(painter, bar.adjusted(0, 0, 0, _BAR_RADIUS), index, colors, bar)
            painter.setPen(colors["text"])
            painter.drawText(
                QRectF(left, bar.top() - top_space, slot, top_space - 2),
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom,
                f"{value:,}",
            )
            painter.setPen(colors["muted"])
            painter.drawText(
                QRectF(left, baseline + 2, slot, bottom_space - 2),
                Qt.AlignmentFlag.AlignCenter,
                name,
            )


__all__ = ["DailyChart", "PlatformChart"]
