import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from PySide6.QtCore import (
    QProcess,
    QProcessEnvironment,
    QSortFilterProxyModel,
    Qt,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QGuiApplication,
    QKeySequence,
    QShortcut,
    QStandardItem,
    QStandardItemModel,
    QTextCharFormat,
    QTextCursor,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QTableView,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from config import get_default_config, load_config, save_config
from gui_state import (
    DEPTH_LEVELS,
    RESEARCH_PROFILES,
    RunProgressState,
    WorkspaceSnapshot,
    apply_depth,
    apply_profile,
    build_ai_report_prompt,
    build_research_plan_summary,
    check_api_key_status,
    classify_log_line,
    delete_custom_profile,
    detect_depth_id,
    detect_profile_id,
    inspect_workspace_results,
    load_custom_profiles,
    normalize_queries,
    parse_engine_line,
    parse_imported_json,
    parse_iso_duration,
    purge_workspace_results,
    save_custom_profile,
)
from ui_theme import (
    PALETTE,
    CollapsibleSection,
    StageCard,
    StatCard,
    StatusPill,
    build_report_css,
    build_stylesheet,
    make_mono_font,
)

BASE_DIR = Path(__file__).resolve().parent

ORDER_OPTIONS = [
    ("Vistas (viewCount)", "viewCount"),
    ("Relevancia (relevance)", "relevance"),
    ("Fecha (date)", "date"),
    ("Valoración (rating)", "rating"),
]

DURATION_OPTIONS = [
    ("Media · 4 a 20 min (medium)", "medium"),
    ("Cualquiera (any)", "any"),
    ("Corta · < 4 min (short)", "short"),
    ("Larga · > 20 min (long)", "long"),
]


class OptionalIntControl(QWidget):
    """SpinBox paired with a 'Sin límite' checkbox for nullable integer config fields."""

    valueChanged = Signal()

    def __init__(self, minimum: int, maximum: int, suffix: str = "", parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.spin = QSpinBox()
        self.spin.setRange(minimum, maximum)
        if suffix:
            self.spin.setSuffix(suffix)
        self.spin.valueChanged.connect(lambda _: self.valueChanged.emit())

        self.none_check = QCheckBox("Sin límite")
        self.none_check.toggled.connect(self._sync_enabled)

        layout.addWidget(self.spin, 1)
        layout.addWidget(self.none_check)

    def _sync_enabled(self, is_none: bool) -> None:
        self.spin.setEnabled(not is_none)
        self.valueChanged.emit()

    def set_value(self, value: int | None) -> None:
        self.blockSignals(True)
        self.spin.blockSignals(True)
        self.none_check.blockSignals(True)
        if value is None:
            self.none_check.setChecked(True)
            self.spin.setEnabled(False)
        else:
            self.none_check.setChecked(False)
            self.spin.setEnabled(True)
            self.spin.setValue(value)
        self.none_check.blockSignals(False)
        self.spin.blockSignals(False)
        self.blockSignals(False)

    def value(self) -> int | None:
        return None if self.none_check.isChecked() else int(self.spin.value())


class ImportConfigDialog(QDialog):
    """Modal dialog to paste, validate, preview, and apply AI-generated JSON configs."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Importar configuración JSON (ChatGPT / Claude)")
        self.resize(620, 540)
        self.validated_config: dict | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        intro = QLabel(
            "Pega aquí la configuración JSON generada por tu IA. "
            "Se validará y mostrará un resumen antes de aplicarla (no inicia la investigación)."
        )
        intro.setWordWrap(True)
        intro.setStyleSheet(f"color: {PALETTE['text_secondary']};")
        layout.addWidget(intro)

        self.json_edit = QPlainTextEdit()
        self.json_edit.setFont(make_mono_font(10))
        self.json_edit.setPlaceholderText('{\n  "search": { ... },\n  "research": { ... },\n  "filters": { ... }\n}')
        self.json_edit.textChanged.connect(self._on_text_edited)
        layout.addWidget(self.json_edit, 1)

        self.status_lbl = QLabel("")
        self.status_lbl.setWordWrap(True)
        self.status_lbl.setFont(make_mono_font(9))
        layout.addWidget(self.status_lbl)

        self.preview_card = QFrame()
        self.preview_card.setObjectName("PlanCard")
        p_layout = QVBoxLayout(self.preview_card)
        p_layout.setContentsMargins(10, 8, 10, 8)
        self.preview_lbl = QLabel("Pulsa «Validar y previsualizar» para verificar el JSON.")
        self.preview_lbl.setWordWrap(True)
        self.preview_lbl.setStyleSheet(f"color: {PALETTE['text_secondary']}; font-size: 12px; border: none;")
        p_layout.addWidget(self.preview_lbl)
        layout.addWidget(self.preview_card)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.validate_btn = QPushButton("Validar y previsualizar")
        self.validate_btn.setObjectName("AccentButton")
        self.validate_btn.clicked.connect(self._validate)

        self.apply_btn = QPushButton("Aplicar configuración")
        self.apply_btn.setObjectName("PrimaryAction")
        self.apply_btn.setEnabled(False)
        self.apply_btn.clicked.connect(self.accept)

        cancel_btn = QPushButton("Cancelar")
        cancel_btn.clicked.connect(self.reject)

        btn_row.addWidget(self.validate_btn)
        btn_row.addStretch(1)
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(self.apply_btn)
        layout.addLayout(btn_row)

    def _on_text_edited(self) -> None:
        self.validated_config = None
        self.apply_btn.setEnabled(False)
        self.status_lbl.setText("")

    def _validate(self) -> None:
        try:
            cfg = parse_imported_json(self.json_edit.toPlainText())
        except ValueError as err:
            self.validated_config = None
            self.apply_btn.setEnabled(False)
            self.status_lbl.setStyleSheet(f"color: {PALETTE['error']};")
            self.status_lbl.setText(f"Error de validación: {err}")
            self.preview_lbl.setText("Corrige el JSON e inténtalo de nuevo.")
            return

        self.validated_config = cfg
        self.apply_btn.setEnabled(True)
        self.status_lbl.setStyleSheet(f"color: {PALETTE['neon_green']};")
        self.status_lbl.setText("✓ JSON válido y compatible con el motor.")

        summary = build_research_plan_summary(cfg)
        lines = [
            f"<b>Temática:</b> {summary['topic']} · <b>Consultas:</b> {summary['queries_count']}",
            f"<b>Perfil detectado:</b> {summary['profile_name']} · <b>Profundidad:</b> {summary['depth_name']}",
            summary["paragraph"],
        ]
        if summary["warnings"]:
            lines.append(f"<span style='color:{PALETTE['warning']}'>⚠ {' '.join(summary['warnings'])}</span>")
        self.preview_lbl.setText("<br>".join(lines))


class MultiColumnFilterProxy(QSortFilterProxyModel):
    """Case-insensitive substring filter across all visible columns with numeric sort support."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._query = ""
        self.setSortRole(Qt.ItemDataRole.UserRole)

    def set_filter_text(self, text: str) -> None:
        self._query = text.strip().lower()
        self.invalidateFilter()

    def filterAcceptsRow(self, source_row: int, source_parent) -> bool:
        if not self._query:
            return True
        model = self.sourceModel()
        if model is None:
            return True
        for col in range(model.columnCount()):
            idx = model.index(source_row, col, source_parent)
            display = str(model.data(idx, Qt.ItemDataRole.DisplayRole) or "").lower()
            extra = str(model.data(idx, Qt.ItemDataRole.ToolTipRole) or "").lower()
            if self._query in display or self._query in extra:
                return True
        return False


def _make_empty_state(title: str, subtitle: str) -> QFrame:
    """Create a clean informative empty-state panel for tabs without matching data."""
    frame = QFrame()
    frame.setStyleSheet(
        f"QFrame {{ background-color: {PALETTE['bg_input']}; border: none; }}"
    )
    layout = QVBoxLayout(frame)
    layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
    layout.setSpacing(8)
    layout.setContentsMargins(24, 24, 24, 24)

    title_lbl = QLabel(title)
    title_lbl.setFont(make_mono_font(12, bold=True))
    title_lbl.setStyleSheet(f"color: {PALETTE['cyan']}; border: none;")
    title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

    sub_lbl = QLabel(subtitle)
    sub_lbl.setWordWrap(True)
    sub_lbl.setStyleSheet(f"color: {PALETTE['text_secondary']}; font-size: 12px; border: none;")
    sub_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    sub_lbl.setMaximumWidth(420)

    layout.addWidget(title_lbl)
    layout.addWidget(sub_lbl)
    return frame


class KitDirectorResearchWindow(QMainWindow):
    """Main Cyber Intelligence Terminal window for KitDirector Research Engine V1."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("KITDIRECTOR // RESEARCH ENGINE")
        self.resize(1480, 900)
        self.setMinimumSize(1120, 700)

        self._process: QProcess | None = None
        self._stdout_buffer = ""
        self._cancel_requested = False
        self._run_started_at: datetime | None = None
        self._run_outcome: str | None = None
        self._progress_state = RunProgressState()
        self._pulse_phase = False
        self._syncing_ui = False
        self._loaded_topic = ""
        self._loaded_related_snapshot: list[str] = []
        self._active_custom_profile_name: str | None = None
        self._current_snapshot = WorkspaceSnapshot(
            status="none", badge_text="SIN RESULTADOS", tone="neutral", message=""
        )

        self._elapsed_timer = QTimer(self)
        self._elapsed_timer.setInterval(1000)
        self._elapsed_timer.timeout.connect(self._update_elapsed_card)

        self._pulse_timer = QTimer(self)
        self._pulse_timer.setInterval(650)
        self._pulse_timer.timeout.connect(self._pulse_running_stage)

        self._copy_reset_timer = QTimer(self)
        self._copy_reset_timer.setSingleShot(True)
        self._copy_reset_timer.timeout.connect(lambda: self.copy_feedback_lbl.setText(""))

        self._build_ui()
        self._bind_shortcuts()
        self._refresh_api_status()
        self._load_config_into_ui()
        self._refresh_results_from_disk(startup=True)

    # ------------------------------------------------------------------ UI setup
    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("RootWindow")
        self.setCentralWidget(root)

        outer = QVBoxLayout(root)
        outer.setContentsMargins(12, 10, 12, 12)
        outer.setSpacing(10)

        outer.addWidget(self._build_header())

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(6)
        splitter.addWidget(self._build_left_panel())
        splitter.addWidget(self._build_center_panel())
        splitter.addWidget(self._build_right_panel())
        splitter.setSizes([450, 400, 630])
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setStretchFactor(2, 2)

        outer.addWidget(splitter, 1)

    def _build_header(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("HeaderBar")
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(12)

        brand_col = QVBoxLayout()
        brand_col.setSpacing(2)

        title = QLabel("KITDIRECTOR // RESEARCH ENGINE")
        title.setFont(make_mono_font(14, bold=True))
        title.setStyleSheet(f"color: {PALETTE['neon_green']}; border: none; letter-spacing: 1px;")

        subtitle = QLabel("TERMINAL DE INTELIGENCIA COMPETITIVA · YOUTUBE V1")
        subtitle.setFont(make_mono_font(9))
        subtitle.setStyleSheet(f"color: {PALETTE['text_secondary']}; border: none;")

        brand_col.addWidget(title)
        brand_col.addWidget(subtitle)

        hints = QLabel("Atajos: Ctrl+Enter Iniciar · Ctrl+S Guardar · Esc Cancelar")
        hints.setFont(make_mono_font(9))
        hints.setStyleSheet(f"color: {PALETTE['text_secondary']}; border: none;")

        self.api_pill = StatusPill("API KEY: VERIFICANDO", "neutral")
        self.run_pill = StatusPill("LISTO", "neutral")

        layout.addLayout(brand_col)
        layout.addStretch(1)
        layout.addWidget(hints)
        layout.addWidget(self.api_pill)
        layout.addWidget(self.run_pill)
        return bar

    # ------------------------------------------------------------ Left panel
    def _build_pill_grid(self, options: list[tuple[str, object]], cols: int, callback) -> tuple[QWidget, QButtonGroup, dict]:
        """Build a compact wrapped grid of mutually exclusive option pills."""
        host = QWidget()
        grid = QGridLayout(host)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(6)

        group = QButtonGroup(self)
        group.setExclusive(True)
        buttons = {}

        for idx, (label, val) in enumerate(options):
            btn = QPushButton(label)
            btn.setObjectName("OptionPill")
            btn.setCheckable(True)
            btn.clicked.connect(lambda _=False, v=val: callback(v))
            group.addButton(btn)
            buttons[val] = btn
            grid.addWidget(btn, idx // cols, idx % cols)

        return host, group, buttons

    def _build_step_card(self, step_num: str, title: str, subtitle: str = "") -> tuple[QFrame, QVBoxLayout]:
        card = QFrame()
        card.setObjectName("PanelCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(7)

        hdr = QLabel(f"PASO {step_num} — {title}")
        hdr.setFont(make_mono_font(10, bold=True))
        hdr.setStyleSheet(f"color: {PALETTE['cyan']}; border: none;")
        layout.addWidget(hdr)

        if subtitle:
            sub = QLabel(subtitle)
            sub.setWordWrap(True)
            sub.setStyleSheet(f"color: {PALETTE['text_secondary']}; font-size: 11px; border: none;")
            layout.addWidget(sub)

        return card, layout

    def _build_left_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("PanelCard")
        panel.setMinimumWidth(400)
        root = QVBoxLayout(panel)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(8)

        header_row = QHBoxLayout()
        header_row.setSpacing(6)
        eyebrow = QLabel("01 // CONFIGURACIÓN DEL MOTOR")
        eyebrow.setObjectName("SectionEyebrow")
        header_row.addWidget(eyebrow, 1)

        self.import_json_btn = QPushButton("Importar JSON")
        self.import_json_btn.setObjectName("AccentButton")
        self.import_json_btn.setStyleSheet("padding: 4px 9px; font-size: 11px;")
        self.import_json_btn.setToolTip("Pega una configuración JSON generada por ChatGPT o Claude y valídala antes de aplicar.")
        self.import_json_btn.clicked.connect(self._on_import_json)

        self.copy_cfg_btn = QPushButton("Copiar JSON")
        self.copy_cfg_btn.setStyleSheet("padding: 4px 9px; font-size: 11px;")
        self.copy_cfg_btn.setToolTip("Copia la configuración actual en formato JSON para compartirla con tu IA.")
        self.copy_cfg_btn.clicked.connect(self._on_copy_config_json)

        header_row.addWidget(self.import_json_btn)
        header_row.addWidget(self.copy_cfg_btn)
        root.addLayout(header_row)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        form_root = QVBoxLayout(container)
        form_root.setContentsMargins(0, 0, 4, 0)
        form_root.setSpacing(10)

        # ---------------- PASO 01 — ¿Qué quiero investigar?
        step1, s1_layout = self._build_step_card("01", "¿Qué quiero investigar?")

        q_lbl = QLabel("Temática principal")
        q_lbl.setObjectName("FieldLabel")
        self.primary_query_edit = QLineEdit()
        self.primary_query_edit.setMinimumHeight(34)
        self.primary_query_edit.setPlaceholderText("Ej: Psicología humana, IA y empleo, Comportamiento financiero...")
        self.primary_query_edit.setToolTip("Tema central de la investigación. Se combina automáticamente con tus consultas relacionadas.")
        self.primary_query_edit.textChanged.connect(self._on_queries_edited)
        s1_layout.addWidget(q_lbl)
        s1_layout.addWidget(self.primary_query_edit)

        rel_hdr = QHBoxLayout()
        rel_lbl = QLabel("Consultas relacionadas (pega varias, una por línea)")
        rel_lbl.setObjectName("FieldLabel")
        self.replace_queries_btn = QPushButton("Reemplazar / Limpiar")
        self.replace_queries_btn.setStyleSheet("padding: 3px 8px; font-size: 11px;")
        self.replace_queries_btn.setToolTip("Limpia las consultas actuales para pegar o escribir unas nuevas.")
        self.replace_queries_btn.clicked.connect(self._clear_related_queries)
        rel_hdr.addWidget(rel_lbl, 1)
        rel_hdr.addWidget(self.replace_queries_btn)
        s1_layout.addLayout(rel_hdr)

        self.related_queries_edit = QPlainTextEdit()
        self.related_queries_edit.setMinimumHeight(86)
        self.related_queries_edit.setMaximumHeight(120)
        self.related_queries_edit.setPlaceholderText("Pega aquí varias consultas (una por línea).\nSe omiten líneas vacías y duplicados.")
        self.related_queries_edit.textChanged.connect(self._on_queries_edited)
        s1_layout.addWidget(self.related_queries_edit)

        self.query_status_lbl = QLabel("")
        self.query_status_lbl.setWordWrap(True)
        self.query_status_lbl.setFont(make_mono_font(9))
        self.query_status_lbl.setStyleSheet(f"color: {PALETTE['text_secondary']}; border: none;")
        s1_layout.addWidget(self.query_status_lbl)

        self.topic_warning_banner = QFrame()
        self.topic_warning_banner.setObjectName("WarningBanner")
        tw_layout = QHBoxLayout(self.topic_warning_banner)
        tw_layout.setContentsMargins(8, 6, 8, 6)
        tw_layout.setSpacing(6)
        self.topic_warning_lbl = QLabel("Cambiaste la temática principal pero quedan consultas anteriores.")
        self.topic_warning_lbl.setWordWrap(True)
        self.topic_warning_lbl.setStyleSheet(f"color: {PALETTE['warning']}; font-size: 11px; border: none;")
        self.topic_warning_btn = QPushButton("Limpiar anteriores")
        self.topic_warning_btn.setStyleSheet("padding: 3px 8px; font-size: 11px;")
        self.topic_warning_btn.clicked.connect(self._clear_related_queries)
        tw_layout.addWidget(self.topic_warning_lbl, 1)
        tw_layout.addWidget(self.topic_warning_btn)
        self.topic_warning_banner.setVisible(False)
        s1_layout.addWidget(self.topic_warning_banner)
        form_root.addWidget(step1)

        # ---------------- PASO 02 — ¿Qué estoy buscando?
        step2, s2_layout = self._build_step_card(
            "02",
            "¿Qué estoy buscando?",
            "Elige un punto de partida experimental según el tipo de oportunidad (no garantiza viralidad).",
        )

        prof_grid = QGridLayout()
        prof_grid.setSpacing(6)
        self.profile_group = QButtonGroup(self)
        self.profile_group.setExclusive(True)
        self.profile_buttons: dict[str, QPushButton] = {}

        profile_order = ["broad", "viral", "emerging", "recent"]
        for idx, pid in enumerate(profile_order):
            pdata = RESEARCH_PROFILES[pid]
            title_txt = pdata["title"]
            if pdata["badge"]:
                title_txt += f" · {pdata['badge']}"
            btn = QPushButton(f"{title_txt}\n{pdata['description']}")
            btn.setObjectName("ProfileCardBtn")
            btn.setCheckable(True)
            btn.setToolTip(pdata["description"])
            btn.clicked.connect(lambda _=False, p_id=pid: self._on_profile_selected(p_id))
            self.profile_group.addButton(btn)
            self.profile_buttons[pid] = btn
            prof_grid.addWidget(btn, idx // 2, idx % 2)
        s2_layout.addLayout(prof_grid)

        self.profile_state_lbl = QLabel("")
        self.profile_state_lbl.setWordWrap(True)
        self.profile_state_lbl.setFont(make_mono_font(9))
        self.profile_state_lbl.setStyleSheet(f"color: {PALETTE['neon_green']}; border: none;")
        s2_layout.addWidget(self.profile_state_lbl)

        # Local saved custom profiles bar (profiles.json)
        custom_prof_row = QHBoxLayout()
        custom_prof_row.setSpacing(6)
        self.saved_profiles_combo = QComboBox()
        self.saved_profiles_combo.setToolTip("Perfiles personalizados guardados localmente en profiles.json.")
        self.load_profile_btn = QPushButton("Cargar")
        self.load_profile_btn.setStyleSheet("padding: 4px 8px; font-size: 11px;")
        self.load_profile_btn.clicked.connect(self._on_load_custom_profile)
        self.save_profile_btn = QPushButton("Guardar perfil")
        self.save_profile_btn.setStyleSheet("padding: 4px 8px; font-size: 11px;")
        self.save_profile_btn.clicked.connect(self._on_save_custom_profile)
        self.del_profile_btn = QPushButton("✕")
        self.del_profile_btn.setFixedWidth(28)
        self.del_profile_btn.setToolTip("Elimina el perfil personalizado seleccionado.")
        self.del_profile_btn.clicked.connect(self._on_delete_custom_profile)

        custom_prof_row.addWidget(self.saved_profiles_combo, 1)
        custom_prof_row.addWidget(self.load_profile_btn)
        custom_prof_row.addWidget(self.save_profile_btn)
        custom_prof_row.addWidget(self.del_profile_btn)
        s2_layout.addLayout(custom_prof_row)
        form_root.addWidget(step2)

        # ---------------- PASO 03 — Ajustar la investigación
        step3, s3_layout = self._build_step_card("03", "Ajustar la investigación")

        # 3a. Antigüedad de publicaciones
        s3_layout.addWidget(self._field_header("Antigüedad de las publicaciones"))
        age_widget, self.age_pill_group, self.age_pills = self._build_pill_grid(
            [("30 días", 30), ("90 días", 90), ("180 días", 180), ("1 año", 365), ("Personalizado", "__custom__")],
            cols=3,
            callback=self._on_age_pill_clicked,
        )
        s3_layout.addWidget(age_widget)
        self.age_custom_ctrl = OptionalIntControl(1, 3650, " días")
        self.age_custom_ctrl.setVisible(False)
        self.age_custom_ctrl.valueChanged.connect(lambda: self._sync_from_simple_custom("age"))
        s3_layout.addWidget(self.age_custom_ctrl)

        # 3b. Visualizaciones mínimas
        s3_layout.addWidget(self._field_header("Visualizaciones mínimas del video"))
        views_widget, self.views_pill_group, self.views_pills = self._build_pill_grid(
            [
                ("Sin mínimo", 0),
                ("10K", 10_000),
                ("25K", 25_000),
                ("50K", 50_000),
                ("100K", 100_000),
                ("250K", 250_000),
                ("Personalizado", "__custom__"),
            ],
            cols=4,
            callback=self._on_views_pill_clicked,
        )
        s3_layout.addWidget(views_widget)
        self.views_custom_spin = QSpinBox()
        self.views_custom_spin.setRange(0, 100_000_000)
        self.views_custom_spin.setSingleStep(5000)
        self.views_custom_spin.setSuffix(" vistas")
        self.views_custom_spin.setVisible(False)
        self.views_custom_spin.valueChanged.connect(lambda: self._sync_from_simple_custom("views"))
        s3_layout.addWidget(self.views_custom_spin)

        # 3c. Tamaño máximo del canal
        s3_layout.addWidget(self._field_header("Tamaño máximo del canal"))
        subs_widget, self.subs_pill_group, self.subs_pills = self._build_pill_grid(
            [
                ("10K", 10_000),
                ("50K", 50_000),
                ("100K", 100_000),
                ("500K", 500_000),
                ("Sin límite", None),
                ("Personalizado", "__custom__"),
            ],
            cols=3,
            callback=self._on_subs_pill_clicked,
        )
        s3_layout.addWidget(subs_widget)
        self.subs_custom_spin = QSpinBox()
        self.subs_custom_spin.setRange(0, 100_000_000)
        self.subs_custom_spin.setSingleStep(5000)
        self.subs_custom_spin.setSuffix(" suscriptores")
        self.subs_custom_spin.setVisible(False)
        self.subs_custom_spin.valueChanged.connect(lambda: self._sync_from_simple_custom("subs"))
        s3_layout.addWidget(self.subs_custom_spin)

        # 3d. Idioma
        s3_layout.addWidget(self._field_header("Idioma"))
        lang_widget, self.lang_pill_group, self.lang_pills = self._build_pill_grid(
            [("Español", "es"), ("Inglés", "en"), ("Portugués", "pt"), ("Todos", None)],
            cols=4,
            callback=self._on_lang_pill_clicked,
        )
        s3_layout.addWidget(lang_widget)
        self.custom_lang_note = QLabel("")
        self.custom_lang_note.setFont(make_mono_font(9))
        self.custom_lang_note.setStyleSheet(f"color: {PALETTE['cyan']}; border: none;")
        self.custom_lang_note.setVisible(False)
        s3_layout.addWidget(self.custom_lang_note)

        # 3e. Duración del contenido
        s3_layout.addWidget(self._field_header("Duración del contenido"))
        dur_widget, self.dur_pill_group, self.dur_pills = self._build_pill_grid(
            [("Cualquiera", "any"), ("Menos de 4 min", "short"), ("4–20 min", "medium"), ("Más de 20 min", "long")],
            cols=2,
            callback=self._on_dur_pill_clicked,
        )
        s3_layout.addWidget(dur_widget)
        form_root.addWidget(step3)

        # ---------------- PASO 04 — Profundidad de investigación
        step4, s4_layout = self._build_step_card(
            "04",
            "Profundidad de investigación",
            "Una investigación más profunda consume más solicitudes de búsqueda y no garantiza más oportunidades.",
        )

        depth_row = QHBoxLayout()
        depth_row.setSpacing(6)
        self.depth_group = QButtonGroup(self)
        self.depth_group.setExclusive(True)
        self.depth_buttons: dict[str, QPushButton] = {}

        for did in ("quick", "standard", "deep"):
            lvl = DEPTH_LEVELS[did]
            lbl = lvl["title"]
            if lvl["badge"]:
                lbl += f"\n({lvl['badge']})"
            btn = QPushButton(f"{lbl}\n{lvl['summary']}")
            btn.setObjectName("ProfileCardBtn")
            btn.setCheckable(True)
            btn.clicked.connect(lambda _=False, d_id=did: self._on_depth_selected(d_id))
            self.depth_group.addButton(btn)
            self.depth_buttons[did] = btn
            depth_row.addWidget(btn)
        s4_layout.addLayout(depth_row)

        self.depth_state_lbl = QLabel("")
        self.depth_state_lbl.setFont(make_mono_font(9))
        self.depth_state_lbl.setStyleSheet(f"color: {PALETTE['text_secondary']}; border: none;")
        s4_layout.addWidget(self.depth_state_lbl)
        form_root.addWidget(step4)

        # ---------------- Configuración avanzada (closed by default, synced bidirectionally)
        self.advanced_section = CollapsibleSection("Configuración avanzada (API y detalles)", expanded=False)
        adv_form = QFormLayout()
        adv_form.setSpacing(8)
        adv_form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)

        self.max_results_spin = QSpinBox()
        self.max_results_spin.setRange(1, 500)
        self.max_results_spin.valueChanged.connect(self._on_advanced_changed)
        adv_form.addRow("Resultados por consulta:", self.max_results_spin)

        self.page_size_spin = QSpinBox()
        self.page_size_spin.setRange(1, 50)
        self.page_size_spin.valueChanged.connect(self._on_advanced_changed)
        adv_form.addRow("Tamaño de página:", self.page_size_spin)

        self.max_pages_spin = QSpinBox()
        self.max_pages_spin.setRange(1, 20)
        self.max_pages_spin.valueChanged.connect(self._on_advanced_changed)
        adv_form.addRow("Máximo de páginas:", self.max_pages_spin)

        self.max_videos_channel_spin = QSpinBox()
        self.max_videos_channel_spin.setRange(1, 50)
        self.max_videos_channel_spin.valueChanged.connect(self._on_advanced_changed)
        adv_form.addRow("Videos por catálogo:", self.max_videos_channel_spin)

        self.order_combo = QComboBox()
        for label, val in ORDER_OPTIONS:
            self.order_combo.addItem(label, val)
        self.order_combo.currentIndexChanged.connect(self._on_advanced_changed)
        adv_form.addRow("Ordenamiento:", self.order_combo)

        self.duration_combo = QComboBox()
        for label, val in DURATION_OPTIONS:
            self.duration_combo.addItem(label, val)
        self.duration_combo.currentIndexChanged.connect(self._on_advanced_changed)
        adv_form.addRow("Categoría de duración:", self.duration_combo)

        self.published_days_ctrl = OptionalIntControl(1, 3650, " días")
        self.published_days_ctrl.valueChanged.connect(self._on_advanced_changed)
        adv_form.addRow("Antigüedad máx. video:", self.published_days_ctrl)

        lang_row = QWidget()
        lang_l = QHBoxLayout(lang_row)
        lang_l.setContentsMargins(0, 0, 0, 0)
        lang_l.setSpacing(6)
        self.language_edit = QLineEdit()
        self.language_edit.setMaxLength(10)
        self.language_edit.setPlaceholderText("es")
        self.language_edit.textChanged.connect(self._on_advanced_changed)
        self.any_lang_check = QCheckBox("Todos")
        self.any_lang_check.toggled.connect(self._on_any_lang_toggled)
        lang_l.addWidget(self.language_edit, 1)
        lang_l.addWidget(self.any_lang_check)
        adv_form.addRow("Idioma (código ISO):", lang_row)

        self.strict_lang_check = QCheckBox("Filtrado estricto por idioma declarado")
        self.strict_lang_check.toggled.connect(self._on_advanced_changed)
        adv_form.addRow("", self.strict_lang_check)

        self.unknown_lang_check = QCheckBox("Incluir videos sin idioma declarado")
        self.unknown_lang_check.toggled.connect(self._on_advanced_changed)
        adv_form.addRow("", self.unknown_lang_check)

        self.min_views_spin = QSpinBox()
        self.min_views_spin.setRange(0, 100_000_000)
        self.min_views_spin.setSingleStep(5000)
        self.min_views_spin.valueChanged.connect(self._on_advanced_changed)
        adv_form.addRow("Vistas mínimas:", self.min_views_spin)

        self.min_subs_ctrl = OptionalIntControl(0, 100_000_000)
        self.min_subs_ctrl.valueChanged.connect(self._on_advanced_changed)
        adv_form.addRow("Suscriptores mínimos:", self.min_subs_ctrl)

        self.max_subs_ctrl = OptionalIntControl(0, 100_000_000)
        self.max_subs_ctrl.valueChanged.connect(self._on_advanced_changed)
        adv_form.addRow("Suscriptores máximos:", self.max_subs_ctrl)

        self.unknown_subs_check = QCheckBox("Incluir canales con suscriptores desconocidos")
        self.unknown_subs_check.toggled.connect(self._on_advanced_changed)
        adv_form.addRow("", self.unknown_subs_check)

        self.max_channel_age_ctrl = OptionalIntControl(0, 10000, " días")
        self.max_channel_age_ctrl.valueChanged.connect(self._on_advanced_changed)
        adv_form.addRow("Antigüedad máx. canal:", self.max_channel_age_ctrl)

        self.min_age_days_spin = QSpinBox()
        self.min_age_days_spin.setRange(0, 3650)
        self.min_age_days_spin.setSuffix(" días")
        self.min_age_days_spin.valueChanged.connect(self._on_advanced_changed)
        adv_form.addRow("Antigüedad mín. contraejemplos:", self.min_age_days_spin)

        # Clearly identify legacy duration bounds not connected to the active motor
        self.min_dur_sec_ctrl = OptionalIntControl(0, 86400, " s")
        self.max_dur_sec_ctrl = OptionalIntControl(0, 86400, " s")
        self.min_dur_sec_ctrl.setEnabled(False)
        self.max_dur_sec_ctrl.setEnabled(False)
        adv_form.addRow("Duración mín. (no conectado):", self.min_dur_sec_ctrl)
        adv_form.addRow("Duración máx. (no conectado):", self.max_dur_sec_ctrl)

        legacy_note = QLabel(
            "Nota: Los límites en segundos solo se conservan por compatibilidad con config.json; "
            "el motor actual filtra la duración mediante la categoría oficial de búsqueda del Paso 03."
        )
        legacy_note.setWordWrap(True)
        legacy_note.setStyleSheet(f"color: {PALETTE['text_secondary']}; font-size: 11px; border: none;")
        adv_form.addRow(legacy_note)

        self.advanced_section.body_layout.addLayout(adv_form)
        form_root.addWidget(self.advanced_section)

        # ---------------- Plan Summary Card (Smart Natural-Language Summary)
        self.plan_card = QFrame()
        self.plan_card.setObjectName("PlanCard")
        plan_layout = QVBoxLayout(self.plan_card)
        plan_layout.setContentsMargins(10, 10, 10, 10)
        plan_layout.setSpacing(6)

        plan_hdr = QLabel("PLAN DE INVESTIGACIÓN")
        plan_hdr.setFont(make_mono_font(10, bold=True))
        plan_hdr.setStyleSheet(f"color: {PALETTE['neon_green']}; border: none;")
        plan_layout.addWidget(plan_hdr)

        self.plan_meta_lbl = QLabel("")
        self.plan_meta_lbl.setWordWrap(True)
        self.plan_meta_lbl.setFont(make_mono_font(9))
        self.plan_meta_lbl.setStyleSheet(f"color: {PALETTE['text_primary']}; border: none;")
        plan_layout.addWidget(self.plan_meta_lbl)

        self.plan_body_lbl = QLabel("")
        self.plan_body_lbl.setWordWrap(True)
        self.plan_body_lbl.setStyleSheet(f"color: {PALETTE['text_secondary']}; font-size: 12px; border: none;")
        plan_layout.addWidget(self.plan_body_lbl)

        self.plan_warnings_lbl = QLabel("")
        self.plan_warnings_lbl.setWordWrap(True)
        self.plan_warnings_lbl.setStyleSheet(f"color: {PALETTE['warning']}; font-size: 11px; border: none;")
        self.plan_warnings_lbl.setVisible(False)
        plan_layout.addWidget(self.plan_warnings_lbl)
        form_root.addWidget(self.plan_card)

        form_root.addStretch(1)
        scroll.setWidget(container)
        root.addWidget(scroll, 1)

        self.config_feedback_lbl = QLabel("")
        self.config_feedback_lbl.setWordWrap(True)
        self.config_feedback_lbl.setFont(make_mono_font(9))
        root.addWidget(self.config_feedback_lbl)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.save_cfg_btn = QPushButton("Guardar configuración")
        self.save_cfg_btn.setObjectName("AccentButton")
        self.save_cfg_btn.setToolTip("Valida y guarda los cambios en config.json (Ctrl+S).")
        self.save_cfg_btn.clicked.connect(self._on_save_config)

        self.reset_cfg_btn = QPushButton("Restaurar predeterminados")
        self.reset_cfg_btn.setToolTip("Restaura la configuración predeterminada del motor y guarda.")
        self.reset_cfg_btn.clicked.connect(self._on_restore_defaults)

        btn_row.addWidget(self.save_cfg_btn)
        btn_row.addWidget(self.reset_cfg_btn)
        root.addLayout(btn_row)
        return panel

    def _field_header(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setObjectName("FieldLabel")
        return lbl

    # ------------------------------------------------------------ Center panel
    def _build_center_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("PanelCard")
        panel.setMinimumWidth(390)
        root = QVBoxLayout(panel)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        eyebrow = QLabel("02 // CENTRO DE OPERACIONES")
        eyebrow.setObjectName("SectionEyebrow")
        root.addWidget(eyebrow)

        # Launch & Cancel bar
        cta_row = QHBoxLayout()
        cta_row.setSpacing(8)
        self.start_btn = QPushButton("▶  INICIAR INVESTIGACIÓN")
        self.start_btn.setObjectName("PrimaryAction")
        self.start_btn.setToolTip("Guarda la configuración actual y ejecuta el flujo completo sin bloquear (Ctrl+Enter).")
        self.start_btn.clicked.connect(self._start_investigation)

        self.cancel_btn = QPushButton("■  Cancelar")
        self.cancel_btn.setObjectName("DangerAction")
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.setToolTip("Detiene de forma segura la investigación en curso (Esc).")
        self.cancel_btn.clicked.connect(self._cancel_investigation)

        cta_row.addWidget(self.start_btn, 1)
        cta_row.addWidget(self.cancel_btn)
        root.addLayout(cta_row)

        # 4 Pipeline Stage Cards
        stages_grid = QGridLayout()
        stages_grid.setSpacing(8)
        self.stage_cards = [
            StageCard(1, "Descubrimiento de videos"),
            StageCard(2, "Selección competitiva"),
            StageCard(3, "Extracción de catálogos"),
            StageCard(4, "Generación del informe"),
        ]
        for idx, card in enumerate(self.stage_cards):
            stages_grid.addWidget(card, idx // 2, idx % 2)
        root.addLayout(stages_grid)

        # Real Progress Bar
        prog_header = QHBoxLayout()
        self.progress_label = QLabel("Listo para iniciar")
        self.progress_label.setFont(make_mono_font(9))
        self.progress_label.setStyleSheet(f"color: {PALETTE['text_secondary']};")

        self.progress_pct_label = QLabel("0%")
        self.progress_pct_label.setFont(make_mono_font(9, bold=True))
        self.progress_pct_label.setStyleSheet(f"color: {PALETTE['neon_green']};")

        prog_header.addWidget(self.progress_label, 1)
        prog_header.addWidget(self.progress_pct_label)
        root.addLayout(prog_header)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        root.addWidget(self.progress_bar)

        # 5 Telemetry Stat Cards
        stats_grid = QGridLayout()
        stats_grid.setSpacing(8)
        self.stat_queries = StatCard("Consultas", "0", PALETTE["cyan"])
        self.stat_videos = StatCard("Videos descubiertos", "0", PALETTE["neon_green"])
        self.stat_channels = StatCard("Canales elegidos", "0", PALETTE["cyan"])
        self.stat_catalog = StatCard("Videos catálogo", "0", PALETTE["neon_green"])
        self.stat_elapsed = StatCard("Tiempo", "00:00", PALETTE["warning"])

        stats_grid.addWidget(self.stat_queries, 0, 0)
        stats_grid.addWidget(self.stat_videos, 0, 1)
        stats_grid.addWidget(self.stat_channels, 0, 2)
        stats_grid.addWidget(self.stat_catalog, 1, 0)
        stats_grid.addWidget(self.stat_elapsed, 1, 1, 1, 2)
        root.addLayout(stats_grid)

        # Live Terminal Console
        term_header = QHBoxLayout()
        term_title = QLabel("CONSOLA DE TELEMETRÍA EN VIVO")
        term_title.setObjectName("SectionEyebrow")
        self.clear_log_btn = QPushButton("Limpiar consola")
        self.clear_log_btn.setStyleSheet("padding: 3px 8px; font-size: 11px;")
        self.clear_log_btn.clicked.connect(lambda: self.terminal.clear())
        term_header.addWidget(term_title, 1)
        term_header.addWidget(self.clear_log_btn)
        root.addLayout(term_header)

        self.terminal = QPlainTextEdit()
        self.terminal.setObjectName("TerminalOutput")
        self.terminal.setReadOnly(True)
        self.terminal.setMaximumBlockCount(4000)
        root.addWidget(self.terminal, 1)
        return panel

    # ------------------------------------------------------------ Right panel
    def _build_right_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("PanelCard")
        panel.setMinimumWidth(440)
        root = QVBoxLayout(panel)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        eyebrow = QLabel("03 // RESULTADOS E INTELIGENCIA")
        eyebrow.setObjectName("SectionEyebrow")
        root.addWidget(eyebrow)

        # Provenance banner
        banner = QFrame()
        banner.setStyleSheet(
            f"QFrame {{ background-color: {PALETTE['bg_elevated']}; border: 1px solid {PALETTE['border']}; border-radius: 8px; }}"
        )
        b_layout = QHBoxLayout(banner)
        b_layout.setContentsMargins(10, 7, 10, 7)
        b_layout.setSpacing(10)

        self.dataset_pill = StatusPill("SIN RESULTADOS", "neutral")
        self.dataset_msg_lbl = QLabel("")
        self.dataset_msg_lbl.setWordWrap(True)
        self.dataset_msg_lbl.setStyleSheet(f"color: {PALETTE['text_secondary']}; font-size: 12px; border: none;")

        b_layout.addWidget(self.dataset_pill)
        b_layout.addWidget(self.dataset_msg_lbl, 1)

        self.purge_btn = QPushButton("Purgar datos")
        self.purge_btn.setToolTip("Elimina del disco los archivos JSON e informe previos para limpiar o cumplir la política de 30 días.")
        self.purge_btn.setStyleSheet("padding: 4px 10px; font-size: 11px;")
        self.purge_btn.clicked.connect(self._purge_disk_results)
        b_layout.addWidget(self.purge_btn)

        root.addWidget(banner)

        # Tabs
        self.tabs = QTabWidget()

        # Tab 1: Discovered Videos
        videos_tab = QWidget()
        v_layout = QVBoxLayout(videos_tab)
        v_layout.setContentsMargins(8, 8, 8, 8)
        v_layout.setSpacing(8)

        self.video_filter_edit = QLineEdit()
        self.video_filter_edit.setPlaceholderText("Filtrar videos por título, canal o consulta...")
        v_layout.addWidget(self.video_filter_edit)

        self.videos_model = QStandardItemModel(0, 6)
        self.videos_model.setHorizontalHeaderLabels(
            ["Título", "Canal", "Vistas", "Fecha", "Dur.", "Link"]
        )
        self.videos_proxy = MultiColumnFilterProxy(self)
        self.videos_proxy.setSourceModel(self.videos_model)
        self.video_filter_edit.textChanged.connect(self.videos_proxy.set_filter_text)

        self.videos_table = self._configure_table(self.videos_proxy)
        self.videos_table.doubleClicked.connect(lambda idx: self._open_table_url(self.videos_table, 5, idx))
        self.videos_table.customContextMenuRequested.connect(
            lambda pos: self._show_table_context_menu(self.videos_table, pos)
        )

        self.videos_stack = QStackedWidget()
        self.videos_stack.addWidget(self.videos_table)
        self.videos_stack.addWidget(
            _make_empty_state(
                "SIN VIDEOS DISPONIBLES",
                "Ningún video cumple los filtros actuales o aún no se ha completado la fase de descubrimiento.",
            )
        )
        v_layout.addWidget(self.videos_stack, 1)
        self.tabs.addTab(videos_tab, "Videos descubiertos (0)")

        # Tab 2: Selected Channels
        channels_tab = QWidget()
        c_layout = QVBoxLayout(channels_tab)
        c_layout.setContentsMargins(8, 8, 8, 8)
        c_layout.setSpacing(8)

        self.channel_filter_edit = QLineEdit()
        self.channel_filter_edit.setPlaceholderText("Filtrar canales por nombre...")
        c_layout.addWidget(self.channel_filter_edit)

        self.channels_model = QStandardItemModel(0, 6)
        self.channels_model.setHorizontalHeaderLabels(
            ["Nombre", "Suscriptores", "Vistas totales", "Publicaciones", "Antigüedad", "Enlace"]
        )
        self.channels_proxy = MultiColumnFilterProxy(self)
        self.channels_proxy.setSourceModel(self.channels_model)
        self.channel_filter_edit.textChanged.connect(self.channels_proxy.set_filter_text)

        self.channels_table = self._configure_table(self.channels_proxy)
        self.channels_table.doubleClicked.connect(lambda idx: self._open_table_url(self.channels_table, 5, idx))
        self.channels_table.customContextMenuRequested.connect(
            lambda pos: self._show_table_context_menu(self.channels_table, pos, is_channel_table=True)
        )

        self.channels_stack = QStackedWidget()
        self.channels_stack.addWidget(self.channels_table)
        self.channels_stack.addWidget(
            _make_empty_state(
                "NINGÚN CANAL CUMPLE LOS FILTROS",
                "No es un error de ejecución: ningún canal alcanzó simultáneamente las visualizaciones mínimas y los límites competitivos.",
            )
        )
        c_layout.addWidget(self.channels_stack, 1)
        self.tabs.addTab(channels_tab, "Canales seleccionados (0)")

        # Tab 3: Channel Catalog Explorer (full extracted videos from research_results.json)
        catalog_tab = QWidget()
        cat_layout = QVBoxLayout(catalog_tab)
        cat_layout.setContentsMargins(8, 8, 8, 8)
        cat_layout.setSpacing(8)

        cat_controls = QHBoxLayout()
        cat_controls.setSpacing(8)
        self.catalog_channel_combo = QComboBox()
        self.catalog_channel_combo.setMinimumWidth(200)
        self.catalog_channel_combo.setToolTip("Filtra el catálogo extraído por un canal específico.")
        self.catalog_channel_combo.currentIndexChanged.connect(self._on_catalog_channel_changed)

        self.catalog_filter_edit = QLineEdit()
        self.catalog_filter_edit.setPlaceholderText("Filtrar videos del catálogo por título o canal...")
        cat_controls.addWidget(self.catalog_channel_combo)
        cat_controls.addWidget(self.catalog_filter_edit, 1)
        cat_layout.addLayout(cat_controls)

        self.catalog_model = QStandardItemModel(0, 6)
        self.catalog_model.setHorizontalHeaderLabels(
            ["Título", "Canal", "Vistas", "Fecha", "Dur.", "Link"]
        )
        self.catalog_proxy = MultiColumnFilterProxy(self)
        self.catalog_proxy.setSourceModel(self.catalog_model)
        self.catalog_filter_edit.textChanged.connect(self.catalog_proxy.set_filter_text)

        self.catalog_table = self._configure_table(self.catalog_proxy)
        self.catalog_table.doubleClicked.connect(lambda idx: self._open_table_url(self.catalog_table, 5, idx))
        self.catalog_table.customContextMenuRequested.connect(
            lambda pos: self._show_table_context_menu(self.catalog_table, pos)
        )

        self.catalog_stack = QStackedWidget()
        self.catalog_stack.addWidget(self.catalog_table)
        self.catalog_stack.addWidget(
            _make_empty_state(
                "SIN CATÁLOGOS DISPONIBLES",
                "Ejecuta la etapa 3 (Extracción de catálogos) para explorar aquí todos los videos recuperados por canal.",
            )
        )
        cat_layout.addWidget(self.catalog_stack, 1)
        self.tabs.addTab(catalog_tab, "Catálogo de canales (0)")

        # Tab 4: Markdown Report
        report_tab = QWidget()
        r_layout = QVBoxLayout(report_tab)
        r_layout.setContentsMargins(0, 0, 0, 0)

        self.report_viewer = QTextBrowser()
        self.report_viewer.setObjectName("ReportViewer")
        self.report_viewer.setOpenExternalLinks(True)
        self.report_viewer.document().setDefaultStyleSheet(build_report_css())

        self.report_stack = QStackedWidget()
        self.report_stack.addWidget(self.report_viewer)
        self.report_stack.addWidget(
            _make_empty_state(
                "INFORME NO GENERADO",
                "Ejecuta las 4 etapas de investigación para generar y previsualizar market_report.md.",
            )
        )
        r_layout.addWidget(self.report_stack)
        self.tabs.addTab(report_tab, "Informe de mercado")

        root.addWidget(self.tabs, 1)

        # Bottom Actions (2 compact rows for report/AI & navigation/disk)
        actions_grid = QGridLayout()
        actions_grid.setSpacing(6)

        self.copy_report_btn = QPushButton("Copiar informe completo")
        self.copy_report_btn.setObjectName("AccentButton")
        self.copy_report_btn.setToolTip("Copia el contenido completo de market_report.md al portapapeles.")
        self.copy_report_btn.clicked.connect(lambda: self._copy_report(with_prompt=False))

        self.copy_ai_btn = QPushButton("Copiar para IA")
        self.copy_ai_btn.setObjectName("AccentButton")
        self.copy_ai_btn.setToolTip("Copia el informe junto con un prompt estructurado listo para pegar en tu IA.")
        self.copy_ai_btn.clicked.connect(lambda: self._copy_report(with_prompt=True))

        self.open_report_btn = QPushButton("Abrir informe")
        self.open_report_btn.setToolTip("Abre market_report.md en tu visor externo predeterminado.")
        self.open_report_btn.clicked.connect(self._open_report_file)

        self.save_copy_btn = QPushButton("Guardar copia")
        self.save_copy_btn.setToolTip("Guarda una copia de market_report.md en la ubicación que elijas.")
        self.save_copy_btn.clicked.connect(self._save_report_copy)

        self.open_link_btn = QPushButton("Abrir enlace")
        self.open_link_btn.setToolTip("Abre en el navegador el video o canal seleccionado en la tabla activa.")
        self.open_link_btn.clicked.connect(self._open_active_row_link)

        self.open_folder_btn = QPushButton("Abrir carpeta")
        self.open_folder_btn.setToolTip("Abre la carpeta de resultados en el explorador.")
        self.open_folder_btn.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(BASE_DIR)))
        )

        actions_grid.addWidget(self.copy_report_btn, 0, 0)
        actions_grid.addWidget(self.copy_ai_btn, 0, 1)
        actions_grid.addWidget(self.open_report_btn, 0, 2)
        actions_grid.addWidget(self.save_copy_btn, 0, 3)
        actions_grid.addWidget(self.open_link_btn, 1, 0, 1, 2)
        actions_grid.addWidget(self.open_folder_btn, 1, 2, 1, 2)
        root.addLayout(actions_grid)

        self.copy_feedback_lbl = QLabel("")
        self.copy_feedback_lbl.setFont(make_mono_font(9, bold=True))
        self.copy_feedback_lbl.setStyleSheet(f"color: {PALETTE['neon_green']};")
        root.addWidget(self.copy_feedback_lbl)
        return panel

    def _configure_table(self, proxy: QSortFilterProxyModel) -> QTableView:
        table = QTableView()
        table.setModel(proxy)
        table.setSortingEnabled(True)
        table.setAlternatingRowColors(True)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        table.setWordWrap(True)
        table.setTextElideMode(Qt.TextElideMode.ElideNone)
        table.verticalHeader().setVisible(False)
        table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        table.horizontalHeader().setStretchLastSection(False)
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        table.setColumnWidth(0, 340)
        table.setColumnWidth(1, 145)
        for col in range(2, 6):
            table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        return table

    def _bind_shortcuts(self) -> None:
        QShortcut(QKeySequence("Ctrl+S"), self, activated=self._on_save_config)
        QShortcut(QKeySequence("Ctrl+Return"), self, activated=self._start_investigation)
        QShortcut(QKeySequence("Ctrl+Enter"), self, activated=self._start_investigation)
        QShortcut(QKeySequence("Escape"), self, activated=self._on_escape_pressed)

    def _on_escape_pressed(self) -> None:
        if self._is_running():
            self._cancel_investigation()

    # ------------------------------------------------------------ Config logic
    def _refresh_api_status(self) -> bool:
        status = check_api_key_status(BASE_DIR)
        if status["available"]:
            src = status["source"]
            self.api_pill.set_status(f"API KEY: ACTIVA ({src})", "success")
            return True
        self.api_pill.set_status("API KEY: NO CONFIGURADA", "error")
        return False

    def _clear_related_queries(self) -> None:
        self.related_queries_edit.clear()
        self._loaded_topic = self.primary_query_edit.text().strip()
        self._loaded_related_snapshot = []
        self._refresh_query_status_and_plan()

    def _on_queries_edited(self) -> None:
        if self._syncing_ui:
            return
        self._refresh_query_status_and_plan()

    def _set_exclusive_group_value(self, group: QButtonGroup, mapping: dict, target_val) -> bool:
        """Select matching button in an exclusive group, or clear all if unmatched."""
        group.setExclusive(False)
        matched = False
        for val, btn in mapping.items():
            is_match = val == target_val and type(val) is type(target_val)
            btn.setChecked(is_match)
            if is_match:
                matched = True
        group.setExclusive(True)
        return matched

    def _sync_simple_from_config(self, config: dict) -> None:
        """Sync Steps 02, 03, and 04 controls from the canonical config dictionary."""
        s = config["search"]
        f = config["filters"]

        # Step 02: Profile cards
        prof_id = detect_profile_id(config)
        self._set_exclusive_group_value(self.profile_group, self.profile_buttons, prof_id)
        if self._active_custom_profile_name:
            self.profile_state_lbl.setStyleSheet(f"color: {PALETTE['cyan']}; border: none;")
            self.profile_state_lbl.setText(f"Perfil personalizado: {self._active_custom_profile_name}")
        elif prof_id in RESEARCH_PROFILES:
            self.profile_state_lbl.setStyleSheet(f"color: {PALETTE['neon_green']}; border: none;")
            self.profile_state_lbl.setText(f"Perfil activo: {RESEARCH_PROFILES[prof_id]['title']}")
        else:
            self.profile_state_lbl.setStyleSheet(f"color: {PALETTE['warning']}; border: none;")
            self.profile_state_lbl.setText("Perfil activo: Personalizado (parámetros ajustados)")

        # Step 03a: Publication age
        days = s.get("published_within_days")
        age_focused = self.age_custom_ctrl.spin.hasFocus() or self.age_custom_ctrl.none_check.hasFocus()
        if days in (30, 90, 180, 365) and not age_focused:
            self._set_exclusive_group_value(self.age_pill_group, self.age_pills, days)
            self.age_custom_ctrl.setVisible(False)
        else:
            self._set_exclusive_group_value(self.age_pill_group, self.age_pills, "__custom__")
            if not age_focused:
                self.age_custom_ctrl.set_value(days)
            self.age_custom_ctrl.setVisible(True)

        # Step 03b: Min views
        min_views = int(f.get("min_views", 0))
        views_focused = self.views_custom_spin.hasFocus()
        if min_views in (0, 10_000, 25_000, 50_000, 100_000, 250_000) and not views_focused:
            self._set_exclusive_group_value(self.views_pill_group, self.views_pills, min_views)
            self.views_custom_spin.setVisible(False)
        else:
            self._set_exclusive_group_value(self.views_pill_group, self.views_pills, "__custom__")
            if not views_focused:
                self.views_custom_spin.blockSignals(True)
                self.views_custom_spin.setValue(min_views)
                self.views_custom_spin.blockSignals(False)
            self.views_custom_spin.setVisible(True)

        # Step 03c: Max subscribers
        max_subs = f.get("max_subscribers")
        subs_focused = self.subs_custom_spin.hasFocus()
        if max_subs in (10_000, 50_000, 100_000, 500_000, None) and not subs_focused:
            self._set_exclusive_group_value(self.subs_pill_group, self.subs_pills, max_subs)
            self.subs_custom_spin.setVisible(False)
        else:
            self._set_exclusive_group_value(self.subs_pill_group, self.subs_pills, "__custom__")
            if not subs_focused and max_subs is not None:
                self.subs_custom_spin.blockSignals(True)
                self.subs_custom_spin.setValue(int(max_subs))
                self.subs_custom_spin.blockSignals(False)
            self.subs_custom_spin.setVisible(True)

        # Step 03d: Language
        lang = s.get("language")
        norm_lang = lang.lower() if isinstance(lang, str) else None
        if norm_lang in ("es", "en", "pt", None):
            self._set_exclusive_group_value(self.lang_pill_group, self.lang_pills, norm_lang)
            self.custom_lang_note.setVisible(False)
        else:
            self._set_exclusive_group_value(self.lang_pill_group, self.lang_pills, "__none__")
            self.custom_lang_note.setText(f"Idioma personalizado activo: «{lang}» (editable en Avanzada)")
            self.custom_lang_note.setVisible(True)

        # Step 03e: Duration
        self._set_exclusive_group_value(self.dur_pill_group, self.dur_pills, s.get("duration", "medium"))

        # Step 04: Depth
        depth_id = detect_depth_id(config)
        self._set_exclusive_group_value(self.depth_group, self.depth_buttons, depth_id)
        if depth_id in DEPTH_LEVELS:
            self.depth_state_lbl.setText(f"Profundidad: {DEPTH_LEVELS[depth_id]['title']}")
        else:
            self.depth_state_lbl.setText(
                f"Profundidad: Personalizada ({s.get('max_results')}/consulta · "
                f"{s.get('max_pages')} págs · {config['research'].get('max_videos_per_channel')} cat.)"
            )

    def _on_profile_selected(self, profile_id: str) -> None:
        if self._syncing_ui:
            return
        self._active_custom_profile_name = None
        updated = apply_profile(self._collect_config_from_ui(), profile_id)
        self._populate_ui_from_config(updated, preserve_topic_baseline=True)
        self._set_config_feedback(
            f"Perfil «{RESEARCH_PROFILES[profile_id]['title']}» aplicado (sin guardar en disco aún).",
            "neutral",
        )

    def _on_depth_selected(self, depth_id: str) -> None:
        if self._syncing_ui:
            return
        self._active_custom_profile_name = None
        updated = apply_depth(self._collect_config_from_ui(), depth_id)
        self._populate_ui_from_config(updated, preserve_topic_baseline=True)
        self._set_config_feedback(
            f"Profundidad «{DEPTH_LEVELS[depth_id]['title']}» aplicada.",
            "neutral",
        )

    def _on_age_pill_clicked(self, value) -> None:
        if self._syncing_ui:
            return
        self._active_custom_profile_name = None
        if value == "__custom__":
            self.age_custom_ctrl.set_value(self.published_days_ctrl.value())
            self.age_custom_ctrl.setVisible(True)
            self._sync_simple_from_config(self._collect_config_from_ui())
            self._refresh_query_status_and_plan()
            return
        self.age_custom_ctrl.setVisible(False)
        self._syncing_ui = True
        self.published_days_ctrl.set_value(value)
        self._syncing_ui = False
        self._on_advanced_changed()

    def _on_views_pill_clicked(self, value) -> None:
        if self._syncing_ui:
            return
        self._active_custom_profile_name = None
        if value == "__custom__":
            self.views_custom_spin.blockSignals(True)
            self.views_custom_spin.setValue(self.min_views_spin.value())
            self.views_custom_spin.blockSignals(False)
            self.views_custom_spin.setVisible(True)
            return
        self.views_custom_spin.setVisible(False)
        self._syncing_ui = True
        self.min_views_spin.setValue(int(value))
        self._syncing_ui = False
        self._on_advanced_changed()

    def _on_subs_pill_clicked(self, value) -> None:
        if self._syncing_ui:
            return
        self._active_custom_profile_name = None
        if value == "__custom__":
            cur = self.max_subs_ctrl.value()
            self.subs_custom_spin.blockSignals(True)
            self.subs_custom_spin.setValue(cur if cur is not None else 50_000)
            self.subs_custom_spin.blockSignals(False)
            self.subs_custom_spin.setVisible(True)
            self._syncing_ui = True
            self.max_subs_ctrl.set_value(self.subs_custom_spin.value())
            self._syncing_ui = False
            self._on_advanced_changed()
            return
        self.subs_custom_spin.setVisible(False)
        self._syncing_ui = True
        self.max_subs_ctrl.set_value(value)
        self._syncing_ui = False
        self._on_advanced_changed()

    def _on_lang_pill_clicked(self, value) -> None:
        if self._syncing_ui:
            return
        self._syncing_ui = True
        if value is None:
            self.any_lang_check.setChecked(True)
            self.language_edit.setEnabled(False)
            self.language_edit.setText("")
        else:
            self.any_lang_check.setChecked(False)
            self.language_edit.setEnabled(True)
            self.language_edit.setText(value)
        self._syncing_ui = False
        self._on_advanced_changed()

    def _on_dur_pill_clicked(self, value) -> None:
        if self._syncing_ui:
            return
        self._syncing_ui = True
        idx = self.duration_combo.findData(value)
        if idx >= 0:
            self.duration_combo.setCurrentIndex(idx)
        self._syncing_ui = False
        self._on_advanced_changed()

    def _sync_from_simple_custom(self, kind: str) -> None:
        if self._syncing_ui:
            return
        self._active_custom_profile_name = None
        self._syncing_ui = True
        if kind == "age":
            self.published_days_ctrl.set_value(self.age_custom_ctrl.value())
        elif kind == "views":
            self.min_views_spin.setValue(self.views_custom_spin.value())
        elif kind == "subs":
            self.max_subs_ctrl.set_value(self.subs_custom_spin.value())
        self._syncing_ui = False
        self._on_advanced_changed()

    def _on_any_lang_toggled(self, checked: bool) -> None:
        self.language_edit.setEnabled(not checked)
        if not self._syncing_ui:
            self._on_advanced_changed()

    def _on_advanced_changed(self) -> None:
        if self._syncing_ui:
            return
        self._active_custom_profile_name = None
        cfg = self._collect_config_from_ui()
        self._syncing_ui = True
        try:
            self._sync_simple_from_config(cfg)
            self._update_section_summaries(cfg)
            self._refresh_query_status_and_plan(cfg)
        finally:
            self._syncing_ui = False

    def _refresh_query_status_and_plan(self, config: dict | None = None) -> None:
        cfg = config or self._collect_config_from_ui()
        qinfo = normalize_queries(
            self.primary_query_edit.text(),
            self.related_queries_edit.toPlainText(),
        )

        dup_note = f" · {qinfo['duplicates_removed']} duplicadas omitidas" if qinfo["duplicates_removed"] else ""
        preview = " | ".join(qinfo["effective"][:4])
        if len(qinfo["effective"]) > 4:
            preview += f" (+{len(qinfo['effective']) - 4} más)"
        self.query_status_lbl.setText(
            f"Consultas activas: {len(qinfo['effective'])}{dup_note}\n"
            f"Se ejecutarán: {preview or '(ninguna)'}"
        )

        # Warn if primary topic changed while old saved related queries stayed unchanged
        current_primary = qinfo["primary"]
        topic_mismatch = (
            bool(self._loaded_topic)
            and bool(current_primary)
            and current_primary.lower() != self._loaded_topic.lower()
            and bool(qinfo["related"])
            and qinfo["related"] == self._loaded_related_snapshot
        )
        self.topic_warning_banner.setVisible(topic_mismatch)

        summary = build_research_plan_summary(
            cfg,
            profile_label=self._active_custom_profile_name,
            topic_mismatch=topic_mismatch,
        )
        self.plan_meta_lbl.setText(
            f"Temática: {summary['topic']}  |  Consultas: {summary['queries_count']}\n"
            f"Perfil: {summary['profile_name']}  |  Profundidad: {summary['depth_name']}"
        )
        bullets_html = "".join(f"• {b}<br>" for b in summary["bullets"])
        self.plan_body_lbl.setText(f"{summary['paragraph']}<br><br>{bullets_html}")

        if summary["warnings"]:
            self.plan_warnings_lbl.setText("\n".join(f"⚠ {w}" for w in summary["warnings"]))
            self.plan_warnings_lbl.setVisible(True)
        else:
            self.plan_warnings_lbl.setVisible(False)

    def _populate_ui_from_config(self, config: dict, *, preserve_topic_baseline: bool = False) -> None:
        s = config["search"]
        r = config["research"]
        f = config["filters"]

        self._syncing_ui = True
        try:
            self.primary_query_edit.setText(s.get("query", ""))
            related = [q for q in s.get("queries", []) if isinstance(q, str) and q.strip()]
            self.related_queries_edit.setPlainText("\n".join(related))
            self.published_days_ctrl.set_value(s.get("published_within_days"))

            lang = s.get("language")
            if lang is None:
                self.any_lang_check.setChecked(True)
                self.language_edit.setEnabled(False)
                self.language_edit.setText("")
            else:
                self.any_lang_check.setChecked(False)
                self.language_edit.setEnabled(True)
                self.language_edit.setText(lang)

            self.strict_lang_check.setChecked(bool(s.get("strict_language", True)))
            self.unknown_lang_check.setChecked(bool(s.get("include_unknown_language", True)))

            order_idx = self.order_combo.findData(s.get("order", "viewCount"))
            if order_idx >= 0:
                self.order_combo.setCurrentIndex(order_idx)

            dur_idx = self.duration_combo.findData(s.get("duration", "medium"))
            if dur_idx >= 0:
                self.duration_combo.setCurrentIndex(dur_idx)

            self.max_results_spin.setValue(int(s.get("max_results", 100)))
            self.page_size_spin.setValue(int(s.get("page_size", 50)))
            self.max_pages_spin.setValue(int(s.get("max_pages", 5)))

            self.min_views_spin.setValue(int(f.get("min_views", 0)))
            self.min_subs_ctrl.set_value(f.get("min_subscribers"))
            self.max_subs_ctrl.set_value(f.get("max_subscribers"))
            self.max_channel_age_ctrl.set_value(f.get("max_channel_age_days"))
            self.unknown_subs_check.setChecked(bool(f.get("include_unknown_subscribers", False)))
            self.min_age_days_spin.setValue(int(f.get("min_age_days", 7)))
            self.min_dur_sec_ctrl.set_value(f.get("min_duration_seconds"))
            self.max_dur_sec_ctrl.set_value(f.get("max_duration_seconds"))

            self.max_videos_channel_spin.setValue(int(r.get("max_videos_per_channel", 50)))

            if not preserve_topic_baseline:
                self._loaded_topic = s.get("query", "").strip()
                self._loaded_related_snapshot = list(related)

            self._sync_simple_from_config(config)
            self._update_section_summaries(config)
            self._refresh_query_status_and_plan(config)
        finally:
            self._syncing_ui = False

    def _collect_config_from_ui(self) -> dict:
        qinfo = normalize_queries(
            self.primary_query_edit.text(),
            self.related_queries_edit.toPlainText(),
        )
        lang = None if self.any_lang_check.isChecked() else self.language_edit.text().strip()

        return {
            "search": {
                "query": qinfo["primary"],
                "queries": qinfo["related"],
                "published_within_days": self.published_days_ctrl.value(),
                "language": lang,
                "strict_language": self.strict_lang_check.isChecked(),
                "include_unknown_language": self.unknown_lang_check.isChecked(),
                "order": self.order_combo.currentData(),
                "duration": self.duration_combo.currentData(),
                "max_results": int(self.max_results_spin.value()),
                "page_size": int(self.page_size_spin.value()),
                "max_pages": int(self.max_pages_spin.value()),
            },
            "research": {
                "max_videos_per_channel": int(self.max_videos_channel_spin.value()),
            },
            "filters": {
                "min_views": int(self.min_views_spin.value()),
                "min_subscribers": self.min_subs_ctrl.value(),
                "max_subscribers": self.max_subs_ctrl.value(),
                "max_channel_age_days": self.max_channel_age_ctrl.value(),
                "include_unknown_subscribers": self.unknown_subs_check.isChecked(),
                "min_age_days": int(self.min_age_days_spin.value()),
                "min_duration_seconds": self.min_dur_sec_ctrl.value(),
                "max_duration_seconds": self.max_dur_sec_ctrl.value(),
            },
        }

    def _update_section_summaries(self, config: dict) -> None:
        s = config["search"]
        r = config["research"]
        self.advanced_section.set_summary(
            f"{s['order']} · {s['page_size']}/pág · {r['max_videos_per_channel']} cat."
        )

    def _refresh_custom_profiles_combo(self, select_name: str | None = None) -> None:
        profiles = load_custom_profiles(BASE_DIR)
        self.saved_profiles_combo.clear()
        if not profiles:
            self.saved_profiles_combo.addItem("Sin perfiles guardados...", "")
            self.load_profile_btn.setEnabled(False)
            self.del_profile_btn.setEnabled(False)
            return

        self.saved_profiles_combo.addItem("Perfiles locales guardados...", "")
        for name in sorted(profiles):
            self.saved_profiles_combo.addItem(name, name)
        self.load_profile_btn.setEnabled(True)
        self.del_profile_btn.setEnabled(True)

        if select_name:
            idx = self.saved_profiles_combo.findData(select_name)
            if idx >= 0:
                self.saved_profiles_combo.setCurrentIndex(idx)

    def _on_save_custom_profile(self) -> None:
        cfg = self._collect_config_from_ui()
        if not cfg["search"]["query"]:
            self._set_config_feedback("Introduce una temática principal antes de guardar un perfil.", "error")
            return
        name, ok = QInputDialog.getText(
            self,
            "Guardar perfil personalizado",
            "Nombre para este perfil local (se guardará en profiles.json):",
        )
        if not ok or not name.strip():
            return
        try:
            save_custom_profile(BASE_DIR, name.strip(), cfg)
        except (ValueError, OSError) as err:
            self._set_config_feedback(f"No se pudo guardar el perfil: {err}", "error")
            return
        self._active_custom_profile_name = name.strip()
        self._refresh_custom_profiles_combo(select_name=self._active_custom_profile_name)
        self._sync_simple_from_config(cfg)
        self._refresh_query_status_and_plan(cfg)
        self._set_config_feedback(f"✓ Perfil local «{name.strip()}» guardado", "success")

    def _on_load_custom_profile(self) -> None:
        if self._is_running():
            return
        name = self.saved_profiles_combo.currentData()
        if not name:
            return
        profiles = load_custom_profiles(BASE_DIR)
        profile_cfg = profiles.get(name)
        if not profile_cfg:
            return
        self._active_custom_profile_name = name
        self._populate_ui_from_config(profile_cfg)
        self._set_config_feedback(f"✓ Perfil «{name}» cargado (pulsa Guardar o Iniciar para persistir)", "success")

    def _on_delete_custom_profile(self) -> None:
        name = self.saved_profiles_combo.currentData()
        if not name:
            return
        delete_custom_profile(BASE_DIR, name)
        if self._active_custom_profile_name == name:
            self._active_custom_profile_name = None
        self._refresh_custom_profiles_combo()
        self._set_config_feedback(f"Perfil «{name}» eliminado.", "neutral")

    def _on_import_json(self) -> None:
        if self._is_running():
            self._set_config_feedback("Detén la ejecución actual antes de importar otra configuración.", "warning")
            return
        dialog = ImportConfigDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.validated_config is not None:
            self._active_custom_profile_name = None
            self._populate_ui_from_config(dialog.validated_config)
            try:
                save_config(dialog.validated_config)
                self._set_config_feedback("✓ Configuración importada, validada y guardada en config.json", "success")
            except OSError as err:
                self._set_config_feedback(f"Importada en pantalla, error al guardar: {err}", "warning")

    def _on_copy_config_json(self) -> None:
        cfg = self._collect_config_from_ui()
        QGuiApplication.clipboard().setText(json.dumps(cfg, indent=4, ensure_ascii=False))
        self._set_config_feedback("✓ Configuración JSON copiada al portapapeles", "success")

    def _load_config_into_ui(self) -> None:
        self._refresh_custom_profiles_combo()
        try:
            config = load_config()
            self._populate_ui_from_config(config)
            self._set_config_feedback("Configuración cargada desde config.json", "neutral")
        except SystemExit as err:
            self._set_config_feedback(f"Error en config.json: {err}", "error")
            self._populate_ui_from_config(get_default_config())

    def _set_config_feedback(self, message: str, tone: str = "neutral") -> None:
        color = {
            "success": PALETTE["neon_green"],
            "error": PALETTE["error"],
            "warning": PALETTE["warning"],
            "neutral": PALETTE["text_secondary"],
        }.get(tone, PALETTE["text_secondary"])
        self.config_feedback_lbl.setStyleSheet(f"color: {color};")
        self.config_feedback_lbl.setText(message)

    def _validate_and_save_config(self) -> dict | None:
        candidate = self._collect_config_from_ui()
        if not candidate["search"]["query"]:
            self._set_config_feedback("La temática principal no puede estar vacía.", "error")
            self.primary_query_edit.setFocus()
            return None

        if not self.any_lang_check.isChecked() and not candidate["search"]["language"]:
            self._set_config_feedback(
                "Indica un código de idioma (ej: es) o marca 'Todos'.", "error"
            )
            return None

        try:
            saved = save_config(candidate)
        except (ValueError, OSError) as err:
            self._set_config_feedback(f"Validación: {err}", "error")
            return None

        # Normalize editor display to match cleaned deduplicated queries
        self._populate_ui_from_config(saved)
        self._set_config_feedback("✓ Configuración validada y guardada en config.json", "success")
        return saved

    def _on_save_config(self) -> None:
        if self._is_running():
            self._set_config_feedback("No se puede modificar la configuración durante una ejecución.", "warning")
            return
        self._validate_and_save_config()

    def _on_restore_defaults(self) -> None:
        if self._is_running():
            return
        self._active_custom_profile_name = None
        defaults = get_default_config()
        self._populate_ui_from_config(defaults)
        try:
            save_config(defaults)
            self._set_config_feedback("✓ Valores predeterminados restaurados y guardados", "success")
        except OSError as err:
            self._set_config_feedback(f"No se pudo guardar config.json: {err}", "error")

    # ------------------------------------------------------------ Execution
    def _is_running(self) -> bool:
        return (
            self._process is not None
            and self._process.state() != QProcess.ProcessState.NotRunning
        )

    def _set_running_ui(self, running: bool) -> None:
        self.start_btn.setEnabled(not running)
        self.cancel_btn.setEnabled(running)
        self.save_cfg_btn.setEnabled(not running)
        self.reset_cfg_btn.setEnabled(not running)
        self.import_json_btn.setEnabled(not running)
        self.save_profile_btn.setEnabled(not running)
        self.load_profile_btn.setEnabled(not running and self.saved_profiles_combo.count() > 1)
        self.purge_btn.setEnabled(not running)

    def _append_log(self, line: str, force_tone: str | None = None) -> None:
        tone = force_tone or classify_log_line(line)
        color = {
            "info": PALETTE["text_primary"],
            "accent": PALETTE["cyan"],
            "success": PALETTE["neon_green"],
            "warning": PALETTE["warning"],
            "error": PALETTE["error"],
        }.get(tone, PALETTE["text_primary"])

        stamp = datetime.now().strftime("%H:%M:%S")
        cursor = self.terminal.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)

        ts_fmt = QTextCharFormat()
        ts_fmt.setForeground(QColor(PALETTE["text_secondary"]))
        cursor.insertText(f"[{stamp}] ", ts_fmt)

        msg_fmt = QTextCharFormat()
        msg_fmt.setForeground(QColor(color))
        cursor.insertText(f"{line}\n", msg_fmt)

        self.terminal.setTextCursor(cursor)
        self.terminal.ensureCursorVisible()

    def _start_investigation(self) -> None:
        if self._is_running():
            return

        if not self._refresh_api_status():
            QMessageBox.warning(
                self,
                "API Key no configurada",
                "Configura YOUTUBE_API_KEY dentro del archivo .env antes de iniciar la investigación.",
            )
            return

        saved = self._validate_and_save_config()
        if saved is None:
            return

        # Reset operational telemetry and isolate current run results from old disk artifacts
        self._cancel_requested = False
        self._stdout_buffer = ""
        self._run_started_at = datetime.now(timezone.utc)
        self._run_outcome = None
        self._progress_state = RunProgressState()
        self._progress_state.queries_total = len(
            dict.fromkeys([saved["search"]["query"]] + saved["search"].get("queries", []))
        )

        for card in self.stage_cards:
            card.set_state("pending", "En espera")

        self.progress_bar.setValue(0)
        self.progress_pct_label.setText("0%")
        self.progress_label.setText("Iniciando motor...")
        self.stat_queries.set_value(f"0/{self._progress_state.queries_total}")
        self.stat_videos.set_value("0")
        self.stat_channels.set_value("0")
        self.stat_catalog.set_value("0")
        self.stat_elapsed.set_value("00:00")

        self._clear_results_for_new_run()
        self.terminal.clear()
        self._append_log(
            f"Iniciando investigación · Tema: «{saved['search']['query']}»",
            force_tone="accent",
        )

        self._set_running_ui(True)
        self.run_pill.set_status("EJECUTANDO", "accent")
        self._elapsed_timer.start()
        self._pulse_timer.start()

        proc = QProcess(self)
        proc.setWorkingDirectory(str(BASE_DIR))
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)

        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONUNBUFFERED", "1")
        env.insert("PYTHONIOENCODING", "utf-8")
        env.insert("KITDIRECTOR_NON_INTERACTIVE", "1")
        proc.setProcessEnvironment(env)

        proc.readyReadStandardOutput.connect(self._on_process_output)
        proc.finished.connect(self._on_process_finished)
        proc.errorOccurred.connect(self._on_process_error)

        self._process = proc
        proc.start(sys.executable, [str(BASE_DIR / "run.py")])

    def _cancel_investigation(self) -> None:
        if not self._is_running():
            return
        self._cancel_requested = True
        self.cancel_btn.setEnabled(False)
        self._append_log("Cancelando investigación y deteniendo subprocesos...", force_tone="warning")

        pid = self._process.processId()
        if sys.platform == "win32" and pid > 0:
            subprocess.run(
                ["taskkill", "/PID", str(pid), "/T", "/F"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        else:
            self._process.terminate()

    def _on_process_output(self) -> None:
        if self._process is None:
            return
        raw = bytes(self._process.readAllStandardOutput()).decode("utf-8", errors="replace")
        self._stdout_buffer += raw

        while "\n" in self._stdout_buffer:
            line, self._stdout_buffer = self._stdout_buffer.split("\n", 1)
            clean = line.rstrip("\r")
            if clean.strip():
                self._append_log(clean)
                prev_stage = self._progress_state.current_stage
                parse_engine_line(clean, self._progress_state)
                self._sync_operational_widgets()
                if self._progress_state.current_stage > prev_stage and prev_stage >= 0:
                    self._refresh_results_from_disk(startup=False)

    def _on_process_error(self, error) -> None:
        if self._cancel_requested:
            return
        self._append_log(f"Error de proceso Qt: {error}", force_tone="error")

    def _on_process_finished(self, exit_code: int, exit_status) -> None:
        if self._stdout_buffer.strip():
            clean = self._stdout_buffer.strip()
            self._append_log(clean)
            parse_engine_line(clean, self._progress_state)
            self._stdout_buffer = ""

        self._elapsed_timer.stop()
        self._pulse_timer.stop()
        self._set_running_ui(False)

        if self._cancel_requested:
            self._run_outcome = "cancelled"
            for idx, st in enumerate(self._progress_state.stage_states):
                if st == "running":
                    self._progress_state.stage_states[idx] = "cancelled"
                    self._progress_state.stage_details[idx] = "Cancelada por usuario"
            self._progress_state.progress_label = "Investigación cancelada"
            self.run_pill.set_status("CANCELADA", "warning")
            self._append_log("Investigación cancelada de forma segura.", force_tone="warning")
        elif exit_code == 0:
            self._run_outcome = "completed"
            for idx in range(4):
                self._progress_state.stage_states[idx] = "completed"
            self._progress_state.progress = 100
            self._progress_state.progress_label = "Investigación completada"
            self.run_pill.set_status("COMPLETADA", "success")
            self._append_log("Flujo completo finalizado con éxito.", force_tone="success")
        else:
            self._run_outcome = "error"
            active = self._progress_state.current_stage
            if 0 <= active < 4:
                self._progress_state.stage_states[active] = "error"
                self._progress_state.stage_details[active] = f"Código de salida {exit_code}"
            self._progress_state.progress_label = f"Error en etapa {max(active + 1, 1)}/4"
            self.run_pill.set_status("ERROR", "error")
            self._append_log(
                f"La ejecución terminó con error (código {exit_code}).",
                force_tone="error",
            )

        self._sync_operational_widgets()
        self._refresh_results_from_disk(startup=False)
        self._process = None

    def _sync_operational_widgets(self) -> None:
        st = self._progress_state
        for idx, card in enumerate(self.stage_cards):
            card.set_state(st.stage_states[idx], st.stage_details[idx])

        self.progress_bar.setValue(st.progress)
        self.progress_pct_label.setText(f"{st.progress}%")
        self.progress_label.setText(st.progress_label)

        q_tot = st.queries_total or st.queries_done
        self.stat_queries.set_value(f"{st.queries_done}/{q_tot}" if q_tot else str(st.queries_done))
        self.stat_videos.set_value(f"{st.videos_discovered:,}")
        self.stat_channels.set_value(f"{st.channels_selected:,}")
        self.stat_catalog.set_value(f"{st.catalog_videos:,}")

    def _update_elapsed_card(self) -> None:
        if self._run_started_at is None:
            return
        elapsed = int((datetime.now(timezone.utc) - self._run_started_at).total_seconds())
        mins, secs = divmod(max(elapsed, 0), 60)
        self.stat_elapsed.set_value(f"{mins:02d}:{secs:02d}")

    def _pulse_running_stage(self) -> None:
        self._pulse_phase = not self._pulse_phase
        for card in self.stage_cards:
            card.pulse(self._pulse_phase)

    # ------------------------------------------------------------ Results UI
    def _clear_results_for_new_run(self) -> None:
        self.videos_model.removeRows(0, self.videos_model.rowCount())
        self.channels_model.removeRows(0, self.channels_model.rowCount())
        self.catalog_model.removeRows(0, self.catalog_model.rowCount())
        self.catalog_channel_combo.blockSignals(True)
        self.catalog_channel_combo.clear()
        self.catalog_channel_combo.blockSignals(False)
        self.report_viewer.clear()
        self.videos_stack.setCurrentIndex(1)
        self.channels_stack.setCurrentIndex(1)
        self.catalog_stack.setCurrentIndex(1)
        self.report_stack.setCurrentIndex(1)
        self.tabs.setTabText(0, "Videos descubiertos (0)")
        self.tabs.setTabText(1, "Canales seleccionados (0)")
        self.tabs.setTabText(2, "Catálogo de canales (0)")
        self.dataset_pill.set_status("EJECUCIÓN EN CURSO", "accent")
        self.dataset_msg_lbl.setText("Esperando resultados generados en esta ejecución...")
        self._update_report_buttons(None)

    def _refresh_results_from_disk(self, startup: bool) -> None:
        snap = inspect_workspace_results(
            BASE_DIR,
            run_started_at=None if startup else self._run_started_at,
            run_outcome=None if startup else self._run_outcome,
        )
        self._current_snapshot = snap
        self.dataset_pill.set_status(snap.badge_text, snap.tone)
        self.dataset_msg_lbl.setText(snap.message)

        self._populate_videos_table(snap.search_data)
        self._populate_channels_table(snap.channel_data)
        self._populate_catalog_tab(snap.research_data)
        self._populate_report_view(snap.report_markdown, snap.report_path)

        # On startup, hydrate stat cards from valid previous snapshot if no live run occurred
        if startup and snap.status == "previous" and snap.search_data and snap.channel_data and snap.research_data:
            q_count = len(snap.search_data.get("queries", [snap.search_data.get("query", "")]))
            self.stat_queries.set_value(f"{q_count}/{q_count}")
            self.stat_videos.set_value(f"{snap.search_data.get('total_videos', 0):,}")
            self.stat_channels.set_value(f"{snap.channel_data.get('total_channels', 0):,}")
            self.stat_catalog.set_value(f"{snap.research_data.get('total_videos', 0):,}")

    def _populate_video_model(self, model: QStandardItemModel, videos: list[dict]) -> None:
        """Populate a 6-column video table model with readable durations and numeric sort keys."""
        model.removeRows(0, model.rowCount())
        for video in videos:
            views = video.get("views")
            views_item = QStandardItem(f"{views:,}" if views is not None else "N/A")
            views_item.setData(views if views is not None else -1, Qt.ItemDataRole.UserRole)
            views_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

            title = video.get("title", "")
            matched = ", ".join(video.get("matched_queries", []))
            title_item = QStandardItem(title)
            title_item.setData(title.lower(), Qt.ItemDataRole.UserRole)
            title_item.setToolTip(f"{title}\nConsultas: {matched}" if matched else title)

            channel = video.get("channel", "")
            channel_item = QStandardItem(channel)
            channel_item.setData(channel.lower(), Qt.ItemDataRole.UserRole)

            pub = str(video.get("published_at", ""))[:10]
            pub_item = QStandardItem(pub)
            pub_item.setData(pub, Qt.ItemDataRole.UserRole)

            raw_dur = video.get("duration")
            dur_display, dur_seconds = parse_iso_duration(raw_dur)
            dur_item = QStandardItem(dur_display)
            dur_item.setData(dur_seconds, Qt.ItemDataRole.UserRole)
            dur_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            if raw_dur:
                dur_item.setToolTip(f"ISO-8601: {raw_dur}")

            url = str(video.get("url", ""))
            url_item = QStandardItem("Abrir ↗" if url else "")
            url_item.setData(url, Qt.ItemDataRole.UserRole)
            url_item.setToolTip(url)
            url_item.setForeground(QColor(PALETTE["cyan"]))
            url_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            model.appendRow([title_item, channel_item, views_item, pub_item, dur_item, url_item])

    def _populate_videos_table(self, search_data: dict | None) -> None:
        videos = search_data.get("videos", []) if search_data else []
        self.tabs.setTabText(0, f"Videos descubiertos ({len(videos)})")
        self._populate_video_model(self.videos_model, videos)
        self.videos_stack.setCurrentIndex(0 if videos else 1)

    def _populate_channels_table(self, channel_data: dict | None) -> None:
        self.channels_model.removeRows(0, self.channels_model.rowCount())
        channels = channel_data.get("channels", []) if channel_data else []
        self.tabs.setTabText(1, f"Canales seleccionados ({len(channels)})")

        if not channels:
            self.channels_stack.setCurrentIndex(1)
            return

        for ch in channels:
            name = ch.get("title", "")
            name_item = QStandardItem(name)
            name_item.setData(name.lower(), Qt.ItemDataRole.UserRole)
            name_item.setData(ch.get("channel_id", ""), Qt.ItemDataRole.UserRole + 1)

            subs = ch.get("subscribers")
            subs_item = QStandardItem(f"{subs:,}" if subs is not None else "Ocultos")
            subs_item.setData(subs if subs is not None else -1, Qt.ItemDataRole.UserRole)
            subs_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

            tot_views = ch.get("total_views")
            tv_item = QStandardItem(f"{tot_views:,}" if tot_views is not None else "N/A")
            tv_item.setData(tot_views if tot_views is not None else -1, Qt.ItemDataRole.UserRole)
            tv_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

            vcount = ch.get("video_count")
            vc_item = QStandardItem(f"{vcount:,}" if vcount is not None else "N/A")
            vc_item.setData(vcount if vcount is not None else -1, Qt.ItemDataRole.UserRole)
            vc_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

            age = ch.get("age_days")
            age_item = QStandardItem(f"{age:,} d" if age is not None else "N/A")
            age_item.setData(age if age is not None else -1, Qt.ItemDataRole.UserRole)
            age_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

            url = str(ch.get("url", ""))
            url_item = QStandardItem("Abrir ↗" if url else "")
            url_item.setData(url, Qt.ItemDataRole.UserRole)
            url_item.setToolTip(url)
            url_item.setForeground(QColor(PALETTE["cyan"]))
            url_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            self.channels_model.appendRow([name_item, subs_item, tv_item, vc_item, age_item, url_item])

        self.channels_stack.setCurrentIndex(0)

    def _populate_catalog_tab(self, research_data: dict | None) -> None:
        catalogs = research_data.get("catalogs", []) if research_data else []
        total_videos = sum(len(cat.get("videos", [])) for cat in catalogs)
        self.tabs.setTabText(2, f"Catálogo de canales ({total_videos})")

        self.catalog_channel_combo.blockSignals(True)
        self.catalog_channel_combo.clear()
        if catalogs:
            self.catalog_channel_combo.addItem(f"Todos los canales ({total_videos} videos)", "__ALL__")
            for cat in catalogs:
                ch = cat.get("channel", {})
                title = ch.get("title", "Canal")
                ch_id = ch.get("channel_id", "")
                count = len(cat.get("videos", []))
                self.catalog_channel_combo.addItem(f"{title} ({count} videos)", ch_id)
        self.catalog_channel_combo.blockSignals(False)
        self._on_catalog_channel_changed()

    def _on_catalog_channel_changed(self) -> None:
        research_data = self._current_snapshot.research_data
        catalogs = research_data.get("catalogs", []) if research_data else []
        if not catalogs:
            self.catalog_model.removeRows(0, self.catalog_model.rowCount())
            self.catalog_stack.setCurrentIndex(1)
            return

        selected_id = self.catalog_channel_combo.currentData()
        videos = []
        for cat in catalogs:
            ch_id = cat.get("channel", {}).get("channel_id", "")
            if selected_id in (None, "__ALL__", ch_id):
                videos.extend(cat.get("videos", []))

        self._populate_video_model(self.catalog_model, videos)
        self.catalog_stack.setCurrentIndex(0 if videos else 1)

    def _jump_to_channel_catalog(self, channel_id: str) -> None:
        if not channel_id:
            return
        idx = self.catalog_channel_combo.findData(channel_id)
        if idx >= 0:
            self.catalog_channel_combo.setCurrentIndex(idx)
        self.tabs.setCurrentIndex(2)

    def _populate_report_view(self, markdown_text: str, report_path: Path | None) -> None:
        if markdown_text.strip() and report_path is not None:
            self.report_viewer.setMarkdown(markdown_text)
            self.report_stack.setCurrentIndex(0)
            self._update_report_buttons(report_path)
        else:
            self.report_viewer.clear()
            self.report_stack.setCurrentIndex(1)
            self._update_report_buttons(None)

    def _update_report_buttons(self, report_path: Path | None) -> None:
        has_report = report_path is not None and report_path.exists()
        self.copy_report_btn.setEnabled(has_report)
        self.copy_ai_btn.setEnabled(has_report)
        self.open_report_btn.setEnabled(has_report)
        self.save_copy_btn.setEnabled(has_report)

    def _copy_report(self, with_prompt: bool = False) -> None:
        text = self._current_snapshot.report_markdown
        if not text:
            return
        payload = build_ai_report_prompt(text) if with_prompt else text
        QGuiApplication.clipboard().setText(payload)
        msg = (
            "✓ Informe + prompt para IA copiado al portapapeles"
            if with_prompt
            else "✓ Informe completo copiado al portapapeles"
        )
        self.copy_feedback_lbl.setText(msg)
        self._copy_reset_timer.start(3000)

    def _purge_disk_results(self) -> None:
        if self._is_running():
            return
        reply = QMessageBox.question(
            self,
            "Purgar datos en disco",
            "¿Eliminar los archivos JSON de resultados e informe (market_report.md) del directorio actual?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        removed = purge_workspace_results(BASE_DIR)
        self._run_started_at = None
        self._run_outcome = None
        self.stat_queries.set_value("0")
        self.stat_videos.set_value("0")
        self.stat_channels.set_value("0")
        self.stat_catalog.set_value("0")
        self.stat_elapsed.set_value("00:00")
        self._refresh_results_from_disk(startup=True)

        if removed:
            self._append_log(f"Archivos eliminados del disco: {', '.join(removed)}", force_tone="warning")
        else:
            self._append_log("No había archivos de resultados para eliminar.", force_tone="info")

    def _show_table_context_menu(self, table: QTableView, pos, *, is_channel_table: bool = False) -> None:
        index = table.indexAt(pos)
        if not index.isValid():
            return
        table.selectRow(index.row())
        model = table.model()
        title_val = str(model.data(model.index(index.row(), 0), Qt.ItemDataRole.DisplayRole) or "")
        url_cell = model.index(index.row(), 5)
        url_val = str(
            model.data(url_cell, Qt.ItemDataRole.UserRole)
            or model.data(url_cell, Qt.ItemDataRole.DisplayRole)
            or ""
        ).strip()

        menu = QMenu(self)
        open_action = menu.addAction("Abrir en navegador")
        copy_url_action = menu.addAction("Copiar enlace")
        copy_title_action = menu.addAction("Copiar nombre" if is_channel_table else "Copiar título")

        catalog_action = None
        channel_id = ""
        if is_channel_table:
            proxy_model = table.model()
            src_idx = proxy_model.mapToSource(model.index(index.row(), 0))
            channel_id = str(proxy_model.sourceModel().data(src_idx, Qt.ItemDataRole.UserRole + 1) or "")
            if channel_id:
                menu.addSeparator()
                catalog_action = menu.addAction("Ver catálogo del canal")

        chosen = menu.exec(table.viewport().mapToGlobal(pos))
        if chosen is None:
            return
        if chosen == open_action and url_val.startswith("http"):
            QDesktopServices.openUrl(QUrl(url_val))
        elif chosen == copy_url_action and url_val:
            QGuiApplication.clipboard().setText(url_val)
            self.copy_feedback_lbl.setText("✓ Enlace copiado al portapapeles")
            self._copy_reset_timer.start(2500)
        elif chosen == copy_title_action and title_val:
            QGuiApplication.clipboard().setText(title_val)
            self.copy_feedback_lbl.setText("✓ Texto copiado al portapapeles")
            self._copy_reset_timer.start(2500)
        elif catalog_action is not None and chosen == catalog_action:
            self._jump_to_channel_catalog(channel_id)

    def _open_report_file(self) -> None:
        path = self._current_snapshot.report_path
        if path and path.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def _save_report_copy(self) -> None:
        text = self._current_snapshot.report_markdown
        if not text:
            return
        dest, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar copia del informe",
            str(BASE_DIR / "market_report_copia.md"),
            "Markdown (*.md);;Todos los archivos (*.*)",
        )
        if not dest:
            return
        Path(dest).write_text(text, encoding="utf-8")
        self.copy_feedback_lbl.setText(f"✓ Copia guardada en {Path(dest).name}")
        self._copy_reset_timer.start(3500)

    def _open_table_url(self, table: QTableView, url_col: int, index) -> None:
        model = table.model()
        if model is None or not index.isValid():
            return
        url_idx = model.index(index.row(), url_col)
        url = str(
            model.data(url_idx, Qt.ItemDataRole.UserRole)
            or model.data(url_idx, Qt.ItemDataRole.DisplayRole)
            or ""
        ).strip()
        if url.startswith("http"):
            QDesktopServices.openUrl(QUrl(url))

    def _open_active_row_link(self) -> None:
        tab_idx = self.tabs.currentIndex()
        table_map = {
            0: self.videos_table,
            1: self.channels_table,
            2: self.catalog_table,
        }
        table = table_map.get(tab_idx)
        if table is None:
            return
        selected = table.selectionModel().selectedRows()
        if not selected:
            QMessageBox.information(self, "Selecciona una fila", "Haz clic en una fila de la tabla para abrir su enlace.")
            return
        self._open_table_url(table, 5, selected[0])

    def closeEvent(self, event) -> None:
        if self._is_running():
            reply = QMessageBox.question(
                self,
                "Investigación en curso",
                "Hay una investigación ejecutándose. ¿Deseas cancelarla y cerrar la aplicación?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            self._cancel_investigation()
        event.accept()


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("KITDIRECTOR // RESEARCH ENGINE")
    app.setStyleSheet(build_stylesheet())

    window = KitDirectorResearchWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
