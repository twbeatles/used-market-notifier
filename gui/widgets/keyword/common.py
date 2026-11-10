# gui/keyword_manager.py
"""Enhanced keyword management widget with modern card-based design"""

from PySide6.QtWidgets import (  # noqa: F401 # hub re-export (cards,dialog,widget)
    QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem,
    QPushButton, QDialog, QFormLayout, QLineEdit, QSpinBox, QComboBox,
    QCheckBox, QLabel, QGroupBox, QMessageBox, QTextEdit, QFrame,
    QScrollArea, QGridLayout, QSizePolicy, QGraphicsDropShadowEffect,
    QInputDialog
)
from PySide6.QtCore import Qt, Signal  # noqa: F401 # hub re-export (cards,widget)
from qfluentwidgets import (  # noqa: F401 # hub re-export (dialog,widget)
    CaptionLabel,
    CheckBox,
    ComboBox,
    FluentIcon as FIF,
    InfoBar,
    InfoBarPosition,
    LineEdit,
    PrimaryPushButton,
    PushButton,
    ScrollArea,
    SpinBox,
    SubtitleLabel,
    TextEdit,
)
from gui.loading_spinner import EmptyStateWidget  # noqa: F401 # hub re-export (widget)
from models import SearchKeyword, KeywordPreset  # noqa: F401 # hub re-export (cards,dialog,metadata,search_flow)
