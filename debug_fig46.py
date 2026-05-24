import fitz
import sys
from tools.extract_pdf_figures import find_captions, image_bboxes, drawing_bboxes

doc = fitz.open("Vishram Singh Textbook of Anatomy Vol 1.pdf")
for page_idx in range(50, 150):
    page = doc[page_idx]
    captions = find_captions(page, None)
    for cap in captions:
        if cap.figure == 6 and cap.chapter == 4:
            print(f"Found fig 4.6 on page {page_idx+1}")
            print(f"Caption bbox: {cap.bbox}")
            
            graphics = image_bboxes(page) + drawing_bboxes(page)
            for r in graphics:
                print(f"Graphic: {r}")
