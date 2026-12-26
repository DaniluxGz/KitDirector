from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

PALETTE = {
    "bg_main": "#080B10",
    "bg_panel": "#10151D",
    "bg_elevated": "#141B25",
    "bg_input": "#0B0F16",
    "border": "#202C38",
    "border_hover": "#2E4052",
    "neon_green": "#00FF9D",
    "cyan": "#00D9FF",
    "text_primary": "#E6EDF3",
    "text_secondary": "#8492A6",
    "warning": "#FFB454",
    "error": "#FF4757",
}

TONE_COLORS = {
    "neutral": "#8492A6",
    "accent": "#00D9FF",
    "success": "#00FF9D",
    "warning": "#FFB454",
    "error": "#FF4757",
}

STAGE_STATUS_META = {
    "pending": ("PENDIENTE", "#8492A6", "#161E29"),
    "running": ("EJECUTANDO", "#00D9FF", "#0A2230"),
    "completed": ("COMPLETADA", "#00FF9D", "#08291E"),
    "error": ("ERROR", "#FF4757", "#2A1016"),
    "cancelled": ("CANCELADA", "#FFB454", "#2B200F"),
}

UI_FONT_FAMILY = "Segoe UI"
MONO_FONT_FAMILY = "Cascadia Code, Consolas, Courier New"


def make_mono_font(size: int = 10, bold: bool = False) -> QFont:
    """Create a crisp monospace font for terminal logs, counters, and identifiers."""
    font = QFont("Cascadia Code", size)
    font.setStyleHint(QFont.StyleHint.Monospace)
    font.setBold(bold)
    return font


