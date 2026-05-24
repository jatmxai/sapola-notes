import fitz
import re
import sys
from pathlib import Path

FIGURE_RE = re.compile(r"\bFig\.\s*(\d{1,2})\.(\d{1,3})", re.IGNORECASE)

def is_label_candidate(text: str) -> bool:
    if not text:
        return False
    if "Fig." in text or "fig." in text:
        return False
    if len(text) > 200:
        return False
        
    letters = [char for char in text if char.isalpha()]
    if letters and sum(1 for char in letters if char.isupper()) / len(letters) > 0.85:
        return False
        
    paragraph_words = {
        "the", "these", "this", "that", "therefore", "however", "because", "which", "whereas", "it", "they", "in", "a", "an", "is", "are"
    }
    
    words = text.split()
    if not words: return True
    
    first_word = words[0].strip(".,:;").lower()
    
    # If it starts with a common paragraph word, it's a paragraph
    if first_word in paragraph_words and len(words) > 5:
        return False
        
    # If there are many lowercase common words, it's likely a paragraph
    common_word_count = sum(1 for w in words if w.strip(".,:;").lower() in paragraph_words)
    if common_word_count > 3 and len(words) > 10:
        return False
        
    return True

def is_header_or_footer(rect, page_height):
    if rect.y1 < page_height * 0.08:
        return True
    if rect.y0 > page_height * 0.92:
        return True
    return False

def test_ocr_bounding(pdf_path, page_num):
    doc = fitz.open(pdf_path)
    page = doc[page_num - 1]
    
    blocks = page.get_text("dict")["blocks"]
    text_blocks = [b for b in blocks if b["type"] == 0]
    
    page_height = page.rect.height
    page_width = page.rect.width
    midpoint = page_width / 2

    for index, block in enumerate(text_blocks):
        text = "".join(s["text"] for l in block["lines"] for s in l["spans"]).strip()
        match = FIGURE_RE.search(text)
        if not match:
            continue
            
        figname = f"fig_{match.group(1).zfill(2)}_{match.group(2).zfill(3)}.png"
        cap_rect = fitz.Rect(block["bbox"])
        
        if cap_rect.width > page_width * 0.55:
            col_x0, col_x1 = 0, page_width
        elif (cap_rect.x0 + cap_rect.x1)/2 < midpoint:
            col_x0, col_x1 = 0, midpoint
        else:
            col_x0, col_x1 = midpoint, page_width
            
        column_width = col_x1 - col_x0
            
        ceiling_y = 0
        preceding_text = ""
        
        for other_block in text_blocks:
            other_rect = fitz.Rect(other_block["bbox"])
            other_text = "".join(s["text"] for l in other_block["lines"] for s in l["spans"]).strip()
            
            if is_header_or_footer(other_rect, page_height):
                if ceiling_y == 0: 
                    ceiling_y = other_rect.y1
                continue
                
            if other_rect.y1 < cap_rect.y0 - 5: 
                if max(0, min(other_rect.x1, col_x1) - max(other_rect.x0, col_x0)) > 20:
                    # Treat it as a ceiling IF it's NOT a label (meaning it's a paragraph or table)
                    if not is_label_candidate(other_text) or "Table" in other_text[:15]:
                        if other_rect.y1 > ceiling_y:
                            ceiling_y = other_rect.y1
                            preceding_text = other_text
        
        diagram_rect = fitz.Rect(col_x0, ceiling_y, col_x1, cap_rect.y0)
        
        print(f"--- {figname} ---")
        print(f"Found Ceiling Y: {ceiling_y}")
        print(f"Preceding Text: {preceding_text[:100]}...")
        
        dpi = 150
        scale = dpi / 72.0
        pix = page.get_pixmap(dpi=dpi)
        import cv2
        import numpy as np
        img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
        if pix.n == 3: img = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
        else: img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
        
        x0 = int(diagram_rect.x0 * scale)
        y0 = int(diagram_rect.y0 * scale)
        x1 = int(diagram_rect.x1 * scale)
        y1 = int(diagram_rect.y1 * scale)
        
        cv2.rectangle(img, (x0, y0), (x1, y1), (0, 0, 255), 2)
        cv2.imwrite(f"test_ocr_bounds_{figname}", img)

if __name__ == "__main__":
    test_ocr_bounding("Vishram Singh Textbook of Anatomy Vol 1.pdf", 26)
