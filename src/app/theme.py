# theme.py
"""Theme constants and QSS (Qt Style Sheets) for Jio Validation Suite - ERP style."""

class Theme:
    # Jio brand and clean ERP colors
    COLOR_PRIMARY = "#002D72"    # Brand deep blue
    COLOR_ACCENT = "#0056C6"     # Vibrant action blue
    COLOR_ACCENT_HOVER = "#0042A0"
    COLOR_BG = "#F4F6F9"         # Slate-tinged light grey main background
    COLOR_CARD_BG = "#FFFFFF"    # Crisp white card background
    COLOR_BORDER = "#E2E8F0"      # Subtle light grey borders
    COLOR_BORDER_FOCUS = "#0056C6"
    COLOR_TEXT_MAIN = "#1E293B"  # Soft black / charcoal text
    COLOR_TEXT_MUTED = "#64748B" # Muted grey caption text
    COLOR_ALERT_BG = "#F0F6FF"   # Light blue info background
    COLOR_ALERT_BORDER = "#B9D1F9"

    QSS_STYLESHEET = """
        /* Main Application Window */
        QMainWindow {
            background-color: #F4F6F9;
        }

        /* Generic Labels */
        QLabel {
            color: #1E293B;
            font-family: "Segoe UI", "Open Sans", sans-serif;
            font-size: 11px;
        }

        /* Title / Header Labels */
        QLabel#headerTitle {
            color: #FFFFFF;
            font-family: "Segoe UI", "Open Sans", sans-serif;
            font-size: 18px;
            font-weight: 700;
            letter-spacing: 0.8px;
        }
        QLabel#headerSubtitle {
            color: #A8C4E8;
            font-family: "Segoe UI", "Open Sans", sans-serif;
            font-size: 10px;
            font-weight: 500;
            opacity: 0.9;
        }
        QLabel#statusTitle {
            color: #002D72;
            font-size: 11px;
            font-weight: bold;
        }
        QLabel#statusSubtitle {
            color: #64748B;
            font-size: 9px;
        }

        /* Standard Text Line Edits */
        QLineEdit {
            background-color: #FFFFFF;
            border: 1px solid #CBD5E1;
            border-radius: 6px;
            padding: 5px 8px;
            color: #0F172A;
            font-size: 11px;
        }
        QLineEdit:hover {
            border-color: #94A3B8;
        }
        QLineEdit:focus {
            border-color: #0056C6;
            background-color: #FFFFFF;
        }

        /* Left-Rounded Line Edit for browse combinations */
        QLineEdit#mergedInput {
            border-top-right-radius: 0px;
            border-bottom-right-radius: 0px;
            border-right: none;
        }

        /* Dropdown Selection Comboboxes */
        QComboBox {
            background-color: #FFFFFF;
            border: 1px solid #CBD5E1;
            border-radius: 6px;
            padding: 5px 28px 5px 8px;
            color: #0F172A;
            font-size: 11px;
            min-height: 16px;
        }
        QComboBox:hover {
            border-color: #94A3B8;
        }
        QComboBox:focus {
            border-color: #0056C6;
        }
        QComboBox::drop-down {
            subcontrol-origin: padding;
            subcontrol-position: top right;
            width: 24px;
            border-left-width: 0px;
            border-top-right-radius: 6px;
            border-bottom-right-radius: 6px;
        }
        QComboBox::down-arrow {
            border-top: 4px solid #64748B;
            border-left: 4px solid transparent;
            border-right: 4px solid transparent;
            margin-top: 1px;
        }
        QComboBox::down-arrow:hover {
            border-top-color: #0056C6;
        }
        QComboBox QAbstractItemView {
            background-color: #FFFFFF;
            border: 1px solid #CBD5E1;
            selection-background-color: #F0F6FF;
            selection-color: #0056C6;
            outline: 0px;
        }

        /* Base Buttons */
        QPushButton {
            font-family: "Segoe UI", sans-serif;
            font-size: 11px;
            font-weight: bold;
            border-radius: 6px;
            padding: 6px 12px;
        }

        /* Merged Browse Button for browse combinations */
        QPushButton#mergedBrowse {
            border: 1px solid #CBD5E1;
            border-top-left-radius: 0px;
            border-bottom-left-radius: 0px;
            background-color: #FFFFFF;
            color: #0056C6;
            padding: 5px 12px;
        }
        QPushButton#mergedBrowse:hover {
            background-color: #F0F6FF;
            border-color: #0056C6;
        }

        /* Outline Action Buttons (Undo, Clear All) */
        QPushButton#outlineAction {
            border: 1px solid #94A3B8;
            background-color: #FFFFFF;
            color: #475569;
            padding: 6px 16px;
        }
        QPushButton#outlineAction:hover {
            background-color: #F8FAFC;
            border-color: #64748B;
            color: #0F172A;
        }

        /* Solid Action Buttons (Validate All) */
        QPushButton#solidAction {
            background-color: #0056C6;
            color: #FFFFFF;
            padding: 6px 20px;
            border: none;
        }
        QPushButton#solidAction:hover {
            background-color: #0042A0;
        }
        QPushButton#solidAction:disabled {
            background-color: #94A3B8;
            color: #E2E8F0;
        }

        /* Hero / Large Solid Button in header */
        QPushButton#heroAction {
            background-color: #0056C6;
            color: #FFFFFF;
            font-size: 12px;
            padding: 8px 20px;
            border: 1px solid #FFFFFF;
        }
        QPushButton#heroAction:hover {
            background-color: #0042A0;
        }

        /* Cards/Containers */
        QFrame#cardFrame {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 8px;
        }

        /* Alert Banners */
        QFrame#alertFrame {
            background-color: #F0F6FF;
            border: 1px solid #B9D1F9;
            border-radius: 6px;
        }

        /* Hero Header Banner */
        QFrame#headerFrame {
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #002D72, stop:1 #0F4CD9);
            border-bottom: 3px solid #0056C6;
        }

        /* Bottom Footer Panel */
        QFrame#footerFrame {
            background-color: #FFFFFF;
            border-top: 1px solid #E2E8F0;
        }
    """