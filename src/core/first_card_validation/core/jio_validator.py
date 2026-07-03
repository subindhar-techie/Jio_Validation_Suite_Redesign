import os
import re
import csv
import traceback

validation_debug_logs = []
validation_diagnostics = []

def dbg_print(msg):
    validation_debug_logs.append(msg)
    print(msg)

def diag_print(msg):
    validation_diagnostics.append(msg)

class SCMReader:
    def __init__(self, scm_path):
        self.scm_path = scm_path
        self.records = []
        self.header_map = {} # Original header -> Normalized Header
        self.data_by_iccid = {} # ICCID -> Row Index
        self.load_scm()

    def load_scm(self):
        """Loads SCM file with normalized headers and builds an ICCID index."""
        try:
            if not self.scm_path or not os.path.exists(self.scm_path):
                print(f"[WARN] SCM file not found: {self.scm_path}")
                return

            with open(self.scm_path, 'r', encoding='utf-8', errors='ignore') as f:
                # Read first line to detect headers
                header_line = f.readline()
                if not header_line: return
                
                raw_headers = header_line.strip().split('\t')
                normalized_headers = [h.strip().upper().replace("_", "").replace(" ", "") for h in raw_headers]
                self.header_map = {normalized_headers[i]: raw_headers[i] for i in range(len(raw_headers))}
                
                # Use standard csv reader for the rest
                reader = csv.reader(f, delimiter='\t')
                for idx, row in enumerate(reader):
                    if not row: continue
                    # Pad row if columns are missing
                    if len(row) < len(raw_headers):
                        row += [""] * (len(raw_headers) - len(row))
                    
                    record = {normalized_headers[i]: row[i] for i in range(len(raw_headers))}
                    
                    # Apply aliases for internal consistency
                    sku_aliases = ["SKUCODE", "EAN", "MATNR", "PRODUCTCODE", "PARTNO"]
                    po_aliases = ["PONUM", "PO", "PURCHASEORDER", "PONO"]
                    
                    for alias in sku_aliases:
                        if alias in record and record[alias]: 
                            record["SKUCODE"] = record[alias]
                            break
                    for alias in po_aliases:
                        if alias in record and record[alias]: 
                            record["PONUM"] = record[alias]
                            break

                    self.records.append(record)
                    
                    # Index by ICCID (clean) - use the actual list index
                    iccid_val = record.get("ICCID", "")
                    if iccid_val:
                        clean_iccid = re.sub(r'\D', '', str(iccid_val))
                        self.data_by_iccid[clean_iccid] = len(self.records) - 1
                
                print(f"[PASS] Loaded {len(self.records)} records from SCM. Indexed {len(self.data_by_iccid)} ICCIDs.")
        except Exception as e:
            print(f"Error loading SCM: {e}")
            traceback.print_exc()

    def get_record_by_iccid(self, iccid):
        clean_iccid = re.sub(r'\D', '', str(iccid))
        if not clean_iccid:
            return None, -1
        # Exact match first
        if clean_iccid in self.data_by_iccid:
            idx = self.data_by_iccid[clean_iccid]
            return self.records[idx], idx
        
        # Try substring match if exact fails (expensive, but fallback) - only if input is long enough to be a valid partial ICCID
        if len(clean_iccid) >= 18:
            for clean_scm_iccid, idx in self.data_by_iccid.items():
                if clean_iccid in clean_scm_iccid or clean_scm_iccid in clean_iccid:
                    return self.records[idx], idx
        return None, -1

    def get_block(self, start_index, quantity):
        if start_index == -1: return []
        return self.records[start_index : start_index + quantity]

def construct_msn(skucode, po, counter):
    try:
        prefix = "URT"
        # Original logic: 9-digit zfill, then slice from index 1 (8 digits)
        sku_val = str(skucode).strip()
        if sku_val.isdigit():
            sku_str = sku_val.zfill(9)
            sku_part = sku_str[1:] if len(sku_str) == 9 else sku_str[-8:]
        else:
            sku_part = sku_val[-8:]
            
        # Original logic: last 3 digits of PO
        po_str = str(po).strip()
        po_part = po_str[-3:] if len(po_str) >= 3 else po_str.zfill(3)
        return f"{prefix}{sku_part}{po_part}{counter}"
    except: return ""

def construct_msc(skucode, po, counter):
    try:
        prefix = "URT"
        # SKU part: strictly last 8 digits
        sku_str = str(skucode).strip()
        sku_part = sku_str[-8:] if len(sku_str) >= 8 else sku_str.zfill(8)
        # PO part: strictly last 3 digits
        po_str = str(po).strip()
        po_part = po_str[-3:] if len(po_str) >= 3 else po_str.zfill(3)
        return f"{prefix}{sku_part}{po_part}{counter}"
    except: return ""

def clean_circle_name(name):
    if not name:
        return ""
    name_clean = str(name).strip().upper().replace(" ", "").replace("_", "")
    # Common Jio circle mappings
    mappings = {
        "KARNATAKA": "KA",
        "MUMBAI": "MU",
        "MAHARASHTRA": "MH",
        "DELHI": "DL",
        "GUJARAT": "GJ",
        "ANDHRAPRADESH": "AP",
        "TAMILNADU": "TN",
        "KERALA": "KL",
        "KOLKATA": "KO",
        "WESTBENGAL": "WB",
        "BIHAR": "BR",
        "JHARKHAND": "JH",
        "ODISHA": "OR",
        "ORISSA": "OR",
        "PUNJAB": "PB",
        "RAJASTHAN": "RJ",
        "HARYANA": "HR",
        "HIMACHALPRADESH": "HP",
        "ASSAM": "AS",
        "NORTHEAST": "NE",
        "JAMMUKASHMIR": "JK",
        "MADHYAPRADESH": "MP",
        "UTTARPRADESH": "UP",
        "UTTARPRADESHWEST": "UPW",
        "UTTARPRADESHEAST": "UPE",
        "UE": "UPE",
        "UW": "UPW"
    }
    return mappings.get(name_clean, name_clean)

def construct_pid(skucode, po, counter):
    try:
        prefix = "PRT"
        # Split by . to handle potential float inputs and strip whitespace
        sku_str = str(skucode).strip().split('.')[0]
        po_str = str(po).strip().split('.')[0]
        
        # SKU Part: strips first 2 characters of SKU code if length > 2
        sku_part = sku_str[2:] if len(sku_str) > 2 else sku_str
        # PO Part: last 4 characters of the PO number
        po_part = po_str[-4:] if len(po_str) >= 4 else po_str
        # Counter: last 4 characters of the scanned PID (defaults to A001 if too short)
        counter_str = str(counter).strip()
        pid_counter = counter_str[-4:] if len(counter_str) >= 4 else "A001"
        
        return f"{prefix}{sku_part}{po_part}{pid_counter}"
    except: return ""

