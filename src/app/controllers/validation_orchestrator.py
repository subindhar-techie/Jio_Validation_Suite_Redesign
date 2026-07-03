"""
Validation Orchestrator - Single click entry point for all three modules.
This will be expanded to call the real refactored engines.
"""

import threading
from datetime import datetime

class ValidationOrchestrator:
    def __init__(self, log_callback=None):
        self.log = log_callback or print

    def run_all(self, first_card_data: dict, mno_data: dict, machine_log_data: dict):
        self.log("=== UNIFIED VALIDATION ORCHESTRATOR STARTED ===")
        
        # Run in background thread so UI stays responsive
        def _worker():
            try:
                # Placeholder - real calls will be added after engine integration
                self.log("[1/3] First Card Validation - data received")
                self.log("[2/3] MNO File Validation - data received")
                self.log("[3/3] Machine Log Validation - data received")
                
                self.log("All modules prepared. Real engine wiring in next development pass.")
                self.log("=== ORCHESTRATION COMPLETE ===")
            except Exception as e:
                self.log(f"ERROR: {str(e)}", level="error")

        threading.Thread(target=_worker, daemon=True).start()
