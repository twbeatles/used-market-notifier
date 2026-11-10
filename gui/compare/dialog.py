# gui/compare_dialog.py
"""Enhanced dialog for comparing multiple listings side by side"""

from PySide6.QtWidgets import (
    QDialog
)


from .mixins import (
    CompareUiMixin,
    CompareActionsMixin,
)

class CompareDialog(
    CompareUiMixin,  # pyright: ignore[reportGeneralTypeIssues]  # static-only cycle; runtime base is object
    CompareActionsMixin,  # pyright: ignore[reportGeneralTypeIssues]  # static-only cycle; runtime base is object
    QDialog,
):
    """CompareDialog dialog."""

    def __init__(self, listings: list, parent=None):
        super().__init__(parent)
        self.listings = listings
        self.notes = {}  # Row notes for comparison
        self.setup_ui()

