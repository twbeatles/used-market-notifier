"""Keyword edit dialog."""

import re
from dataclasses import replace

from .common import *

_ABOVE_DONG_SUFFIX_RE = re.compile(r"(구|시|군|도)$")
_DONG_LIKE_SUFFIX_RE = re.compile(r"(동|읍|면|리)\d*$")


def looks_like_above_dong_level(location: str | None) -> bool:
    """구·시·군·도 단위 입력인지 추정한다.

    당근 매물에는 동(읍·면·리) 이름만 나오므로, 동 이하 단위가 없는 지역
    입력과는 매칭되는 매물이 없다. 저장을 막지는 않고 확인만 받는다.
    """
    text = (location or "").strip()
    if not text:
        return False
    if _DONG_LIKE_SUFFIX_RE.search(text):
        return False
    return bool(_ABOVE_DONG_SUFFIX_RE.search(text))


class KeywordEditDialog(QDialog):
    """Modern dialog for editing keyword configuration"""

    def __init__(
        self, keyword: SearchKeyword | None = None, settings_manager=None, parent=None
    ):
        super().__init__(parent)
        self.keyword = keyword or SearchKeyword(keyword="")
        self.settings_manager = settings_manager
        self.setup_ui()
        self.load_keyword()

    def setup_ui(self):
        self.setWindowTitle("키워드 설정")
        self.setMinimumWidth(560)

        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(24, 24, 24, 24)

        # Title
        layout.addWidget(SubtitleLabel("키워드 설정", self))

        # Keyword input group
        keyword_group = QGroupBox("기본 정보")
        keyword_layout = QFormLayout(keyword_group)
        keyword_layout.setSpacing(12)

        self.keyword_edit = LineEdit(self)
        self.keyword_edit.setPlaceholderText("예: 맥북 에어 M2")
        keyword_layout.addRow("검색어", self.keyword_edit)

        # Preset dropdown
        preset_row = QHBoxLayout()
        self.preset_combo = ComboBox(self)
        self.preset_combo.addItem("프리셋 선택...")
        self._load_presets()
        self.preset_combo.currentIndexChanged.connect(self._on_preset_selected)
        preset_row.addWidget(self.preset_combo)

        save_preset_btn = PushButton("프리셋 저장", self)
        save_preset_btn.clicked.connect(self._save_as_preset)
        preset_row.addWidget(save_preset_btn)
        keyword_layout.addRow("프리셋", preset_row)

        self.enabled_check = CheckBox("키워드 모니터링 활성화", self)
        self.enabled_check.setChecked(True)
        keyword_layout.addRow("", self.enabled_check)

        self.notify_check = CheckBox("이 키워드 알림 받기", self)
        self.notify_check.setChecked(True)
        keyword_layout.addRow("", self.notify_check)

        layout.addWidget(keyword_group)

        # Price filter group
        price_group = QGroupBox("가격 필터")
        price_layout = QHBoxLayout(price_group)
        price_layout.setSpacing(12)

        self.min_price_spin = SpinBox(self)
        self.min_price_spin.setRange(0, 100000000)
        self.min_price_spin.setSingleStep(10000)
        self.min_price_spin.setSpecialValueText("최소")
        self.min_price_spin.setSuffix(" 원")
        price_layout.addWidget(QLabel("최소"))
        price_layout.addWidget(self.min_price_spin)

        price_layout.addWidget(QLabel("~"))

        self.max_price_spin = SpinBox(self)
        self.max_price_spin.setRange(0, 100000000)
        self.max_price_spin.setSingleStep(10000)
        self.max_price_spin.setSpecialValueText("최대")
        self.max_price_spin.setSuffix(" 원")
        price_layout.addWidget(QLabel("최대"))
        price_layout.addWidget(self.max_price_spin)

        layout.addWidget(price_group)

        # Location and exclude in a row
        filter_row = QHBoxLayout()
        filter_row.setSpacing(16)

        # Location
        location_group = QGroupBox("지역 (당근)")
        location_layout = QVBoxLayout(location_group)
        self.location_edit = LineEdit(self)
        self.location_edit.setPlaceholderText("예: 역삼동")
        self.location_edit.setToolTip(
            "이 키워드의 당근 검색 지역입니다. 매물 지역명에 같은 동 이름이 있는 것만 남깁니다.\n"
            "당근 매물에는 동 이름만 나오므로 구나 시가 아닌 동으로 적으세요."
        )
        location_layout.addWidget(self.location_edit)
        location_note = CaptionLabel(
            "이 동의 매물만 남깁니다. 구나 시가 아닌 동 이름으로 적으세요. "
            "주변 동까지 보려면 비우고 설정에서 지역을 정하세요."
        )
        location_note.setWordWrap(True)
        location_layout.addWidget(location_note)
        filter_row.addWidget(location_group)

        # Exclude keywords
        exclude_group = QGroupBox("제외 키워드")
        exclude_layout = QVBoxLayout(exclude_group)
        self.exclude_edit = TextEdit(self)
        self.exclude_edit.setMaximumHeight(80)
        self.exclude_edit.setPlaceholderText("케이스\n부품\n택포X")
        exclude_layout.addWidget(self.exclude_edit)
        filter_row.addWidget(exclude_group)

        layout.addLayout(filter_row)

        # Platform selection
        platform_group = QGroupBox("검색 플랫폼")
        platform_layout = QHBoxLayout(platform_group)
        platform_layout.setSpacing(16)

        self.danggeun_check = CheckBox("당근마켓", self)
        self.danggeun_check.setChecked(True)
        platform_layout.addWidget(self.danggeun_check)

        self.bunjang_check = CheckBox("번개장터", self)
        self.bunjang_check.setChecked(True)
        platform_layout.addWidget(self.bunjang_check)

        self.joonggonara_check = CheckBox("중고나라", self)
        self.joonggonara_check.setChecked(True)
        platform_layout.addWidget(self.joonggonara_check)

        platform_layout.addStretch()
        layout.addWidget(platform_group)

        # Buttons
        layout.addStretch()
        button_layout = QHBoxLayout()
        button_layout.setSpacing(8)
        button_layout.addStretch()

        cancel_btn = PushButton("취소", self)
        cancel_btn.setMinimumWidth(100)
        cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(cancel_btn)

        save_btn = PrimaryPushButton("저장", self)
        save_btn.setMinimumWidth(100)
        save_btn.clicked.connect(self._validate_and_accept)
        button_layout.addWidget(save_btn)

        layout.addLayout(button_layout)
        # 자동 줄바꿈 글의 높이까지 반영해 위쪽 입력 칸이 눌리지 않게 한다.
        self.resize(560, max(layout.totalHeightForWidth(560), self.sizeHint().height()))

    def _validate_and_accept(self):
        """Validate input before accepting dialog"""
        # Check keyword is not empty
        keyword = self.keyword_edit.text().strip()
        if not keyword:
            QMessageBox.warning(self, "입력 오류", "검색어를 입력해주세요.")
            self.keyword_edit.setFocus()
            return

        if len(keyword) < 2:
            QMessageBox.warning(
                self, "입력 오류", "검색어는 최소 2자 이상이어야 합니다."
            )
            self.keyword_edit.setFocus()
            return

        # Check at least one platform is selected
        has_platform = (
            self.danggeun_check.isChecked()
            or self.bunjang_check.isChecked()
            or self.joonggonara_check.isChecked()
        )
        if not has_platform:
            QMessageBox.warning(
                self, "입력 오류", "최소 1개 이상의 플랫폼을 선택해주세요."
            )
            return

        min_price = self.min_price_spin.value()
        max_price = self.max_price_spin.value()
        if min_price > 0 and max_price > 0 and min_price > max_price:
            QMessageBox.warning(
                self, "입력 오류", "최소 가격은 최대 가격보다 클 수 없습니다."
            )
            self.min_price_spin.setFocus()
            return

        location = self.location_edit.text().strip()
        if self.danggeun_check.isChecked() and looks_like_above_dong_level(location):
            confirm = QMessageBox.question(
                self,
                "지역 확인",
                "당근 매물에는 동 이름만 나옵니다. 구·시 단위 지역은 매물이 하나도 "
                f"검색되지 않을 수 있습니다.\n입력: {location}\n"
                "동 이름(예: 역삼동)으로 바꾸려면 '아니오'를 누르세요. "
                "그대로 저장하려면 '예'를 누르세요.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if confirm != QMessageBox.StandardButton.Yes:
                self.location_edit.setFocus()
                return

        self.accept()

    def load_keyword(self):
        self.keyword_edit.setText(self.keyword.keyword)
        self.enabled_check.setChecked(self.keyword.enabled)
        self.notify_check.setChecked(getattr(self.keyword, "notify_enabled", True))

        if self.keyword.min_price:
            self.min_price_spin.setValue(self.keyword.min_price)
        if self.keyword.max_price:
            self.max_price_spin.setValue(self.keyword.max_price)

        self.location_edit.setText(self.keyword.location or "")
        self.exclude_edit.setPlainText("\n".join(self.keyword.exclude_keywords))

        self.danggeun_check.setChecked("danggeun" in self.keyword.platforms)
        self.bunjang_check.setChecked("bunjang" in self.keyword.platforms)
        self.joonggonara_check.setChecked("joonggonara" in self.keyword.platforms)

    def _load_presets(self):
        """Load presets into combo box"""
        if self.settings_manager:
            for preset in self.settings_manager.get_presets():
                self.preset_combo.addItem(preset.name, userData=preset)

    def _on_preset_selected(self, index: int):
        """Apply selected preset"""
        if index <= 0:
            return
        preset = self.preset_combo.itemData(index)
        if preset:
            if preset.min_price:
                self.min_price_spin.setValue(preset.min_price)
            else:
                self.min_price_spin.setValue(0)
            if preset.max_price:
                self.max_price_spin.setValue(preset.max_price)
            else:
                self.max_price_spin.setValue(0)
            self.location_edit.setText(preset.location or "")
            self.exclude_edit.setPlainText("\n".join(preset.exclude_keywords))
            self.danggeun_check.setChecked("danggeun" in preset.platforms)
            self.bunjang_check.setChecked("bunjang" in preset.platforms)
            self.joonggonara_check.setChecked("joonggonara" in preset.platforms)

    def _save_as_preset(self):
        """Save current settings as preset"""
        if not self.settings_manager:
            QMessageBox.warning(self, "오류", "설정 관리자 없음")
            return

        name, ok = QInputDialog.getText(self, "프리셋 저장", "프리셋 이름:")
        if not ok or not name.strip():
            return

        min_price = self.min_price_spin.value()
        max_price = self.max_price_spin.value()
        if min_price > 0 and max_price > 0 and min_price > max_price:
            QMessageBox.warning(
                self, "입력 오류", "최소 가격은 최대 가격보다 클 수 없습니다."
            )
            self.min_price_spin.setFocus()
            return

        platforms = []
        if self.danggeun_check.isChecked():
            platforms.append("danggeun")
        if self.bunjang_check.isChecked():
            platforms.append("bunjang")
        if self.joonggonara_check.isChecked():
            platforms.append("joonggonara")

        exclude_text = self.exclude_edit.toPlainText().strip()
        exclude_keywords = [k.strip() for k in exclude_text.split("\n") if k.strip()]

        preset = KeywordPreset(
            name=name.strip(),
            min_price=self.min_price_spin.value()
            if self.min_price_spin.value() > 0
            else None,
            max_price=self.max_price_spin.value()
            if self.max_price_spin.value() > 0
            else None,
            location=self.location_edit.text().strip() or None,
            exclude_keywords=exclude_keywords,
            platforms=platforms,
        )
        self.settings_manager.add_preset(preset)

        # Refresh combo
        self.preset_combo.addItem(name, userData=preset)
        QMessageBox.information(self, "성공", f"프리셋 '{name}'이(가) 저장되었습니다!")

    def get_keyword(self) -> SearchKeyword:
        platforms = []
        if self.danggeun_check.isChecked():
            platforms.append("danggeun")
        if self.bunjang_check.isChecked():
            platforms.append("bunjang")
        if self.joonggonara_check.isChecked():
            platforms.append("joonggonara")

        exclude_text = self.exclude_edit.toPlainText().strip()
        exclude_keywords = [k.strip() for k in exclude_text.split("\n") if k.strip()]

        # 이 창에 없는 값(그룹, 개별 주기, 목표가)은 그대로 둔다.
        return replace(
            self.keyword,
            keyword=self.keyword_edit.text().strip(),
            min_price=self.min_price_spin.value()
            if self.min_price_spin.value() > 0
            else None,
            max_price=self.max_price_spin.value()
            if self.max_price_spin.value() > 0
            else None,
            location=self.location_edit.text().strip() or None,
            exclude_keywords=exclude_keywords,
            platforms=platforms,
            enabled=self.enabled_check.isChecked(),
            notify_enabled=self.notify_check.isChecked(),
        )
