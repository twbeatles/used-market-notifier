"""mixins mixins."""

from .actions import FavoritesActionsMixin
from .core import FavoritesCoreMixin
from .ui import FavoritesUiMixin

__all__ = [
    "FavoritesCoreMixin",
    "FavoritesUiMixin",
    "FavoritesActionsMixin",
]
