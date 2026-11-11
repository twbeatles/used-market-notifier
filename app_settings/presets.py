"""Compatibility facade for settings presets."""

from .manager import SettingsManager
from .mixins.presets import PresetSettingsMixin

__all__ = ["SettingsManager", "PresetSettingsMixin"]
