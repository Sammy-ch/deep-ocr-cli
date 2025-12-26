import os
import argparse
import sys
import json
import time
from dotenv import load_dotenv
import logging

try:
    import pytesseract
    from PIL import Image
    TESSERACT_AVAILABLE = True
except ImportError:
    TESSERACT_AVAILABLE = False

# Import OpenCV for advanced preprocessing
try:
    import cv2
    import numpy as np
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False

# Add current directory to path so imports work cleanly
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.client import LLMWhispererClient
from src.diagram_extractor import DiagramExtractor
from src.doc_generator import DocumentGenerator
from src.pdf_generator import PdfGenerator

# Configure Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler()]
)

def save_result(output_dir, filename, data):
    """Saves the API response to a JSON file."""
    os.makedirs(output_dir, exist_ok=True)
    base_name = os.path.splitext(filename)[0]
    output_path = os.path.join(output_dir, f"{base_name}_output.json")
    
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)
    
    logging.info(f"Saved result to: {output_path}")

    # Also save just the extracted text for convenience
    if 'extracted_text' in data:
        text_path = os.path.join(output_dir, f"{base_name}.txt")
        with open(text_path, 'w', encoding='utf-8') as f:
            f.write(data['extracted_text'])
        logging.info(f"Saved text to: {text_path}")
    elif isinstance(data, dict) and 'result_text' in data:
        # Webhook payload style or retrieve full response
        text_path = os.path.join(output_dir, f"{base_name}.txt")
        with open(text_path, 'w', encoding='utf-8') as f:
            f.write(data['result_text'])
        logging.info(f"Saved text to: {text_path}")

def preprocess_image_for_ocr(image_path):
    """
    Enhances image for OCR using OpenCV:
    1. Grayscale
    2. Rescaling (if too small)
    3. CLAHE (Contrast Limited Adaptive Histogram Equalization) for faded text
    4. Adaptive Thresholding
    """
    if not CV2_AVAILABLE:
        return None

    try:
        img = cv2.imread(image_path)
        if img is None:
            return None

        # 1. Convert to grayscale
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        # 2. Check resolution and resize if necessary
        height, width = gray.shape
        if height < 1000:
            scale = 2
            gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)

        # 3. Apply CLAHE (Contrast Limited Adaptive Histogram Equalization)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(gray)

        # 4. Adaptive Thresholding
        binary = cv2.adaptiveThreshold(
            enhanced, 255, 
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
            cv2.THRESH_BINARY, 
            11, 2
        )
        
        # Denoising
        denoised = cv2.fastNlMeansDenoising(binary, None, 10, 7, 21)
        
        return denoised

    except Exception as e:
        logging.warning(f"Image preprocessing failed: {e}. Falling back to standard method.")
        return None

def process_with_tesseract(source, args, save=True):
    """
    Processes a single file using local Tesseract OCR.
    """
    if not TESSERACT_AVAILABLE:
        logging.error("pytesseract or Pillow not installed. Please install them to use Tesseract engine.")
        return None

    try:
        logging.info(f"Processing with Tesseract: {source}")
        
        # Check if PDF
        if source.lower().endswith('.pdf'):
             logging.error("Tesseract engine currently supports images only (png, jpg, etc) in this CLI.")
             return None

        # Apply enhancement if faded-text flag is added (or always for tesseract if desired)
        # For now, let's keep it optional via logic or just always apply if CV2 is there
        processed_img_array = preprocess_image_for_ocr(source)
        
        if processed_img_array is not None:
            image = Image.fromarray(processed_img_array)
            logging.info("Applied enhancement for faded text.")
        else:
            image = Image.open(source)
        
        text = pytesseract.image_to_string(image)
        
        result = {
            "extracted_text": text,
            "engine": "tesseract"
        }
        
        if save:
            safe_filename = os.path.basename(source)
            save_result(args.output, safe_filename, result)
        return result
        
    except Exception as e:
        logging.error(f"Tesseract processing failed: {e}")
        return None

def process_with_diagram_extractor(source, args):
    """
    Processes a single file to extract diagrams.
    """
    try:
        logging.info(f"Extracting diagrams from: {source}")
        extractor = DiagramExtractor() 
        results = extractor.extract_diagrams(
            image_path=source,
            output_dir=args.output,
            include_caption=True,
            caption_position='below', 
            save_annotated=True,
            save_caption_text=True
        )
        
        formatted_text = ""
        for i, res in enumerate(results):
            caption = res.get('caption', {}).get('text', 'No caption')
            formatted_text += f"Diagram {i+1}: {caption}\n\n"

        return {
            "extracted_text": formatted_text,
            "diagrams": results,
            "engine": "diagram-extractor"
        }
    except Exception as e:
        logging.error(f"Diagram extraction failed: {e}")
        return None

