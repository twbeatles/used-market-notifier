# pyright: reportGeneralTypeIssues=false
"""Fluent 설정 페이지: ScrollArea + Pivot + QStackedWidget (KTrain §17-18).

탭 내용은 기존 settings_panels 믹스인 빌더를 그대로 재사용한다.
업데이트 그룹은 유지보수 탭에 자동 포함되지 않는다(UpdateSettingsMixin
미상속 → getattr 폴백으로 스킵). 업데이트는 하단 Navigation의 UpdatePage가 담당.
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import (
    InfoBar,
    InfoBarPosition,
    Pivot,
    PrimaryPushButton,
    PushButton,
    ScrollArea,
    SingleDirectionScrollArea,
    SubtitleLabel,
)

from backup_manager import BackupManager
from gui.design_tokens import DEFAULT_SPACING, PAGE_MARGIN
from gui.fluent_theme import make_scroll_area_seamless
from gui.settings_panels.mixins import (
    AutoTaggingSettingsMixin,
    GeneralSettingsMixin,
    MaintenanceSettingsMixin,
    MessageTemplatesSettingsMixin,
    NotificationSettingsMixin,
    ScheduleSettingsMixin,
    SellerSettingsMixin,
    SettingsPersistenceMixin,
)
from models import MessageTemplate, TagRule


class SettingsPage(
    GeneralSettingsMixin,  # pyright: ignore[reportGeneralTypeIssues]  # static-only cycle; runtime base is object
    NotificationSettingsMixin,  # pyright: ignore[reportGeneralTypeIssues]  # static-only cycle; runtime base is object
    ScheduleSettingsMixin,  # pyright: ignore[reportGeneralTypeIssues]  # static-only cycle; runtime base is object
    SellerSettingsMixin,  # pyright: ignore[reportGeneralTypeIssues]  # static-only cycle; runtime base is object
    MaintenanceSettingsMixin,  # pyright: ignore[reportGeneralTypeIssues]  # static-only cycle; runtime base is object
    AutoTaggingSettingsMixin,  # pyright: ignore[reportGeneralTypeIssues]  # static-only cycle; runtime base is object
    MessageTemplatesSettingsMixin,  # pyright: ignore[reportGeneralTypeIssues]  # static-only cycle; runtime base is object
    SettingsPersistenceMixin,  # pyright: ignore[reportGeneralTypeIssues]  # static-only cycle; runtime base is object
    ScrollArea,
):
    """Pivot 기반 설정 페이지."""

    _TABS: tuple[tuple[str, str, str], ...] = (
        ("general", "일반", "create_general_tab"),
        ("telegram", "텔레그램", "create_telegram_tab"),
        ("discord", "디스코드", "create_discord_tab"),
        ("slack", "슬랙", "create_slack_tab"),
        ("schedule", "스케줄", "create_schedule_tab"),
        ("seller", "차단 판매자", "create_seller_tab"),
        ("maintenance", "백업·정리", "create_maintenance_tab"),
        ("tagging", "자동 태깅", "create_auto_tagging_tab"),
        ("templates", "문의 문구", "create_message_templates_tab"),
    )

    def __init__(self, settings_manager, parent=None):
        super().__init__(parent)
        self.setObjectName("settingsInterface")
        self.settings = settings_manager
        self.backup_manager = BackupManager()
        self._tag_rules: list[TagRule] = []
        self._message_templates: list[MessageTemplate] = []

        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(PAGE_MARGIN, 0, PAGE_MARGIN, PAGE_MARGIN)
        self.stacked = QStackedWidget(self)
        layout.addWidget(self.stacked, 1)

        # 탭과 저장 버튼은 스크롤과 함께 사라지지 않도록 뷰포트 밖에 고정한다.
        self.header = QWidget(self)
        header_layout = QVBoxLayout(self.header)
        header_layout.setContentsMargins(PAGE_MARGIN, PAGE_MARGIN, PAGE_MARGIN, 8)
        header_layout.setSpacing(DEFAULT_SPACING)

        title_row = QHBoxLayout()
        title_row.setSpacing(DEFAULT_SPACING)
        title_row.addWidget(SubtitleLabel("설정", self))
        title_row.addStretch()
        self.reload_btn = PushButton("변경 취소", self)
        self.reload_btn.setToolTip(
            "저장하지 않은 변경을 버리고 저장된 설정을 불러옵니다"
        )
        self.reload_btn.clicked.connect(self._on_reload_clicked)
        title_row.addWidget(self.reload_btn)
        self.save_btn = PrimaryPushButton("저장", self)
        self.save_btn.clicked.connect(self._on_save_clicked)
        title_row.addWidget(self.save_btn)
        header_layout.addLayout(title_row)

        self.pivot = Pivot(self)
        pivot_area = SingleDirectionScrollArea(self, Qt.Orientation.Horizontal)
        pivot_area.setWidgetResizable(True)
        pivot_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        pivot_area.setFixedHeight(48)
        header_layout.addWidget(pivot_area)

        self._tab_keys: list[str] = []
        for key, title, builder_name in self._TABS:
            builder = getattr(self, builder_name)
            tab = builder()
            self._tab_keys.append(key)
            self.pivot.addItem(key, title)
            self.stacked.addWidget(tab)
        self.pivot.setCurrentItem(self._tab_keys[0])
        self.pivot.currentItemChanged.connect(self._on_pivot_changed)

        pivot_area.setWidget(self.pivot)
        make_scroll_area_seamless(pivot_area)
        self.setWidget(container)
        make_scroll_area_seamless(self)
        self._place_header()

        self.load_settings()

    def _place_header(self) -> None:
        height = self.header.sizeHint().height()
        self.setViewportMargins(0, height, 0, 0)
        self.header.setGeometry(0, 0, self.width(), height)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if hasattr(self, "header"):
            self._place_header()

    # -- internal -------------------------------------------------------------
    def _get_parent_db(self):
        from gui.settings_panels.host import resolve_host_db, resolve_settings_host

        return resolve_host_db(resolve_settings_host(self))

    def _on_pivot_changed(self, key: str) -> None:
        if key in self._tab_keys:
            self.stacked.setCurrentIndex(self._tab_keys.index(key))
            self.verticalScrollBar().setValue(0)
        if key == "seller":
            # Sellers can be blocked from other pages; refresh when the tab is shown.
            self.load_blocked_sellers()

    def _on_reload_clicked(self) -> None:
        self.load_settings()
        InfoBar.info(
            "설정",
            "저장된 설정으로 되돌렸습니다.",
            parent=self.window(),
            position=InfoBarPosition.TOP,
        )

    def _on_save_clicked(self) -> None:
        ok = self.persist_settings_form()
        ok = bool(self.settings.save()) and ok
        if not ok:
            InfoBar.error(
                "저장 실패",
                "설정을 저장하지 못했습니다. 디스크 여유 공간과 파일 권한을 확인한 뒤 다시 시도하세요.",
                parent=self.window(),
                position=InfoBarPosition.TOP,
            )
            return
        InfoBar.success(
            "저장 완료",
            "설정을 저장했습니다. 자동 태깅 규칙은 모니터링 재시작 시 적용됩니다.",
            parent=self.window(),
            position=InfoBarPosition.TOP,
        )
        window = self.window()
        apply_after = getattr(window, "_apply_settings_after_save", None)
        if callable(apply_after):
            apply_after()


__all__ = ["SettingsPage"]
