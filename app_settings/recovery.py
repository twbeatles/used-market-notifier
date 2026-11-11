"""Compatibility facade for settings recovery."""

from .manager import SettingsManager
from .mixins.recovery import SettingsRecoveryMixin

__all__ = ["SettingsManager", "SettingsRecoveryMixin"]
