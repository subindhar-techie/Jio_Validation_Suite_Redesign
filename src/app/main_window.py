# main_window.py
"""
Jio Validation Suite - Professional ERP Edition
Matches the reference design exactly with proper spacing, colors, and layout using PyQt5.
Fits entirely on a single screen without any scrollbars.
"""

import os
import sys
import threading
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QFrame, QLabel, QLineEdit, QComboBox,
    QPushButton, QFileDialog, QMessageBox, QVBoxLayout, QHBoxLayout,
    QGridLayout, QSpacerItem, QSizePolicy, QProgressBar, QCheckBox
)
from PyQt5.QtCore import Qt, QPoint, pyqtSlot, pyqtSignal
from PyQt5.QtGui import QPainter, QPen, QColor, QPolygon, QBrush

# Path setup and theme imports
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(os.path.dirname(current_dir))
for p in [project_root, os.path.join(project_root, "src")]:
    if p not in sys.path:
        sys.path.insert(0, p)

from app.theme import Theme

# Import first card validation modules
try:
    from core.first_card_validation.core.validation_engine import main as first_card_validation_main
    from core.first_card_validation.core.qr_processor import process_qr_code_wbiot
    from core.first_card_validation.core.jio_validator import SCMReader, validate_jio_label, validate_outer_label_5000
    from core.first_card_validation.core.excel_generator import setup_excel_styles, setup_excel_headers, save_report, update_final_verification_status
    from core.first_card_validation.utils.constants import PROFILE_CONFIGS
    FIRST_CARD_VALIDATION_AVAILABLE = True
except ImportError as e:
    print(f"Warning: First card validation modules not available: {e}")
    FIRST_CARD_VALIDATION_AVAILABLE = False

# Import machine log validation modules
try:
    from core.machine_log_validation.core.script_validator import ScriptValidator
    MACHINE_LOG_VALIDATION_AVAILABLE = True
except ImportError as e:
    print(f"Warning: Machine log validation modules not available: {e}")
    MACHINE_LOG_VALIDATION_AVAILABLE = False

# Import MNO file validation modules
try:
    from core.mno_file_validator.core.file_comparator import MNOFileComparator
    MNO_FILE_VALIDATION_AVAILABLE = True
except ImportError as e:
    print(f"Warning: MNO file validation modules not available: {e}")
    MNO_FILE_VALIDATION_AVAILABLE = False

# Helper function for PyInstaller path hooks
try:
    from runtime_hook import resource_path
except ImportError:
    def resource_path(rel):
        return os.path.normpath(os.path.join(project_root, rel))

def get_external_or_internal_path(relative_path):
    """
    Resolves file/directory path:
    1. Checks next to the executable (for compiled PyInstaller exe mode)
    2. Checks in the development project root directory
    3. Falls back to internal temporary directory extraction (_MEIPASS)
    """
    # 1. Check next to the executable if running frozen
    if getattr(sys, 'frozen', False):
        base_dir = os.path.dirname(sys.executable)
        ext_path = os.path.normpath(os.path.join(base_dir, relative_path))
        if os.path.exists(ext_path):
            return ext_path

    # 2. Check in the development project root directory
    dev_path = os.path.normpath(os.path.join(project_root, relative_path))
    if os.path.exists(dev_path):
        return dev_path

    # 3. Fallback to resource_path
    return resource_path(relative_path)


# ── Config Properties Loader ───────────────────────────────────────────
def load_chip_names():
    """Load unique chip names from config.properties file."""
    config_path = get_external_or_internal_path("config.properties")
    chip_names = []
    seen = set()
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                if '=' in line:
                    key = line.split('=')[0].strip()
                    if key:
                        parts = key.split()
                        if len(parts) >= 3:
                            name = " ".join(parts[2:])
                        elif len(parts) == 2:
                            name = parts[1]
                        else:
                            name = key
                        
                        if name.upper() == "TRANS 380":
                            name = "TRANSA 380"
                        
                        if name not in seen:
                            seen.add(name)
                            chip_names.append(name)
    except Exception as e:
        chip_names = ["SAMSUNG 340", "SAMSUNG 480", "TRANSA 380", "SLM17800"]
    return chip_names if chip_names else ["SAMSUNG 340", "SAMSUNG 480", "TRANSA 380", "SLM17800"]


def parse_config_properties():
    """
    Parses config.properties and returns a list of dictionaries,
    each containing: 'full_key', 'group', 'oda_noda', 'chip_name'
    """
    config_path = get_external_or_internal_path("config.properties")
    entries = []
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                if '=' in line:
                    key = line.split('=')[0].strip()
                    if key:
                        parts = key.split()
                        if len(parts) >= 3:
                            group = parts[0]
                            oda_noda = parts[1]
                            chip_name = " ".join(parts[2:])
                        elif len(parts) == 2:
                            group = parts[0]
                            oda_noda = ""
                            chip_name = parts[1]
                        else:
                            group = ""
                            oda_noda = ""
                            chip_name = key
                        
                        if chip_name.upper() == "TRANS 380":
                            chip_name = "TRANSA 380"
                        
                        entries.append({
                            "full_key": key,
                            "group": group.upper(),
                            "oda_noda": oda_noda.upper(),
                            "chip_name": chip_name
                        })
    except Exception as e:
        print(f"Error parsing config.properties: {e}")
    return entries


def get_full_chip_key(profile, oda_noda, chip_name):
    """Reconstructs the full chip key from selected profile, oda/noda, and chip name."""
    profile_to_group = {
        "WB-IoT": "D2",
        "MOB": "CONSUMER",
        "NB-IoT": "N1"
    }
    group = profile_to_group.get(profile, "").upper()
    oda_noda = oda_noda.upper()
    chip_name = chip_name.strip()
    
    if not group or not chip_name:
        return ""
        
    entries = parse_config_properties()
    # 1. Try exact group and status and chip_name match
    for entry in entries:
        if entry["group"] == group and entry["oda_noda"] == oda_noda and entry["chip_name"].upper() == chip_name.upper():
            return entry["full_key"]
            
    # 2. Try matching without ODA/NODA group (fallback)
    for entry in entries:
        if entry["group"] == group and entry["chip_name"].upper() == chip_name.upper():
            return entry["full_key"]
            
    return ""


