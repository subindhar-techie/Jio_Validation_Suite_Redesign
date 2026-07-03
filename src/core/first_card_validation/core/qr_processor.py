import os
import sys
import re
import xml.etree.ElementTree as ET
import concurrent.futures
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

# --- Logging Setup ---
def log_debug(msg):
    try:
        log_path = os.path.join(os.path.expanduser("~"), "barcode_scanner.log")
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(f"{msg}\n")
    except:
        pass
    print(msg)

log_debug("--- NEW SCAN SESSION ---")

# --- Environment Setup for pyzbar DLLs ---
if getattr(sys, 'frozen', False):
    base_path = sys._MEIPASS
    # Try multiple common locations
    dll_dirs = [
        base_path,
        os.path.join(base_path, 'pyzbar'),
    ]
    for d in dll_dirs:
        if os.path.exists(d):
            os.environ['PATH'] = d + os.pathsep + os.environ['PATH']
            if hasattr(os, 'add_dll_directory'):
                try:
                    os.add_dll_directory(d)
                except:
                    pass
            log_debug(f"DEBUG: Added DLL path: {d}")
            log_debug(f"DEBUG: Files in {d}: {os.listdir(d)}")

try:
    from pyzbar import pyzbar
    log_debug("DEBUG: pyzbar successfully imported")
except Exception as e:
    log_debug(f"DEBUG: pyzbar import failed: {e}")
    pyzbar = None

def clean_xml_string(xml_str):
    # Fix malformed XML: <VALUE</TAG> -> <TAG>VALUE</TAG>
    # Example: <URT00001234871A001</MSN1> -> <MSN1>URT00001234871A001</MSN1>
    xml_str = re.sub(r'<([^<>]+)</(\w+)>', r'<\2>\1</\2>', xml_str)
    
    xml_str = re.sub(r'<(/?)(\w+)\s+(\w+)>', r'<\1\2_\3>', xml_str)
    xml_str = re.sub(r'<\?xml.*?\?>', '', xml_str)
    xml_str = re.sub(r'<!--.*?-->', '', xml_str)
    xml_str = xml_str.strip()
    return f"<root>{xml_str}</root>"

def apply_gamma_pil(img_gray, gamma):
    try:
        invGamma = 1.0 / gamma
        lut = [int(((i / 255.0) ** invGamma) * 255) for i in range(256)]
        return img_gray.point(lut)
    except:
        return img_gray

def try_decode(pil_img, pyzbar_lib):
    results = set()
    if pyzbar_lib:
        try:
            barcodes = pyzbar_lib.decode(pil_img)
            for b in barcodes:
                data = b.data.decode('utf-8', errors='ignore')
                if data:
                    results.add(data)
        except Exception as e:
            log_debug(f"pyzbar decode error: {e}")
    return results

def process_qr_code_wbiot(image_path):
    """
    Robust barcode and QR code processor for WBIOT/NBIOT using pure PIL/Pillow.
    Bypasses cv2 and numpy to maintain lightweight package size.
    """
    try:
        # Load image via PIL
        if not os.path.exists(image_path):
            log_debug(f"Image not found: {image_path}")
            return {}
        img = Image.open(image_path)
    except Exception as e:
        log_debug(f"Error loading image: {image_path}, error: {e}")
        return {}

    # Convert to grayscale
    gray = img.convert('L')
    w, h = gray.size

    # Preprocessing Variants Dictionary using PIL
    methods = {
        "Grayscale": gray,
    }
    
    # 1. Sharpened variant
    try:
        sharpener = ImageEnhance.Sharpness(gray)
        methods["Sharpened"] = sharpener.enhance(2.0)
    except Exception as e:
        log_debug(f"Sharpen fail: {e}")

    # 2. Equalized/Enhanced contrast variant (alternative to CLAHE)
    try:
        methods["Equalized"] = ImageOps.equalize(gray)
    except Exception as e:
        log_debug(f"Equalize fail: {e}")

    # 3. Simple thresholding variants (alternative to Otsu)
    try:
        methods["Thresh_127"] = gray.point(lambda p: 255 if p > 127 else 0)
        methods["Thresh_100"] = gray.point(lambda p: 255 if p > 100 else 0)
        methods["Thresh_150"] = gray.point(lambda p: 255 if p > 150 else 0)
    except Exception as e:
        log_debug(f"Threshold fail: {e}")

    # 4. Gamma variants
    try:
        methods["Gamma_0.5"] = apply_gamma_pil(gray, 0.5)
        methods["Gamma_0.8"] = apply_gamma_pil(gray, 0.8)
        methods["Gamma_1.3"] = apply_gamma_pil(gray, 1.3)
        methods["Gamma_1.8"] = apply_gamma_pil(gray, 1.8)
    except Exception as e:
        log_debug(f"Gamma fail: {e}")

    # 5. Resolution Resizing Variants
    try:
        # Check resample method
        resample_mode = Image.Resampling.LANCZOS if hasattr(Image, "Resampling") else Image.LANCZOS
        if w > 2000 or h > 2000:
            methods["Downscaled"] = gray.resize((w // 2, h // 2), resample_mode)
        if w < 1200 or h < 1200:
            methods["Upscaled_3x"] = gray.resize((w * 3, h * 3), resample_mode)
        if w < 800 or h < 800:
            methods["Upscaled_2x"] = gray.resize((w * 2, h * 2), resample_mode)
    except Exception as e:
        log_debug(f"Resizing fail: {e}")

    all_raw_barcodes = set()

    # Parallel Execution of Preprocessing & Decoding
    with concurrent.futures.ThreadPoolExecutor() as executor:
        future_to_method = {
            executor.submit(try_decode, img_variant, pyzbar): name
            for name, img_variant in methods.items()
        }
        for future in concurrent.futures.as_completed(future_to_method):
            name = future_to_method[future]
            try:
                decoded_data = future.result()
                if decoded_data:
                    log_debug(f"DEBUG: {name} found {len(decoded_data)} barcodes")
                    all_raw_barcodes.update(decoded_data)
            except Exception as exc:
                log_debug(f"DEBUG: Method {name} generated an exception: {exc}")

    # Build final results dict
    all_results = {}
    if all_raw_barcodes:
        raw_list = list(all_raw_barcodes)
        all_results["RAW_BARCODES"] = raw_list
        all_results["BARCODE_DATA"] = ", ".join(raw_list)

        # Parse XML barcodes to populating structured tag entries
        for data in raw_list:
            if '<' in data and '>' in data:
                try:
                    xml_data = clean_xml_string(data)
                    log_debug(f"CLEANED XML: {xml_data[:200]}...")
                    root = ET.fromstring(xml_data)
                    tag_entry = {}
                    for child in root:
                        tag_name = child.tag.upper()
                        tag_val = child.text if child.text else ""
                        tag_entry[tag_name] = tag_val
                        all_results[tag_name] = tag_val
                    
                    if "BARCODE_TAGS" not in all_results:
                        all_results["BARCODE_TAGS"] = []
                    all_results["BARCODE_TAGS"].append(tag_entry)
                except ET.ParseError:
                    pass

        return all_results

    log_debug(f"FAIL: No barcode or QR code found in image: {image_path}")
    return {}

def process_qr_code_mob(image_path):
    """Fallback for MOB logic if needed, but WBIOT is the primary target now"""
    return process_qr_code_wbiot(image_path)
