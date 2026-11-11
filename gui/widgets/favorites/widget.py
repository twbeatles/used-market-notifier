# gui/favorites_widget.py
"""Favorites management widget"""

from PySide6.QtWidgets import QWidget

from .mixins import (
    FavoritesActionsMixin,
    FavoritesCoreMixin,
    FavoritesUiMixin,
)


class FavoritesWidget(
    FavoritesCoreMixin,  # pyright: ignore[reportGeneralTypeIssues]  # static-only cycle; runtime base is object
    FavoritesUiMixin,  # pyright: ignore[reportGeneralTypeIssues]  # static-only cycle; runtime base is object
    FavoritesActionsMixin,  # pyright: ignore[reportGeneralTypeIssues]  # static-only cycle; runtime base is object
    QWidget,
):
    """Favorites management widget."""
