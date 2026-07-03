"""
Entry point for the redesigned Jio Validation Suite (single-form ERP layout)
"""

import os
import sys

# Ensure we can import from src
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
from app.main_window import UnifiedValidationApp

def main():
    # Enable High DPI scaling for sharp UI assets and crisp fonts
    try:
        QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
        QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    except Exception:
        pass

    app = QApplication(sys.argv)
    
    # Load and show the redesigned main window
    window = UnifiedValidationApp()
    window.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()

