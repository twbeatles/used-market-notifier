"""Enhanced statistics dashboard."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QWidget,
)

from .mixins import (
    StatsActionsMixin,
    StatsCoreMixin,
    StatsRefreshMixin,
    StatsUiMixin,
)


class StatsWidget(
    StatsCoreMixin,  # pyright: ignore[reportGeneralTypeIssues]  # static-only cycle; runtime base is object
    StatsUiMixin,  # pyright: ignore[reportGeneralTypeIssues]  # static-only cycle; runtime base is object
    StatsRefreshMixin,  # pyright: ignore[reportGeneralTypeIssues]  # static-only cycle; runtime base is object
    StatsActionsMixin,  # pyright: ignore[reportGeneralTypeIssues]  # static-only cycle; runtime base is object
    QWidget,
):
    """Statistics dashboard with recent listings, price changes, and status history."""
