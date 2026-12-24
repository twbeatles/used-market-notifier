"""선택한 매물의 시세 비교, 가격 이력, 동작을 보여 주는 상세 패널."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QGridLayout, QLabel, QStackedLayout, QVBoxLayout, QWidget
from qfluentwidgets import (
    BodyLabel,
    CaptionLabel,
    PrimaryPushButton,
    PushButton,
    ScrollArea,
    SimpleCardWidget,
    StrongBodyLabel,
    SubtitleLabel,
)

from gui.fluent_theme import make_scroll_area_seamless
from gui.market_format import (
    format_db_time,
    market_sentences,
    platform_label,
    relative_time,
    status_label,
)
from gui.thumbnails import DETAIL_EDGE, thumbnail_loader, thumbnail_url

IMAGE_HEIGHT = 160


class ListingDetailPanel(SimpleCardWidget):
    """매물 1건의 판단 근거와 다음 동작."""

    open_requested = Signal()
    favorite_requested = Signal()
    note_requested = Signal()
    message_requested = Signal()
    block_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.listing_id: int | None = None
        self._compact = False
        self._image_url: str | None = None
        self._pages = QStackedLayout(self)
        self._pages.setContentsMargins(1, 1, 1, 1)
        self._pages.addWidget(self._build_placeholder())
        self._pages.addWidget(self._build_content())
        thumbnail_loader().ready.connect(self._on_image_changed)
        thumbnail_loader().failed.connect(self._on_image_changed)

    def _build_placeholder(self) -> QWidget:
        page = QWidget(self)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 24, 24, 24)
        hint = BodyLabel(
            "매물을 선택하면 시세 비교와 가격 이력을 볼 수 있습니다.", page
        )
        hint.setWordWrap(True)
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(hint)
        return page

    def _label(self, factory, layout: QVBoxLayout):
        label = factory("", self)
        label.setWordWrap(True)
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(label)
        return label

    def _build_content(self) -> QWidget:
        page = QWidget(self)
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 12)
        outer.setSpacing(8)

        area = ScrollArea(page)
        area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(16, 16, 16, 8)
        layout.setSpacing(4)

        self.image_label = QLabel(body)
        self.image_label.setFixedHeight(IMAGE_HEIGHT)
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_label.setAccessibleName("매물 사진")
        self.image_label.hide()
        layout.addWidget(self.image_label)
        layout.addSpacing(4)
        self.title_label = self._label(StrongBodyLabel, layout)
        self.price_label = self._label(SubtitleLabel, layout)
        self.market_label = self._label(BodyLabel, layout)
        self.basis_label = self._label(CaptionLabel, layout)
        layout.addSpacing(12)
        self.meta_label = self._label(BodyLabel, layout)
        layout.addSpacing(12)
        self.history_title = self._label(StrongBodyLabel, layout)
        self.history_label = self._label(BodyLabel, layout)
        self.note_title = self._label(StrongBodyLabel, layout)
        self.note_label = self._label(BodyLabel, layout)
        layout.addStretch()
        area.setWidget(body)
        make_scroll_area_seamless(area)
        outer.addWidget(area, 1)

        self._actions = QGridLayout()
        self._actions.setContentsMargins(16, 0, 16, 0)
        self._actions.setSpacing(8)
        self.open_btn = PrimaryPushButton("매물 페이지 열기", page)
        self.favorite_btn = PushButton("즐겨찾기 추가", page)
        self.note_btn = PushButton("메모 추가", page)
        self.message_btn = PushButton("문의 문구", page)
        self.message_btn.setToolTip("판매자에게 보낼 메시지를 만들어 복사합니다")
        self.block_btn = PushButton("판매자 차단", page)
        for button, signal in (
            (self.open_btn, self.open_requested),
            (self.favorite_btn, self.favorite_requested),
            (self.note_btn, self.note_requested),
            (self.message_btn, self.message_requested),
            (self.block_btn, self.block_requested),
        ):
            button.clicked.connect(signal)
        self._place_actions()
        outer.addLayout(self._actions)
        return page

    def set_compact(self, compact: bool) -> None:
        """낮은 공간에서는 주요 동작만 한 줄로 둔다 (나머지는 우클릭 메뉴에 있다)."""
        if compact == self._compact:
            return
        self._compact = compact
        self._place_actions()
        self._update_image()

    def _place_actions(self) -> None:
        buttons = (self.favorite_btn, self.note_btn, self.message_btn, self.block_btn)
        for button in (self.open_btn, *buttons):
            self._actions.removeWidget(button)
        if self._compact:
            for column, button in enumerate((self.open_btn, *buttons[:2])):
                self._actions.addWidget(button, 0, column)
        else:
            self._actions.addWidget(self.open_btn, 0, 0, 1, 2)
            for index, button in enumerate(buttons):
                self._actions.addWidget(button, 1 + index // 2, index % 2)
        self.message_btn.setVisible(not self._compact)
        self.block_btn.setVisible(not self._compact)

    def _on_image_changed(self, url: str) -> None:
        if url == self._image_url:
            self._update_image()

    def _update_image(self) -> None:
        url = self._image_url
        if self._compact or url is None or thumbnail_loader().has_failed(url):
            self.image_label.hide()
            return
        # 받는 동안에도 자리를 잡아 두어 글이 밀려 내려가지 않게 한다.
        self.image_label.show()
        pixmap = thumbnail_loader().get(url)
        if pixmap is None:
            self.image_label.clear()
            return
        ratio = self.devicePixelRatioF()
        scaled = pixmap.scaled(
            QSize(round(IMAGE_HEIGHT * 1.6 * ratio), round(IMAGE_HEIGHT * ratio)),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        scaled.setDevicePixelRatio(ratio)
        self.image_label.setPixmap(scaled)

    def clear(self) -> None:
        self.listing_id = None
        self._image_url = None
        self._pages.setCurrentIndex(0)

    def show_listing(
        self,
        listing: Mapping[str, Any],
        *,
        summary: Mapping[str, Any] | None,
        history: Sequence[Mapping[str, Any]],
        note: str = "",
        tags: Sequence[str] = (),
        is_favorite: bool = False,
    ) -> None:
        self.listing_id = listing.get("id")
        self._image_url = thumbnail_url(listing.get("thumbnail"), DETAIL_EDGE)
        self._update_image()
        keyword = str(listing.get("keyword") or "")
        self.title_label.setText(str(listing.get("title") or "제목 없음"))
        self.price_label.setText(str(listing.get("price") or "가격 정보 없음"))

        verdict, basis = market_sentences(
            listing.get("price_numeric"), keyword, summary
        )
        self.market_label.setText(verdict)
        self.basis_label.setText(basis)
        self.basis_label.setVisible(bool(basis))

        seller = str(listing.get("seller") or "")
        found = listing.get("created_at")
        lines = [
            f"상태: {status_label(listing.get('sale_status'))}",
            f"플랫폼: {platform_label(listing.get('platform'))}",
            f"지역: {listing.get('location') or '정보 없음'}",
            f"판매자: {seller or '정보 없음'}",
            f"검색 키워드: {keyword or '-'}",
            f"발견: {relative_time(found)} ({format_db_time(found)})",
        ]
        if tags:
            lines.append(f"태그: {', '.join(tags)}")
        self.meta_label.setText("\n".join(lines))

        self.history_title.setText("가격 이력")
        self.history_label.setText(
            "\n".join(
                f"{relative_time(row.get('changed_at'))}: "
                f"{row.get('old_price')} → {row.get('new_price')}"
                for row in history
            )
            or "발견한 뒤로 가격이 바뀌지 않았습니다."
        )
        self.note_title.setText("내 메모")
        self.note_label.setText(note)
        self.note_title.setVisible(bool(note))
        self.note_label.setVisible(bool(note))

        self.open_btn.setEnabled(bool(listing.get("url")))
        self.favorite_btn.setText("즐겨찾기 해제" if is_favorite else "즐겨찾기 추가")
        self.note_btn.setText("메모 수정" if note else "메모 추가")
        self.block_btn.setEnabled(bool(seller))
        self.block_btn.setToolTip(
            "이 판매자의 매물을 앞으로 수집하지 않습니다"
            if seller
            else "판매자 정보가 없어 차단할 수 없습니다"
        )
        self._pages.setCurrentIndex(1)


__all__ = ["ListingDetailPanel"]