def build_stylesheet() -> str:
    """Return the global cyber intelligence terminal QSS stylesheet."""
    p = PALETTE
    return f"""
    QMainWindow, QDialog, QWidget#RootWindow {{
        background-color: {p['bg_main']};
        color: {p['text_primary']};
        font-family: "{UI_FONT_FAMILY}", sans-serif;
        font-size: 13px;
    }}

    QSplitter::handle {{
        background-color: {p['border']};
        width: 2px;
    }}
    QSplitter::handle:hover {{
        background-color: {p['cyan']};
    }}

    QFrame#PanelCard {{
        background-color: {p['bg_panel']};
        border: 1px solid {p['border']};
        border-radius: 10px;
    }}

    QFrame#HeaderBar {{
        background-color: {p['bg_panel']};
        border: 1px solid {p['border']};
        border-radius: 10px;
    }}

    QLabel#SectionEyebrow {{
        color: {p['cyan']};
        font-family: {MONO_FONT_FAMILY};
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 1px;
    }}

    QLabel#MutedLabel {{
        color: {p['text_secondary']};
        font-size: 12px;
    }}

    QLabel#FieldLabel {{
        color: {p['text_primary']};
        font-size: 12px;
        font-weight: 600;
    }}

    QLineEdit, QPlainTextEdit, QSpinBox, QComboBox {{
        background-color: {p['bg_input']};
        color: {p['text_primary']};
        border: 1px solid {p['border']};
        border-radius: 6px;
        padding: 6px 9px;
        selection-background-color: #164458;
        selection-color: {p['text_primary']};
    }}

    QLineEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QComboBox:focus {{
        border: 1px solid {p['cyan']};
    }}

    QLineEdit:disabled, QSpinBox:disabled {{
        color: {p['text_secondary']};
        background-color: #090C11;
    }}

    QComboBox::drop-down {{
        border: none;
        width: 22px;
    }}

    QComboBox QAbstractItemView {{
        background-color: {p['bg_elevated']};
        color: {p['text_primary']};
        border: 1px solid {p['border_hover']};
        selection-background-color: #133242;
        selection-color: {p['neon_green']};
    }}

    QCheckBox {{
        color: {p['text_primary']};
        spacing: 8px;
    }}

    QCheckBox::indicator {{
        width: 16px;
        height: 16px;
        border-radius: 4px;
        border: 1px solid {p['border_hover']};
        background-color: {p['bg_input']};
    }}

    QCheckBox::indicator:checked {{
        background-color: #0A2E24;
        border: 1px solid {p['neon_green']};
    }}

    QPushButton {{
        background-color: {p['bg_elevated']};
        color: {p['text_primary']};
        border: 1px solid {p['border_hover']};
        border-radius: 7px;
        padding: 7px 12px;
        font-weight: 600;
    }}

    QPushButton:hover {{
        border-color: {p['cyan']};
        background-color: #182330;
    }}

    QPushButton:pressed {{
        background-color: #0E1722;
    }}

    QPushButton:disabled {{
        color: #4E5B6B;
        border-color: #1A232E;
        background-color: #0D1219;
    }}

    QPushButton#PrimaryAction {{
        background-color: #072C22;
        color: {p['neon_green']};
        border: 1px solid {p['neon_green']};
        border-radius: 8px;
        padding: 12px 18px;
        font-family: {MONO_FONT_FAMILY};
        font-size: 13px;
        font-weight: 700;
        letter-spacing: 1px;
    }}

    QPushButton#PrimaryAction:hover {{
        background-color: #0B3E30;
    }}

    QPushButton#PrimaryAction:disabled {{
        background-color: #0F171A;
        color: #3B5C52;
        border-color: #1E332D;
    }}

    QPushButton#DangerAction {{
        background-color: #261017;
        color: {p['error']};
        border: 1px solid #6E2430;
        border-radius: 8px;
        padding: 12px 14px;
        font-weight: 700;
    }}

    QPushButton#DangerAction:hover {{
        border-color: {p['error']};
        background-color: #36151F;
    }}

    QPushButton#DangerAction:disabled {{
        background-color: #12141A;
        color: #4B383E;
        border-color: #232029;
    }}

    QPushButton#AccentButton {{
        background-color: #0B2533;
        color: {p['cyan']};
        border: 1px solid #1E5A75;
    }}

    QPushButton#AccentButton:hover {{
        border-color: {p['cyan']};
        background-color: #103244;
    }}

    QPushButton#OptionPill {{
        background-color: {p['bg_input']};
        color: {p['text_secondary']};
        border: 1px solid {p['border']};
        border-radius: 6px;
        padding: 5px 10px;
        font-size: 12px;
        font-weight: 600;
    }}
    QPushButton#OptionPill:hover {{
        color: {p['text_primary']};
        border-color: {p['border_hover']};
    }}
    QPushButton#OptionPill:checked {{
        background-color: #0B2A38;
        color: {p['cyan']};
        border: 1px solid {p['cyan']};
    }}

    QPushButton#ProfileCardBtn {{
        background-color: {p['bg_input']};
        color: {p['text_primary']};
        border: 1px solid {p['border']};
        border-radius: 8px;
        padding: 9px 10px;
        text-align: left;
        font-weight: 600;
    }}
    QPushButton#ProfileCardBtn:hover {{
        border-color: {p['border_hover']};
        background-color: #131B26;
    }}
    QPushButton#ProfileCardBtn:checked {{
        background-color: #082722;
        color: {p['neon_green']};
        border: 1px solid {p['neon_green']};
    }}

    QFrame#PlanCard {{
        background-color: #0B121B;
        border: 1px solid #1C3A4A;
        border-radius: 8px;
    }}

    QFrame#WarningBanner {{
        background-color: #241B0D;
        border: 1px solid #6E4E1B;
        border-radius: 6px;
    }}

    QProgressBar {{
        background-color: {p['bg_input']};
        border: 1px solid {p['border']};
        border-radius: 6px;
        height: 12px;
        text-align: center;
        color: transparent;
    }}

    QProgressBar::chunk {{
        background: qlineargradient(
            x1:0, y1:0, x2:1, y2:0,
            stop:0 {p['cyan']},
            stop:1 {p['neon_green']}
        );
        border-radius: 5px;
    }}

    QTabWidget::pane {{
        border: 1px solid {p['border']};
        border-radius: 8px;
        background-color: {p['bg_input']};
        top: -1px;
    }}

    QTabBar::tab {{
        background-color: {p['bg_elevated']};
        color: {p['text_secondary']};
        border: 1px solid {p['border']};
        border-bottom: none;
        border-top-left-radius: 6px;
        border-top-right-radius: 6px;
        padding: 8px 14px;
        margin-right: 4px;
        font-weight: 600;
    }}

    QTabBar::tab:selected {{
        background-color: {p['bg_input']};
        color: {p['cyan']};
        border-color: {p['cyan']};
    }}

    QTabBar::tab:hover:!selected {{
        color: {p['text_primary']};
    }}

    QTableView {{
        background-color: {p['bg_input']};
        alternate-background-color: #0E141D;
        color: {p['text_primary']};
        gridline-color: #18222C;
        border: none;
        selection-background-color: #113244;
        selection-color: {p['neon_green']};
    }}

    QHeaderView::section {{
        background-color: {p['bg_elevated']};
        color: {p['text_secondary']};
        border: none;
        border-right: 1px solid {p['border']};
        border-bottom: 1px solid {p['border']};
        padding: 7px 8px;
        font-family: {MONO_FONT_FAMILY};
        font-size: 11px;
        font-weight: 700;
    }}

    QPlainTextEdit#TerminalOutput {{
        background-color: #06090D;
        color: {p['text_primary']};
        border: 1px solid {p['border']};
        border-radius: 8px;
        padding: 8px;
        font-family: {MONO_FONT_FAMILY};
        font-size: 12px;
    }}

    QTextBrowser#ReportViewer {{
        background-color: #090D13;
        color: {p['text_primary']};
        border: none;
        padding: 12px;
    }}

    QScrollArea {{
        border: none;
        background-color: transparent;
    }}

    QScrollBar:vertical {{
        background: {p['bg_main']};
        width: 9px;
        border-radius: 4px;
    }}
    QScrollBar::handle:vertical {{
        background: {p['border_hover']};
        border-radius: 4px;
        min-height: 28px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {p['cyan']};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}
    QScrollBar:horizontal {{
        background: {p['bg_main']};
        height: 9px;
        border-radius: 4px;
    }}
    QScrollBar::handle:horizontal {{
        background: {p['border_hover']};
        border-radius: 4px;
        min-width: 28px;
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0px;
    }}

    QToolTip {{
        background-color: #121B26;
        color: {p['text_primary']};
        border: 1px solid {p['cyan']};
        padding: 6px;
        border-radius: 4px;
    }}

    QMenu {{
        background-color: {p['bg_elevated']};
        color: {p['text_primary']};
        border: 1px solid {p['border_hover']};
        border-radius: 6px;
        padding: 4px;
    }}
    QMenu::item {{
        padding: 6px 14px;
        border-radius: 4px;
    }}
    QMenu::item:selected {{
        background-color: #123142;
        color: {p['neon_green']};
    }}
    QMenu::separator {{
        height: 1px;
        background: {p['border']};
        margin: 4px 6px;
    }}
    """


