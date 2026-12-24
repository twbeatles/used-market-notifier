"""OS 테마 자동 연동 + 네이티브 Qt 위젯 보정 (KTrain theme.py 복제)."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication, QPalette
from PySide6.QtWidgets import QApplication, QFrame, QScrollArea, QWidget
from qfluentwidgets import Theme, isDarkTheme, setFontFamilies, setTheme

from models import ThemeMode

_POLL_MS = 3000


_active_mode = ThemeMode.SYSTEM

# Fluent 기본 글꼴 목록에는 한글 글꼴이 없어 대체 글꼴에 의존하게 된다.
FONT_FAMILIES = ["Segoe UI", "Malgun Gothic", "Noto Sans KR"]


def setup_app_theme(app: QApplication, mode: ThemeMode = ThemeMode.SYSTEM) -> None:
    """QApplication 생성 직후, 윈도우 생성 전에 호출."""
    setFontFamilies(FONT_FAMILIES)
    font = app.font()
    font.setFamilies(FONT_FAMILIES)
    app.setFont(font)
    apply_theme_mode(mode)
    _install_theme_watcher(app)


def apply_theme_mode(mode: ThemeMode) -> None:
    """설정의 테마 모드를 Fluent 테마와 네이티브 Qt 위젯에 반영."""
    global _active_mode
    _active_mode = mode
    if mode == ThemeMode.DARK:
        setTheme(Theme.DARK)
    elif mode == ThemeMode.LIGHT:
        setTheme(Theme.LIGHT)
    else:
        setTheme(Theme.AUTO)
        sync_system_theme()
    sync_native_palette()


def _build_palette(dark: bool) -> QPalette:
    role = QPalette.ColorRole
    colors = (
        {
            role.Window: "#272727",
            role.Base: "#2D2D2D",
            role.AlternateBase: "#323232",
            role.Button: "#333333",
            role.ToolTipBase: "#2D2D2D",
            role.Mid: "#4A4A4A",
            role.PlaceholderText: "#A6A6A6",
        }
        if dark
        else {
            role.Window: "#F9F9F9",
            role.Base: "#FFFFFF",
            role.AlternateBase: "#F3F3F3",
            role.Button: "#FBFBFB",
            role.ToolTipBase: "#FFFFFF",
            role.Mid: "#C8C8C8",
            role.PlaceholderText: "#6B6B6B",
        }
    )
    text = "#F2F2F2" if dark else "#1B1B1B"
    for text_role in (role.WindowText, role.Text, role.ButtonText, role.ToolTipText):
        colors[text_role] = text
    colors[role.Highlight] = "#0067B8"
    colors[role.HighlightedText] = "#FFFFFF"
    palette = QPalette(QColor(colors[role.Button]), QColor(colors[role.Window]))
    for color_role, value in colors.items():
        palette.setColor(color_role, QColor(value))
    disabled = QColor("#8A8A8A" if dark else "#767676")
    for text_role in (role.WindowText, role.Text, role.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, text_role, disabled)
    return palette


def sync_native_palette() -> None:
    """네이티브 Qt 위젯(대화상자, 메뉴, 그룹 상자)도 앱 테마를 따르게 한다."""
    app = QApplication.instance()
    if not isinstance(app, QApplication):
        return
    hints = QGuiApplication.styleHints()
    if hasattr(hints, "setColorScheme"):  # Qt 6.8+
        scheme = {
            ThemeMode.DARK: Qt.ColorScheme.Dark,
            ThemeMode.LIGHT: Qt.ColorScheme.Light,
        }.get(_active_mode, Qt.ColorScheme.Unknown)
        hints.setColorScheme(scheme)
    app.setPalette(_build_palette(isDarkTheme()))


def is_system_dark_mode() -> bool:
    """OS 다크모드 여부 (darkdetect 우선, Windows 레지스트리 폴백)."""
    try:
        import darkdetect

        return darkdetect.theme() == "Dark"
    except Exception:  # noqa: BLE001, S110
        pass
    try:
        import sys

        if sys.platform == "win32":
            import winreg

            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
            )
            value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            winreg.CloseKey(key)
            return value == 0  # 0 = dark mode, 1 = light mode
    except Exception:  # noqa: BLE001, S110
        pass
    return True  # Default to dark mode


def sync_system_theme() -> None:
    """OS 다크/라이트 설정을 qfluentwidgets에 반영. '시스템' 모드에서만 동작한다."""
    if _active_mode != ThemeMode.SYSTEM:
        return
    try:
        import darkdetect

        system = darkdetect.theme()
    except Exception:  # noqa: BLE001
        return

    target = {"Dark": Theme.DARK, "Light": Theme.LIGHT}.get(system or "")
    if target is None or (target == Theme.DARK) == isDarkTheme():
        return
    setTheme(target)
    sync_native_palette()


def _install_theme_watcher(app: QApplication) -> None:
    hints = QGuiApplication.styleHints()
    if hasattr(hints, "colorSchemeChanged"):
        hints.colorSchemeChanged.connect(
            lambda _scheme: QTimer.singleShot(0, sync_system_theme)
        )

    timer = QTimer(app)
    timer.timeout.connect(sync_system_theme)
    timer.start(_POLL_MS)


def configure_fluent_window(window: QWidget) -> None:
    """FluentWindow 계열 Mica/배경 깨짐 완화 (기본 OFF)."""
    set_mica = getattr(window, "setMicaEffectEnabled", None)
    if callable(set_mica):
        try:
            set_mica(False)
        except Exception:  # noqa: BLE001, S110
            pass


def make_scroll_area_seamless(area: QScrollArea) -> None:
    """스크롤 영역이 페이지 배경 위에 별도 판으로 보이지 않게 한다. setWidget() 뒤에 호출."""
    area.setFrameShape(QFrame.Shape.NoFrame)
    area.viewport().setAutoFillBackground(False)
    content = area.widget()
    if content is not None:
        content.setAutoFillBackground(False)


def positive_color() -> QColor:
    """'시세보다 낮음', '목표가 도달'처럼 구매자에게 유리한 상태의 글자색."""
    return QColor("#7BD88F" if isDarkTheme() else "#0B6A2B")


def platform_accent_color(platform: str) -> str:
    """도메인 상태 표현용 플랫폼 색상 (Fluent accent 대체 아님)."""
    return {
        "danggeun": "#FF6F00",
        "bunjang": "#F50057",
        "joonggonara": "#2E7D32",
    }.get(platform, "#0078D4")


__all__ = [
    "apply_theme_mode",
    "configure_fluent_window",
    "is_system_dark_mode",
    "make_scroll_area_seamless",
    "platform_accent_color",
    "positive_color",
    "setup_app_theme",
    "sync_native_palette",
    "sync_system_theme",
]