# ── Custom Shield Widget ───────────────────────────────────────────────
class ShieldIconWidget(QWidget):
    """A premium, vector-painted shield checkmark icon."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(30, 30)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        pen = QPen(QColor("#0056C6"), 2)
        painter.setPen(pen)
        painter.setBrush(QBrush(QColor("#FFFFFF")))

        shield_points = [
            QPoint(15, 3),
            QPoint(26, 5),
            QPoint(26, 15),
            QPoint(15, 26),
            QPoint(4, 15),
            QPoint(4, 5)
        ]
        painter.drawPolygon(QPolygon(shield_points))

        pen_check = QPen(QColor("#0056C6"), 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(pen_check)
        painter.drawLine(10, 14, 14, 18)
        painter.drawLine(14, 18, 20, 10)


# ── Merged Input-Browse Widget ─────────────────────────────────────────
class FileBrowseWidget(QFrame):
    """
    A custom widget that merges a QLineEdit and QPushButton into a single
    continuous form widget.
    """
    def __init__(self, placeholder="", is_folder=False, parent=None):
        super().__init__(parent)
        self.is_folder = is_folder
        self.setContentsMargins(0, 0, 0, 0)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.entry = QLineEdit(self)
        self.entry.setObjectName("mergedInput")
        self.entry.setPlaceholderText(placeholder)
        layout.addWidget(self.entry)

        self.button = QPushButton("📁 Browse", self)
        self.button.setObjectName("mergedBrowse")
        self.button.setCursor(Qt.PointingHandCursor)
        self.button.clicked.connect(self._on_browse)
        layout.addWidget(self.button)

    def _on_browse(self):
        if self.is_folder:
            path = QFileDialog.getExistingDirectory(self, "Select Folder")
            if path:
                self.entry.setText(os.path.normpath(path))
        else:
            path, _ = QFileDialog.getOpenFileName(self, "Select File")
            if path:
                self.entry.setText(os.path.normpath(path))

    def text(self):
        return self.entry.text().strip()

    def setText(self, val):
        self.entry.setText(val)

    def clear(self):
        self.entry.clear()


# ── Unified Application Window ──────────────────────────────────────────
class UnifiedValidationApp(QMainWindow):

    def __init__(self):
        super().__init__()
        self.setWindowTitle("First Card Validation Tool")

        self.resize(1360, 700)
        self.setMinimumSize(1200, 640)
        self.setStyleSheet(Theme.QSS_STYLESHEET)

        self._setup_icon()
        self._init_attributes()
        self._build_ui()

    def _setup_icon(self):
        try:
            from PyQt5.QtGui import QIcon, QPixmap
            p = resource_path("assets/icons/Reliance_Jio_Logo.svg.ico")
            if os.path.exists(p):
                pixmap = QPixmap(p)
                if not pixmap.isNull():
                    scaled_pix = pixmap.scaled(128, 128, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                    self.setWindowIcon(QIcon(scaled_pix))
                else:
                    self.setWindowIcon(QIcon(p))
        except Exception:
            pass

    def _init_attributes(self):
        self._file_inputs  = {}
        self._file_labels  = {}
        self._image_inputs = {}
        self.lbl_il100     = None
        self.lbl_il500     = None
        self.lbl_ol5000    = None
        # Cached reference to the Label & Artwork grid — set in _build_ui,
        # consumed by _on_profile_changed so we never traverse the widget tree.
        self._label_grid   = None

    def _build_ui(self):
        central_widget = QWidget(self)
        self.setCentralWidget(central_widget)

        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(8)

        # ── 1. HERO HEADER BANNER ────────────────────────────────────────
        header = QFrame(self)
        header.setObjectName("headerFrame")
        header.setFixedHeight(68)

        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(24, 0, 24, 0)
        header_layout.setAlignment(Qt.AlignVCenter)

        left_layout = QHBoxLayout()
        left_layout.setSpacing(16)
        left_layout.setAlignment(Qt.AlignVCenter)

        logo_lbl = QLabel(header)
        logo_lbl.setFixedSize(44, 44)
        logo_path = resource_path("assets/icons/Reliance_Jio_Logo.svg.png")
        if os.path.exists(logo_path):
            from PyQt5.QtGui import QPixmap
            pixmap = QPixmap(logo_path)
            ratio = self.devicePixelRatioF()
            target_dim = int(44 * ratio)
            scaled_pixmap = pixmap.scaled(target_dim, target_dim, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            scaled_pixmap.setDevicePixelRatio(ratio)
            logo_lbl.setPixmap(scaled_pixmap)
            logo_lbl.setAlignment(Qt.AlignCenter)
        else:
            logo_lbl.setText("Jio")
            logo_lbl.setStyleSheet(
                "color: white; font-family: 'Segoe UI', sans-serif; "
                "font-size: 16px; font-weight: bold; font-style: italic;"
            )
            logo_lbl.setAlignment(Qt.AlignCenter)
        left_layout.addWidget(logo_lbl)

        divider = QFrame(header)
        divider.setFrameShape(QFrame.VLine)
        divider.setFrameShadow(QFrame.Plain)
        divider.setFixedWidth(1)
        divider.setFixedHeight(24)
        divider.setStyleSheet("background-color: rgba(255, 255, 255, 0.35); border: none;")
        left_layout.addWidget(divider)

        title_col = QVBoxLayout()
        title_col.setSpacing(0)
        title_col.setAlignment(Qt.AlignVCenter)
        title_lbl = QLabel("FIRST CARD VALIDATION TOOL", header)
        title_lbl.setObjectName("headerTitle")
        title_col.addWidget(title_lbl)

        left_layout.addLayout(title_col)
        header_layout.addLayout(left_layout)
        header_layout.addStretch()

        main_layout.addWidget(header)

        # ── Central Form Area ────────────────────────────────────────────
        form_container = QWidget(self)
        form_layout = QVBoxLayout(form_container)
        form_layout.setContentsMargins(16, 4, 16, 4)
        form_layout.setSpacing(16)

        # ── 2. VALIDATION TYPE SELECTION ─────────────────────────────────
        validation_type_card = QFrame(form_container)
        validation_type_card.setObjectName("cardFrame")
        self.validation_type_card = validation_type_card

        validation_type_layout = QHBoxLayout(validation_type_card)
        validation_type_layout.setContentsMargins(20, 10, 20, 10)
        validation_type_layout.setSpacing(24)

        vt_lbl = QLabel("<font color='#0056C6'><b>📋 &nbsp;Validation Type:</b></font>", validation_type_card)
        vt_lbl.setStyleSheet("font-family: 'Segoe UI', sans-serif; font-size: 11px; font-weight: bold;")
        validation_type_layout.addWidget(vt_lbl)

        self.cb_script_comparison = QCheckBox("Script Comparison", validation_type_card)
        self.cb_file_inputs = QCheckBox("File Inputs", validation_type_card)
        self.cb_batch_recon = QCheckBox("Batch Reconciliation (MNO File Validation)", validation_type_card)
        self.cb_overall_validation = QCheckBox("Overall Validation", validation_type_card)

        self.checkbox_group = [
            self.cb_script_comparison,
            self.cb_file_inputs,
            self.cb_batch_recon,
            self.cb_overall_validation
        ]

        for cb in self.checkbox_group:
            cb.setStyleSheet("QCheckBox { font-size: 11px; font-weight: 500; color: #1E293B; } QCheckBox:hover { color: #0056C6; }")
            cb.setCursor(Qt.PointingHandCursor)
            cb.clicked.connect(self._on_checkbox_clicked)
            validation_type_layout.addWidget(cb)

        validation_type_layout.addStretch()
        form_layout.addWidget(validation_type_card)

        # ── 3. PROFILE & BATCH DETAILS ───────────────────────────────────
        self.profile_card = QFrame(form_container)
        self.profile_card.setObjectName("cardFrame")

        profile_layout = QHBoxLayout(self.profile_card)
        profile_layout.setContentsMargins(20, 12, 20, 12)
        profile_layout.setSpacing(24)

        # Profile Dropdown
        prof_col = QVBoxLayout()
        prof_col.setSpacing(5)
        p_lbl = QLabel("Profile <font color='red'>*</font>", self.profile_card)
        p_lbl.setStyleSheet("font-weight: bold; font-size: 11px;")
        prof_col.addWidget(p_lbl)
        self.profile_combo = QComboBox(self.profile_card)
        self.profile_combo.addItems(["", "NB-IoT", "WB-IoT", "MOB"])
        self.profile_combo.setMinimumWidth(110)
        self.profile_combo.currentTextChanged.connect(self._on_profile_or_oda_noda_changed)
        prof_col.addWidget(self.profile_combo)
        profile_layout.addLayout(prof_col, 2)

        # ODA/NODA Dropdown
        oda_noda_col = QVBoxLayout()
        oda_noda_col.setSpacing(5)
        oda_noda_lbl = QLabel("ODA/NODA <font color='red'>*</font>", self.profile_card)
        oda_noda_lbl.setStyleSheet("font-weight: bold; font-size: 11px;")
        oda_noda_col.addWidget(oda_noda_lbl)
        self.oda_noda_combo = QComboBox(self.profile_card)
        self.oda_noda_combo.addItems(["", "ODA", "NODA"])
        self.oda_noda_combo.setMinimumWidth(110)
        self.oda_noda_combo.currentTextChanged.connect(self._on_profile_or_oda_noda_changed)
        oda_noda_col.addWidget(self.oda_noda_combo)
        profile_layout.addLayout(oda_noda_col, 2)

        # Chip Type Dropdown
        chip_col = QVBoxLayout()
        chip_col.setSpacing(5)
        c_lbl = QLabel("Chip Type <font color='red'>*</font>", self.profile_card)
        c_lbl.setStyleSheet("font-weight: bold; font-size: 11px;")
        chip_col.addWidget(c_lbl)
        self.chip_combo = QComboBox(self.profile_card)
        self.chip_combo.addItems([""])
        self.chip_combo.setMinimumWidth(140)
        chip_col.addWidget(self.chip_combo)
        profile_layout.addLayout(chip_col, 3)

        # Circle Dropdown
        circ_col = QVBoxLayout()
        circ_col.setSpacing(5)
        circ_lbl = QLabel("Circle <font color='red'>*</font>", self.profile_card)
        circ_lbl.setStyleSheet("font-weight: bold; font-size: 11px;")
        circ_col.addWidget(circ_lbl)
        self.circle_combo = QComboBox(self.profile_card)
        self.circle_combo.addItems([
            "", "AP", "AS", "BR", "DL", "GJ", "HP", "HR", "JK", "KA", "KL", "KO",
            "MH", "MP", "MU", "NE", "OR", "PB", "RJ", "TN", "UE", "UW", "WB"
        ])
        self.circle_combo.setMinimumWidth(90)
        circ_col.addWidget(self.circle_combo)
        profile_layout.addLayout(circ_col, 2)

        # SOF Number Entry
        sof_col = QVBoxLayout()
        sof_col.setSpacing(5)
        sof_lbl = QLabel("SOF Number <font color='red'>*</font>", self.profile_card)
        sof_lbl.setStyleSheet("font-weight: bold; font-size: 11px;")
        sof_col.addWidget(sof_lbl)
        self.sof_entry = QLineEdit(self.profile_card)
        self.sof_entry.setPlaceholderText("Enter SOF Number (e.g., RTLP10160)")
        self.sof_entry.setMinimumWidth(180)
        sof_col.addWidget(self.sof_entry)
        profile_layout.addLayout(sof_col, 4)

        # Total Qty Entry
        total_qty_col = QVBoxLayout()
        total_qty_col.setSpacing(5)
        total_qty_lbl = QLabel("Total Qty <font color='red'>*</font>", self.profile_card)
        total_qty_lbl.setStyleSheet("font-weight: bold; font-size: 11px;")
        total_qty_col.addWidget(total_qty_lbl)
        self.total_qty_entry = QLineEdit(self.profile_card)
        self.total_qty_entry.setPlaceholderText("Enter Total Qty (e.g., 50K)")
        self.total_qty_entry.setMinimumWidth(140)
        total_qty_col.addWidget(self.total_qty_entry)
        profile_layout.addLayout(total_qty_col, 3)

        form_layout.addWidget(self.profile_card)

        # ── 4. FILE INPUTS CARD ──────────────────────────────────────────
        self.file_card, file_grid = self._create_section_card("File Inputs", form_container)

        file_grid.setColumnStretch(0, 0)
        file_grid.setColumnStretch(1, 1)
        file_grid.setColumnStretch(2, 0)
        file_grid.setColumnStretch(3, 0)
        file_grid.setColumnStretch(4, 1)
        file_grid.setColumnMinimumWidth(2, 40)
        file_grid.setHorizontalSpacing(10)
        file_grid.setVerticalSpacing(8)

        for row, (key, lbl_text) in enumerate([
            ("perso", "Perso Script (.txt)"),
            ("pcom",  "Validation Log (.txt/.L00/.L07)"),
            ("scm",   "SCM File (.txt)"),
        ]):
            lbl = QLabel(lbl_text, self.file_card)
            lbl.setStyleSheet("font-size: 11px; font-weight: 500;")
            file_grid.addWidget(lbl, row, 0)
            bw = FileBrowseWidget(parent=self.file_card)
            file_grid.addWidget(bw, row, 1)
            self._file_inputs[key] = bw
            self._file_labels[key] = lbl

        for row, (key, lbl_text) in enumerate([
            ("ml",     "Machine Log (.txt)"),
            ("cnum",   "CNUM File (.txt)"),
            ("simoda", "SIM ODA (.cps)"),
        ]):
            lbl = QLabel(lbl_text, self.file_card)
            lbl.setStyleSheet("font-size: 11px; font-weight: 500;")
            file_grid.addWidget(lbl, row, 3)
            bw = FileBrowseWidget(parent=self.file_card)
            file_grid.addWidget(bw, row, 4)
            self._file_inputs[key] = bw
            self._file_labels[key] = lbl

        form_layout.addWidget(self.file_card)

        # ── 5. BATCH RECONCILIATION CARD ─────────────────────────────────
        self.batch_card, batch_grid = self._create_section_card(
            "Batch Reconciliation (MNO File Validation)", form_container
        )

        batch_grid.setColumnStretch(0, 0)
        batch_grid.setColumnStretch(1, 1)
        batch_grid.setColumnStretch(2, 0)
        batch_grid.setColumnStretch(3, 0)
        batch_grid.setColumnStretch(4, 1)
        batch_grid.setColumnMinimumWidth(2, 40)
        batch_grid.setHorizontalSpacing(10)
        batch_grid.setVerticalSpacing(8)

        lbl_in = QLabel("Input Folder", self.batch_card)
        lbl_in.setStyleSheet("font-size: 11px; font-weight: 500;")
        batch_grid.addWidget(lbl_in, 0, 0)
        self.mno_input = FileBrowseWidget(is_folder=True, parent=self.batch_card)
        batch_grid.addWidget(self.mno_input, 0, 1)

        lbl_out = QLabel("Output Folder", self.batch_card)
        lbl_out.setStyleSheet("font-size: 11px; font-weight: 500;")
        batch_grid.addWidget(lbl_out, 0, 3)
        self.mno_output = FileBrowseWidget(is_folder=True, parent=self.batch_card)
        batch_grid.addWidget(self.mno_output, 0, 4)

        form_layout.addWidget(self.batch_card)

        # ── 6. LABELS & ARTWORK DETAILS CARD ────────────────────────────
        self.label_card, label_grid = self._create_section_card("Label & Artwork Details", form_container)

        # Cache grid reference for use in _on_profile_changed
        self._label_grid = label_grid

        label_grid.setColumnStretch(0, 0)
        label_grid.setColumnStretch(1, 1)
        label_grid.setColumnStretch(2, 0)
        label_grid.setColumnStretch(3, 0)
        label_grid.setColumnStretch(4, 1)
        label_grid.setColumnStretch(5, 0)
        label_grid.setColumnStretch(6, 0)
        label_grid.setColumnStretch(7, 1)
        label_grid.setColumnMinimumWidth(2, 30)
        label_grid.setColumnMinimumWidth(5, 30)
        label_grid.setHorizontalSpacing(10)
        label_grid.setVerticalSpacing(8)

        # Row 0, col 0-1 — Inner Label 100
        self.lbl_il100 = QLabel("Inner Label 100", self.label_card)
        self.lbl_il100.setStyleSheet("font-size: 11px; font-weight: 500;")
        label_grid.addWidget(self.lbl_il100, 0, 0)
        self.il100_w = FileBrowseWidget(parent=self.label_card)
        label_grid.addWidget(self.il100_w, 0, 1)
        self._image_inputs["inner100"] = self.il100_w

        # Row 1, col 0-1 — Inner Label 500
        self.lbl_il500 = QLabel("Inner Label 500", self.label_card)
        self.lbl_il500.setStyleSheet("font-size: 11px; font-weight: 500;")
        label_grid.addWidget(self.lbl_il500, 1, 0)
        self.il500_w = FileBrowseWidget(parent=self.label_card)
        label_grid.addWidget(self.il500_w, 1, 1)
        self._image_inputs["inner500"] = self.il500_w

        # Row 0, col 3-4 — Outer Label 5000
        self.lbl_ol5000 = QLabel("Outer Label 5000", self.label_card)
        self.lbl_ol5000.setStyleSheet("font-size: 11px; font-weight: 500;")
        label_grid.addWidget(self.lbl_ol5000, 0, 3)
        self.ol5000_w = FileBrowseWidget(parent=self.label_card)
        label_grid.addWidget(self.ol5000_w, 0, 4)
        self._image_inputs["outer5000"] = self.ol5000_w

        # Row 0, col 6-7 — Artwork Front
        lbl_artf = QLabel("Artwork Front", self.label_card)
        lbl_artf.setStyleSheet("font-size: 11px; font-weight: 500;")
        label_grid.addWidget(lbl_artf, 0, 6)
        self.artf_w = FileBrowseWidget(parent=self.label_card)
        label_grid.addWidget(self.artf_w, 0, 7)
        self._image_inputs["art_front"] = self.artf_w

        # Row 1, col 6-7 — Artwork Back
        lbl_artb = QLabel("Artwork Back", self.label_card)
        lbl_artb.setStyleSheet("font-size: 11px; font-weight: 500;")
        label_grid.addWidget(lbl_artb, 1, 6)
        self.artb_w = FileBrowseWidget(parent=self.label_card)
        label_grid.addWidget(self.artb_w, 1, 7)
        self._image_inputs["art_back"] = self.artb_w

        form_layout.addWidget(self.label_card)
        form_layout.addStretch(1)

        main_layout.addWidget(form_container)
        main_layout.addSpacing(6)

        # ── 7. BOTTOM ACTIONS ────────────────────────────────────────────
        self.footer_widget = QWidget(self)
        self.footer_widget.setObjectName("footerWidget")
        
        footer_layout = QVBoxLayout(self.footer_widget)
        footer_layout.setContentsMargins(0, 0, 0, 0)
        footer_layout.setSpacing(0)

        bottom_layout = QHBoxLayout()
        bottom_layout.setContentsMargins(16, 0, 16, 12)
        bottom_layout.addStretch()

        button_layout = QHBoxLayout()
        button_layout.setSpacing(12)

        self.clear_btn = QPushButton("✕  Clear All", self.footer_widget)
        self.clear_btn.setObjectName("outlineAction")
        self.clear_btn.setFixedHeight(36)
        self.clear_btn.setCursor(Qt.PointingHandCursor)
        self.clear_btn.clicked.connect(self._clear_all)
        button_layout.addWidget(self.clear_btn)

        self.footer_btn = QPushButton("▶  Validate All", self.footer_widget)
        self.footer_btn.setObjectName("solidAction")
        self.footer_btn.setFixedHeight(36)
        self.footer_btn.setCursor(Qt.PointingHandCursor)
        self.footer_btn.clicked.connect(self._on_run)
        button_layout.addWidget(self.footer_btn)

        bottom_layout.addLayout(button_layout)

        # ── Progress Bar (hidden until validation starts) ─────────────────
        progress_layout = QVBoxLayout()
        progress_layout.setSpacing(4)
        progress_layout.setContentsMargins(0, 6, 0, 0)

        self.progress_status_lbl = QLabel("", self.footer_widget)
        self.progress_status_lbl.setObjectName("progressStatusLabel")
        self.progress_status_lbl.setStyleSheet(
            "color: #0056C6; font-size: 11px; font-weight: 600;"
        )
        self.progress_status_lbl.setAlignment(Qt.AlignCenter)
        self.progress_status_lbl.setVisible(False)
        progress_layout.addWidget(self.progress_status_lbl)

        self.progress_bar = QProgressBar(self.footer_widget)
        self.progress_bar.setObjectName("validationProgressBar")
        self.progress_bar.setFixedHeight(8)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setRange(0, 0)  # Indeterminate (pulse) mode
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                background-color: #E8EDF5;
                border: none;
                border-radius: 4px;
            }
            QProgressBar::chunk {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #0056C6, stop:0.5 #00AEEF, stop:1 #0056C6);
                border-radius: 4px;
            }
        """)
        self.progress_bar.setVisible(False)
        progress_layout.addWidget(self.progress_bar)

        footer_layout.addLayout(progress_layout)
        footer_layout.addLayout(bottom_layout)

        main_layout.addWidget(self.footer_widget)

        # Initialize UI visibility based on the unchecked default state (none checked)
        self._update_ui_visibility()

        # Connect signals for auto fetching the Perso Script path
        self.profile_combo.currentTextChanged.connect(self._auto_fetch_perso_script)
        self.oda_noda_combo.currentTextChanged.connect(self._auto_fetch_perso_script)
        self.chip_combo.currentTextChanged.connect(self._auto_fetch_perso_script)
        self.circle_combo.currentTextChanged.connect(self._auto_fetch_perso_script)

        # Trigger initial auto fetch once UI is fully loaded
        self._auto_fetch_perso_script()

    # ── Section Card Factory ───────────────────────────────────────────
    def _create_section_card(self, title, parent):
        """Creates a titled section widget wrapped inside a QFrame card."""
        card = QFrame(parent)
        card.setObjectName("cardFrame")

        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 14, 20, 14)
        layout.setSpacing(12)

        hdr_layout = QHBoxLayout()
        hdr_layout.setContentsMargins(0, 0, 0, 0)
        title_lbl = QLabel(f"<font color='#0056C6'><b>📁 &nbsp;{title}</b></font>", card)
        title_lbl.setStyleSheet(
            "font-family: 'Segoe UI', sans-serif; font-size: 11px; font-weight: bold;"
        )
        hdr_layout.addWidget(title_lbl)
        hdr_layout.addStretch()
        layout.addLayout(hdr_layout)

        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(grid)

        return card, grid

    # ── Checkbox Click Handler & Dynamic UI Visibility ────────────────
    def _on_checkbox_clicked(self):
        sender = self.sender()
        if sender is None:
            self._update_ui_visibility()
            return

        if not sender.isChecked():
            # If the user clicked the already checked checkbox to uncheck it,
            # allow it so they can return to the initial state (all hidden).
            pass
        else:
            # Uncheck all other checkboxes
            for cb in self.checkbox_group:
                if cb != sender:
                    cb.blockSignals(True)
                    cb.setChecked(False)
                    cb.blockSignals(False)

        # Clear already filled paths when switching validation type
        self._clear_input_paths()

        # Update visibility of UI elements based on the newly checked checkbox
        self._update_ui_visibility()

    def _clear_input_paths(self):
        # Clear file inputs
        for w in self._file_inputs.values():
            w.clear()
        # Clear image inputs
        for w in self._image_inputs.values():
            w.clear()
        # Clear batch inputs
        self.mno_input.clear()
        self.mno_output.clear()

    def _update_ui_visibility(self):
        # Determine the active mode
        if self.cb_script_comparison.isChecked():
            mode = "script_comparison"
        elif self.cb_file_inputs.isChecked():
            mode = "file_inputs"
        elif self.cb_batch_recon.isChecked():
            mode = "batch_recon"
        elif self.cb_overall_validation.isChecked():
            mode = "overall"
        else:
            mode = "none"

        # The Profile Card is always visible
        self.profile_card.setVisible(True)

        if mode == "script_comparison":
            self.footer_widget.setVisible(True)
            # Show file card and show ONLY perso & ml inputs
            self.file_card.setVisible(True)

            for key, bw in self._file_inputs.items():
                visible = key in ["perso", "ml"]
                bw.setVisible(visible)
                self._file_labels[key].setVisible(visible)

            # Hide other cards
            self.batch_card.setVisible(False)
            self.label_card.setVisible(False)

            self.footer_btn.setText("▶  Compare Scripts")
            self.footer_btn.setEnabled(True)

        elif mode == "file_inputs":
            self.footer_widget.setVisible(True)
            # Show file card with all its inputs
            self.file_card.setVisible(True)

            for key, bw in self._file_inputs.items():
                bw.setVisible(True)
                self._file_labels[key].setVisible(True)

            # Hide other cards
            self.batch_card.setVisible(False)
            self.label_card.setVisible(False)

            self.footer_btn.setText("▶  Validate File Inputs")
            self.footer_btn.setEnabled(True)

        elif mode == "batch_recon":
            self.footer_widget.setVisible(True)
            # Hide file card and label card
            self.file_card.setVisible(False)

            # Show batch card
            self.batch_card.setVisible(True)

            self.label_card.setVisible(False)

            self.footer_btn.setText("▶  Reconcile Batch")
            self.footer_btn.setEnabled(True)

        elif mode == "overall":
            self.footer_widget.setVisible(True)
            # Show all cards
            self.file_card.setVisible(True)
            for key, bw in self._file_inputs.items():
                bw.setVisible(True)
                self._file_labels[key].setVisible(True)

            self.batch_card.setVisible(True)
            self.label_card.setVisible(True)
            # Ensure label card matches current profile selection (MOB or not)
            self._on_profile_changed(self.profile_combo.currentText())

            self.footer_btn.setText("▶  Validate All")
            self.footer_btn.setEnabled(True)

        else:  # none
            self.footer_widget.setVisible(False)
            # Only the validation checkboxes and profile details are visible.
            # Hide all validation-specific inputs.
            self.file_card.setVisible(False)
            self.batch_card.setVisible(False)
            self.label_card.setVisible(False)

    def _on_profile_or_oda_noda_changed(self, text):
        self._update_chip_combo()
        self._on_profile_changed(self.profile_combo.currentText())

    def _update_chip_combo(self):
        selected_profile = self.profile_combo.currentText().strip()
        
        profile_to_group = {
            "WB-IoT": "D2",
            "MOB": "CONSUMER",
            "NB-IoT": "N1"
        }
        target_group = profile_to_group.get(selected_profile, None)
        
        # If no profile is selected, clear the chip types dropdown
        if not target_group:
            self.chip_combo.blockSignals(True)
            self.chip_combo.clear()
            self.chip_combo.addItem("")
            self.chip_combo.setCurrentIndex(0)
            self.chip_combo.blockSignals(False)
            self._auto_fetch_perso_script()
            return
            
        entries = parse_config_properties()
        
        filtered_chips = []
        seen = set()
        for entry in entries:
            if entry["group"] == target_group:
                chip_name = entry["chip_name"]
                if chip_name not in seen:
                    seen.add(chip_name)
                    filtered_chips.append(chip_name)
        
        self.chip_combo.blockSignals(True)
        current_selection = self.chip_combo.currentText()
        self.chip_combo.clear()
        self.chip_combo.addItem("")
        self.chip_combo.addItems(filtered_chips)
        
        idx = self.chip_combo.findText(current_selection)
        if idx >= 0:
            self.chip_combo.setCurrentIndex(idx)
        else:
            self.chip_combo.setCurrentIndex(0)
        self.chip_combo.blockSignals(False)
        self._auto_fetch_perso_script()

    # ── Profile Change Handler ─────────────────────────────────────────
    def _on_profile_changed(self, text):
        """
        MOB profile — hierarchical label shift:

          Non-MOB                       MOB
          ──────────────────────────    ──────────────────────────────
          Row 0  col 0-1  IL-100        hidden entirely
          Row 1  col 0-1  IL-500   →    Row 0  col 0-1  "500 inner"
          Row 0  col 3-4  OL-5000  →    Row 1  col 0-1  "5000 outer"  ← directly below 500 inner
          Row 0  col 6-7  Art Front     unchanged
          Row 1  col 6-7  Art Back      unchanged

        Restores original layout when switching away from MOB.
        """
        g = self._label_grid

        if text == "MOB":
            # Step 1: Detach all three shifting pairs so Qt releases their cells
            g.removeWidget(self.lbl_il100)
            g.removeWidget(self.il100_w)
            g.removeWidget(self.lbl_il500)
            g.removeWidget(self.il500_w)
            g.removeWidget(self.lbl_ol5000)
            g.removeWidget(self.ol5000_w)

            # Step 2: Hide IL-100 — no MOB equivalent
            self.lbl_il100.setVisible(False)
            self.il100_w.setVisible(False)

            # Step 3: "500 inner" occupies row 0, col 0-1 (vacated by IL-100)
            self.lbl_il500.setText("500 inner")
            g.addWidget(self.lbl_il500, 0, 0)
            g.addWidget(self.il500_w,   0, 1)
            self.lbl_il500.setVisible(True)
            self.il500_w.setVisible(True)

            # Step 4: "5000 outer" sits at row 1, col 0-1 — directly below "500 inner"
            self.lbl_ol5000.setText("5000 outer")
            g.addWidget(self.lbl_ol5000, 1, 0)   # col 0: left-aligned, same column as 500 inner
            g.addWidget(self.ol5000_w,   1, 1)   # col 1: browse widget spans same column
            self.lbl_ol5000.setVisible(True)
            self.ol5000_w.setVisible(True)

        else:
            # Restore: detach from MOB positions first
            g.removeWidget(self.lbl_il500)
            g.removeWidget(self.il500_w)
            g.removeWidget(self.lbl_ol5000)
            g.removeWidget(self.ol5000_w)

            # Restore IL-100 → row 0, col 0-1
            self.lbl_il100.setText("Inner Label 100")
            g.addWidget(self.lbl_il100, 0, 0)
            g.addWidget(self.il100_w,   0, 1)
            self.lbl_il100.setVisible(True)
            self.il100_w.setVisible(True)

            # Restore IL-500 → row 1, col 0-1
            self.lbl_il500.setText("Inner Label 500")
            g.addWidget(self.lbl_il500, 1, 0)
            g.addWidget(self.il500_w,   1, 1)
            self.lbl_il500.setVisible(True)
            self.il500_w.setVisible(True)

            # Restore OL-5000 → row 0, col 3-4 (original right-column position)
            self.lbl_ol5000.setText("Outer Label 5000")
            g.addWidget(self.lbl_ol5000, 0, 3)
            g.addWidget(self.ol5000_w,   0, 4)
            self.lbl_ol5000.setVisible(True)
            self.ol5000_w.setVisible(True)

    def _auto_fetch_perso_script(self):
        """Automatically find and fill the Perso Script (.txt) path based on profile, chip, and circle."""
        selected_profile = self.profile_combo.currentText().strip()
        selected_oda_noda = self.oda_noda_combo.currentText().strip()
        selected_chip_type = self.chip_combo.currentText().strip()
        selected_circle = self.circle_combo.currentText().strip()

        # If any of the four inputs is empty, clear the perso field and return
        if not selected_profile or not selected_oda_noda or not selected_chip_type or not selected_circle:
            self._file_inputs["perso"].clear()
            return

        # Resolve full chip key from UI selections
        full_key = get_full_chip_key(selected_profile, selected_oda_noda, selected_chip_type)
        if not full_key:
            self._file_inputs["perso"].clear()
            return

        chip_code = ""
        config_path = get_external_or_internal_path("config.properties")
        try:
            if os.path.exists(config_path):
                with open(config_path, 'r', encoding='utf-8') as f:
                    for line in f:
                        line = line.strip()
                        if not line or line.startswith('#'):
                            continue
                        if '=' in line:
                            parts = line.split('=', 1)
                            key = parts[0].strip()
                            if key == full_key:
                                value = parts[1].strip()
                                import re
                                m = re.search(r'Chip\("([^"]+)"\)', value)
                                if m:
                                    chip_code = m.group(1)
                                    break
        except Exception as e:
            print(f"Error parsing config.properties for chip code: {e}")

        if not chip_code:
            fallback_map = {
                "SAMSUNG 340": "S3FW9FG",
                "SAMSUNG 480": "S3FW9FV",
                "TRANSA 380": "TSS380A1",
                "SLM17800": "SLM17ECB800B"
            }
            for k, v in fallback_map.items():
                if k in selected_chip_type:
                    chip_code = v
                    break

        if not chip_code:
            return

        # Search for the directory in Script/ case-insensitively
        parent_script_dir = get_external_or_internal_path("Script")
        script_dir = None
        if os.path.isdir(parent_script_dir):
            # 1. Try exact match case-insensitively
            for dname in os.listdir(parent_script_dir):
                if dname.lower() == full_key.lower():
                    script_dir = os.path.join(parent_script_dir, dname)
                    break
            
            # 2. Try stripped key (remove " NODA"/" ODA") case-insensitively for fallback (like N1)
            if not script_dir:
                stripped_key = full_key.replace(" NODA", "").replace(" ODA", "")
                for dname in os.listdir(parent_script_dir):
                    if dname.lower() == stripped_key.lower():
                        script_dir = os.path.join(parent_script_dir, dname)
                        break

        if not script_dir or not os.path.isdir(script_dir):
            self._file_inputs["perso"].clear()
            return

        pattern = f"_PP-{selected_circle}-EP-"
        matching_file = None
        try:
            for fname in os.listdir(script_dir):
                if fname.lower().endswith(".txt"):
                    if pattern.lower() in fname.lower():
                        # For TRANSA 380, match 'tss380a1', 'transa380', or 'trasna380'
                        if "TRANSA 380" in selected_chip_type.upper() or "TRANSA 380" in full_key.upper():
                            is_chip_match = any(x in fname.lower() for x in ["tss380a1", "transa380", "trasna380"])
                        else:
                            is_chip_match = chip_code.lower() in fname.lower()
                        
                        if is_chip_match:
                            matching_file = os.path.normpath(os.path.join(script_dir, fname))
                            break
        except Exception as e:
            print(f"Error listing script directory: {e}")

        if matching_file and os.path.exists(matching_file):
            self._file_inputs["perso"].setText(matching_file)
        else:
            self._file_inputs["perso"].clear()

    # ── Actions ────────────────────────────────────────────────────────
    def _clear_all(self):
        for w in self._file_inputs.values():
            w.clear()
        for w in self._image_inputs.values():
            w.clear()
        self.circle_combo.setCurrentIndex(0)
        self.oda_noda_combo.setCurrentIndex(0)
        self.sof_entry.clear()
        self.total_qty_entry.clear()
        self.mno_input.clear()
        self.mno_output.clear()

        # Resetting index fires _on_profile_changed → restores label grid automatically
        self.profile_combo.setCurrentIndex(0)
        self.chip_combo.setCurrentIndex(0)

        QMessageBox.information(self, "Cleared", "All fields have been cleared.")

    def _undo(self):
        QMessageBox.information(self, "Undo", "Undo last change - feature coming soon.")

    def _check_file_open_by_path_or_title(self, filepath, label):
        if not filepath or not os.path.exists(filepath):
            return True
            
        fname = os.path.basename(filepath)
        
        # 1. First, check if Windows locks it (Excel, exclusive lock)
        try:
            os.rename(filepath, filepath)
        except OSError:
            QMessageBox.critical(
                self, "File Open Error",
                f"The {label} file is currently open or locked: \n'{fname}'\n\nPlease close the file and try again."
            )
            return False
            
        # 2. Check window titles for Notepad/other non-locking editors
        try:
            import ctypes
            from ctypes import wintypes
            
            EnumWindows = ctypes.windll.user32.EnumWindows
            GetWindowText = ctypes.windll.user32.GetWindowTextW
            GetWindowTextLength = ctypes.windll.user32.GetWindowTextLengthW
            IsWindowVisible = ctypes.windll.user32.IsWindowVisible
            
            WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
            EnumWindows.argtypes = [WNDENUMPROC, wintypes.LPARAM]
            EnumWindows.restype = wintypes.BOOL
            GetWindowText.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
            GetWindowText.restype = ctypes.c_int
            GetWindowTextLength.argtypes = [wintypes.HWND]
            GetWindowTextLength.restype = ctypes.c_int
            IsWindowVisible.argtypes = [wintypes.HWND]
            IsWindowVisible.restype = wintypes.BOOL
            
            found = [False]
            lower_fname = fname.lower().strip()
            base_fname = os.path.splitext(lower_fname)[0]
            
            def foreach_window(hwnd, lParam):
                if IsWindowVisible(hwnd):
                    length = GetWindowTextLength(hwnd)
                    if length > 0:
                        buff = ctypes.create_unicode_buffer(length + 1)
                        GetWindowText(hwnd, buff, length + 1)
                        title = buff.value
                        if title:
                            t_lower = title.lower()
                            # Check if filename is in window title
                            if lower_fname in t_lower or (len(base_fname) > 5 and base_fname in t_lower):
                                found[0] = True
                                return False # Stop enumeration
                return True
                
            proc = WNDENUMPROC(foreach_window)
            EnumWindows(proc, 0)
            
            if found[0]:
                QMessageBox.critical(
                    self, "File Open Error",
                    f"The {label} file is currently open in an editor or viewer: \n'{fname}'\n\nPlease close it and try again."
                )
                return False
        except Exception:
            pass # Fallback silent on non-Windows/ctypes error
            
        return True

    def _check_locked_files(self, data, active_mode):
        # 1. Check if any input file is open/locked
        for label, key in [
            ("Perso Script", "perso"),
            ("Machine Log", "ml"),
            ("PCOM", "pcom"),
            ("CNUM", "cnum"),
            ("SCM", "scm"),
            ("SIM ODA", "simoda")
        ]:
            if active_mode == "script_comparison" and key not in ["perso", "ml"]:
                continue
            if active_mode == "file_inputs" and key in ["mno_input", "mno_output"]:
                continue
            
            filepath = data.get(key)
            if filepath and os.path.exists(filepath):
                if not self._check_file_open_by_path_or_title(filepath, f"input '{label}'"):
                    return False

        # 2. Check if output report files are open/locked
        ml_path = data.get("ml")
        pcom_path = data.get("pcom")
        
        # Resolve folders to check
        folders_to_check = []
        if ml_path and os.path.exists(os.path.dirname(ml_path)):
            folders_to_check.append(os.path.normpath(os.path.dirname(ml_path)))
        if pcom_path and os.path.exists(os.path.dirname(pcom_path)):
            pcom_folder = os.path.normpath(os.path.dirname(pcom_path))
            if pcom_folder not in folders_to_check:
                folders_to_check.append(pcom_folder)
        desktop = os.path.normpath(os.path.join(os.path.expanduser("~"), "Desktop"))
        if desktop not in folders_to_check:
            folders_to_check.append(desktop)
            
        # Get raw_number and swapped_number from ml_path
        raw_number = ""
        swapped_number = ""
        if ml_path:
            base_name = os.path.splitext(os.path.basename(ml_path))[0]
            import re
            match = re.search(r'\d{18,22}', base_name)
            if match:
                raw_number = match.group(0)
            else:
                match_fallback = re.search(r'\d+', base_name)
                raw_number = match_fallback.group(0) if match_fallback else base_name
            
            for i in range(0, len(raw_number), 2):
                if i + 1 < len(raw_number):
                    swapped_number += raw_number[i+1] + raw_number[i]
                else:
                    swapped_number += raw_number[i]

        # Check all files in target folders that match swapped_number, raw_number, or "Unknown_ICCID"
        search_terms = []
        if swapped_number:
            search_terms.append(swapped_number)
        if raw_number:
            search_terms.append(raw_number)
        search_terms.append("Unknown_ICCID")
        
        for folder in folders_to_check:
            if not os.path.isdir(folder):
                continue
            try:
                for fname in os.listdir(folder):
                    # Match report files
                    is_match = False
                    for term in search_terms:
                        if term.lower() in fname.lower() and (fname.lower().endswith(".xlsx") or fname.lower().endswith(".txt")):
                            # Ignore the input files themselves
                            is_input_file = False
                            for key in ["ml", "perso", "pcom", "scm", "cnum", "simoda"]:
                                inp_path = data.get(key)
                                if inp_path and os.path.normpath(inp_path) == os.path.normpath(os.path.join(folder, fname)):
                                    is_input_file = True
                                    break
                            if not is_input_file:
                                is_match = True
                                break
                    
                    if is_match:
                        filepath = os.path.join(folder, fname)
                        if not self._check_file_open_by_path_or_title(filepath, "output report"):
                            return False
            except Exception as e:
                print(f"Error scanning folder {folder} for locks: {e}")

        return True

    def _on_run(self):
        """Disables controls and spawns the responsive background validation thread."""
        selected_profile = self.profile_combo.currentText().strip()
        selected_oda_noda = self.oda_noda_combo.currentText().strip()
        selected_chip = self.chip_combo.currentText().strip()
        full_chip_key = get_full_chip_key(selected_profile, selected_oda_noda, selected_chip)

        data = {
            "profile":    selected_profile,
            "chip":       full_chip_key if full_chip_key else selected_chip,
            "circle":     self.circle_combo.currentText(),
            "sof":        self.sof_entry.text(),
            "oda_noda":   selected_oda_noda,
            "total_qty":  self.total_qty_entry.text(),
            "perso":      self._file_inputs["perso"].text(),
            "ml":         self._file_inputs["ml"].text(),
            "pcom":       self._file_inputs["pcom"].text(),
            "cnum":       self._file_inputs["cnum"].text(),
            "scm":        self._file_inputs["scm"].text(),
            "simoda":     self._file_inputs["simoda"].text(),
            "mno_input":  self.mno_input.text(),
            "mno_output": self.mno_output.text(),
            "images":     [w.text() for w in self._image_inputs.values() if w.text()],
        }

        # Determine the active validation mode
        if self.cb_script_comparison.isChecked():
            active_mode = "script_comparison"
        elif self.cb_file_inputs.isChecked():
            active_mode = "file_inputs"
        elif self.cb_batch_recon.isChecked():
            active_mode = "batch_recon"
        elif self.cb_overall_validation.isChecked():
            active_mode = "overall"
        else:
            active_mode = "none"

        # Check for open/locked files before starting validation
        if not self._check_locked_files(data, active_mode):
            return

        self.footer_btn.setEnabled(False)
        self.clear_btn.setEnabled(False)
        # Show progress bar
        self.progress_status_lbl.setText("⏳  Validation in progress, please wait...")
        self.progress_status_lbl.setVisible(True)
        self.progress_bar.setVisible(True)

        # Determine the active validation mode
        if self.cb_script_comparison.isChecked():
            active_mode = "script_comparison"
        elif self.cb_file_inputs.isChecked():
            active_mode = "file_inputs"
        elif self.cb_batch_recon.isChecked():
            active_mode = "batch_recon"
        elif self.cb_overall_validation.isChecked():
            active_mode = "overall"
        else:
            active_mode = "none"

        def task():
            import os
            results = []

            # ── 1. FIRST CARD VALIDATION & LABEL/ARTWORK CHECK ──
            run_first_card = active_mode in ["file_inputs", "overall"]
            has_first_card_inputs = any([data["ml"], data["pcom"], data["scm"], data["simoda"]])
            if run_first_card and has_first_card_inputs:
                if not FIRST_CARD_VALIDATION_AVAILABLE:
                    results.append("❌ First Card Validation – Modules not available")
                else:
                    missing_files = []
                    for key, label in [("ml", "Machine Log"), ("pcom", "PCOM"), ("scm", "SCM"), ("simoda", "SIM ODA")]:
                        if not data[key]:
                            missing_files.append(f"Missing {label}")
                        elif not os.path.exists(data[key]):
                            missing_files.append(f"{label} not found")
                            
                    if missing_files:
                        results.append("❌ First Card Validation – Skipped:\n  • " + "\n  • ".join(missing_files))
                    else:
                        try:
                            # Map GUI profile to engine compliant profile names
                            profile_map = {"NB-IoT": "NBIOT", "WB-IoT": "WBIOT", "MOB": "MOB"}
                            profile_type = profile_map.get(data["profile"], "NBIOT")
                            
                            # Build structured image list matching INNER 100, INNER 500, OUTER 5000, FRONT, BACK
                            # Skip INNER 100 EAN/PO matching for MOB profile
                            image_paths = [
                                self.il100_w.text() if data["profile"] != "MOB" else "",
                                self.il500_w.text(),
                                self.ol5000_w.text(),
                                self.artf_w.text(),
                                self.artb_w.text()
                            ]
                            
                            report_path, validation_errors = first_card_validation_main(
                                profile_type=profile_type,
                                filepath=data["ml"],
                                pcom_path=data["pcom"],
                                scm_path=data["scm"],
                                sim_oda_path=data["simoda"],
                                cnum_path=data["cnum"] if data["cnum"] else None,
                                image_paths=image_paths,
                                circle_value=data["circle"] if data["circle"] else None,
                                perso_script_path=data["perso"] if data["perso"] else None,
                                sof_value=data["sof"] if data["sof"] else None,
                                oda_noda_value=data["oda_noda"] if data["oda_noda"] else None,
                                total_qty_value=data["total_qty"],
                                validate_labels=(active_mode == "overall")
                            )
                            
                            if not validation_errors:
                                results.append(f"✔ First Card Validation & Artwork Check – PASSED\n  Report: {report_path}")
                            else:
                                results.append(f"❌ First Card & Artwork Validation – FAILED ({len(validation_errors)} errors)\n  Report: {report_path}")
                        except Exception as e:
                            results.append(f"❌ First Card Validation – ERROR: {str(e)}")

            # ── 2. MACHINE LOG VALIDATION (SCRIPT VS LOGS) ──
            run_machine_log = active_mode in ["script_comparison", "file_inputs", "overall"]
            has_machine_log_inputs = data["perso"] and data["ml"]
            if run_machine_log and has_machine_log_inputs:
                if not MACHINE_LOG_VALIDATION_AVAILABLE:
                    results.append("❌ Machine Log Validation – Modules not available")
                else:
                    missing_files = []
                    for key, label in [("perso", "Perso Script"), ("ml", "Machine Log")]:
                        if not os.path.exists(data[key]):
                            missing_files.append(f"{label} not found")
                            
                    if missing_files:
                        results.append("❌ Machine Log Validation – Skipped:\n  • " + "\n  • ".join(missing_files))
                    else:
                        try:
                            validator = ScriptValidator()
                            script_ok = validator.parse_script_file(data["perso"])
                            log_ok = validator.parse_machine_log(data["ml"])
                            if script_ok and log_ok:
                                report_text = validator.validate_script_vs_machine_log()
                                passed = validator.stats['passed']
                                failed = validator.stats['failed']
                                not_found = validator.stats['not_found']
                                
                                # Extract ICCID from Machine Log filename (match first 18-22 digit sequence)
                                base_name = os.path.splitext(os.path.basename(data["ml"]))[0]
                                import re
                                match = re.search(r'\d{18,22}', base_name)
                                if match:
                                    raw_number = match.group(0)
                                else:
                                    match_fallback = re.search(r'\d+', base_name)
                                    raw_number = match_fallback.group(0) if match_fallback else base_name

                                # Pairwise swap each 2 digits
                                swapped_number = ""
                                for i in range(0, len(raw_number), 2):
                                    if i + 1 < len(raw_number):
                                        swapped_number += raw_number[i+1] + raw_number[i]
                                    else:
                                        swapped_number += raw_number[i]
                                
                                # Use swapped_number (ICCID) and current date for filename
                                from datetime import datetime
                                current_date = datetime.now().strftime("%Y%m%d")
                                report_file_name = f"MachineLogValidation_{swapped_number}_{current_date}.txt"
                                
                                report_file_path = os.path.normpath(os.path.join(
                                    os.path.dirname(data["ml"]), 
                                    report_file_name
                                ))
                                with open(report_file_path, "w", encoding="utf-8") as f:
                                    f.write(report_text)
                                    
                                if failed == 0 and not_found == 0:
                                    results.append(f"✔ Machine Log Validation – PASSED ({passed} passed)\n  Report: {report_file_path}")
                                else:
                                    results.append(f"❌ Machine Log Validation – FAILED ({passed} passed, {failed} failed, {not_found} not found)\n  Report: {report_file_path}")
                            else:
                                results.append("❌ Machine Log Validation – FAILED: Could not parse script or machine log files")
                        except Exception as e:
                            results.append(f"❌ Machine Log Validation – ERROR: {str(e)}")

            # ── 3. MNO BATCH RECONCILIATION ──
            run_mno = active_mode in ["batch_recon", "overall"]
            has_mno_inputs = data["mno_input"] and data["mno_output"]
            if run_mno and has_mno_inputs:
                if not MNO_FILE_VALIDATION_AVAILABLE:
                    results.append("❌ MNO File Validation – Modules not available")
                else:
                    missing_dirs = []
                    for key, label in [("mno_input", "Input Folder"), ("mno_output", "Output Folder")]:
                        if not os.path.exists(data[key]):
                            missing_dirs.append(f"{label} not found")
                            
                    if missing_dirs:
                        results.append("❌ MNO File Validation – Skipped:\n  • " + "\n  • ".join(missing_dirs))
                    else:
                        try:
                            comparator = MNOFileComparator()
                            comparator.set_chip_type(data["chip"])
                            success_count, failure_count = comparator.run_validation(
                                parent_folder=data["mno_output"],
                                input_folder=data["mno_input"],
                                output_folder=data["mno_output"]
                            )
                            if success_count > 0 or failure_count > 0:
                                excel_path = comparator.generate_excel_reports(parent_folder=data["mno_output"])
                                if failure_count == 0:
                                    results.append(f"✔ MNO File Validation – PASSED ({success_count} batches)\n  Report: {excel_path}")
                                else:
                                    results.append(f"❌ MNO File Validation – FAILED ({success_count} passed, {failure_count} failed)\n  Report: {excel_path}")
                            else:
                                results.append("❌ MNO File Validation – No matching batches found to validate")
                        except Exception as e:
                            results.append(f"❌ MNO File Validation – ERROR: {str(e)}")

            if not results:
                results.append("⚠ No input files or directories provided for validation")

            from PyQt5.QtCore import QMetaObject, Q_ARG
            QMetaObject.invokeMethod(
                self, "_validation_done",
                Qt.QueuedConnection,
                Q_ARG(list, results)
            )

        threading.Thread(target=task, daemon=True).start()

    @pyqtSlot(list)
    def _validation_done(self, results):
        self.footer_btn.setEnabled(True)
        self.clear_btn.setEnabled(True)
        # Hide progress bar
        self.progress_bar.setVisible(False)
        self.progress_status_lbl.setVisible(False)
        QMessageBox.information(self, "Validation Summary", "\n".join(results))