def build_report_css() -> str:
    """Return CSS for rendering market_report.md inside QTextBrowser."""
    p = PALETTE
    return f"""
    body {{
        color: {p['text_primary']};
        font-family: "{UI_FONT_FAMILY}", sans-serif;
        font-size: 13px;
        line-height: 1.5;
    }}
    h1 {{
        color: {p['neon_green']};
        font-size: 20px;
        border-bottom: 1px solid {p['border']};
        padding-bottom: 6px;
    }}
    h2 {{
        color: {p['cyan']};
        font-size: 16px;
        margin-top: 18px;
    }}
    h3 {{
        color: {p['text_primary']};
        font-size: 14px;
        margin-top: 14px;
    }}
    h4 {{
        color: {p['warning']};
        font-size: 13px;
        margin-top: 10px;
    }}
    a {{
        color: {p['cyan']};
        text-decoration: none;
    }}
    table {{
        border-collapse: collapse;
        width: 100%;
        margin: 8px 0 14px 0;
    }}
    th {{
        background-color: {p['bg_elevated']};
        color: {p['cyan']};
        border: 1px solid {p['border']};
        padding: 6px 8px;
        text-align: left;
    }}
    td {{
        background-color: {p['bg_panel']};
        border: 1px solid {p['border']};
        padding: 5px 8px;
    }}
    li {{
        margin-bottom: 3px;
    }}
    """


