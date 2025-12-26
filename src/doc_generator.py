from docx import Document
from docx.shared import Inches
import os

class DocumentGenerator:
    def __init__(self):
        self.document = Document()
        self.document.add_heading('Extracted Content', 0)

    def add_entry(self, tag, text, image_path=None):
        """
        Adds a new section to the document for a processed image.
        
        Args:
            tag (str): The heading/tag for this entry (e.g., "Image 1").
            text (str): The extracted text content.
            image_path (str, optional): Path to the image file to include a visual reference.
        """
        self.document.add_heading(tag, level=1)
        
        if image_path and os.path.exists(image_path):
            try:
                # Add image, constraining width to fit page
                self.document.add_picture(image_path, width=Inches(5.0))
            except Exception as e:
                # Fallback if image format not supported by python-docx or other error
                self.document.add_paragraph(f"[Image could not be embedded: {e}]")
        
        if text:
            self.document.add_paragraph(text)
        else:
            self.document.add_paragraph("[No text extracted]")
            
        # Add a visual separator or just space
        self.document.add_paragraph()
        self.document.add_paragraph("-" * 20)
        self.document.add_paragraph()

    def save(self, output_path):
        self.document.save(output_path)
