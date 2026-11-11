"""Compatibility facade for settings serialization."""

from .manager import SettingsManager
from .mixins.serialization import SettingsSerializationMixin

__all__ = ["SettingsManager", "SettingsSerializationMixin"]
