# gui/export_dialog.py
"""Enhanced export dialog with filtering options"""

from collections.abc import Mapping

from PySide6.QtWidgets import QDialog

from .mixins import (
    ExportActionsMixin,
    ExportUiMixin,
)


class ExportDialog(
    ExportUiMixin,  # pyright: ignore[reportGeneralTypeIssues]  # static-only cycle; runtime base is object
    ExportActionsMixin,  # pyright: ignore[reportGeneralTypeIssues]  # static-only cycle; runtime base is object
    QDialog,
):
    """ExportDialog dialog."""

    def __init__(
        self, db, current_filters: Mapping[str, object] | None = None, parent=None
    ):
        super().__init__(parent)
        self.db = db
        self.current_filters = current_filters or {}
        self.setup_ui()
