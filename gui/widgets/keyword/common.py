# gui/keyword_manager.py
"""Enhanced keyword management widget with modern card-based design"""

from PySide6.QtCore import Qt, Signal  # noqa: F401 # hub re-export (cards,widget)
from PySide6.QtWidgets import (  # noqa: F401 # hub re-export (cards,dialog,widget)
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import (  # noqa: F401 # hub re-export (dialog,widget)
    CaptionLabel,
    CheckBox,
    ComboBox,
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
from qfluentwidgets import (  # noqa: F401 # hub re-export (dialog,widget)
    FluentIcon as FIF,
)

from gui.loading_spinner import EmptyStateWidget  # noqa: F401 # hub re-export (widget)
from models import KeywordPreset, SearchKeyword  # noqa: F401 # hub re-export (cards,dialog,metadata,search_flow)
