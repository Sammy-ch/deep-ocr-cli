import cv2
import numpy as np
import os
from pathlib import Path
try:
    import pytesseract
    from pytesseract import Output
    TESSERACT_AVAILABLE = True
except ImportError:
    TESSERACT_AVAILABLE = False
    print("Warning: pytesseract not installed. Install with: pip install pytesseract")
    print("Also ensure Tesseract OCR is installed on your system.")

class DiagramExtractor:
    def __init__(self, min_diagram_area=10000, aspect_ratio_range=(0.3, 3.0),
                 tesseract_config='--psm 6', languages='eng'):
        """
        Initialize the diagram extractor.
        
        Args:
            min_diagram_area: Minimum area in pixels for a valid diagram
            aspect_ratio_range: (min, max) aspect ratio for valid diagrams
            tesseract_config: Tesseract configuration string
                             --psm 6: Assume a single uniform block of text
                             --psm 11: Sparse text. Find as much text as possible
            languages: Languages for OCR (e.g., 'eng', 'fra', 'deu', 'spa', 'chi_sim', 'ara')
                      Combine multiple: 'eng+fra+deu'
        """
        self.min_diagram_area = min_diagram_area
        self.aspect_ratio_range = aspect_ratio_range
        self.tesseract_config = tesseract_config
        self.languages = languages
        
        if not TESSERACT_AVAILABLE:
            print("Warning: Tesseract features will be disabled")
        else:
            # Check available languages
            try:
                available_langs = pytesseract.get_languages()
                print(f"Available Tesseract languages: {', '.join(available_langs)}")
                
                # Verify requested languages are available
                requested_langs = languages.split('+')
                for lang in requested_langs:
                    if lang not in available_langs:
                        print(f"Warning: Language '{lang}' not installed. Using 'eng' as fallback.")
                        self.languages = 'eng'
                        break
            except:
                print("Could not check available languages. Proceeding with default.")
        
        # Enhanced caption pattern matching for multiple languages
        self.caption_patterns = {
            'eng': ['fig', 'figure', 'diagram', 'image', 'illustration', 'chart', 'graph', 'table'],
            'fra': ['fig', 'figure', 'diagramme', 'image', 'illustration', 'graphique', 'tableau'],
            'deu': ['abb', 'abbildung', 'diagramm', 'bild', 'grafik', 'tabelle'],
            'spa': ['fig', 'figura', 'diagrama', 'imagen', 'ilustración', 'gráfico', 'tabla'],
            'ita': ['fig', 'figura', 'diagramma', 'immagine', 'illustrazione', 'grafico', 'tabella'],
            'por': ['fig', 'figura', 'diagrama', 'imagem', 'ilustração', 'gráfico', 'tabela'],
            'chi_sim': ['图', '图片', '图像', '示意图', '图表'],
            'chi_tra': ['圖', '圖片', '圖像', '示意圖', '圖表'],
            'jpn': ['図', '図表', '画像', 'イラスト', 'チャート'],
            'ara': ['شكل', 'صورة', 'رسم', 'مخطط', 'جدول'],
            'rus': ['рис', 'рисунок', 'диаграмма', 'изображение', 'график', 'таблица']
        }
        
    def preprocess_image(self, img):
        """Preprocess image for better contour detection."""
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # Apply bilateral filter to reduce noise while keeping edges sharp
        blurred = cv2.bilateralFilter(gray, 9, 75, 75)
        
        # Adaptive thresholding
        binary = cv2.adaptiveThreshold(blurred, 255,
                                       cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                       cv2.THRESH_BINARY_INV, 11, 2)
        
        # Morphological operations to connect nearby elements
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel, iterations=2)
        binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel, iterations=1)
        
        return binary
    
    def find_diagrams(self, img, binary):
        """Find diagram regions in the image."""
        # Find contours
        contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, 
                                       cv2.CHAIN_APPROX_SIMPLE)
        
        diagrams = []
        
        for contour in contours:
            area = cv2.contourArea(contour)
            x, y, w, h = cv2.boundingRect(contour)
            aspect_ratio = w / float(h)
            
            # Filter based on size and aspect ratio
            if (area > self.min_diagram_area and 
                self.aspect_ratio_range[0] < aspect_ratio < self.aspect_ratio_range[1]):
                
                # Calculate density (how filled the bounding box is)
                density = area / (w * h)
                
                # Diagrams typically have moderate density (not too sparse, not too filled)
                if 0.1 < density < 0.9:
                    diagrams.append({
                        'x': x, 'y': y, 'w': w, 'h': h,
                        'area': area, 'contour': contour,
                        'density': density
                    })
        
        # Sort by position (top to bottom, left to right)
        diagrams.sort(key=lambda d: (d['y'], d['x']))
        
        return diagrams
    
    def extract_text_ocr(self, img_region):
        """
        Extract text from image region using Tesseract OCR.
        
        Args:
            img_region: Image region to extract text from
            
        Returns:
            Dictionary with extracted text and confidence
        """
        if not TESSERACT_AVAILABLE:
            return {'text': '', 'confidence': 0, 'words': []}
        
        try:
            # Convert to grayscale if needed
            if len(img_region.shape) == 3:
                gray = cv2.cvtColor(img_region, cv2.COLOR_BGR2GRAY)
            else:
                gray = img_region
            
            # Enhance text for better OCR
            # Resize if image is too small (improves OCR accuracy)
            height, width = gray.shape[:2]
            if height < 100:
                scale = 100 / height
                gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
            
            # Apply thresholding
            _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            
            # Denoise
            denoised = cv2.fastNlMeansDenoising(binary, None, 10, 7, 21)
            
            # Build Tesseract config with language support
            config = f'{self.tesseract_config} -l {self.languages}'
            
            # Get detailed OCR data
            ocr_data = pytesseract.image_to_data(denoised, config=config,
                                                 output_type=Output.DICT)
            
            # Extract text and filter by confidence
            words = []
            text_parts = []
            
            for i in range(len(ocr_data['text'])):
                conf = int(ocr_data['conf'][i])
                text = ocr_data['text'][i].strip()
                
                if conf > 30 and text:  # Only include reasonably confident detections
                    words.append({
                        'text': text,
                        'confidence': conf,
                        'bbox': (ocr_data['left'][i], ocr_data['top'][i],
                                ocr_data['width'][i], ocr_data['height'][i])
                    })
                    text_parts.append(text)
            
            full_text = ' '.join(text_parts)
            avg_confidence = np.mean([w['confidence'] for w in words]) if words else 0
            
            return {
                'text': full_text,
                'confidence': avg_confidence,
                'words': words
            }
            
        except Exception as e:
            print(f"OCR Error: {e}")
            return {'text': '', 'confidence': 0, 'words': []}
    
    def detect_figure_caption(self, img, diagram_info, search_range=150):
        """
        Detect and extract figure caption using OCR with improved analysis.
        
        Args:
            img: Original image
            diagram_info: Dictionary with diagram coordinates
            search_range: Pixels to search above and below diagram
            
        Returns:
            Dictionary with caption text and location
        """
        x, y, w, h = diagram_info['x'], diagram_info['y'], diagram_info['w'], diagram_info['h']
        
        caption_results = {'above': None, 'below': None}
        
        # Search above the diagram
        y_start = max(0, y - search_range)
        y_end = y
        if y_end > y_start:
            caption_region_above = img[y_start:y_end, x:x+w]
            ocr_above = self.extract_text_ocr(caption_region_above)
            
            # Check if it looks like a figure caption
            if self._is_figure_caption(ocr_above['text']):
                structure = self.detect_caption_structure(ocr_above['text'])
                caption_results['above'] = {
                    'text': ocr_above['text'],
                    'confidence': ocr_above['confidence'],
                    'bbox': (x, y_start, w, y_end - y_start),
                    'words': ocr_above['words'],
                    'structure': structure
                }
        
        # Search below the diagram
        y_start_below = y + h
        y_end_below = min(img.shape[0], y + h + search_range)
        if y_end_below > y_start_below:
            caption_region_below = img[y_start_below:y_end_below, x:x+w]
            ocr_below = self.extract_text_ocr(caption_region_below)
            
            if self._is_figure_caption(ocr_below['text']):
                structure = self.detect_caption_structure(ocr_below['text'])
                caption_results['below'] = {
                    'text': ocr_below['text'],
                    'confidence': ocr_below['confidence'],
                    'bbox': (x, y_start_below, w, y_end_below - y_start_below),
                    'words': ocr_below['words'],
                    'structure': structure
                }
        
        return caption_results
    
    def _is_figure_caption(self, text):
        """Check if text looks like a figure caption using multilingual patterns."""
        if not text:
            return False
        
        text_lower = text.lower()
        
        # Get patterns for active languages
        active_langs = self.languages.split('+')
        all_patterns = []
        
        for lang in active_langs:
            if lang in self.caption_patterns:
                all_patterns.extend(self.caption_patterns[lang])
        
        # If no specific patterns found, use English as fallback
        if not all_patterns:
            all_patterns = self.caption_patterns['eng']
        
        # Check for caption keywords
        for keyword in all_patterns:
            if keyword in text_lower:
                return True
        
        # Additional check: contains numbers (often in captions like "Fig. 2")
        import re
        if re.search(r'\d+', text):
            # Check if number is near caption keywords
            for keyword in all_patterns[:3]:  # Check first few patterns
                if keyword in text_lower:
                    return True
        
        return False
    
    def detect_caption_structure(self, text):
        """
        Analyze caption structure to extract figure number and description.
        
        Returns:
            Dictionary with figure_number, description, and type
        """
        import re
        
        result = {
            'figure_number': None,
            'description': text,
            'type': 'unknown'
        }
        
        if not text:
            return result
        
        # Pattern for figure references (works across languages)
        # Matches: "Fig 2", "Figure 3.", "FIG. 1", "图 2", "Abb. 5", etc.
        patterns = [
            r'(?:fig|figure|diagram|image|abb|abbildung|figura|图|図|شكل|рис)[.\s]*(\d+)',
            r'(?:table|tableau|tabelle|tabla|表|таблица)[.\s]*(\d+)',
            r'(?:chart|graph|graphique|grafik|gráfico|グラフ)[.\s]*(\d+)'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                result['figure_number'] = match.group(1)
                # Extract description after the figure reference
                desc_start = match.end()
                result['description'] = text[desc_start:].strip(' .:,-')
                
                # Determine type
                match_text = match.group(0).lower()
                if any(t in match_text for t in ['table', 'tableau', 'tabelle', 'tabla', '表', 'таблица']):
                    result['type'] = 'table'
                elif any(t in match_text for t in ['chart', 'graph', 'graphique', 'grafik', 'gráfico']):
                    result['type'] = 'chart'
                else:
                    result['type'] = 'figure'
                break
        
        return result
    
    def find_caption(self, img, diagram_info, search_range=150):
        """
        Find figure caption near the diagram.
        
        Args:
            img: Original image
            diagram_info: Dictionary with diagram coordinates
            search_range: Pixels to search above and below diagram
        """
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        x, y, w, h = diagram_info['x'], diagram_info['y'], diagram_info['w'], diagram_info['h']
        
        # Search above the diagram
        y_start = max(0, y - search_range)
        y_end = y
        caption_region_above = gray[y_start:y_end, x:x+w]
        
        # Search below the diagram
        y_start_below = y + h
        y_end_below = min(img.shape[0], y + h + search_range)
        caption_region_below = gray[y_start_below:y_end_below, x:x+w]
        
        # Use OCR if available
        if TESSERACT_AVAILABLE:
            caption_data = self.detect_figure_caption(img, diagram_info, search_range)
            caption_info = {
                'above': (max(0, y - search_range), y),
                'below': (y + h, min(img.shape[0], y + h + search_range)),
                'ocr': caption_data
            }
        else:
            caption_info = {
                'above': (max(0, y - search_range), y),
                'below': (y + h, min(img.shape[0], y + h + search_range))
            }
        
        return caption_info
    
    def extract_with_caption(self, img, diagram_info, include_caption=True, 
                           caption_position='below', padding=20):
        """
        Extract diagram with or without caption.
        
        Args:
            img: Original image
            diagram_info: Dictionary with diagram coordinates
            include_caption: Whether to include the caption
            caption_position: 'above', 'below', or 'both'
            padding: Extra padding around the extraction
        """
        x, y, w, h = diagram_info['x'], diagram_info['y'], diagram_info['w'], diagram_info['h']
        
        if include_caption:
            caption_info = self.find_caption(img, diagram_info)
            
            if caption_position == 'above':
                y1 = caption_info['above'][0]
                y2 = y + h
            elif caption_position == 'below':
                y1 = y
                y2 = caption_info['below'][1]
            else:  # both
                y1 = caption_info['above'][0]
                y2 = caption_info['below'][1]
        else:
            y1 = y
            y2 = y + h
        
        # Add padding
        y1 = max(0, y1 - padding)
        y2 = min(img.shape[0], y2 + padding)
        x1 = max(0, x - padding)
        x2 = min(img.shape[1], x + w + padding)
        
        extracted = img[y1:y2, x1:x2]
        
        return extracted, (x1, y1, x2, y2)
    
    def extract_diagrams(self, image_path, output_dir='extracted_diagrams', 
                        include_caption=True, caption_position='below',
                        save_annotated=True, save_caption_text=True):
        """
        Main method to extract all diagrams from an image.
        
        Args:
            image_path: Path to input image
            output_dir: Directory to save extracted diagrams
            include_caption: Whether to include captions
            caption_position: Where to look for captions ('above', 'below', 'both')
            save_annotated: Save an annotated version showing detected regions
            save_caption_text: Save caption text to a separate file
        """
        # Create output directory
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        
        # Read image
        img = cv2.imread(image_path)
        if img is None:
            raise ValueError(f"Could not read image: {image_path}")
        
        # Preprocess
        binary = self.preprocess_image(img)
        
        # Find diagrams
        diagrams = self.find_diagrams(img, binary)
        
        print(f"Found {len(diagrams)} potential diagram(s)")
        
        # Create annotated image
        if save_annotated:
            annotated = img.copy()
        
        extracted_diagrams = []
        
        for i, diagram_info in enumerate(diagrams):
            # Get caption info (includes OCR if available)
            caption_info = self.find_caption(img, diagram_info)
            
            # Extract diagram
            extracted, coords = self.extract_with_caption(
                img, diagram_info, include_caption, caption_position
            )
            
            # Save extracted diagram
            base_name = Path(image_path).stem
            output_path = os.path.join(output_dir, f'{base_name}_diagram_{i+1}.png')
            cv2.imwrite(output_path, extracted)
            
            diagram_data = {
                'index': i + 1,
                'path': output_path,
                'coords': coords,
                'size': (diagram_info['w'], diagram_info['h']),
                'area': diagram_info['area']
            }
            
            # Process OCR results if available
            if TESSERACT_AVAILABLE and 'ocr' in caption_info:
                ocr_data = caption_info['ocr']
                caption_text = None
                caption_confidence = 0
                
                # Determine which caption to use based on position preference
                if caption_position == 'above' and ocr_data['above']:
                    caption_text = ocr_data['above']['text']
                    caption_confidence = ocr_data['above']['confidence']
                elif caption_position == 'below' and ocr_data['below']:
                    caption_text = ocr_data['below']['text']
                    caption_confidence = ocr_data['below']['confidence']
                elif caption_position == 'both':
                    # Combine both captions
                    captions = []
                    if ocr_data['above']:
                        captions.append(ocr_data['above']['text'])
                    if ocr_data['below']:
                        captions.append(ocr_data['below']['text'])
                    caption_text = ' '.join(captions)
                    # Average confidence
                    confs = [c['confidence'] for c in [ocr_data['above'], ocr_data['below']] if c]
                    caption_confidence = np.mean(confs) if confs else 0
                
                diagram_data['caption'] = {
                    'text': caption_text,
                    'confidence': caption_confidence
                }
                
                # Save caption text to file
                if save_caption_text and caption_text:
                    caption_file = os.path.join(output_dir, f'{base_name}_diagram_{i+1}_caption.txt')
                    with open(caption_file, 'w', encoding='utf-8') as f:
                        f.write(f"Figure {i+1} Caption:\n")
                        f.write(f"{caption_text}\n\n")
                        f.write(f"OCR Confidence: {caption_confidence:.2f}%")
                        
                        # Add structured caption info
                        caption_data = None
                        if caption_position == 'below' and ocr_data['below']:
                            caption_data = ocr_data['below']
                        elif caption_position == 'above' and ocr_data['above']:
                            caption_data = ocr_data['above']
                        
                        if caption_data and 'structure' in caption_data:
                            structure = caption_data['structure']
                            f.write(f"\n\nStructured Information:\n")
                            if structure['figure_number']:
                                f.write(f"  Figure Number: {structure['figure_number']}\n")
                            f.write(f"  Type: {structure['type']}\n")
                            if structure['description']:
                                f.write(f"  Description: {structure['description']}\n")
                    
                    # Print structured info
                    if caption_data and 'structure' in caption_data:
                        structure = caption_data['structure']
                        print(f"  Caption: {caption_text}")
                        print(f"  Type: {structure['type']}, Number: {structure.get('figure_number', 'N/A')}")
                        print(f"  Confidence: {caption_confidence:.2f}%")
                    else:
                        print(f"  Caption: {caption_text}")
                        print(f"  Confidence: {caption_confidence:.2f}%")
            
            extracted_diagrams.append(diagram_data)
            
            print(f"Saved diagram {i+1}: {output_path}")
            print(f"  Size: {diagram_info['w']}x{diagram_info['h']} pixels")
            print(f"  Location: ({diagram_info['x']}, {diagram_info['y']})")
            
            # Annotate
            if save_annotated:
                x1, y1, x2, y2 = coords
                cv2.rectangle(annotated, (x1, y1), (x2, y2), (0, 255, 0), 3)
                
                # Add label
                label = f'Fig {i+1}'
                if TESSERACT_AVAILABLE and diagram_data.get('caption') and diagram_data['caption']['text']:
                    # Truncate caption for display
                    caption_preview = diagram_data['caption']['text'][:30]
                    if len(diagram_data['caption']['text']) > 30:
                        caption_preview += '...'
                    label += f': {caption_preview}'
                
                cv2.putText(annotated, label, (x1, y1-10),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        
        # Save annotated image
        if save_annotated and len(diagrams) > 0:
            annotated_path = os.path.join(output_dir, f'{base_name}_annotated.png')
            cv2.imwrite(annotated_path, annotated)
            print(f"\nSaved annotated image: {annotated_path}")
        
        # Save summary with all captions
        if save_caption_text and TESSERACT_AVAILABLE and extracted_diagrams:
            summary_file = os.path.join(output_dir, f'{base_name}_captions_summary.txt')
            with open(summary_file, 'w', encoding='utf-8') as f:
                f.write(f"Extracted Diagrams Summary\n")
                f.write(f"Language(s): {self.languages}\n")
                f.write(f"{ '='*60}\n\n")
                for diag in extracted_diagrams:
                    f.write(f"Diagram {diag['index']}:\n")
                    f.write(f"  File: {diag['path']}\n")
                    f.write(f"  Size: {diag['size'][0]}x{diag['size'][1]} pixels\n")
                    if 'caption' in diag and diag['caption']['text']:
                        f.write(f"  Caption: {diag['caption']['text']}\n")
                        f.write(f"  Confidence: {diag['caption']['confidence']:.2f}%")
                        
                        # Add structured info if available
                        if 'structure' in diag['caption']:
                            struct = diag['caption']['structure']
                            f.write(f"\n  Type: {struct['type']}\n")
                            if struct['figure_number']:
                                f.write(f"  Figure Number: {struct['figure_number']}\n")
                            if struct['description']:
                                f.write(f"  Description: {struct['description']}\n")
                    f.write(f"\n")
            print(f"Saved captions summary: {summary_file}")
        
        return extracted_diagrams