def process_single_item(client, source, is_url, args, save=True):
    """
    Handles the workflow for a single file or URL.
    """
    if args.engine == "tesseract":
        return process_with_tesseract(source, args, save=save)

    if args.engine == "diagram-extractor":
        return process_with_diagram_extractor(source, args)

    try:
        logging.info(f"Initiating whisper for: {source}")
        
        if is_url:
            resp = client.whisper(url=source, mode=args.mode, output_mode=args.output_mode, pages_to_extract=args.pages)
        else:
            resp = client.whisper(file_path=source, mode=args.mode, output_mode=args.output_mode, pages_to_extract=args.pages)

        whisper_hash = resp.get("whisper_hash")
        if not whisper_hash:
            logging.error(f"Failed to get whisper_hash for {source}.")
            return None

        logging.info(f"Started. Whisper Hash: {whisper_hash}")

        # Polling Status
        while True:
            status_resp = client.whisper_status(whisper_hash)
            status = status_resp.get("status")
            
            if status == "processed":
                logging.info(f"Status: {status}. Retrieving result...")
                break
            elif status in ["processing_error", "validation_error", "error"]:
                logging.error(f"Processing failed with status: {status}")
                return None
            else:
                logging.info(f"Status: {status}. Waiting...")
                time.sleep(2)

        result = client.whisper_retrieve(whisper_hash, text_only=False)
        if save:
            save_result(args.output, os.path.basename(source) if not is_url else "url_input", result)
        return result

    except Exception as e:
        logging.error(f"Failed to process {source}: {e}")
        return None

def main():
    parser = argparse.ArgumentParser(description="Unstract LLM Whisperer CLI V2")
    parser.add_argument("input", nargs="?", help="Path to image, directory, or URL")
    parser.add_argument("--output", "-o", default="./output", help="Output directory")
    parser.add_argument("--mode", default="form", choices=["form", "native_text", "low_cost", "high_quality"], help="Whisper mode")
    parser.add_argument("--output-mode", default="layout_preserving", choices=["layout_preserving", "text"], help="Whisper output mode")
    parser.add_argument("--pages", help="Pages to extract")
    parser.add_argument("--url-input", action="store_true", help="Input is a URL")
    parser.add_argument("--engine", default="llm-whisperer", choices=["llm-whisperer", "tesseract", "diagram-extractor"])
    parser.add_argument("--consolidate", action="store_true", help="Single combined file")
    parser.add_argument("--output-format", default="docx", choices=["docx", "pdf"])
    parser.add_argument("--no-save", action="store_true", help="No individual JSON/TXT files")
    parser.add_argument("--start-index", type=int, default=1, help="Start processing from this image index (default: 1)")
    
    args = parser.parse_args()
    load_dotenv()
    api_key = os.getenv("LLM_WHISPERER_API_KEY")

    client = None
    if args.engine == "llm-whisperer":
        client = LLMWhispererClient(api_key)

    if not args.input:
        parser.print_help()
        sys.exit(1)

    doc_gen = None
    if args.consolidate:
        if args.output_format == "pdf":
            doc_gen = PdfGenerator()
            doc_gen.create_title_page("Consolidated Extraction Report", f"Source: {args.input}")
        else:
            doc_gen = DocumentGenerator()

    save_individual = not args.no_save
    os.makedirs(args.output, exist_ok=True)

    if args.url_input:
        res = process_single_item(client, args.input, True, args, save_individual)
        if res and doc_gen:
            doc_gen.add_entry("img1", res.get('extracted_text') or res.get('result_text') or "")
    else:
        if os.path.isfile(args.input):
            res = process_single_item(client, args.input, False, args, save_individual)
            if res:
                text = res.get('extracted_text') or res.get('result_text') or ""
                if doc_gen: doc_gen.add_entry("img1", text, args.input)
                elif args.output_format == "pdf":
                    gen = PdfGenerator()
                    # For individual files, we can still add a minimal title or just the entry
                    gen.add_entry("Extracted Content", text, args.input)
                    gen.save(os.path.join(args.output, "img1.pdf"))
        elif os.path.isdir(args.input):
            exts = ('.png', '.jpg', '.jpeg', '.pdf', '.tiff', '.bmp')
            files = sorted([os.path.join(args.input, f) for f in os.listdir(args.input) if f.lower().endswith(exts)])
            logging.info(f"Found {len(files)} file(s).")
            for i, f in enumerate(files):
                current_index = i + 1
                if current_index < args.start_index:
                    continue
                
                res = process_single_item(client, f, False, args, save_individual)
                if res:
                    text = res.get('extracted_text') or res.get('result_text') or ""
                    tag = f"img{current_index}"
                    if doc_gen: doc_gen.add_entry(tag, text, f)
                    elif args.output_format == "pdf":
                        gen = PdfGenerator()
                        gen.add_entry(f"Extracted Content - {os.path.basename(f)}", text, f)
                        gen.save(os.path.join(args.output, f"{tag}.pdf"))
                        logging.info(f"Individual PDF saved to: {os.path.join(args.output, f'{tag}.pdf')}")

    if doc_gen:
        ext = args.output_format
        output_path = os.path.join(args.output, f"consolidated_output.{ext}")
        doc_gen.save(output_path)
        logging.info(f"Saved: {output_path}")

if __name__ == "__main__":
    main()
