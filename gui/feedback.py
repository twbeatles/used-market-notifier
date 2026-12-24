"""작업 흐름을 막지 않는 짧은 알림."""

from PySide6.QtWidgets import QWidget
from qfluentwidgets import InfoBar, InfoBarPosition


def notify(parent: QWidget, title: str, message: str = "", level: str = "success"):
    """level: success | info | warning | error"""
    show = getattr(InfoBar, level)
    return show(
        title,
        message,
        parent=parent.window(),
        position=InfoBarPosition.TOP,
        duration=6000 if level in {"warning", "error"} else 2500,
    )


__all__ = ["notify"]