def validate_pid_field(pid_val, scanned_ean, scm_ean, scanned_po, scm_po):
    """
    Validates the PID field strictly for logic/formula correctness.
    It uses the EAN (starts with 499...) and PO for construction.
    Does not check against SCM PID.
    """
    if not pid_val:
        return {"status": "PASS", "details": []}
        
    # Prioritize SCM values for logic checks, fallback to scanned values only if SCM is empty
    logic_sku = scm_ean if scm_ean else scanned_ean
    logic_po = scm_po if scm_po else scanned_po
    
    pid_counter = pid_val[-4:] if len(pid_val) >= 4 else "A001"
    logic_pid = construct_pid(logic_sku, logic_po, pid_counter)
    
    dbg_print(f"[DEBUG validate_pid_field] scanned_ean='{scanned_ean}', scm_ean='{scm_ean}' -> logic_sku='{logic_sku}'")
    dbg_print(f"  scanned_po='{scanned_po}', scm_po='{scm_po}' -> logic_po='{logic_po}'")
    dbg_print(f"  Scanned PID='{pid_val}', Constructed expected: '{logic_pid}' (matches: {pid_val == logic_pid})")
    
    if pid_val != logic_pid:
        return {
            "status": "FAIL",
            "details": [f"PID Logic Mismatch: Expected {logic_pid}"]
        }
    return {"status": "PASS", "details": []}

