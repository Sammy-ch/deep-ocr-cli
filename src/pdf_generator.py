from fpdf import FPDF
import os
from datetime import datetime

from fpdf import FPDF
import os
from datetime import datetime

class PdfGenerator(FPDF):
    def __init__(self):
        super().__init__()
        self.set_auto_page_break(auto=True, margin=20)
        self.set_margins(left=20, top=25, right=20)
        self.set_font("Helvetica", size=11)
        self._title_added = False
        # Professional Color Palette
        self.primary_color = (41, 128, 185)    # Professional Blue
        self.secondary_color = (44, 62, 80)    # Dark Slate
        self.accent_color = (236, 240, 241)    # Light Gray
        self.text_color = (33, 37, 41)         # Near Black

    def header(self):
        if self.page_no() > 1:
            # Header line
            self.set_draw_color(*self.primary_color)
            self.set_line_width(0.5)
            self.line(20, 20, 190, 20)
            
            self.set_y(10)
            self.set_font("Helvetica", "B", 8)
            self.set_text_color(*self.secondary_color)
            self.cell(0, 10, "LLM WHISPERER ANALYSIS REPORT", align="R")
            
            self.set_font("Helvetica", "I", 8)
            self.set_text_color(128, 128, 128)
            self.set_y(10)
            self.cell(0, 10, "Confidential - For Internal Use Only", align="L")
            self.ln(15)

    def footer(self):
        self.set_y(-20)
        self.set_draw_color(*self.accent_color)
        self.set_line_width(0.2)
        self.line(20, self.get_y(), 190, self.get_y())
        
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(128, 128, 128)
        date_str = datetime.now().strftime("%B %d, %Y")
        self.cell(0, 10, f"Generated on {date_str}", align="L")
        
        self.set_font("Helvetica", "B", 8)
        self.set_text_color(*self.secondary_color)
        self.cell(0, 10, f"Page {self.page_no()} of {{nb}}", align="R")

    def create_title_page(self, title="Extracted Content", subtitle="LLM Whisperer Analysis Report"):
        self.add_page()
        self._title_added = True
        
        # Add a decorative element
        self.set_fill_color(*self.primary_color)
        self.rect(0, 0, 10, 297, "F")
        
        self.set_y(80)
        self.set_font("Helvetica", "B", 32)
        self.set_text_color(*self.secondary_color)
        self.multi_cell(0, 15, title.upper(), align="L")
        
        self.ln(5)
        self.set_draw_color(*self.primary_color)
        self.set_line_width(2)
        self.line(20, self.get_y(), 80, self.get_y())
        self.ln(10)
        
        if subtitle:
            self.set_font("Helvetica", "", 18)
            self.set_text_color(100, 100, 100)
            self.cell(0, 10, subtitle, align="L", ln=True)
            
        self.set_y(-60)
        self.set_font("Helvetica", "", 10)
        self.set_text_color(128, 128, 128)
        self.cell(0, 6, "This report contains automated extractions and analysis", align="L", ln=True)
        self.cell(0, 6, "performed by the LLM Whisperer engine.", align="L", ln=True)
        
        self.ln(10)
        self.set_font("Helvetica", "B", 10)
        self.set_text_color(*self.secondary_color)
        self.cell(0, 6, "UNSTRACT INC.", align="L", ln=True)

    def write_heading(self, text, level=1):
        if not self.page_no():
            self.add_page()

        if level == 0:
            self.set_font("Helvetica", "B", 24)
            self.set_text_color(*self.primary_color)
            self.ln(10)
        elif level == 1:
            self.set_font("Helvetica", "B", 18)
            self.set_text_color(*self.secondary_color)
            self.ln(8)
        else:
            self.set_font("Helvetica", "B", 14)
            self.set_text_color(*self.secondary_color)
            self.ln(5)
        
        try:
            safe_text = text.encode('latin-1', 'replace').decode('latin-1')
        except:
            safe_text = text
            
        self.cell(0, 12, safe_text, ln=True)
        
        if level == 1:
            self.set_draw_color(*self.primary_color)
            self.set_line_width(0.7)
            self.line(20, self.get_y() - 2, 100, self.get_y() - 2)
            self.ln(6)
            
        self.set_font("Helvetica", size=11)
        self.set_text_color(*self.text_color)

    def add_entry(self, tag, text, image_path=None):
        if not self.page_no():
            if not self._title_added:
                self.add_page()
            else:
                self.add_page()

        self.write_heading(tag, level=1)
        
        if image_path and os.path.exists(image_path):
            try:
                # Center the image with a subtle border
                available_width = 170
                self.image(image_path, x=20, w=available_width)
                self.ln(5)
            except Exception as e:
                self.set_font("Helvetica", "I", 9)
                self.set_text_color(200, 0, 0)
                self.multi_cell(0, 10, f"[Image Error: {e}]")
                self.set_text_color(*self.text_color)
                self.ln()
        
        if text:
            # Box for text to make it look cleaner
            self.set_fill_color(*self.accent_color)
            self.set_font("Courier", size=9) # Use Courier for fixed-width/extraction feel or Helvetica
            
            # Count lines to estimate height for background
            try:
                safe_text = text.encode('latin-1', 'replace').decode('latin-1')
            except:
                safe_text = "Error encoding text."
            
            # Instead of a full box which might break pages weirdly, let's use a left border
            self.set_draw_color(*self.primary_color)
            self.set_line_width(0.5)
            
            # We'll use multi_cell but keep track of position
            start_y = self.get_y()
            self.set_font("Helvetica", size=10)
            self.multi_cell(0, 6, safe_text)
            end_y = self.get_y()
            
            # Draw a vertical line on the left of the text
            self.line(22, start_y, 22, end_y)
        else:
            self.set_font("Helvetica", "I", 10)
            self.set_text_color(128, 128, 128)
            self.multi_cell(0, 5, "[No content detected]")
            
        self.ln(15)

    def save(self, output_path):
        self.alias_nb_pages()
        self.output(output_path)

    def save(self, output_path):
        self.alias_nb_pages()
        self.output(output_path)