class StatusPill(QFrame):
    """Compact status indicator pill with a glowing dot and monospace label."""

    def __init__(self, text: str = "", tone: str = "neutral", parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.setSpacing(6)

        self.dot = QLabel("●")
        self.label = QLabel(text)
        self.label.setFont(make_mono_font(9, bold=True))

        layout.addWidget(self.dot)
        layout.addWidget(self.label)
        self.set_status(text, tone)

    def set_status(self, text: str, tone: str = "neutral") -> None:
        color = TONE_COLORS.get(tone, TONE_COLORS["neutral"])
        self.label.setText(text)
        self.dot.setStyleSheet(f"color: {color}; font-size: 10px; border: none;")
        self.label.setStyleSheet(f"color: {color}; border: none;")
        self.setStyleSheet(
            f"QFrame {{ background-color: #0D131C; border: 1px solid {color}; border-radius: 12px; }}"
        )


class CollapsibleSection(QFrame):
    """Collapsible configuration card keeping advanced controls accessible yet unobtrusive."""

    def __init__(self, title: str, expanded: bool = False, summary: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("PanelCard")
        self._expanded = expanded

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 8)
        root.setSpacing(6)

        header = QHBoxLayout()
        header.setSpacing(6)

        self.toggle_btn = QToolButton()
        self.toggle_btn.setCheckable(True)
        self.toggle_btn.setChecked(expanded)
        self.toggle_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.toggle_btn.setArrowType(
            Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow
        )
        self.toggle_btn.setText(f" {title}")
        self.toggle_btn.setStyleSheet(
            "QToolButton { border: none; color: #E6EDF3; font-weight: 700; font-size: 12px; background: transparent; }"
            "QToolButton:hover { color: #00D9FF; }"
        )
        self.toggle_btn.toggled.connect(self._on_toggled)

        self.summary_label = QLabel(summary)
        self.summary_label.setFont(make_mono_font(9))
        self.summary_label.setStyleSheet(f"color: {PALETTE['text_secondary']}; border: none;")
        self.summary_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        header.addWidget(self.toggle_btn)
        header.addWidget(self.summary_label, 1)
        root.addLayout(header)

        self.body_widget = QWidget()
        self.body_layout = QVBoxLayout(self.body_widget)
        self.body_layout.setContentsMargins(4, 6, 4, 2)
        self.body_layout.setSpacing(8)
        self.body_widget.setVisible(expanded)
        root.addWidget(self.body_widget)

    def _on_toggled(self, checked: bool) -> None:
        self._expanded = checked
        self.toggle_btn.setArrowType(
            Qt.ArrowType.DownArrow if checked else Qt.ArrowType.RightArrow
        )
        self.body_widget.setVisible(checked)

    def set_summary(self, summary: str) -> None:
        self.summary_label.setText(summary)


class StageCard(QFrame):
    """Visual pipeline step indicator showing step number, title, status badge, and live detail."""

    def __init__(self, step_num: int, title: str, parent=None):
        super().__init__(parent)
        self._step_num = step_num
        self._state = "pending"

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(10)

        self.index_label = QLabel(f"0{step_num}")
        self.index_label.setFont(make_mono_font(11, bold=True))
        self.index_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.index_label.setFixedSize(28, 28)

        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        self.title_label = QLabel(title)
        self.title_label.setStyleSheet("font-weight: 700; font-size: 12px; border: none;")
        self.detail_label = QLabel("En espera")
        self.detail_label.setFont(make_mono_font(9))
        self.detail_label.setStyleSheet(f"color: {PALETTE['text_secondary']}; border: none;")
        text_col.addWidget(self.title_label)
        text_col.addWidget(self.detail_label)

        self.badge_label = QLabel("PENDIENTE")
        self.badge_label.setFont(make_mono_font(9, bold=True))
        self.badge_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.badge_label.setFixedWidth(92)

        layout.addWidget(self.index_label)
        layout.addLayout(text_col, 1)
        layout.addWidget(self.badge_label)
        self.set_state("pending", "En espera")

    def set_state(self, state: str, detail: str = "") -> None:
        self._state = state
        badge_text, fg, bg = STAGE_STATUS_META.get(state, STAGE_STATUS_META["pending"])
        border_color = fg if state in ("running", "error", "completed") else PALETTE["border"]

        self.setStyleSheet(
            f"QFrame {{ background-color: {PALETTE['bg_elevated']}; border: 1px solid {border_color}; border-radius: 8px; }}"
        )
        self.index_label.setStyleSheet(
            f"background-color: {bg}; color: {fg}; border: 1px solid {fg}; border-radius: 6px;"
        )
        self.badge_label.setText(badge_text)
        self.badge_label.setStyleSheet(
            f"background-color: {bg}; color: {fg}; border: 1px solid {fg}; border-radius: 5px; padding: 3px 6px;"
        )
        if detail:
            self.detail_label.setText(detail)
        elif state == "pending":
            self.detail_label.setText("En espera")
        elif state == "completed":
            self.detail_label.setText("Completada")

    def pulse(self, bright: bool) -> None:
        if self._state != "running":
            return
        border = PALETTE["neon_green"] if bright else PALETTE["cyan"]
        self.setStyleSheet(
            f"QFrame {{ background-color: {PALETTE['bg_elevated']}; border: 1px solid {border}; border-radius: 8px; }}"
        )


class StatCard(QFrame):
    """Monospace telemetry card for live operational metrics."""

    def __init__(self, label: str, initial_value: str = "0", accent: str = PALETTE["cyan"], parent=None):
        super().__init__(parent)
        self._accent = accent
        self.setStyleSheet(
            f"QFrame {{ background-color: {PALETTE['bg_elevated']}; border: 1px solid {PALETTE['border']}; border-radius: 8px; }}"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(3)

        self.title_lbl = QLabel(label.upper())
        self.title_lbl.setFont(make_mono_font(8, bold=True))
        self.title_lbl.setStyleSheet(f"color: {PALETTE['text_secondary']}; border: none;")

        self.value_lbl = QLabel(initial_value)
        self.value_lbl.setFont(make_mono_font(15, bold=True))
        self.value_lbl.setStyleSheet(f"color: {accent}; border: none;")

        layout.addWidget(self.title_lbl)
        layout.addWidget(self.value_lbl)

    def set_value(self, value: str) -> None:
        self.value_lbl.setText(value)
