"""
MNO File Validator - Excel report generation
"""

import os
import sys

# Add the modules path to sys.path
current_dir = os.path.dirname(__file__)
project_root = os.path.abspath(os.path.join(current_dir, '..', '..', '..'))
modules_path = os.path.join(project_root, 'modules')

if modules_path not in sys.path:
    sys.path.insert(0, modules_path)
    
import openpyxl
from pathlib import Path
from datetime import datetime
from typing import List, Dict
import re


class ExcelReportGenerator:
    """Handles Excel report generation for validation results"""
    
    def generate_excel_reports(self, excel_reports: List[Dict], parent_folder: str) -> Path:
        """Generate professional Excel reports for all batches"""
        if not excel_reports:
            raise ValueError("No validation data available for Excel reports")

        # Sort excel_reports by batch_number in ascending order
        try:
            sorted_reports = sorted(excel_reports, key=lambda x: int(x.get('batch_number', 0)))
        except (ValueError, TypeError):
            # If batch_number is not numeric, sort alphabetically
            sorted_reports = sorted(excel_reports, key=lambda x: str(x.get('batch_number', '')))
        
        # Get PO number from the first report to name the file
        po_number = None
        for report in excel_reports:
            po_num = report.get('po_number')
            if po_num:
                po_number = po_num
                break
        
        # Generate date string for filename
        date_str = datetime.now().strftime('%Y%m%d')
        
        if po_number:
            excel_filename = f"Bulk_Validation_{po_number}_{date_str}.xlsx"
        else:
            parent_name = Path(parent_folder).name  # Fallback to folder name
            excel_filename = f"Bulk_Validation_{parent_name}_{date_str}.xlsx"
        
        excel_path = Path(parent_folder) / excel_filename
        
        wb = openpyxl.Workbook()
        
        # Create Executive Summary sheet
        self._create_executive_summary(wb, sorted_reports)
        
        # Create Batch Details sheets
        self._create_batch_details(wb, sorted_reports)

        # Create Error Details sheet
        self._create_error_details(wb, sorted_reports)
        
        # Remove the default sheet if it exists and wasn't used
        if 'Sheet' in wb.sheetnames:
            wb.remove(wb['Sheet'])
            
        wb.save(excel_path)
        return excel_path

    
    def _create_executive_summary(self, wb, excel_reports: List[Dict]):
        """Create executive summary sheet with clickable batch numbers."""
        summary_data = []
        
        for report in excel_reports:
            # Count passed validations
            passed_count = sum(1 for result in report['validation_results'].values() if result[0])
            total_validations = len(report['validation_results'])
            
            summary_data.append({
                'Batch Number': report['batch_number'],
                'PO Number': report['po_number'],
                'SIM Quantity': report['sim_quantity'],
                'Overall Status': 'PASS' if report['all_passed'] else 'FAIL',
                'Passed Validations': passed_count,
                'Total Validations': total_validations,
            })
        
        if summary_data:
            worksheet = wb.create_sheet(title='Executive Summary')
            
            # Write headers
            headers = ['Batch Number', 'PO Number', 'SIM Quantity', 'Overall Status', 'Passed Validations', 'Total Validations']
            worksheet.append(headers)
            
            # Write data rows
            for row_idx, report_data in enumerate(summary_data, start=2):
                row_values = [report_data[h] for h in headers]
                worksheet.append(row_values)
                
                # Column A contains Batch Number
                cell = worksheet[f"A{row_idx}"]
                
                batch_number = report_data['Batch Number']
                sheet_name = f"Batch_{batch_number}"
                
                # Excel sheet name cannot exceed 31 characters
                if len(sheet_name) > 31:
                    sheet_name = sheet_name[:31]

                # Create internal hyperlink to the batch sheet
                cell.hyperlink = f"#{sheet_name}!A1"
                cell.style = "Hyperlink"

            # Auto-adjust columns width
            for column in worksheet.columns:
                max_length = 0
                column_letter = column[0].column_letter
                for cell in column:
                    try:
                        if cell.value is not None:
                            max_length = max(max_length, len(str(cell.value)))
                    except:
                        pass
                adjusted_width = (max_length + 2)
                worksheet.column_dimensions[column_letter].width = adjusted_width
        
    def _create_batch_details(self, wb, excel_reports: List[Dict]):
        """Create detailed batch sheets with grouped errors for all validation types"""
        for report in excel_reports:
            sheet_name = f"Batch_{report['batch_number']}"
            if len(sheet_name) > 31:
                sheet_name = sheet_name[:31]
            
            batch_data = []
            validation_results = report['validation_results']
            
            for validation_name, (success, message, errors) in validation_results.items():
                status = "PASS" if success else "FAIL"
                error_count = len(errors) if errors else (0 if success else 1)
                
                # Show grouped errors for ALL validation types
                if not success and errors:
                    # Analyze errors to determine if they're grouped
                    # Check if errors contain line range information
                    has_line_ranges = any("lines affected" in str(e).lower() or "line " in str(e).lower() for e in errors)
                    
                    if has_line_ranges:
                        # Errors are already grouped - show all unique error types
                        details = f"{message}\n\nGrouped Errors:\n"
                        details += "\n".join([f"• {error}" for error in errors])
                    else:
                        # Legacy format - show first 10 errors
                        if error_count <= 10:
                            all_errors = "\n".join([f"• {error}" for error in errors])
                            details = f"{message}\n\nAll Errors ({error_count}):\n{all_errors}"
                        else:
                            all_errors = "\n".join([f"• {error}" for error in errors])
                            details = f"{message}\n\nAll Errors ({error_count} total):\n{all_errors}"
                else:
                    details = message
                
                batch_data.append({
                    'Validation Step': self._format_validation_name(validation_name),
                    'Status': status,
                    'Error Count': error_count,
                    'Details': details
                })
            
            worksheet = wb.create_sheet(title=sheet_name)
            
            # Write headers
            headers = ['Validation Step', 'Status', 'Error Count', 'Details']
            worksheet.append(headers)
            
            # Write data rows
            for row_data in batch_data:
                worksheet.append([row_data[h] for h in headers])
            
            # Set specific column widths
            worksheet.column_dimensions['A'].width = 25
            worksheet.column_dimensions['B'].width = 12
            worksheet.column_dimensions['C'].width = 12
            worksheet.column_dimensions['D'].width = 80
            
            # Enable text wrapping for all cells
            for row in worksheet.iter_rows():
                for cell in row:
                    cell.alignment = openpyxl.styles.Alignment(
                        wrap_text=True,
                        vertical='top',
                        horizontal='left'
                    )
            
            # Set specific row heights for rows with errors
            for idx, row_data in enumerate(batch_data, start=2):
                if row_data['Error Count'] > 0:
                    error_count = row_data['Error Count']
                    base_height = 15
                    additional_height = min(error_count * 12, 150)
                    worksheet.row_dimensions[idx].height = base_height + additional_height
                else:
                    worksheet.row_dimensions[idx].height = 20
    
    def _create_error_details(self, wb, excel_reports: List[Dict]):
        """Create detailed error breakdown"""
        error_data = []
        
        for report in excel_reports:
            for validation_name, (success, message, errors) in report['validation_results'].items():
                if not success and errors:
                    for error in errors:
                        error_data.append({
                            'Batch Number': report['batch_number'],
                            'Validation Step': self._format_validation_name(validation_name),
                            'Error Type': self._classify_error_type(error),
                            'Error Message': error
                        })
        
        if error_data:
            worksheet = wb.create_sheet(title='Error Details')
            
            # Write headers
            headers = ['Batch Number', 'Validation Step', 'Error Type', 'Error Message']
            worksheet.append(headers)
            
            # Write data rows
            for row_data in error_data:
                worksheet.append([row_data[h] for h in headers])
    
    def _format_validation_name(self, validation_name: str) -> str:
        """Format validation name for display"""
        names = {
            'ORIG_TRIG': 'ORIG_TRIG Validation',
            'HEADER': 'Header Validation',
            'DATA_FIELD': 'Data Field Validation',
            'CNUM_QUANTITY': 'CNUM Quantity Check',
            'SCM_QUANTITY': 'SCM Quantity Check',
            'SCM_STRUCTURE': 'SCM Validation',
            'SIMODA': 'SIMODA Validation'
        }
        return names.get(validation_name, validation_name)
    
    def _classify_error_type(self, error: str) -> str:
        """Classify error type"""
        error_lower = error.lower()
        if 'mismatch' in error_lower:
            return 'Data Mismatch'
        elif 'missing' in error_lower:
            return 'Missing Data'
        elif 'invalid' in error_lower or 'failed' in error_lower:
            return 'Validation Failed'
        elif 'length' in error_lower:
            return 'Length Issue'
        else:
            return 'General Error'
    
    def _extract_line_number(self, error: str) -> str:
        """Extract line number from error message"""
        line_match = re.search(r'Line\s+(\d+)', error)
        return line_match.group(1) if line_match else 'N/A'