def validate_jio_label(label_type, label_data, scm_reader, gui_circle=None, profile_type=None):
    results = {"status": "PASS", "details": [], "field_status": {}}
    
    # 1. Normalize Inputs
    iccid_start = str(label_data.get("ICCID Start", "")).strip()
    iccid_end = str(label_data.get("ICCID End", "")).strip()
    po = str(label_data.get("PO", "")).strip()
    qty = str(label_data.get("QTY", "0")).strip()
    ean = str(label_data.get("EAN", "")).strip()
    msn = str(label_data.get("MSN", "")).strip()
    msc = str(label_data.get("MSC", "")).strip()
    pid = str(label_data.get("PID", "")).strip()

    # === LOCAL PO/EAN ALIGNMENT CHECK USING MSN/PID ===
    # Since barcodes are unstructured, PO and EAN (which can both be 9-digit numbers)
    # might be swapped. We can use the scanned MSN or PID to correctly identify them.
    po_suffix = ""
    ean_pattern = ""
    if msn or pid:
        msn_clean = str(msn).strip()
        pid_clean = str(pid).strip()
        
        # Try extracting PO suffix and EAN pattern from MSN (3 digits before A)
        if msn_clean.startswith("URT") and len(msn_clean) >= 14:
            a_idx = msn_clean.rfind("A")
            if a_idx != -1 and a_idx >= 11:
                po_suffix = msn_clean[a_idx-3:a_idx]
                ean_pattern = msn_clean[3:a_idx-3]
                
        # Try extracting PO suffix and EAN pattern from PID (4 digits before A)
        if not po_suffix and pid_clean.startswith("PRT") and len(pid_clean) >= 14:
            a_idx = pid_clean.rfind("A")
            if a_idx != -1 and a_idx >= 11:
                po_suffix = pid_clean[a_idx-4:a_idx]
                ean_pattern = pid_clean[3:a_idx-4]
                
        if po_suffix:
            # Case 1: Both PO and EAN are present and swapped
            if po and ean and po != ean:
                if ean.endswith(po_suffix) and not po.endswith(po_suffix):
                    print(f"[INFO] Local alignment swap: Swapping PO={po} and EAN={ean} based on MSN/PID PO suffix '{po_suffix}'")
                    po, ean = ean, po
                    label_data["PO"] = po
                    label_data["EAN"] = ean
            # Case 2: Only PO was resolved, but it is actually the EAN
            elif po and not ean:
                if ean_pattern and ean_pattern in po and not po.endswith(po_suffix):
                    print(f"[INFO] Local alignment correction: Mapping PO={po} to EAN based on MSN/PID EAN pattern '{ean_pattern}'")
                    po, ean = "", po
                    label_data["PO"] = po
                    label_data["EAN"] = ean
            # Case 3: Only EAN was resolved, but it is actually the PO
            elif ean and not po:
                if ean.endswith(po_suffix):
                    print(f"[INFO] Local alignment correction: Mapping EAN={ean} to PO based on MSN/PID PO suffix '{po_suffix}'")
                    po, ean = ean, ""
                    label_data["PO"] = po
                    label_data["EAN"] = ean

    # Define expected fields based on label type
    if str(label_type) == "100":
        expected_fields = ["ICCID Start", "ICCID End", "PO", "QTY", "EAN", "Circle", "MSN", "PID"]
    elif str(label_type) == "500":
        expected_fields = ["ICCID Start", "ICCID End", "PO", "QTY", "EAN", "Circle", "MSN"]
    else:
        expected_fields = ["ICCID Start"]

    # === INNER LABEL 100 SPECIAL ALIGNMENT & VALIDATION ===
    if str(label_type) == "100":
        first_scm_iccid = ""
        if scm_reader and hasattr(scm_reader, "records") and isinstance(scm_reader.records, list) and len(scm_reader.records) > 0:
            first_scm_iccid = re.sub(r'\D', '', str(scm_reader.records[0].get("ICCID", "")))
        
        clean_start = re.sub(r'\D', '', iccid_start)
        clean_end = re.sub(r'\D', '', iccid_end)
        
        if first_scm_iccid:
            if clean_start == first_scm_iccid:
                # Start matches first SCM record
                pass
            elif clean_end == first_scm_iccid:
                # Swapped alignment
                iccid_start, iccid_end = iccid_end, iccid_start
                label_data["ICCID Start"] = iccid_start
                label_data["ICCID End"] = iccid_end
            else:
                # Default everything to FAIL initially
                for k in list(label_data.keys()) + expected_fields:
                    results["field_status"][k] = "FAIL"
                results["status"] = "FAIL"
                results["details"].append("start and end ICCID do not match in the label")
                return results

    expected_qty = int(label_type)

    # === ORDER-INDEPENDENT ALIGNMENT CHECK ===
    # Strategy: Find if (start, end) or (end, start) forms a valid block of 'expected_qty' in SCM
    # If found, we update iccid_start/end to match the SCM block order for consistent reporting.
    # print(f"[SCAN] Order-Independent Check: Scanning for block of {expected_qty}...")
    
    alignment_found = False
    scm_start_record, start_idx = scm_reader.get_record_by_iccid(iccid_start)
    
    # Check Try 1: As provided
    if scm_start_record and expected_qty > 1:
        end_idx_expected = start_idx + expected_qty - 1
        if end_idx_expected < len(scm_reader.records):
            scm_end_rec = scm_reader.records[end_idx_expected]
            scm_end_iccid = re.sub(r'\D', '', str(scm_end_rec.get("ICCID", "")))
            if scm_end_iccid == re.sub(r'\D', '', iccid_end):
                print(f"[PASS] Alignment found (As Scanned). Row {start_idx} to {end_idx_expected}")
                alignment_found = True

    # Try 2: Swapped - DISABLED per user request
    # We now use only what is scanned from the barcode without any swapping
    # if not alignment_found and iccid_end and expected_qty > 1:
    #     # This logic is disabled - use only as-scanned values

    # Default everything to PASS initially
    for k in list(label_data.keys()) + expected_fields:
        results["field_status"][k] = "PASS"

    # 3. Final SCM Record Validation
    if not scm_start_record:
        results["status"] = "FAIL"
        
        # Set all fields to FAIL because start record is not found in SCM
        for k in results["field_status"].keys():
            results["field_status"][k] = "FAIL"
        
        # USER REQUEST: Calculate how many records are actually available
        # If End is found, we can calculate the gap
        if iccid_end:
            scm_end_record, end_idx = scm_reader.get_record_by_iccid(iccid_end)
            if scm_end_record:
                # We know where End is, but Start is missing
                # This means at least 1 record is missing from the beginning
                results["field_status"]["QTY"] = "FAIL"
                if msn: results["field_status"]["MSN"] = "FAIL"
                if msc: results["field_status"]["MSC"] = "FAIL"
                
                results["details"].append(f"ICCID Start: Starting ICCID missing")
                results["details"].append(f"QTY: Count mismatch (1+ records missing from start)")
                return results
        
        # Both Start and End are missing - complete batch failure
        results["field_status"]["QTY"] = "FAIL"
        if msn: results["field_status"]["MSN"] = "FAIL"
        if msc: results["field_status"]["MSC"] = "FAIL"
        
        results["details"].append(f"ICCID Start: Starting ICCID missing")
        results["details"].append(f"QTY: Batch count broken (Start record not found)")
        return results

    # print(f"[LOC] SCM Match: ICCID={iccid_start} found at Row Index {start_idx}")
    scm_record = scm_start_record # Alias for clarity

    # --- STRICT END VALIDATION ---
    scm_end_record = None
    end_idx = -1
    if iccid_end:
        scm_end_record, end_idx = scm_reader.get_record_by_iccid(iccid_end)
        if not scm_end_record:
            results["status"] = "FAIL"
            results["field_status"]["ICCID End"] = "FAIL"
            results["details"].append(f"End ICCID {iccid_end} not found in SCM")
    
    # 4. Range and Continuity Validation
    expected_qty = int(label_type)
    
    # Check 1: Does the printed QTY match expectation?
    clean_qty = re.sub(r'\D', '', str(qty))
    clean_expected = re.sub(r'\D', '', str(expected_qty))
    
    if clean_qty != clean_expected and clean_qty != "0": 
        results["field_status"]["QTY"] = "FAIL"
        results["details"].append(f"QTY Mismatch: Label='{qty}' ({clean_qty}), Expected='{expected_qty}'")
    
    # Check 2: Check SCM Gap (Continuity) - DISABLED per user request
    # We now use the scanned values directly without validating SCM continuity
    # This ensures the label values are used as-is without requiring consecutive records
    # USER REQUEST: Removed swap detection logic - use ICCIDs as scanned without validating order
    # We now use the scanned values directly without checking if they're swapped
    if iccid_end and start_idx != -1 and end_idx != -1:
        actual_scm_gap = end_idx - start_idx + 1
        
        # Check if QTY matches the count between Start and End ICCID (without checking swap)
        if actual_scm_gap != expected_qty:
            # Count mismatch between label QTY and SCM records
            results["field_status"]["ICCID End"] = "FAIL"
            results["field_status"]["QTY"] = "FAIL"
            missing_count = expected_qty - actual_scm_gap
            results["details"].append(f"QTY: ICCID Present but {missing_count} Data Missing (Expected: {expected_qty}, Found: {actual_scm_gap})")
            results["status"] = "FAIL"
        else:
            # QTY matches
            results["field_status"]["ICCID End"] = "PASS"
            results["field_status"]["QTY"] = "PASS"
    elif iccid_end and (start_idx == -1 or end_idx == -1):
        # Both or one ICCID not found in SCM - still fail
        if start_idx == -1:
            results["field_status"]["ICCID Start"] = "FAIL"
        if end_idx == -1:
            results["field_status"]["ICCID End"] = "FAIL"
        results["field_status"]["QTY"] = "FAIL"
    elif not iccid_end and expected_qty > 1:
        results["field_status"]["QTY"] = "FAIL"
        results["field_status"]["ICCID End"] = "FAIL"
        results["details"].append("ICCID End missing on label for multi-card batch")
    
    # Check 3: Final fallback for QTY if no End ICCID (1-card or missing scan)
    if not iccid_end and expected_qty == 1:
        results["field_status"]["QTY"] = "PASS"
    elif not iccid_end and expected_qty > 1:
        results["field_status"]["QTY"] = "FAIL"

    # Get the actual records for field checks
    if iccid_end and end_idx != -1:
        block = scm_reader.get_block(start_idx, abs(end_idx - start_idx) + 1)
    else:
        block = scm_reader.get_block(start_idx, expected_qty)

    if len(block) < expected_qty:
         results["field_status"]["QTY"] = "FAIL"
         results["details"].append(f"SCM only has {len(block)} records remaining from this start point")

    # 5. Field Content Validation (Image vs SCM)
    scm_sku = scm_record.get("SKUCODE", "").strip()
    scm_ean = scm_record.get("EAN", "").strip()
    if not scm_ean:
        scm_ean = scm_sku

    scm_po = scm_record.get("PONUM", "").strip()
    scm_msn = scm_record.get("MSN", "").strip()
    scm_msc = scm_record.get("MSC", "").strip()
    scm_pid = scm_record.get("PID", "").strip() # Added PID

    # Auto-correct PO and EAN assignments based on SCM expected values
    if po == scm_ean and ean == scm_po and po != ean:
        po, ean = ean, po
        label_data["PO"] = po
        label_data["EAN"] = ean
    elif ean == scm_po and not po:
        po, ean = ean, ""
        label_data["PO"] = po
        label_data["EAN"] = ean
    elif po == scm_ean and not ean:
        po, ean = "", po
        label_data["PO"] = po
        label_data["EAN"] = ean

    # SCM-based auto-reconstruction for missing/unscanned PO:
    if not po and scm_po and po_suffix:
        if scm_po.endswith(po_suffix):
            print(f"[INFO] Reconstructing missing PO as {scm_po} based on MSN/PID PO suffix '{po_suffix}' matching SCM PO")
            po = scm_po
            label_data["PO"] = po

    # SCM-based auto-reconstruction for missing/unscanned EAN:
    if not ean and scm_ean and ean_pattern:
        clean_scm_ean = re.sub(r'\D', '', scm_ean)
        norm_scm = clean_scm_ean
        if norm_scm.startswith("4"):
            norm_scm = "9" + norm_scm[1:]
        if norm_scm == ean_pattern or clean_scm_ean == ean_pattern or clean_scm_ean.endswith(ean_pattern) or ean_pattern.endswith(clean_scm_ean):
            print(f"[INFO] Reconstructing missing EAN as {scm_ean} based on MSN/PID EAN pattern '{ean_pattern}' matching SCM EAN")
            ean = scm_ean
            label_data["EAN"] = ean

    # Check for missing expected fields (run after reconstruction)
    for field in expected_fields:
        val = str(label_data.get(field, "")).strip()
        if not val:
            results["field_status"][field] = "FAIL"
            results["details"].append(f"{field} is missing on label")
            results["status"] = "FAIL"

    # Basic Format Checks (Image Data Quality)
    if iccid_start and len(re.sub(r'\D', '', iccid_start)) < 18:
        results["field_status"]["ICCID Start"] = "FAIL"
        results["details"].append("Invalid ICCID Start format")
        results["status"] = "FAIL"

    if po and not po.isdigit():
        results["field_status"]["PO"] = "FAIL"
        results["details"].append("PO should be numeric")
        results["status"] = "FAIL"

    if str(label_type) in ["100", "500"] and msn and not msn.startswith("URT"):
        results["field_status"]["MSN"] = "FAIL"
        results["details"].append("MSN should start with URT")
        results["status"] = "FAIL"

    # Log overall Information
    if str(label_type) in ["100", "500"]:
        if not iccid_start and not iccid_end and not po and not ean and not msn and not pid:
            overall_info = f"Inner Lable {label_type} is missing"
        else:
            circle_lbl = str(label_data.get("Circle", label_data.get("CIRCLE", ""))).strip()
            scanned_parts = []
            if iccid_start: scanned_parts.append(f"ICCID Start='{iccid_start}'")
            if iccid_end: scanned_parts.append(f"ICCID End='{iccid_end}'")
            if po: scanned_parts.append(f"PO='{po}'")
            if qty and qty != "0": scanned_parts.append(f"QTY='{qty}'")
            if ean: scanned_parts.append(f"EAN='{ean}'")
            if circle_lbl: scanned_parts.append(f"Circle='{circle_lbl}'")
            if msn: scanned_parts.append(f"MSN='{msn}'")
            if msc: scanned_parts.append(f"MSC='{msc}'")
            if pid: scanned_parts.append(f"PID='{pid}'")
            scanned_str = ", ".join(scanned_parts)

            scm_parts = []
            if scm_po: scm_parts.append(f"PO='{scm_po}'")
            if scm_msn: scm_parts.append(f"MSN='{scm_msn}'")
            if scm_pid and scm_pid != "None": scm_parts.append(f"PID='{scm_pid}'")
            if scm_msc and scm_msc != "None": scm_parts.append(f"MSC='{scm_msc}'")
            if scm_ean: scm_parts.append(f"EAN='{scm_ean}'")
            scm_str = ", ".join(scm_parts)

            overall_info = (
                f"Inner Lable {label_type} Overall Scanned Data: {scanned_str} | "
                f"SCM Expected Data: {scm_str}"
            )
        dbg_print(overall_info)
        diag_print(overall_info)
    
    # Dynamic Match Fallback: If label value doesn't match header but exists in record (user request)
    exclude_for_po = {"SKUCODE", "EAN", "ICCID", "CIRCLE", "MSN", "MSC", "PID"}
    scm_po_candidates = [val for col, val in scm_record.items() if col not in exclude_for_po]
    
    exclude_for_ean = {"PONUM", "ICCID", "CIRCLE", "MSN", "MSC", "PID"}
    scm_ean_candidates = [val for col, val in scm_record.items() if col not in exclude_for_ean]
    
    if ean and ean != scm_ean and ean in scm_ean_candidates:
        print(f"[INFO] Dynamic Header Match: Found EAN {ean} in SCM record (ignoring header mismatch)")
        scm_ean = ean
    
    if po and po != scm_po and po in scm_po_candidates:
        print(f"[INFO] Dynamic Header Match: Found PO {po} in SCM record (ignoring header mismatch)")
        scm_po = po

    # print(f"[DATA] SCM Values for Row {start_idx}: EAN={scm_ean}, PO={scm_po}, MSN={scm_msn}")

    if ean and ean != scm_ean:
        results["field_status"]["EAN"] = "FAIL"
        results["details"].append(f"EAN Mismatch: Label={ean}, SCM={scm_ean}")
    
    if po and po != scm_po:
        results["field_status"]["PO"] = "FAIL"
        results["details"].append(f"PO Mismatch: Label={po}, SCM={scm_po}")

    dbg_print(f"[DEBUG validate_jio_label] label_type={label_type}")
    dbg_print(f"  Scanned: EAN='{ean}', PO='{po}', MSN='{msn}', PID='{pid}'")
    dbg_print(f"  SCM Row matched: {start_idx}")
    if scm_record:
        dbg_print(f"  SCM record details: SKUCODE='{scm_sku}', EAN='{scm_ean}', PO='{scm_po}', MSN='{scm_record.get('MSN')}', PID='{scm_record.get('PID')}'")
    
    # 6. Logic Validation (Derived vs Scanned)
    # Reverted to SCM SKUCODE for MSN/MSC logic validation
    # Use SCM values as priority for constructing expected MSN/PID, fall back to scanned only if SCM is empty
    logic_sku = scm_ean if scm_ean else scm_sku if scm_sku else ean
    logic_po = scm_po if scm_po else po

    dbg_print(f"  Derived: logic_sku='{logic_sku}', logic_po='{logic_po}'")

    if msn:
        # User Request: MSN counter increases every 500 (A001, A002, ...)
        # Current block = (start_idx // 500) + 1
        msn_block = (start_idx // 500) + 1
        expected_counter = f"A{str(msn_block).zfill(3)}"
        
        logic_msn = construct_msn(logic_sku, logic_po, expected_counter)
        dbg_print(f"  MSN check - Scanned: '{msn}', Constructed expected: '{logic_msn}' (matches: {msn == logic_msn}), SCM expected: '{scm_record.get('MSN') if scm_record else None}' (matches: {scm_record and msn == scm_record.get('MSN')})")
        if msn != logic_msn:
            results["field_status"]["MSN"] = "FAIL"
            results["details"].append(f"MSN Logic Mismatch: Expected {logic_msn}")
            results["status"] = "FAIL"
        if msn != scm_msn:
            results["field_status"]["MSN"] = "FAIL"
            results["details"].append(f"MSN SCM Mismatch: Label={msn}, SCM={scm_msn}")
            results["status"] = "FAIL"

    if msc:
        # For URT99...MC01, counter is MC01
        msc_counter = msc[-4:] if len(msc) >= 4 else "MC01"
        logic_msc = construct_msc(logic_sku, logic_po, msc_counter)
        if msc != logic_msc:
            results["field_status"]["MSC"] = "FAIL"
            results["details"].append(f"MSC Logic Mismatch: Expected {logic_msc}")
            results["status"] = "FAIL"
        if msc != scm_msc:
            results["field_status"]["MSC"] = "FAIL"
            results["details"].append(f"MSC SCM Mismatch: Label={msc}, SCM={scm_msc}")
            results["status"] = "FAIL"

    # 7. Circle Validation (Cross-check with GUI input & SCM record)
    scanned_circle = label_data.get("Circle", label_data.get("CIRCLE"))
    circle = str(scanned_circle).strip() if scanned_circle is not None else ""
    
    if gui_circle is not None and str(gui_circle).strip():
        is_artwork = (label_type == "1")
        
        gui_circle_mapped = clean_circle_name(gui_circle)
        circle_mapped = clean_circle_name(circle)
        scm_circle_mapped = clean_circle_name(scm_record.get("CIRCLE", "")) if scm_record else ""
        
        if circle:
            is_circle_match = (circle_mapped == gui_circle_mapped)
            if profile_type and "ODA" in str(profile_type).upper() and circle_mapped == "GL":
                is_circle_match = True
                
            if not is_circle_match:
                results["field_status"]["Circle"] = "FAIL"
                results["field_status"]["CIRCLE"] = "FAIL"
                results["details"].append(f"Circle Mismatch (Type {label_type}): Scanned={circle}, Expected(GUI)={gui_circle}")
            else:
                results["field_status"]["Circle"] = "PASS"
                results["field_status"]["CIRCLE"] = "PASS"
        elif gui_circle and not is_artwork:
             # Scanned Circle is empty but GUI has a value (Skip failure if it is Artwork)
             results["field_status"]["Circle"] = "FAIL"
             results["field_status"]["CIRCLE"] = "FAIL"
             results["details"].append(f"Circle Missing on Label: Expected(GUI)={gui_circle}")
        elif is_artwork:
            # Both are empty and it's artwork OR logic skipped failure because is_artwork
            results["field_status"]["Circle"] = "PASS"
            results["field_status"]["CIRCLE"] = "PASS"
            print(f"[INFO] Artwork Circle check skipped or passed (is_artwork={is_artwork}, scan_empty={not circle})")
        else:
            # Both are empty and not artwork -> PASS
            results["field_status"]["Circle"] = "PASS"
            results["field_status"]["CIRCLE"] = "PASS"
    
        # Also check against SCM (label data)
        scm_circle = scm_record.get("CIRCLE", "").strip() if scm_record else ""
        if scm_circle:
            if gui_circle_mapped != scm_circle_mapped:
                results["field_status"]["Circle"] = "FAIL"
                results["field_status"]["CIRCLE"] = "FAIL"
                results["details"].append(f"Circle SCM Mismatch: GUI={gui_circle}, SCM={scm_circle}")
                results["status"] = "FAIL"
    elif circle:
        # USER FIX: gui_circle is None/empty but label has circle data -> FAIL
        # The user must provide a Circle value in the UI for cross-validation
        is_circle_ok = False
        if profile_type and "ODA" in str(profile_type).upper() and clean_circle_name(circle) == "GL":
            is_circle_ok = True
            
        if not is_circle_ok:
            results["field_status"]["Circle"] = "FAIL"
            results["field_status"]["CIRCLE"] = "FAIL"
            results["details"].append(f"Circle not provided in UI but found on label: {circle}")
            results["status"] = "FAIL"
        else:
            results["field_status"]["Circle"] = "PASS"
            results["field_status"]["CIRCLE"] = "PASS"

    if pid:
        pid_res = validate_pid_field(pid, ean, scm_ean, po, scm_po)
        if pid_res["status"] == "FAIL":
            results["field_status"]["PID"] = "FAIL"
            results["details"].extend(pid_res["details"])

    # Final overall status
    if any(s == "FAIL" for s in results["field_status"].values()):
        results["status"] = "FAIL"
    
    # USER REQUEST: Individual MSN block count check (A001 should represent 500 units)
    # If the block start point doesn't have 500 records available in SCM, mark MSN as FAIL.
    if msn:
        msn_block_idx = (start_idx // 500) * 500
        msn_block_records = scm_reader.get_block(msn_block_idx, 500)
        if len(msn_block_records) < 500:
            results["field_status"]["MSN"] = "FAIL"
            results["details"].append(f"MSN Block Count Mismatch: Block starting at Row {msn_block_idx} only has {len(msn_block_records)} records in SCM (Expected 500)")
            results["status"] = "FAIL"

    # USER REQUEST: Propagate QTY/Continuity failures to MSN, MSC, and PID statuses
    if results["field_status"].get("QTY") == "FAIL" or results["field_status"].get("ICCID End") == "FAIL":
        for k in ["MSN", "MSC", "PID"]:
            if label_data.get(k):
                results["field_status"][k] = "FAIL"
        results["status"] = "FAIL"
    
    return results

def validate_outer_label_5000(label_data, scm_reader, gui_circle=None, profile_type=None):
    results = {"status": "PASS", "details": [], "field_status": {}}
    
    expected_fields = ["ICCID Start", "ICCID End", "PO", "QTY", "EAN", "Circle", "MSC"] + [f"MSN{i}" for i in range(1, 11)]
    # Default everything to PASS initially
    for k in list(label_data.keys()) + expected_fields:
        results["field_status"][k] = "PASS"

    iccid_start = str(label_data.get("ICCID Start", "")).strip()
    iccid_end = str(label_data.get("ICCID End", "")).strip()
    ean = str(label_data.get("EAN", "")).strip()
    po = str(label_data.get("PO", "")).strip()
    msc = str(label_data.get("MSC", "")).strip()
    msn = str(label_data.get("MSN", "")).strip()
    pid = str(label_data.get("PID", "")).strip()
    qty = str(label_data.get("QTY", "5000")).strip()

    # === LOCAL PO/EAN ALIGNMENT CHECK USING MSN/PID ===
    # Since barcodes are unstructured, PO and EAN (which can both be 9-digit numbers)
    # might be swapped. We can use the scanned MSN or PID to correctly identify them.
    po_suffix = ""
    ean_pattern = ""
    if msn or pid:
        msn_clean = str(msn).strip()
        pid_clean = str(pid).strip()
        
        # Try extracting PO suffix and EAN pattern from MSN (3 digits before A)
        if msn_clean.startswith("URT") and len(msn_clean) >= 14:
            a_idx = msn_clean.rfind("A")
            if a_idx != -1 and a_idx >= 11:
                po_suffix = msn_clean[a_idx-3:a_idx]
                ean_pattern = msn_clean[3:a_idx-3]
                
        # Try extracting PO suffix and EAN pattern from PID (4 digits before A)
        if not po_suffix and pid_clean.startswith("PRT") and len(pid_clean) >= 14:
            a_idx = pid_clean.rfind("A")
            if a_idx != -1 and a_idx >= 11:
                po_suffix = pid_clean[a_idx-4:a_idx]
                ean_pattern = pid_clean[3:a_idx-4]
                
        if po_suffix:
            # Case 1: Both PO and EAN are present and swapped
            if po and ean and po != ean:
                if ean.endswith(po_suffix) and not po.endswith(po_suffix):
                    print(f"[INFO] Local alignment swap: Swapping PO={po} and EAN={ean} based on MSN/PID PO suffix '{po_suffix}'")
                    po, ean = ean, po
                    label_data["PO"] = po
                    label_data["EAN"] = ean
            # Case 2: Only PO was resolved, but it is actually the EAN
            elif po and not ean:
                if ean_pattern and ean_pattern in po and not po.endswith(po_suffix):
                    print(f"[INFO] Local alignment correction: Mapping PO={po} to EAN based on MSN/PID EAN pattern '{ean_pattern}'")
                    po, ean = "", po
                    label_data["PO"] = po
                    label_data["EAN"] = ean
            # Case 3: Only EAN was resolved, but it is actually the PO
            elif ean and not po:
                if ean.endswith(po_suffix):
                    print(f"[INFO] Local alignment correction: Mapping EAN={ean} to PO based on MSN/PID PO suffix '{po_suffix}'")
                    po, ean = ean, ""
                    label_data["PO"] = po
                    label_data["EAN"] = ean

    # Look up start and end
    scm_start_record, start_idx = scm_reader.get_record_by_iccid(iccid_start)

    # === ORDER-INDEPENDENT ALIGNMENT CHECK (Outer 5000) ===
    expected_qty = 5000
    alignment_found = False
    
    # Try 1: As provided
    if scm_start_record:
        end_idx_expected = start_idx + expected_qty - 1
        if end_idx_expected < len(scm_reader.records):
            scm_end_iccid = re.sub(r'\D', '', str(scm_reader.records[end_idx_expected].get("ICCID", "")))
            if scm_end_iccid == re.sub(r'\D', '', str(iccid_end)):
                print(f"[PASS] Outer Alignment found (As Scanned). Row {start_idx}")
                alignment_found = True

    # Try 2: Swapped - DISABLED per user request
    # We now use only what is scanned from the barcode without any swapping
    # if not alignment_found and iccid_end:
    #     print("[INFO] Trying swapped alignment for Outer...")
    #     # This logic is disabled - use only as-scanned values

    # Strict End Validation
    scm_end_record = None
    end_idx = -1
    if iccid_end:
        scm_end_record, end_idx = scm_reader.get_record_by_iccid(iccid_end)
        if not scm_end_record:
            results["status"] = "FAIL"
            results["field_status"]["ICCID End"] = "FAIL"
            results["details"].append(f"Outer End {iccid_end} not found in SCM")

    if not scm_start_record:
        results["status"] = "FAIL"
        
        # Set all fields to FAIL because start record is not found in SCM
        for k in results["field_status"].keys():
            results["field_status"][k] = "FAIL"
        
        # USER REQUEST: Calculate how many records are actually available
        if iccid_end:
            scm_end_record_check, end_idx_check = scm_reader.get_record_by_iccid(iccid_end)
            if scm_end_record_check:
                # We know where End is, but Start is missing
                results["field_status"]["QTY"] = "FAIL"
                results["field_status"]["MSC"] = "FAIL"
                for i in range(1, 11):
                    results["field_status"][f"MSN{i}"] = "FAIL"
                    
                results["details"].append(f"ICCID Start: Starting ICCID missing")
                results["details"].append(f"QTY: Count mismatch (1+ records missing from start)")
                return results
        
        # Both Start and End are missing - complete batch failure
        results["field_status"]["QTY"] = "FAIL"
        results["field_status"]["MSC"] = "FAIL"
        for i in range(1, 11):
            results["field_status"][f"MSN{i}"] = "FAIL"
            
        results["details"].append(f"ICCID Start: Starting ICCID missing")
        results["details"].append(f"QTY: Batch count broken (Start record not found)")
        return results
    
    scm_record = scm_start_record
    scm_sku = scm_record.get("SKUCODE", "").strip()
    scm_ean = scm_record.get("EAN", "").strip()
    if not scm_ean:
        scm_ean = scm_sku

    scm_po = scm_record.get("PONUM", "").strip()
    scm_msn = scm_record.get("MSN", "").strip()
    scm_msc = scm_record.get("MSC", "").strip()
    scm_pid = scm_record.get("PID", "").strip()

    # Auto-correct PO and EAN assignments based on SCM expected values
    if po == scm_ean and ean == scm_po and po != ean:
        po, ean = ean, po
        label_data["PO"] = po
        label_data["EAN"] = ean
    elif ean == scm_po and not po:
        po, ean = ean, ""
        label_data["PO"] = po
        label_data["EAN"] = ean
    elif po == scm_ean and not ean:
        po, ean = "", po
        label_data["PO"] = po
        label_data["EAN"] = ean

    # SCM-based auto-reconstruction for missing/unscanned PO:
    if not po and scm_po and po_suffix:
        if scm_po.endswith(po_suffix):
            print(f"[INFO] Reconstructing missing PO as {scm_po} based on MSN/PID PO suffix '{po_suffix}' matching SCM PO")
            po = scm_po
            label_data["PO"] = po

    # SCM-based auto-reconstruction for missing/unscanned EAN:
    if not ean and scm_ean and ean_pattern:
        clean_scm_ean = re.sub(r'\D', '', scm_ean)
        norm_scm = clean_scm_ean
        if norm_scm.startswith("4"):
            norm_scm = "9" + norm_scm[1:]
        if norm_scm == ean_pattern or clean_scm_ean == ean_pattern or clean_scm_ean.endswith(ean_pattern) or ean_pattern.endswith(clean_scm_ean):
            print(f"[INFO] Reconstructing missing EAN as {scm_ean} based on MSN/PID EAN pattern '{ean_pattern}' matching SCM EAN")
            ean = scm_ean
            label_data["EAN"] = ean

    # Check for missing expected fields (run after reconstruction)
    for field in expected_fields:
        # MSN1..10 are optional sub-blocks and validated later, skip them here
        if "MSN" in field.upper() and any(c.isdigit() for c in field):
            continue
        val = str(label_data.get(field, "")).strip()
        if not val:
            results["field_status"][field] = "FAIL"
            results["details"].append(f"{field} is missing on label")
            results["status"] = "FAIL"

    # Log overall Information
    if not iccid_start and not iccid_end and not po and not ean and not msn and not pid:
        overall_info = "Outer Lable 5000 is missing"
    else:
        circle_lbl = str(label_data.get("Circle", label_data.get("CIRCLE", ""))).strip()
        scanned_parts = []
        if iccid_start: scanned_parts.append(f"ICCID Start='{iccid_start}'")
        if iccid_end: scanned_parts.append(f"ICCID End='{iccid_end}'")
        if po: scanned_parts.append(f"PO='{po}'")
        if qty and qty != "0": scanned_parts.append(f"QTY='{qty}'")
        if ean: scanned_parts.append(f"EAN='{ean}'")
        if circle_lbl: scanned_parts.append(f"Circle='{circle_lbl}'")
        if msn: scanned_parts.append(f"MSN='{msn}'")
        if msc: scanned_parts.append(f"MSC='{msc}'")
        if pid: scanned_parts.append(f"PID='{pid}'")
        scanned_str = ", ".join(scanned_parts)

        scm_parts = []
        if scm_po: scm_parts.append(f"PO='{scm_po}'")
        if scm_msn: scm_parts.append(f"MSN='{scm_msn}'")
        if scm_pid and scm_pid != "None": scm_parts.append(f"PID='{scm_pid}'")
        if scm_msc and scm_msc != "None": scm_parts.append(f"MSC='{scm_msc}'")
        if scm_ean: scm_parts.append(f"EAN='{scm_ean}'")
        scm_str = ", ".join(scm_parts)

        overall_info = (
            f"Outer Lable 5000 Overall Scanned Data: {scanned_str} | "
            f"SCM Expected Data: {scm_str}"
        )
    dbg_print(overall_info)
    diag_print(overall_info)

    # Dynamic Match Fallback (User request: Use value if header doesn't match)
    exclude_for_po = {"SKUCODE", "EAN", "ICCID", "CIRCLE", "MSN", "MSC", "PID"}
    scm_po_candidates = [val for col, val in scm_record.items() if col not in exclude_for_po]
    
    exclude_for_ean = {"PONUM", "ICCID", "CIRCLE", "MSN", "MSC", "PID"}
    scm_ean_candidates = [val for col, val in scm_record.items() if col not in exclude_for_ean]
    
    if ean and ean != scm_ean and ean in scm_ean_candidates:
        scm_ean = ean
    if po and po != scm_po and po in scm_po_candidates:
        scm_po = po

    # Circle Validation (Consolidated at the end)
    circle = str(label_data.get("Circle", label_data.get("CIRCLE", ""))).strip()

    # Global QTY/Continuity check
    qty = str(label_data.get("QTY", "5000")).strip() 
    clean_qty = re.sub(r'\D', '', qty)
    label_batch_qty = int(clean_qty) if clean_qty else 5000
    
    # User Request: If QTY is 500 on both system and label, it's a golden sample
    # Dynamic expected_qty for continuity check
    expected_qty = label_batch_qty
    
    # USER REQUEST: Removed swap detection logic - use ICCIDs as scanned without validating order
    # Check SCM Gap (Continuity) - Verify QTY by counting records between Start and End ICCID
    actual_scm_gap = expected_qty # Default
    if start_idx != -1 and end_idx != -1:
        actual_scm_gap = end_idx - start_idx + 1
        
        # Check if QTY matches the count between Start and End ICCID (without checking swap)
        if actual_scm_gap != expected_qty:
            # Count mismatch between label QTY and SCM records
            results["field_status"]["ICCID End"] = "FAIL"
            results["field_status"]["QTY"] = "FAIL"
            missing_count = expected_qty - actual_scm_gap
            results["details"].append(f"QTY: ICCID Present but {missing_count} Data Missing (Expected: {expected_qty}, Found: {actual_scm_gap})")
            results["status"] = "FAIL"
        else:
            # QTY matches
            results["field_status"]["ICCID End"] = "PASS"
            results["field_status"]["QTY"] = "PASS"
    elif iccid_end:
        # One or both records missing from SCM - still fail
        if start_idx == -1:
            results["field_status"]["ICCID Start"] = "FAIL"
        if end_idx == -1:
            results["field_status"]["ICCID End"] = "FAIL"
        results["field_status"]["QTY"] = "FAIL"
    else:
        # No End ICCID provided? Fail if QTY > 500 (standard Outer usually has End)
        if label_batch_qty > 500:
            results["field_status"]["QTY"] = "FAIL"
            results["details"].append("Outer Label requires both Start and End ICCIDs for large quantities")
        else:
            results["field_status"]["QTY"] = "PASS"
            results["field_status"]["ICCID End"] = "PASS"

    if ean and ean != scm_ean:
        results["field_status"]["EAN"] = "FAIL"
        results["details"].append(f"Outer EAN Mismatch: Label={ean}, SCM={scm_ean}")
    
    if po and po != scm_po:
        results["field_status"]["PO"] = "FAIL"
        results["details"].append(f"Outer PO Mismatch: Label={po}, SCM={scm_po}")

    # 6. MSN/MSC/PID Logic Validation for Outer batch (against Master SCM Record)
    # Reverted to SCM SKUCODE for MSN/MSC logic validation
    # Use SCM values as priority for constructing expected MSN/PID, fall back to scanned only if SCM is empty
    logic_sku = scm_ean if scm_ean else scm_sku if scm_sku else ean
    logic_po = scm_po if scm_po else po

    msn = str(label_data.get("MSN", "")).strip()
    msc = str(label_data.get("MSC", "")).strip()
    pid = str(label_data.get("PID", "")).strip()

    if msn:
        # User Request: MSN counter increases every 500 Globally
        # For a 5000 label, allow any of the 10 block counters in the batch (start to start+4500)
        valid_counters = []
        for i in range(1, 11):
            target_row = start_idx + (i-1)*500
            if target_row < len(scm_reader.records):
                block_num = (target_row // 500) + 1
                valid_counters.append(f"A{str(block_num).zfill(3)}")
        
        if msn[-4:] in valid_counters:
            # Matches one of the blocks in this range
            pass
        else:
            msn_block = (start_idx // 500) + 1
            expected_counter = f"A{str(msn_block).zfill(3)}"
            logic_msn = construct_msn(logic_sku, logic_po, expected_counter)
            
            # Logic check: If not in valid counters, flag it
            results["field_status"]["MSN"] = "FAIL"
            results["details"].append(f"Outer MSN Logic Mismatch: Scanned {msn[-4:]} not in valid blocks for this batch")
            results["status"] = "FAIL"

        if msn != scm_msn:
            # Still check against SCM record for the START row as baseline
            # Let's be lenient: if it matches logic for any block in the range, and SKU/PO/Prefix are correct, PASS.
            if any(msn == construct_msn(logic_sku, logic_po, c) for c in valid_counters):
                results["field_status"]["MSN"] = "PASS"
            else:
                results["field_status"]["MSN"] = "FAIL"
                results["details"].append(f"Outer MSN SCM Mismatch: Label={msn}, SCM expected range alignment")
                results["status"] = "FAIL"

    if msc:
        msc_counter = msc[-4:] if len(msc) >= 4 else "MC01"
        logic_msc = construct_msc(logic_sku, logic_po, msc_counter)
        if msc != logic_msc:
            results["field_status"]["MSC"] = "FAIL"
            results["details"].append(f"Outer MSC Logic Mismatch: Expected {logic_msc}")
            results["status"] = "FAIL"
        if msc != scm_msc:
            results["field_status"]["MSC"] = "FAIL"
            results["details"].append(f"Outer MSC SCM Mismatch: Label={msc}, SCM={scm_msc}")
            results["status"] = "FAIL"

    if pid:
        pid_res = validate_pid_field(pid, ean, scm_ean, po, scm_po)
        if pid_res["status"] == "FAIL":
            results["field_status"]["PID"] = "FAIL"
            results["details"].extend(pid_res["details"])
            results["status"] = "FAIL"

    # User Request: If production is less than 5000 (e.g. 500), only validate relevant blocks
    # Determine if there's a global continuity/count mismatch to propagate to sub-blocks
    global_count_fail = (actual_scm_gap != expected_qty)
    max_blocks = (actual_scm_gap + 499) // 500
    
    # Determine if there are missing records
    # When records are missing from the batch, we cannot determine which specific MSN block
    # the missing data belongs to. Therefore, we fail ALL MSN blocks from A002 onwards.
    missing_records = expected_qty - actual_scm_gap
    has_missing_records = missing_records > 0 and start_idx != -1

    total_msn_qty = 0
    for i in range(1, 11):
        msn_key = f"MSN{i}"
        label_msn = label_data.get(msn_key, "")
        
        # If this block index exceeds the production quantity, skip if empty
        if i > max_blocks:
            if not label_msn:
                continue
            # If scanned but shouldn't be there according to QTY, we'll still validate if present
        
        if not label_msn:
            if i <= max_blocks:
                # Missing a block that should have been there
                results["field_status"][msn_key] = "FAIL"
                results["details"].append(f"Missing mandatory sub-block {msn_key} for quantity {actual_scm_gap}")
            continue

        # Each MSN block represents 500 records
        total_msn_qty += 500

        # USER REQUEST: Check if this specific 500-record segment is complete
        # Calculate position for this block
        block_start_pos = start_idx + ((i-1) * 500)
        
        # Calculate how many complete 500-record blocks we have based on actual record count
        # If we have 4999 records, we have 9 complete blocks (4500) + 1 incomplete block (499)
        complete_blocks = actual_scm_gap // 500
        remaining_records = actual_scm_gap % 500
        
        # Check if this block is complete or incomplete
        # ALL blocks fail if there are missing records - we cannot determine which block is affected
        if i <= complete_blocks:
            # If there are missing records, flag subsequent blocks (i >= 2) as failed
            if has_missing_records and i >= 2:
                results["field_status"][msn_key] = "FAIL"
                results["details"].append(f"{msn_key}: Data Missing in Batch")
                results["status"] = "FAIL"
                continue
            # No missing records or is first block - get block for further validation
            block = scm_reader.get_block(block_start_pos, 500)
        elif i == complete_blocks + 1 and remaining_records > 0:
            # This block has partial records - fail
            results["field_status"][msn_key] = "FAIL"
            results["details"].append(f"{msn_key}: Data Missing in Batch")
            results["status"] = "FAIL"
            continue
        else:
            # This block has no records - fail
            results["field_status"][msn_key] = "FAIL"
            results["details"].append(f"{msn_key}: Data Missing in Batch")
            results["status"] = "FAIL"
            continue
        
        # SCM record for this specific sub-block start
        block_record = block[0]
        scm_msn = block_record.get("MSN", "")
        
        # Logic check (Use Sequential Counter A001-A010 for sub-blocks)
        counter = f"A{str(i).zfill(3)}"
        logic_msn = construct_msn(logic_sku, logic_po, counter)
        
        if label_msn != logic_msn:
            results["field_status"][msn_key] = "FAIL"
            results["details"].append(f"{msn_key} Logic Mismatch: Expected {logic_msn}")
            results["status"] = "FAIL"
        if label_msn and label_msn != scm_msn: # Fixed: changed elif to if and added status=FAIL
            results["field_status"][msn_key] = "FAIL"
            results["details"].append(f"{msn_key} SCM Mismatch at block {i}")
            results["status"] = "FAIL"
            
    # Remove redundant/repeated MSC check below for clarity
    # MSC Count Mismatch Logic
    if msc:
        msc_label_qty = label_batch_qty # Usually 5000
        # print(f"[MSC] Count Check: MSN_SUM={total_msn_qty}, SCM_GAP={actual_scm_gap}, Label_QTY={msc_label_qty}")
        
        if total_msn_qty != msc_label_qty or actual_scm_gap != msc_label_qty:
            results["field_status"]["MSC"] = "FAIL"
            missing = msc_label_qty - actual_scm_gap if actual_scm_gap < msc_label_qty else 0
            if missing > 0:
                results["details"].append(f"MSC: ICCID Present but {missing} Data Missing")
            else:
                results["details"].append(f"Count Mismatch: Sum MSN={total_msn_qty}, SCM Records={actual_scm_gap}, Label QTY={msc_label_qty}")
            results["status"] = "FAIL"

    # Circle Validation for Outer
    circle = str(label_data.get("Circle", label_data.get("CIRCLE", ""))).strip()
    scm_circle = scm_record.get("CIRCLE", "").strip() if scm_record else ""
    
    if gui_circle:
        gui_circle_mapped = clean_circle_name(gui_circle)
        circle_mapped = clean_circle_name(circle)
        scm_circle_mapped = clean_circle_name(scm_circle)
        
        if circle:
            is_circle_match = (circle_mapped == gui_circle_mapped)
            if profile_type and "ODA" in str(profile_type).upper() and circle_mapped == "GL":
                is_circle_match = True
                
            if not is_circle_match:
                results["field_status"]["Circle"] = "FAIL"
                results["field_status"]["CIRCLE"] = "FAIL"
                results["details"].append(f"Circle Mismatch (Outer): Scanned={circle}, Expected(GUI)={gui_circle}")
                results["status"] = "FAIL"
            else:
                results["field_status"]["Circle"] = "PASS"
                results["field_status"]["CIRCLE"] = "PASS"
        else:
            # Scanned circle is empty (outer barcode might not have circle tag). Check GUI circle against SCM circle instead!
            if scm_circle:
                if gui_circle_mapped != scm_circle_mapped:
                    results["field_status"]["Circle"] = "FAIL"
                    results["field_status"]["CIRCLE"] = "FAIL"
                    results["details"].append(f"Outer Circle Mismatch: GUI={gui_circle}, SCM={scm_circle}")
                    results["status"] = "FAIL"
                else:
                    results["field_status"]["Circle"] = "PASS"
                    results["field_status"]["CIRCLE"] = "PASS"
            else:
                # No SCM circle and no scanned circle -> default to PASS
                results["field_status"]["Circle"] = "PASS"
                results["field_status"]["CIRCLE"] = "PASS"
    elif circle:
        # GUI circle is empty/not provided but scanned circle has a value -> FAIL
        is_circle_ok = False
        if profile_type and "ODA" in str(profile_type).upper() and clean_circle_name(circle) == "GL":
            is_circle_ok = True
            
        if not is_circle_ok:
            results["field_status"]["Circle"] = "FAIL"
            results["field_status"]["CIRCLE"] = "FAIL"
            results["details"].append(f"Outer Circle Mismatch: Scanned circle '{circle}' but GUI circle is empty")
            results["status"] = "FAIL"
        else:
            results["field_status"]["Circle"] = "PASS"
            results["field_status"]["CIRCLE"] = "PASS"
    else:
        # Both empty -> PASS
        results["field_status"]["Circle"] = "PASS"
        results["field_status"]["CIRCLE"] = "PASS"

    # USER REQUEST: Propagate QTY/Continuity failures to MSN, MSC, and PID fields
    if results["field_status"].get("QTY") == "FAIL" or results["field_status"].get("ICCID End") == "FAIL":
        for k in ["MSC", "PID", "MSN"]:
            if label_data.get(k):
                results["field_status"][k] = "FAIL"
        results["status"] = "FAIL"

    if any(s == "FAIL" for s in results["field_status"].values()):
        results["status"] = "FAIL"
    
    return results
